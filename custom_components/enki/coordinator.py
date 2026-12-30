"""Data update coordinator for Enki."""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import EnkiAPI
from .const import (
    CONF_ENABLE_CLOUD_PUSH,
    CONF_REFRESH_TOKEN,
    DEFAULT_ENABLE_CLOUD_PUSH,
    DOMAIN,
    LOGGER,
)
from .domain.models import EnkiDevice
from .exceptions import EnkiAuthError, EnkiConnectionError
from .migration import resolve_scan_interval
from .notifications import EnkiNotifier, notify_for_connection_error
from .telemetry import EnkiTelemetryReporter

if TYPE_CHECKING:
    from .api.cloud_push import EnkiCloudPush, NodeStateChange

# How long an optimistic value stays authoritative against the cloud. The Enki
# cloud can take ~30 s to reflect a command, so a poll inside that window still
# returns the pre-command state; holding a bit past that keeps HA from reverting
# an optimistic change before the cloud catches up (issue #111).
_OPTIMISTIC_HOLD_SECONDS = 45.0


def _override_current(device: EnkiDevice, path: tuple) -> Any:
    """Read the value a stored override targets from live device state."""
    reported = device.last_reported_value
    kind = path[0]
    if kind == "top":
        return reported.get(path[1])
    if kind == "nested":
        parent = reported.get(path[1])
        return parent.get(path[2]) if isinstance(parent, dict) else None
    if kind == "endpoint":
        for endpoint in reported.get("electrical_endpoints") or []:
            if isinstance(endpoint, dict) and endpoint.get("id") == path[1]:
                value = endpoint.get("lastReportedValue")
                return value.get("power") if isinstance(value, dict) else value
    return None


def _override_apply(device: EnkiDevice, path: tuple, value: Any) -> None:
    """Re-apply a held optimistic value onto freshly polled device state."""
    reported = device.last_reported_value
    kind = path[0]
    if kind == "top":
        reported[path[1]] = value
    elif kind == "nested":
        parent = reported.setdefault(path[1], {})
        if isinstance(parent, dict):
            parent[path[2]] = value
    elif kind == "endpoint":
        for endpoint in reported.get("electrical_endpoints") or []:
            if isinstance(endpoint, dict) and endpoint.get("id") == path[1]:
                current = endpoint.get("lastReportedValue")
                if isinstance(current, dict):
                    current["power"] = value
                else:
                    endpoint["lastReportedValue"] = value
                break


class EnkiCoordinator(DataUpdateCoordinator[list[EnkiDevice]]):
    """Poll Enki cloud and expose device snapshots to platforms."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry) -> None:
        self.config_entry = config_entry
        self._suspend_notify = False
        # node_id -> {path: (optimistic value, monotonic expiry)}. Holds optimistic
        # writes authoritative until the cloud reflects them or they expire (#111).
        self._overrides: dict[str, dict[tuple, tuple[Any, float]]] = {}
        # node_id -> {endpoint: power} captured before a fan start, restored on stop
        # to mirror the Cadix pre-fan light configuration optimistically (#106).
        self._fan_light_restore: dict[str, dict[int, str | None]] = {}
        self.api = EnkiAPI(
            config_entry.data[CONF_USERNAME],
            config_entry.data.get(CONF_PASSWORD),
            refresh_token=config_entry.data.get(CONF_REFRESH_TOKEN),
        )
        # What the entry's options looked like when this coordinator was built, so
        # a data-only rewrite, a rotated refresh token, is not read as a settings
        # change that needs the integration reloaded (#325).
        self._known_options = dict(config_entry.options)
        self._cloud_push: EnkiCloudPush | None = None
        self._notifier = EnkiNotifier(hass, config_entry)
        self._telemetry = EnkiTelemetryReporter(hass, config_entry, self)
        scan_interval = resolve_scan_interval(config_entry)
        super().__init__(
            hass,
            LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )

    def options_changed(self) -> bool:
        """True when the entry's options moved since this coordinator read them."""
        current = dict(self.config_entry.options)
        if current == self._known_options:
            return False
        self._known_options = current
        return True

    def _persist_rotated_refresh_token(self) -> None:
        """Keep a federated account's stored token current (#325).

        Keycloak may hand back a new refresh token every time one is used, and
        for an account signed in with Google or Apple that token is the only
        credential there is: lose the current one and the next Home Assistant
        restart has nothing to start from. A password entry is left alone, its
        password is the credential of record, and a token written beside it would
        outlive a password change.
        """
        data = self.config_entry.data
        if data.get(CONF_PASSWORD) is not None:
            return
        current = self.api.refresh_token
        if not current or current == data.get(CONF_REFRESH_TOKEN):
            return
        self.hass.config_entries.async_update_entry(
            self.config_entry, data={**data, CONF_REFRESH_TOKEN: current}
        )

    async def _async_update_data(self) -> list[EnkiDevice]:
        await self._async_sync_maintenance_notification()
        try:
            devices = await self.api.async_get_devices()
        except EnkiAuthError as err:
            # Surfaces HA's native reauth flow (Settings → Repairs) instead of a
            # persistent notification, so the user re-enters the password inline.
            raise ConfigEntryAuthFailed(f"Authentication error: {err}") from err
        except EnkiConnectionError as err:
            notify_for_connection_error(self._notifier, err)
            raise UpdateFailed(f"Cannot reach Enki cloud: {err}") from err
        else:
            self._persist_rotated_refresh_token()
            self._notifier.dismiss_operational_errors()
            try:
                await self._telemetry.async_report(self.api.discovery_records)
            except Exception as err:  # noqa: BLE001 - telemetry must never break polling
                LOGGER.warning(
                    "Enki telemetry skipped after discovery error: %s",
                    err,
                    exc_info=LOGGER.isEnabledFor(logging.DEBUG),
                )
            try:
                await self.api.async_refresh_scenarios()
            except Exception as err:  # noqa: BLE001 - scenarios must never break device poll
                LOGGER.debug(
                    "Scenario refresh skipped: %s",
                    err,
                    exc_info=LOGGER.isEnabledFor(logging.DEBUG),
                )
            try:
                await self.api.async_refresh_security()
            except Exception as err:  # noqa: BLE001 - the alarm must never break device poll
                LOGGER.debug(
                    "Alarm refresh skipped: %s",
                    err,
                    exc_info=LOGGER.isEnabledFor(logging.DEBUG),
                )
            return self._apply_optimistic_overrides(devices)

    async def _async_sync_maintenance_notification(self) -> None:
        """Re-check Enki maintenance flag each poll; dismiss when it clears."""
        try:
            settings = await self.api.async_fetch_mobile_settings()
        except Exception as err:  # noqa: BLE001 - must not break polling
            LOGGER.debug(
                "Maintenance status check skipped: %s",
                err,
                exc_info=LOGGER.isEnabledFor(logging.DEBUG),
            )
            return
        self._notifier.sync_maintenance_mode(settings)

    def get_device_by_node(self, node_id: str) -> EnkiDevice | None:
        if not self.data:
            return None
        return next((device for device in self.data if device.node_id == node_id), None)

    def request_reconcile(self) -> None:
        """Schedule a debounced re-poll to reconcile firmware-driven side effects.

        Optimistic caching reflects the commanded change instantly, but some
        devices apply coupled changes in firmware that HA cannot predict, e.g.
        the Inspire Cadix forces the ambient ring OFF and the main light ON when
        the fan starts, and restores the ring when it stops (issue #106). This
        pulls the real state shortly after a command instead of waiting for the
        next scheduled poll. HA debounces async_request_refresh, so a burst of
        commands coalesces into a single poll.
        """
        self.hass.async_create_task(self.async_request_refresh())

    def _notify(self) -> None:
        """Push cached state to entities unless a batch is coalescing writes.

        Uses ``async_update_listeners`` rather than ``async_set_updated_data``:
        the latter also reschedules the poll timer, so a device pushing state
        faster than the scan interval would keep starving the fallback poll that
        carries the alarm, scenarios and token persistence (#418). The data list
        is mutated in place, so entities already see the new values.
        """
        if self._suspend_notify or self.data is None:
            return
        self.async_update_listeners()

    def apply_push_event(self, event: NodeStateChange) -> bool:
        """Fold a broker NodeStateChangeEvent into cached state (#418).

        Runs on the event loop. Writes the pushed value through the same
        optimistic-override path a command uses, so the next (lagging) poll does
        not revert it, and routes to electrical endpoints for a multi-gang device
        when the event names them. Returns True when something was applied.
        """
        from .api.cloud_push import (
            coerce_push_value,
            endpoint_state_keys,
            flat_state_keys,
            is_coercion_drop,
        )

        if event.value is None:
            return False
        device = self.get_device_by_node(event.node_id)
        if device is None or self.data is None:
            return False
        value = coerce_push_value(event.key, event.value)
        if is_coercion_drop(value):
            LOGGER.debug("Enki push: value for %s could not be used, left to the poll", event.key)
            return False

        endpoint_keys = endpoint_state_keys(event.key)
        if endpoint_keys:
            known = device.reported.electrical_endpoint_ids()
            targets = [endpoint for endpoint in event.endpoint_ids if endpoint in known]
            with self.batch_updates():
                if targets:
                    for endpoint in targets:
                        self.update_endpoint_power(event.node_id, endpoint, value)
                else:
                    for state_key in endpoint_keys:
                        self.update_cached_value(event.node_id, state_key, value)
            return True

        flat_keys = flat_state_keys(event.key)
        if not flat_keys:
            LOGGER.debug("Enki push: no mapping for key %s, left to the poll", event.key)
            return False
        with self.batch_updates():
            for state_key in flat_keys:
                self.update_cached_value(event.node_id, state_key, value)
        return True

    async def async_start_cloud_push(self) -> None:
        """Subscribe to the Enki broker so entities update on push (#418).

        Best-effort: a broker that cannot be reached, or a missing paho, leaves
        the integration on polling rather than failing setup.
        """
        if self._cloud_push is not None:
            return
        if not self.config_entry.options.get(CONF_ENABLE_CLOUD_PUSH, DEFAULT_ENABLE_CLOUD_PUSH):
            LOGGER.debug("Enki cloud push disabled in options; staying on polling")
            return
        from .api.cloud_push import EnkiCloudPush

        try:
            home_ids = await self.api.async_list_homes()
        except EnkiConnectionError as err:
            LOGGER.debug("Enki cloud push not started, cannot list homes: %s", err)
            return
        if not home_ids:
            return
        push = EnkiCloudPush(
            home_ids=home_ids,
            credential_provider=self._cloud_push_credentials,
            on_event=self.apply_push_event,
            loop=self.hass.loop,
        )
        await push.async_start()
        self._cloud_push = push

    async def async_stop_cloud_push(self) -> None:
        """Tear down the broker subscription on unload."""
        if self._cloud_push is None:
            return
        await self._cloud_push.async_stop()
        self._cloud_push = None

    async def _cloud_push_credentials(self, home_id: str, *, force_refresh: bool) -> str:
        """The MQTT password for a home: a fresh access token, rotation persisted."""
        token = await self.api.async_access_token(force_refresh=force_refresh)
        self._persist_rotated_refresh_token()
        return token

    @contextmanager
    def optimistic(self, node_id: str) -> Iterator[None]:
        """Apply the cache writes inside the block now, undo them if it raises.

        Writing optimistic state *after* awaiting the command leaves the entity
        showing the old value for the whole round trip, and the Enki cloud takes
        seconds: long enough for a toggle to send the opposite command (#296).
        So callers write first and send second, and this puts the node back the
        way it was when the command fails.
        """
        device = self.get_device_by_node(node_id)
        before_state = deepcopy(device.last_reported_value) if device is not None else None
        before_overrides = dict(self._overrides.get(node_id, {}))
        try:
            yield
        except Exception:
            if device is not None and before_state is not None:
                device.last_reported_value.clear()
                device.last_reported_value.update(before_state)
            # Not `self._overrides[node_id] = before_overrides`: that leaves an
            # empty mapping behind until the next poll clears it.
            if before_overrides:
                self._overrides[node_id] = before_overrides
            else:
                self._overrides.pop(node_id, None)
            self._notify()
            raise

    @contextmanager
    def batch_updates(self) -> Iterator[None]:
        """Coalesce optimistic cache writes into a single state refresh.

        Each update_* helper normally notifies HA immediately, so one service
        call can emit several refreshes and re-render every entity on a node
        repeatedly (observed as UI flicker on multi-entity nodes like the
        Inspire Cadix). Within this block intermediate notifications are
        suppressed and a single refresh is emitted on exit.

        **Never wrap a command's await in this.** Nothing reaches Home Assistant
        until the block exits, so an optimistic write made before the command
        stays invisible for the whole round trip, which is the lag it exists to
        remove (#296). Close the block, then await.
        """
        previous = self._suspend_notify
        self._suspend_notify = True
        try:
            yield
        finally:
            self._suspend_notify = previous
            if not previous:
                self._notify()

    def remember_fan_light_state(self, node_id: str, states: dict[int, str | None]) -> None:
        """Snapshot light-endpoint power before a fan start (for stop-restore, #106)."""
        self._fan_light_restore[node_id] = states

    def pop_fan_light_state(self, node_id: str) -> dict[int, str | None] | None:
        """Return and clear the pre-fan light snapshot, if any."""
        return self._fan_light_restore.pop(node_id, None)

    def revise_fan_light_state(self, node_id: str, endpoint_id: int, power: str) -> None:
        """Fold a manual light change into a pending pre-fan snapshot (#196).

        Turning a light off while the fan runs must survive the fan stopping;
        without this the restore replays the state captured before the fan
        started and switches the light back on.
        """
        saved = self._fan_light_restore.get(node_id)
        if saved is not None and endpoint_id in saved:
            saved[endpoint_id] = power

    def _record_override(
        self,
        node_id: str,
        path: tuple,
        value: Any,
        hold_seconds: float | None = None,
    ) -> None:
        hold = _OPTIMISTIC_HOLD_SECONDS if hold_seconds is None else hold_seconds
        self._overrides.setdefault(node_id, {})[path] = (
            value,
            time.monotonic() + hold,
        )

    def update_cached_value(
        self,
        node_id: str,
        key: str,
        value: Any,
        hold_seconds: float | None = None,
    ) -> None:
        """Optimistically patch cached state after a successful command.

        ``hold_seconds`` overrides how long the value outranks the cloud. Pass
        ``math.inf`` for a device that never reports back: nothing will ever
        confirm or contradict the command, so expiring it only turns the entity
        unknown until the next one (#203).
        """
        device = self.get_device_by_node(node_id)
        if device is None or self.data is None:
            return
        device.last_reported_value[key] = value
        self._record_override(node_id, ("top", key), value, hold_seconds)
        self._notify()

    def update_cached_nested(self, node_id: str, parent_key: str, key: str, value: Any) -> None:
        """Optimistically patch a nested value in cached device state."""
        device = self.get_device_by_node(node_id)
        if device is None or self.data is None:
            return
        parent = device.last_reported_value.setdefault(parent_key, {})
        if isinstance(parent, dict):
            parent[key] = value
        self._record_override(node_id, ("nested", parent_key, key), value)
        self._notify()

    def update_endpoint_power(self, node_id: str, endpoint_id: int, power: str) -> None:
        """Optimistically update power for one electricalEndpoints entry."""
        device = self.get_device_by_node(node_id)
        if device is None or self.data is None:
            return
        endpoints = device.last_reported_value.get("electrical_endpoints")
        if isinstance(endpoints, list):
            for endpoint in endpoints:
                if isinstance(endpoint, dict) and endpoint.get("id") == endpoint_id:
                    endpoint["lastReportedValue"] = power
                    break
        self._record_override(node_id, ("endpoint", endpoint_id), power)
        self._notify()

    def _apply_optimistic_overrides(self, devices: list[EnkiDevice]) -> list[EnkiDevice]:
        """Re-apply still-pending optimistic writes over freshly polled state.

        The Enki cloud is eventually consistent: a poll within the propagation
        window returns the pre-command value and would revert an optimistic
        change (issue #111). For each held override, drop it once the cloud
        agrees (or it expires) and otherwise re-apply it so the poll can't
        stomp it.
        """
        now = time.monotonic()
        for node_id in list(self._overrides):
            paths = self._overrides[node_id]
            device = next((item for item in devices if item.node_id == node_id), None)
            if device is None:
                del self._overrides[node_id]
                continue
            for path in list(paths):
                value, expires_at = paths[path]
                current = _override_current(device, path)
                if now >= expires_at or current == value:
                    del paths[path]
                    continue
                # A held-forever value belongs to a device that never reports
                # back. The moment the cloud does report something, the plug
                # was switched by its remote, say, it knows better than we do.
                if math.isinf(expires_at) and current is not None:
                    del paths[path]
                    continue
                _override_apply(device, path, value)
            if not paths:
                del self._overrides[node_id]
        return devices
