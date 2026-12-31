"""Enki cloud API client (Leroy Merlin / Adeo)."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import aiohttp

from ..const import DEVICE_TYPE_LIGHTS, LOGGER
from ..domain.airco import build_airconditioner_payload, parse_airconditioner_state
from ..domain.camera_events import parse_camera_events
from ..domain.camera_settings import parse_camera_status
from ..domain.capabilities import EnkiCapabilityProfile, seed_catalogue_capabilities
from ..domain.energy_history import MONTHLY, parse_energy_history
from ..domain.models import EnkiDevice, EnkiDiscoveryRecord, EnkiScenario
from ..domain.profile import (
    build_discovery_record,
    integration_supports_device,
    profile_fingerprint,
    profile_to_export_dict,
    sanitize_poll_state,
)
from ..domain.security import (
    EnkiSecuritySystem,
    parse_configured_modes,
    parse_security_state,
    security_id_from_tile,
)
from ..domain.videophone import parse_videophone_events, parse_videophone_state
from ..exceptions import EnkiApiNotFoundError, EnkiAuthError, EnkiConnectionError
from ..lib.bff import parse_bff_power
from ..lib.command_override import POLICY_MANUAL
from ..lib.conversion import (
    direction_to_enki_rotation,
    enki_rotation_to_direction,
    merge_light_state_payload,
)
from ..lib.enki_scope import device_in_enki_scope
from ..lib.production import parse_production_value
from ..lib.shutter import normalize_shutter_position
from .auth import EnkiAuthSession
from .capability_routing import CAPABILITY_READS, CapabilityRead
from .device_metadata import refresh_device_metadata
from .gateway_keys import fetch_mobile_config
from .meari_signaling import MeariSignalingError, MeariSignalingSession
from .transport import OK_WITH_BODY, EnkiHttpClient
from .videophone_signaling import VideophoneLiveSession

_DISCOVERY_CONCURRENCY = 8
_CAMERA_SETTINGS_TTL_SECONDS = 300.0
# The consumption history moves by the day, so re-reading it every poll would
# only spend requests. An hour keeps the month's running total fresh enough.
_ENERGY_HISTORY_TTL_SECONDS = 3600.0


def _referentiel_model(node_info: dict[str, Any], device_info: dict[str, Any]) -> str | None:
    for key in ("modelNumber", "commercialReference", "reference"):
        for source in (node_info, device_info):
            value = source.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


class EnkiAPI:
    """Async facade over Enki REST micro-services.

    Composes :class:`EnkiAuthSession` (OAuth) and :class:`EnkiHttpClient`
    (per-domain HTTP). Platform modules call the public ``async_*`` methods;
    discovery and state refresh stay internal.
    """

    def __init__(
        self,
        username: str,
        password: str | None = None,
        *,
        refresh_token: str | None = None,
    ) -> None:
        self._auth = EnkiAuthSession(username, password, refresh_token=refresh_token)
        self._session: aiohttp.ClientSession | None = None
        self._http: EnkiHttpClient | None = None
        self._discovery_records: list[EnkiDiscoveryRecord] = []
        self._referentiel_cache: dict[str, dict[str, Any]] = {}
        self._scenarios: tuple[EnkiScenario, ...] = ()
        # home_id -> securityId, from the dashboard SECURITY tile (not a node).
        self._security_ids: dict[str, str] = {}
        self._pending_security_ids: dict[str, str] = {}
        self._security: tuple[EnkiSecuritySystem, ...] = ()
        # node_id -> (monotonic time, parsed settings) for meari cameras.
        self._camera_settings_cache: dict[str, tuple[float, dict[str, Any]]] = {}
        # node_id -> (monotonic time, parsed month-to-date energy) (#270).
        self._energy_history_cache: dict[str, tuple[float, dict[str, Any]]] = {}
        self._node_fingerprints: dict[str, str] = {}
        self._profile_read_errors: dict[str, dict[str, str]] = {}
        self._profile_read_reports: dict[str, dict[str, dict[str, Any]]] = {}
        self._profile_poll_state: dict[str, dict[str, Any]] = {}
        self._pending_fingerprints: dict[str, str] = {}
        self._pending_read_errors: dict[str, dict[str, str]] = {}
        self._pending_read_reports: dict[str, dict[str, dict[str, Any]]] = {}
        self._pending_poll_state: dict[str, dict[str, Any]] = {}

    @property
    def refresh_token(self) -> str | None:
        """The session's current refresh token, for an entry that stores one (#325)."""
        return self._auth.refresh_token

    async def async_close(self) -> None:
        """Close the underlying HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()
        self._session = None
        self._http = None

    async def _ensure_token(self) -> None:
        """Ensure a valid OAuth token (refresh, then password grant)."""
        http = await self._get_http()
        await http.ensure_token()

    async def async_list_homes(self) -> list[str]:
        """Home ids on the account, for the cloud-push MQTT subscriptions (#418)."""
        http = await self._get_http()
        return await http.get_homes()

    async def async_access_token(self, *, force_refresh: bool = False) -> str:
        """A valid access token, which is also the cloud-push MQTT password (#418).

        ``force_refresh`` discards the cached token first, for an MQTT reconnect
        that the broker refused: the token it rejected must not be sent again.
        """
        http = await self._get_http()
        if force_refresh:
            self._auth.invalidate()
        await http.ensure_token()
        token = self._auth.access_token
        if token is None:
            raise EnkiAuthError("No access token after refresh")
        return token

    async def _get_http(self) -> EnkiHttpClient:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
            )
            self._http = EnkiHttpClient(
                self._auth,
                self._session,
            )
        assert self._http is not None
        return self._http

    async def async_connect(self) -> None:
        """Authenticate with Keycloak (resource-owner password grant)."""
        http = await self._get_http()
        await self._auth.connect(http.session)

    async def async_fetch_mobile_settings(self) -> dict[str, Any] | None:
        """Fetch Enki app settings (maintenance flags, min app version, …)."""
        http = await self._get_http()
        try:
            payload = await fetch_mobile_config(http)
        except EnkiConnectionError as err:
            LOGGER.debug("Mobile-config settings skipped: %s", err)
            return None
        return payload if isinstance(payload, dict) else None

    async def async_get_devices(self) -> list[EnkiDevice]:
        """Discover all nodes across every home on the account."""
        http = await self._get_http()
        homes = await http.get_homes()

        # Discovery writes into the pending snapshot and only publishes it once
        # every home succeeded. Clearing upfront exposed readers (diagnostics,
        # telemetry) to a half-built snapshot mid-poll, and left them empty for
        # good whenever a poll raised after the reset.
        self._pending_fingerprints = {}
        self._pending_read_errors = {}
        self._pending_read_reports = {}
        self._pending_poll_state = {}
        self._pending_security_ids = {}

        devices: list[EnkiDevice] = []
        records: list[EnkiDiscoveryRecord] = []
        for home_id in homes:
            home_devices, home_records = await self._discover_home(http, home_id)
            devices.extend(home_devices)
            records.extend(home_records)

        self._discovery_records = records
        self._node_fingerprints = self._pending_fingerprints
        self._profile_read_errors = self._pending_read_errors
        self._profile_read_reports = self._pending_read_reports
        self._profile_poll_state = self._pending_poll_state
        self._security_ids = self._pending_security_ids
        return devices

    @property
    def discovery_records(self) -> list[EnkiDiscoveryRecord]:
        return list(self._discovery_records)

    def read_errors_for_fingerprint(self, fingerprint: str) -> dict[str, str]:
        """Anonymized API read failures from the last poll (no node or home ids)."""
        return dict(self._profile_read_errors.get(fingerprint, {}))

    def read_reports_for_fingerprint(self, fingerprint: str) -> dict[str, dict[str, Any]]:
        """Anonymized full request/response reports for the last poll's read failures."""
        return dict(self._profile_read_reports.get(fingerprint, {}))

    def poll_state_for_fingerprint(self, fingerprint: str) -> dict[str, Any]:
        """Anonymized state values merged from the last poll (no node or home ids)."""
        return dict(self._profile_poll_state.get(fingerprint, {}))

    def _register_node_profile(self, node_id: str, record: EnkiDiscoveryRecord) -> None:
        export = profile_to_export_dict(record, integration_version="", ha_version="")
        self._pending_fingerprints[node_id] = profile_fingerprint(export)

    def _register_poll_state(self, node_id: str, state: dict[str, Any]) -> None:
        fingerprint = self._pending_fingerprints.get(node_id)
        if not fingerprint:
            return
        sanitized = sanitize_poll_state(state)
        if sanitized:
            self._pending_poll_state[fingerprint] = sanitized

    def _note_read_error(
        self,
        node_id: str,
        *,
        service: str,
        capability: str,
        err: Exception,
    ) -> None:
        fingerprint = self._pending_fingerprints.get(node_id)
        if not fingerprint:
            return
        status = getattr(err, "status", None)
        label = f"HTTP {status}" if status else err.__class__.__name__
        key = f"{service}/{capability}"
        self._pending_read_errors.setdefault(fingerprint, {})[key] = label
        report = getattr(err, "report", None)
        if report:
            self._pending_read_reports.setdefault(fingerprint, {})[key] = report

    @property
    def scenarios(self) -> tuple[EnkiScenario, ...]:
        return self._scenarios

    async def async_videophone_events(self, home_id: str, node_id: str) -> list[dict[str, Any]]:
        """The doorbell's event list, newest first, for the media source (#267).

        The poll reduces this to the latest call; browsing Media needs all of it,
        so the read lives here rather than on the coordinator's cached state.
        """
        http = await self._get_http()
        payload = await http.get_videophone_events(home_id, node_id)
        items = payload.get("items") if isinstance(payload, dict) else None
        return items if isinstance(items, list) else []

    async def async_refresh_scenarios(self) -> None:
        """Load scenario list for every home on the account (best-effort, atomic)."""
        http = await self._get_http()
        try:
            home_ids = await http.get_homes()
        except EnkiConnectionError as err:
            LOGGER.debug("Scenario list skipped, cannot list homes: %s", err)
            return

        if not home_ids:
            self._scenarios = ()
            return

        scenarios: list[EnkiScenario] = []
        failed = False

        async def load_home(home_id: str) -> None:
            nonlocal failed
            try:
                items = await http.list_scenarios(home_id)
            except Exception as err:  # noqa: BLE001 - one home must not break the poll
                LOGGER.debug("Scenario list skipped for home %s: %s", home_id, err)
                failed = True
                return
            for item in items:
                parsed = _parse_scenario(item, home_id)
                if parsed is not None:
                    scenarios.append(parsed)

        await asyncio.gather(*(load_home(home_id) for home_id in sorted(home_ids)))

        if failed:
            return

        self._scenarios = tuple(scenarios)

    @property
    def security_systems(self) -> tuple[EnkiSecuritySystem, ...]:
        return self._security

    async def async_refresh_security(self) -> None:
        """Read each home's alarm state and configured modes (best-effort)."""
        if not self._security_ids:
            self._security = ()
            return
        http = await self._get_http()
        systems: list[EnkiSecuritySystem] = []
        for home_id, security_id in sorted(self._security_ids.items()):
            try:
                state = await http.get_security_state(home_id)
                modes = await http.get_security_modes(home_id)
            except EnkiConnectionError as err:
                LOGGER.debug("Alarm state skipped for home %s: %s", home_id, err)
                continue
            system = parse_security_state(
                state,
                home_id=home_id,
                security_id=security_id,
                configured_modes=parse_configured_modes(modes),
            )
            if system is not None:
                systems.append(system)
        self._security = tuple(systems)

    async def async_set_security_mode(self, home_id: str, security_id: str, mode: str) -> None:
        """Arm or disarm a home's alarm."""
        http = await self._get_http()
        await http.set_security_mode(home_id, security_id, mode)

    async def _discover_home(
        self,
        http: EnkiHttpClient,
        home_id: str,
    ) -> tuple[list[EnkiDevice], list[EnkiDiscoveryRecord]]:
        dashboard = await http.get_dashboard(home_id)
        sections = dashboard.get("sections", [])
        items = [item for section in sections for item in section.get("items", [])]
        if LOGGER.isEnabledFor(logging.DEBUG):
            # A home that is seen but yields no devices gives no other clue today:
            # log the dashboard shape (keys and counts only, never ids or values)
            # so a "nothing shows up" report tells us where the items went (#401).
            LOGGER.debug(
                "Enki dashboard shape: top-level keys=%s, %d section(s), %d item(s)",
                sorted(dashboard.keys()),
                len(sections),
                len(items),
            )
            for section in sections:
                LOGGER.debug(
                    "Enki dashboard section: keys=%s, %d item(s)",
                    sorted(section.keys()),
                    len(section.get("items", [])),
                )
            for item in items:
                metadata = item.get("metadata") or {}
                LOGGER.debug(
                    "Enki dashboard item: metadata keys=%s, deviceType=%s",
                    sorted(metadata.keys()),
                    metadata.get("deviceType"),
                )
        # The alarm is a dashboard tile, not a node: no deviceId, so it never
        # reaches device discovery. Its securityId is all the alarm API needs.
        for item in items:
            security_id = security_id_from_tile(item)
            if security_id is not None:
                self._pending_security_ids[home_id] = security_id
        semaphore = asyncio.Semaphore(_DISCOVERY_CONCURRENCY)

        async def discover_item(
            item: dict[str, Any],
        ) -> tuple[EnkiDevice | None, EnkiDiscoveryRecord | None]:
            async with semaphore:
                try:
                    return await self._discover_dashboard_item(http, home_id, item)
                except Exception as err:  # noqa: BLE001 - one item must not break discovery
                    LOGGER.debug("Dashboard item skipped in home %s: %s", home_id, err)
                    return None, None

        results = await asyncio.gather(*(discover_item(item) for item in items))

        devices: list[EnkiDevice] = []
        records: list[EnkiDiscoveryRecord] = []
        for device, record in results:
            if record is not None:
                records.append(record)
            if device is not None:
                devices.append(device)
        return devices, records

    async def _get_referentiel_device(
        self,
        http: EnkiHttpClient,
        device_id: str,
    ) -> dict[str, Any]:
        if device_id not in self._referentiel_cache:
            self._referentiel_cache[device_id] = await http.get_referentiel_device(device_id)
        return self._referentiel_cache[device_id]

    async def _discover_dashboard_item(
        self,
        http: EnkiHttpClient,
        home_id: str,
        item: dict[str, Any],
    ) -> tuple[EnkiDevice | None, EnkiDiscoveryRecord | None]:
        metadata = item.get("metadata", {})
        if "nodeId" not in metadata or "deviceId" not in metadata:
            return None, None

        node_id = metadata["nodeId"]
        device_id = metadata["deviceId"]
        bff_type = metadata.get("deviceType", "")
        main_change_capability = metadata.get("mainChangeCapability") or {}
        main_change_endpoints = [
            endpoint
            for endpoint in (main_change_capability.get("endpoints") or [])
            if isinstance(endpoint, dict) and endpoint.get("id") is not None
        ]

        node_info = await http.get_node(home_id, node_id)
        device_info = await self._get_referentiel_device(http, device_id)
        device_type = device_info.get("type") or bff_type
        possible_values = device_info.get("possibleValues", {})
        power_production = parse_bff_power(item.get("description"))

        title = item.get("title") or {}
        device_name = title.get("label") or node_id
        model = _referentiel_model(node_info, device_info)
        # A catalogue model whose referentiel declares nothing (BE_ELHE_1) is
        # seeded from what a reporter probed on the hardware, so discovery and
        # every later poll (profile is rebuilt from device.capabilities) see it.
        capabilities = seed_catalogue_capabilities(model, device_info.get("capabilities", []))

        skeleton = EnkiDevice(
            home_id=home_id,
            device_id=device_id,
            node_id=node_id,
            device_name=device_name,
            device_type=device_type,
            is_enabled=item.get("isEnabled", True),
            state=item.get("state", "ACTIVE"),
            capabilities=capabilities,
            possible_values=possible_values,
            bff_device_type=bff_type,
            main_change_capability_id=metadata.get("mainChangeCapabilityId"),
            main_change_capability_endpoints=main_change_endpoints,
            power_production=power_production,
            referentiel_i18n=str(device_info.get("i18n") or ""),
            referentiel_model=str(model or ""),
        )
        manufacturer = (
            node_info.get("manufacturerId")
            or device_info.get("manufacturerId")
            or device_info.get("manufacturer")
        )
        manufacturer_str = str(manufacturer) if manufacturer else None

        if not device_in_enki_scope(manufacturer=manufacturer_str, device_type=device_type):
            LOGGER.debug(
                "Skipping non-Enki device %s (manufacturer=%s, type=%s), "
                "third-party Zigbee belongs in Zigbee2MQTT or ZHA",
                device_name,
                manufacturer_str or "unknown",
                device_type,
            )
            supported = False
        else:
            supported = integration_supports_device(skeleton)

        preliminary_firmware = node_info.get("version") or device_info.get("version")
        record = build_discovery_record(
            device_type=device_type,
            bff_device_type=bff_type,
            capabilities=capabilities,
            possible_values=possible_values,
            manufacturer=manufacturer_str,
            model=model,
            firmware_version=str(preliminary_firmware) if preliminary_firmware else None,
            supported_by_integration=supported,
            referentiel_device_id=device_id,
            main_change_capability_id=metadata.get("mainChangeCapabilityId"),
            main_change_capability_endpoints=main_change_endpoints,
            referentiel_i18n=skeleton.referentiel_i18n,
        )
        self._register_node_profile(node_id, record)

        last_reported: dict[str, Any] = {}
        if item.get("isEnabled", True):
            last_reported = await self._refresh_device_state(http, skeleton, node_info)
            try:
                await refresh_device_metadata(
                    http,
                    skeleton,
                    last_reported,
                    note_error=self._note_read_error,
                )
            except Exception as err:  # noqa: BLE001 - metadata must never break discovery
                LOGGER.debug(
                    "Device metadata skipped for node %s: %s",
                    node_id,
                    err,
                    exc_info=LOGGER.isEnabledFor(logging.DEBUG),
                )

        if last_reported.get("firmware_version"):
            # Patch in place: rebuilding the record here silently dropped every
            # field the builder gained since.
            record = replace(
                record,
                firmware_version=str(last_reported["firmware_version"]),
            )

        self._register_poll_state(node_id, {**node_info, **last_reported})

        if not supported:
            LOGGER.debug(
                "Skipping unsupported Enki device type %s (%s)",
                device_type,
                item.get("title", {}).get("label"),
            )
            return None, record

        return (
            EnkiDevice(
                home_id=home_id,
                device_id=device_id,
                node_id=node_id,
                device_name=device_name,
                device_type=device_type,
                is_enabled=item.get("isEnabled", True),
                state=item.get("state", "ACTIVE"),
                capabilities=capabilities,
                possible_values=possible_values,
                last_reported_value={**node_info, **last_reported},
                bff_device_type=bff_type,
                main_change_capability_id=metadata.get("mainChangeCapabilityId"),
                main_change_capability_endpoints=main_change_endpoints,
                power_production=power_production,
                referentiel_i18n=str(device_info.get("i18n") or ""),
                referentiel_model=str(model or ""),
            ),
            record,
        )

    async def _refresh_device_state(
        self,
        http: EnkiHttpClient,
        device: EnkiDevice,
        node_info: dict[str, Any],
    ) -> dict[str, Any]:
        """Load live state based on referentiel capabilities (not only device type)."""
        profile = device.profile
        home_id = device.home_id
        node_id = device.node_id

        if profile.is_fan:
            return await self._read_fan_state(http, home_id, node_id)

        if profile.is_cover:
            return await self._read_shutter_state(http, device)

        if profile.is_camera:
            state = await self._read_camera_state(http, home_id, node_id)
            if profile.supports_camera_settings:
                state.update(await self._read_camera_settings(http, home_id, node_id))
            return state

        if profile.is_videophone:
            return await self._read_videophone_state(http, home_id, node_id)

        state: dict[str, Any] = {}

        if profile.supports_light_state or device.device_type == DEVICE_TYPE_LIGHTS:
            try:
                light_state = await self._read_light_payload(http, home_id, node_id)
                state.update(light_state)
                if light_state.get("power"):
                    state["light_power"] = light_state["power"]
            except EnkiConnectionError as err:
                LOGGER.debug("Light state skipped for node %s: %s", node_id, err)
                self._note_read_error(
                    node_id,
                    service="lighting",
                    capability="check-light-state",
                    err=err,
                )

        if profile.supports_electrical_power or profile.is_boiler_switch:
            try:
                power_details = await http.get_electrical_power(home_id, node_id)
                state["electrical_power"] = power_details.get("lastReportedValue")
                state["electrical_endpoints"] = power_details.get("endpoints", [])
                if not state.get("power") and isinstance(state["electrical_power"], str):
                    state["power"] = state["electrical_power"]
            except EnkiConnectionError as err:
                LOGGER.debug("Electrical power skipped for node %s: %s", node_id, err)
                self._note_read_error(
                    node_id,
                    service="power",
                    capability="check-electrical-power",
                    err=err,
                )

        if profile.supports_electrical_consumption:
            try:
                consumption = await http.get_instant_consumption(home_id, node_id)
                if consumption:
                    state["electrical_consumption"] = consumption.get("lastReportedValue")
                    unit = consumption.get("unit")
                    if isinstance(unit, str):
                        state["electrical_consumption_unit"] = unit
                    # Enki's own timestamp: it moves when the value changes, not
                    # when we read it, so an old date is a quiet device (#279).
                    reported_at = consumption.get("lastReportedDate")
                    if isinstance(reported_at, str):
                        state["electrical_consumption_at"] = reported_at
            except EnkiConnectionError as err:
                LOGGER.debug("Electrical consumption skipped for node %s: %s", node_id, err)
                self._note_read_error(
                    node_id,
                    service="consumption",
                    capability="check-instant-consumption",
                    err=err,
                )

        if profile.supports_electrical_consumption:
            state.update(await self._async_energy_history(http, home_id, node_id))

        if profile.supports_airconditioner_state:
            state.update(await self._read_airco_state(http, home_id, node_id))

        if profile.supports_fan_speed:
            try:
                data = await http.airflow_get(home_id, node_id, "check-fan-speed")
                state["fan_speed"] = data["lastReportedValue"]
            except EnkiConnectionError as err:
                LOGGER.debug("Fan speed skipped for node %s: %s", node_id, err)
                self._note_read_error(
                    node_id,
                    service="airflow",
                    capability="check-fan-speed",
                    err=err,
                )

        if profile.supports_airflow_mode:
            try:
                data = await http.airflow_get(home_id, node_id, "check-airflow-mode")
                state["airflow_mode"] = data["lastReportedValue"]
            except EnkiConnectionError as err:
                LOGGER.debug("Airflow mode skipped for node %s: %s", node_id, err)
                self._note_read_error(
                    node_id,
                    service="airflow",
                    capability="check-airflow-mode",
                    err=err,
                )

        if profile.is_inverter and device.power_production is not None:
            state.setdefault("power_production", device.power_production)

        await self._append_capability_states(http, home_id, node_id, profile, state)
        return state

    async def _append_capability_states(
        self,
        http: EnkiHttpClient,
        home_id: str,
        node_id: str,
        profile: EnkiCapabilityProfile,
        state: dict[str, Any],
    ) -> None:
        """Best-effort parallel reads for sensor / heating micro-services."""
        caps = profile.capabilities

        async def read_one(read: CapabilityRead) -> tuple[str, Any] | None:
            if read.capability not in caps and not (
                read.also_when is not None and read.also_when(profile)
            ):
                return None
            if read.skip is not None and read.skip(profile):
                return None
            try:
                data = await http.capability_get(
                    read.transport_id,
                    home_id,
                    node_id,
                    read.capability,
                )
            except EnkiConnectionError as err:
                LOGGER.debug(
                    "Capability %s skipped for node %s: %s",
                    read.capability,
                    node_id,
                    err,
                )
                self._note_read_error(
                    node_id,
                    service=read.transport_id,
                    capability=read.capability,
                    err=err,
                )
                return None
            if data and "lastReportedValue" in data:
                value = data["lastReportedValue"]
                if read.state_key in {"power_production", "energy_production"}:
                    parsed = parse_production_value(value)
                    if parsed is not None:
                        return read.state_key, parsed
                return read.state_key, value
            return None

        results = await asyncio.gather(*(read_one(read) for read in CAPABILITY_READS))
        for result in results:
            if result is not None:
                state[result[0]] = result[1]

    async def _read_camera_state(
        self,
        http: EnkiHttpClient,
        home_id: str,
        node_id: str,
    ) -> dict[str, Any]:
        """Motion / SD state derived from the Lexman camera event list."""
        try:
            data = await http.get_camera_events(home_id, node_id)
        except EnkiConnectionError as err:
            LOGGER.debug("Camera events skipped for node %s: %s", node_id, err)
            self._note_read_error(
                node_id,
                service="camera",
                capability="events",
                err=err,
            )
            return {}
        items = data.get("items", []) if isinstance(data, dict) else []
        return parse_camera_events(items if isinstance(items, list) else [])

    async def _read_airco_state(
        self,
        http: EnkiHttpClient,
        home_id: str,
        node_id: str,
    ) -> dict[str, Any]:
        """What an Equation air conditioner reports about itself (#286)."""
        try:
            payload = await http.get_airconditioner_state(home_id, node_id)
        except EnkiConnectionError as err:
            LOGGER.debug("Air conditioner state skipped for node %s: %s", node_id, err)
            self._note_read_error(
                node_id,
                service="equation_airco",
                capability="check-airconditioner-state",
                err=err,
            )
            return {}
        return parse_airconditioner_state(payload)

    async def _read_videophone_state(
        self,
        http: EnkiHttpClient,
        home_id: str,
        node_id: str,
    ) -> dict[str, Any]:
        """Connection and latest calls of a video doorbell (#233)."""
        state: dict[str, Any] = {}
        for label, read, parse in (
            ("check-videophone-state", http.get_videophone_state, parse_videophone_state),
            ("check-videophone-events", http.get_videophone_events, self._parse_events),
        ):
            try:
                state.update(parse(await read(home_id, node_id)))
            except EnkiConnectionError as err:
                LOGGER.debug("Videophone %s skipped for node %s: %s", label, node_id, err)
                self._note_read_error(node_id, service="videophone", capability=label, err=err)
        return state

    @staticmethod
    def _parse_events(payload: dict[str, Any]) -> dict[str, Any]:
        items = payload.get("items") if isinstance(payload, dict) else None
        return parse_videophone_events(items if isinstance(items, list) else [])

    async def _async_energy_history(
        self,
        http: EnkiHttpClient,
        home_id: str,
        node_id: str,
    ) -> dict[str, Any]:
        """Energy consumed so far this month, read at most once an hour (#270).

        The service answers the period enclosing `startDate`, so asking for now
        returns the current month in daily buckets. A failed read keeps the last
        value rather than dropping to None: an unavailable energy total looks to
        Home Assistant like a meter that reset.
        """
        cached = self._energy_history_cache.get(node_id)
        now = time.monotonic()
        if cached is not None and now - cached[0] < _ENERGY_HISTORY_TTL_SECONDS:
            return cached[1]

        start_date = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        try:
            payload = await http.get_energy_history(home_id, node_id, start_date, MONTHLY)
        except EnkiConnectionError as err:
            LOGGER.debug("Energy history skipped for node %s: %s", node_id, err)
            self._note_read_error(
                node_id, service="consumption", capability="consumption/nodes", err=err
            )
            # Re-stamp on failure too, or a service that refuses us once is asked
            # again on every poll instead of once an hour.
            kept = cached[1] if cached is not None else {}
            self._energy_history_cache[node_id] = (now, kept)
            return kept

        state = parse_energy_history(payload)
        self._energy_history_cache[node_id] = (now, state)
        return state

    async def _read_camera_settings(
        self,
        http: EnkiHttpClient,
        home_id: str,
        node_id: str,
    ) -> dict[str, Any]:
        """Current settings of a meari camera, read at most every few minutes.

        The solar camera runs on a battery: there is no reason to ask it for its
        settings every poll, and a write invalidates the cache anyway.
        """
        cached = self._camera_settings_cache.get(node_id)
        now = time.monotonic()
        if cached is not None and now - cached[0] < _CAMERA_SETTINGS_TTL_SECONDS:
            return cached[1]
        try:
            payload = await http.get_camera_status(home_id, node_id)
        except EnkiConnectionError as err:
            LOGGER.debug("Camera settings skipped for node %s: %s", node_id, err)
            self._note_read_error(
                node_id, service="camera_meari", capability="check_camera_state", err=err
            )
            return cached[1] if cached is not None else {}
        state = parse_camera_status(payload)
        self._camera_settings_cache[node_id] = (now, state)
        return state

    async def async_set_camera_setting(
        self,
        home_id: str,
        node_id: str,
        capability: str,
        value: Any,
    ) -> None:
        """Change one meari camera setting; the next poll re-reads them all."""
        http = await self._get_http()
        await http.capability_post(
            "camera_meari",
            home_id,
            node_id,
            capability,
            value,
            ok_statuses=OK_WITH_BODY,
        )
        self._camera_settings_cache.pop(node_id, None)

    async def async_start_videophone_live(
        self,
        home_id: str,
        node_id: str,
        session: VideophoneLiveSession,
    ) -> tuple[str, list[dict[str, Any]]]:
        """Negotiate a live view with a video doorbell for a WebRTC peer (#259)."""
        http = await self._get_http()
        return await session.negotiate(http, home_id, node_id)

    async def async_start_camera_live(
        self,
        home_id: str,
        node_id: str,
        session: MeariSignalingSession,
        offer_sdp: str,
    ) -> None:
        """Negotiate a live view with a meari camera for a WebRTC peer."""
        http = await self._get_http()
        # The solar camera sleeps between events; the app has a route for this.
        # Best-effort: the signaling server may well wake it on its own.
        try:
            await http.wake_camera(home_id, node_id)
        except EnkiConnectionError as err:
            LOGGER.debug("Camera wake-up skipped for node %s: %s", node_id, err)
        info = await http.get_camera_connect_info(home_id, node_id)
        if not info:
            raise MeariSignalingError("the camera service returned no live-view access")
        await session.start(http.session, info, offer_sdp)

    async def _read_fan_state(
        self,
        http: EnkiHttpClient,
        home_id: str,
        node_id: str,
    ) -> dict[str, Any]:
        state: dict[str, Any] = {}

        try:
            speed_data = await http.airflow_get(home_id, node_id, "check-fan-speed")
            if "lastReportedValue" in speed_data:
                state["fan_speed"] = speed_data["lastReportedValue"]
        except EnkiConnectionError as err:
            LOGGER.debug("Fan speed skipped for node %s: %s", node_id, err)
            self._note_read_error(
                node_id,
                service="airflow",
                capability="check-fan-speed",
                err=err,
            )

        try:
            mode_data = await http.airflow_get(home_id, node_id, "check-airflow-mode")
            if "lastReportedValue" in mode_data:
                state["airflow_mode"] = mode_data["lastReportedValue"]
        except EnkiConnectionError as err:
            LOGGER.debug("Airflow mode skipped for node %s: %s", node_id, err)
            self._note_read_error(
                node_id,
                service="airflow",
                capability="check-airflow-mode",
                err=err,
            )

        rotation, rotation_supported = await self._read_fan_rotation(http, home_id, node_id)
        state["airflow_rotation"] = rotation
        state["airflow_rotation_supported"] = rotation_supported

        try:
            light_state = await http.get_light_state(home_id, node_id)
            last_reported = light_state.get("lastReportedValue", {})
            if isinstance(last_reported, dict):
                state["light_power"] = last_reported.get("power", "OFF")
                state["brightness"] = last_reported.get("brightness")
                state["colorTemperature"] = last_reported.get("colorTemperature")
                state["power"] = last_reported.get("power")
        except EnkiConnectionError as err:
            LOGGER.debug("Fan light state skipped for node %s: %s", node_id, err)
            self._note_read_error(
                node_id,
                service="lighting",
                capability="check-light-state",
                err=err,
            )

        try:
            power_details = await http.get_electrical_power(home_id, node_id)
            state["electrical_power"] = power_details.get("lastReportedValue")
            state["electrical_endpoints"] = power_details.get("endpoints", [])
        except EnkiConnectionError as err:
            LOGGER.debug("Electrical power skipped for fan node %s: %s", node_id, err)
            self._note_read_error(
                node_id,
                service="power",
                capability="check-electrical-power",
                err=err,
            )
        return state

    async def _read_fan_rotation(
        self,
        http: EnkiHttpClient,
        home_id: str,
        node_id: str,
    ) -> tuple[str | None, bool]:
        """Best-effort rotation read; optional probes must not fail discovery."""
        try:
            data = await http.airflow_get(home_id, node_id, "check-fan-rotation-direction")
        except (EnkiApiNotFoundError, EnkiConnectionError) as err:
            LOGGER.debug(
                "Optional airflow check-fan-rotation-direction for node %s skipped: %s",
                node_id,
                err,
            )
            return None, False
        direction = enki_rotation_to_direction(data.get("lastReportedValue"))
        return direction, True

    async def _read_light_payload(
        self,
        http: EnkiHttpClient,
        home_id: str,
        node_id: str,
    ) -> dict[str, Any]:
        state = await http.get_light_state(home_id, node_id)
        return state.get("lastReportedValue", {})

    async def _read_shutter_state(
        self,
        http: EnkiHttpClient,
        device: EnkiDevice,
    ) -> dict[str, Any]:
        """Read roller shutter position/opening from api-enki-rolling-prod."""
        home_id = device.home_id
        node_id = device.node_id
        profile = device.profile
        state: dict[str, Any] = {}

        if profile.supports_shutter_position:
            try:
                position_data = await http.motorization_get(
                    home_id,
                    node_id,
                    "check-shutter-position",
                )
                if position_data:
                    normalized = normalize_shutter_position(position_data.get("lastReportedValue"))
                    if normalized is not None:
                        state["shutter_position"] = normalized
            except EnkiConnectionError as err:
                LOGGER.debug("Shutter position skipped for node %s: %s", node_id, err)

        if profile.supports_shutter_opening:
            try:
                opening_data = await http.motorization_get(
                    home_id,
                    node_id,
                    "check-shutter-opening",
                )
                if opening_data:
                    opening = opening_data.get("lastReportedValue")
                    if isinstance(opening, str):
                        state["shutter_opening"] = opening.upper()
            except EnkiConnectionError as err:
                LOGGER.debug("Shutter opening skipped for node %s: %s", node_id, err)

        if profile.supports_roller_shutter_state:
            try:
                roller_state_data = await http.motorization_get(
                    home_id,
                    node_id,
                    "check-roller-shutter-state",
                )
                if roller_state_data:
                    roller_state = roller_state_data.get("lastReportedValue")
                    if isinstance(roller_state, str):
                        state["roller_shutter_state"] = roller_state.upper()
            except EnkiConnectionError as err:
                LOGGER.debug("Roller shutter state skipped for node %s: %s", node_id, err)

        if profile.supports_roller_shutter_mode:
            try:
                mode_data = await http.motorization_get(
                    home_id,
                    node_id,
                    "check-roller-shutter-mode",
                )
                if mode_data:
                    mode = mode_data.get("lastReportedValue")
                    if isinstance(mode, str):
                        state["roller_shutter_mode"] = mode.upper()
            except EnkiConnectionError as err:
                LOGGER.debug("Roller shutter mode skipped for node %s: %s", node_id, err)

        await self._append_capability_states(
            http,
            home_id,
            node_id,
            profile,
            state,
        )
        return state

    # --- public command API --------------------------------------------------

    async def async_switch_electrical_power(
        self,
        home_id: str,
        node_id: str,
        value: str,
        *,
        endpoint: int | None = None,
    ) -> None:
        """Switch electrical power globally or for one BFF endpoint."""
        http = await self._get_http()
        await http.switch_electrical_power(home_id, node_id, value, endpoint=endpoint)

    async def async_power_on_with_timer(self, home_id: str, node_id: str) -> None:
        """Fire a timed dry-contact impulse (power_on_with_timer capability)."""
        http = await self._get_http()
        await http.power_on_with_timer(home_id, node_id)

    async def async_set_fan_rotation(
        self,
        home_id: str,
        node_id: str,
        direction: str,
    ) -> None:
        """Set blade rotation via change-fan-rotation-direction."""
        http = await self._get_http()
        enki_value = direction_to_enki_rotation(direction)
        await http.airflow_post(home_id, node_id, "change-fan-rotation-direction", enki_value)

    async def async_set_airflow_mode(self, home_id: str, node_id: str, mode: str) -> None:
        """Set ventilation mode (MANUAL / BREEZE)."""
        http = await self._get_http()
        await http.airflow_post(home_id, node_id, "change-airflow-mode", mode)

    async def async_set_fan_speed(self, home_id: str, node_id: str, speed: int) -> None:
        """Set fan speed (0 = off, 1–6 = levels)."""
        http = await self._get_http()
        await http.airflow_post(home_id, node_id, "change-fan-speed", speed)

    async def async_set_shutter_position(
        self,
        home_id: str,
        node_id: str,
        position: int,
    ) -> None:
        """Set roller shutter position (0 = closed, 100 = open)."""
        http = await self._get_http()
        await http.motorization_post(
            home_id,
            node_id,
            "change-shutter-position",
            max(0, min(100, position)),
        )

    async def async_switch_roller_shutter(
        self,
        home_id: str,
        node_id: str,
        opening: str,
    ) -> None:
        """Open or close an RTS shutter, which has no position to aim for."""
        http = await self._get_http()
        await http.motorization_post(
            home_id,
            node_id,
            "switch-roller-shutter",
            opening.upper(),
        )

    async def async_stop_shutter(self, home_id: str, node_id: str) -> None:
        """Stop an in-progress shutter movement."""
        http = await self._get_http()
        await http.motorization_post(
            home_id,
            node_id,
            "stop-change-shutter-position",
            with_value=False,
        )

    async def async_set_roller_shutter_mode(
        self,
        home_id: str,
        node_id: str,
        mode: str,
    ) -> None:
        """Set roller shutter wiring direction (NORMAL / INVERTED)."""
        http = await self._get_http()
        await http.motorization_post(
            home_id,
            node_id,
            "change-roller-shutter-mode",
            mode.upper(),
        )

    async def async_execute_shutter_preset(
        self,
        home_id: str,
        node_id: str,
        preset: str,
    ) -> None:
        """Run a stored roller shutter preset from the referentiel."""
        http = await self._get_http()
        await http.motorization_post(
            home_id,
            node_id,
            "execute-preset",
            preset,
        )

    async def async_set_capability_value(
        self,
        home_id: str,
        node_id: str,
        service: str,
        capability: str,
        value: Any,
    ) -> None:
        """POST a change/switch/activate capability on a sensor or heating micro-service."""
        http = await self._get_http()
        await http.capability_post(service, home_id, node_id, capability, value)

    async def async_set_pilot_wire_mode(
        self,
        home_id: str,
        node_id: str,
        mode: str,
    ) -> None:
        """Set pilot wire mode (COMFORT, ECO, OFF, …)."""
        await self.async_set_capability_value(
            home_id,
            node_id,
            "thermostat",
            "switch_pilot_wire_mode",
            mode,
        )

    async def async_set_water_heater_mode(
        self,
        home_id: str,
        node_id: str,
        mode: str,
    ) -> None:
        """Set an Equation water heater's mode (MANUAL, BOOST, CLEAN, …) (#285)."""
        http = await self._get_http()
        await http.post_policy(home_id, node_id, "change_water_heater_mode", mode)

    async def async_set_airconditioner_state(
        self,
        home_id: str,
        node_id: str,
        state: dict[str, Any],
        **changes: Any,
    ) -> dict[str, Any]:
        """Change one thing on an air conditioner without dropping the rest (#286).

        The write carries the whole state, so the caller passes what it last read
        and this applies `changes` on top. Returns the payload sent, so the caller
        can cache it optimistically.
        """
        payload = build_airconditioner_payload(state, **changes)
        http = await self._get_http()
        await http.change_airconditioner_state(home_id, node_id, payload)
        return payload

    async def async_set_thermostat_target_temperature(
        self,
        home_id: str,
        node_id: str,
        temperature: float,
    ) -> None:
        """Set radiator / thermostat target temperature (°C).

        Enki APK 2.25.1 uses command-override (DEROGATION) rather than a direct
        thermostat-prod POST for this capability, see issue #48.

        A DEROGATION only overrides a running schedule: a radiator in MANUAL
        answers 2xx and keeps its setpoint (seen on a Noirot). There the app
        writes a MANUAL policy carrying the new value, so do the same.
        """
        http = await self._get_http()
        try:
            policy = await http.get_current_policy(home_id, node_id)
        except (EnkiConnectionError, aiohttp.ClientError, TimeoutError) as err:
            LOGGER.debug("Current policy unreadable for node %s: %s", node_id, err)
            policy = {}
        if policy.get("type") == POLICY_MANUAL:
            await http.post_manual_setpoint_policy(home_id, node_id, temperature)
            return
        try:
            await http.create_thermostat_setpoint_override(home_id, node_id, temperature)
        except EnkiConnectionError as err:
            if err.status not in {404, 405, 501}:
                raise
            LOGGER.debug(
                "Command-override setpoint failed (%s), trying thermostat-prod POST",
                err,
            )
            await self.async_set_capability_value(
                home_id,
                node_id,
                "thermostat",
                "change_thermostat_target_temperature",
                temperature,
            )

    async def async_set_light_power(self, home_id: str, node_id: str, on: bool) -> None:
        """Turn the ESDK fan light kit on or off (lighting API)."""
        await self.async_change_light_state(
            home_id,
            node_id,
            {"power": "ON" if on else "OFF"},
        )

    async def _current_light_base(
        self,
        http: EnkiHttpClient,
        home_id: str,
        node_id: str,
    ) -> dict[str, Any]:
        """Last reported light state to merge a change onto, tolerant of a read failure.

        change-light-state is a read-modify-write: it echoes the full
        lastReportedValue back on every POST. Some devices (e.g. the Lexman
        connected light CCT v2, #143) reject check-light-state with a business
        error, which must not block the command, fall back to an empty base so
        the write still carries the requested fields instead of raising.
        """
        try:
            current = await http.get_light_state(home_id, node_id)
        except EnkiConnectionError as err:
            LOGGER.debug(
                "check-light-state unavailable for node %s; sending partial payload: %s",
                node_id,
                err,
            )
            return {}
        base = current.get("lastReportedValue", {})
        return base if isinstance(base, dict) else {}

    async def async_change_light_state(
        self,
        home_id: str,
        node_id: str,
        changes: dict[str, Any],
    ) -> None:
        """Apply one or more lighting fields in a single change-light-state call."""
        http = await self._get_http()
        base = await self._current_light_base(http, home_id, node_id)
        payload = merge_light_state_payload(base, changes)
        try:
            await http.change_light_state(home_id, node_id, payload)
        except EnkiConnectionError as err:
            if err.status != 400 or set(changes) != {"power"}:
                raise
            # The lighting service refuses some bulbs outright, read and write
            # both (#337). On/off is the one thing another service can carry, so
            # it is worth one attempt before giving the user an error.
            LOGGER.debug(
                "change-light-state refused for node %s (%s); trying switch-electrical-power",
                node_id,
                err,
            )
            try:
                await http.switch_electrical_power(home_id, node_id, changes["power"])
            except EnkiConnectionError:
                raise err from None

    async def async_change_light_color(
        self,
        home_id: str,
        node_id: str,
        hue: float,
        saturation: float,
    ) -> None:
        """Set an HS colour and switch the bulb into colour mode."""
        http = await self._get_http()
        base = await self._current_light_base(http, home_id, node_id)
        payload = merge_light_state_payload(
            base,
            {"colorMode": "hs", "hue": hue, "saturation": saturation},
        )
        # Null, not absent: the app's model names all six fields on every write
        # and nulls the colour temperature it is not using (APK js2, #337).
        payload["colorTemperature"] = None
        await http.change_light_state(home_id, node_id, payload)

    async def async_change_light_state_field(
        self,
        home_id: str,
        node_id: str,
        parameter: str,
        value: Any,
    ) -> None:
        """Backward-compatible wrapper for single-field lighting updates."""
        await self.async_change_light_state(home_id, node_id, {parameter: value})

    async def async_activate_scenario(self, home_id: str, scenario_id: str) -> None:
        """Trigger an Enki cloud scenario."""
        http = await self._get_http()
        await http.activate_scenario(home_id, scenario_id)


def _parse_scenario(item: dict[str, Any], home_id: str) -> EnkiScenario | None:
    scenario_id = item.get("id")
    if not isinstance(scenario_id, str) or not scenario_id:
        return None
    label = item.get("label")
    enabled = item.get("enabled")
    status = item.get("status")
    return EnkiScenario(
        home_id=home_id,
        scenario_id=scenario_id,
        label=str(label) if isinstance(label, str) and label else scenario_id,
        enabled=bool(enabled) if isinstance(enabled, bool) else True,
        status=str(status) if isinstance(status, str) else "",
    )
