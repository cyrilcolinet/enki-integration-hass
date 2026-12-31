"""Thin HTTP transport for Enki micro-service APIs."""

from __future__ import annotations

import json
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

import aiohttp

from ..const import ENKI_BASE_URL, ENKI_USER_AGENT, LOGGER, REFERENTIEL_VERSION
from ..exceptions import EnkiApiNotFoundError, EnkiConnectionError
from ..lib.capability_path import capability_to_path_segment
from ..lib.command_override import (
    OVERRIDE_TYPE_DEROGATION,
    POLICY_MANUAL,
    THERMOSTAT_SETPOINT_CAPABILITY,
    override_end_time_iso,
)
from ..lib.conversion import is_command_success_status
from ..lib.request_report import build_request_report
from .auth import EnkiAuthSession
from .gateway_keys import transport_key
from .gateway_registry import OPTIONAL_KEY_TRANSPORT_IDS, WIRED_PATH_PREFIXES

_ERROR_BODY_MAX = 200

# The Adeo gateway's wording when an API key is not authorized for a service.
# It is a standing decision on their side, not a transient failure: every read
# on that micro-service answers the same 403 until they re-open it.
_SERVICE_FORBIDDEN_MARKER = "cannot consume this service"
# The gateway also refuses single routes of a service it otherwise serves, e.g.
# "GET /shutter/.*/check-roller-shutter-mode/?$ not allowed" (#216 logs).
_ROUTE_FORBIDDEN_MARKER = "not allowed"


def _http_error_message(method: str, path: str, status: int, body: str) -> str:
    """Build an error message that carries the response body's reason, if any.

    Enki's gateway returns the actual cause (e.g. a validation message) in the
    body; surfacing a trimmed snippet turns an opaque "HTTP 400" into something
    actionable in the Home Assistant logbook. The snippet stays in the exception
    message only, read-error telemetry keeps just the status code.
    """
    message = f"{method} {path} failed: HTTP {status}"
    detail = " ".join(body.split())
    if detail:
        message = f"{message}: {detail[:_ERROR_BODY_MAX]}"
    return message


# For the endpoints that answer 200 with the updated resource in the body.
OK_WITH_BODY = frozenset({200, 202, 204})


class EnkiHttpClient:
    """Authenticated requests against Enki cloud micro-services.

    Each Enki domain (lighting, airflow, power, …) uses a separate API key
    and sometimes a ``homeId`` header, this class centralises that wiring.
    """

    _ROLLING_PATH_PREFIX = WIRED_PATH_PREFIXES["motorization"]

    def __init__(
        self,
        auth: EnkiAuthSession,
        session: aiohttp.ClientSession,
    ) -> None:
        self._auth = auth
        self._session = session
        self._forbidden_services: set[str] = set()
        self._forbidden_routes: set[tuple[str, str]] = set()

    @property
    def session(self) -> aiohttp.ClientSession:
        return self._session

    async def ensure_token(self) -> None:
        await self._auth.ensure_valid(self._session)

    @property
    def forbidden_services(self) -> frozenset[str]:
        """Micro-services the gateway refused to serve during this session."""
        return frozenset(self._forbidden_services)

    @staticmethod
    def _endpoint(path: str) -> str:
        """Last path segment, which is what the gateway's rules key on."""
        return path.split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1]

    def _note_forbidden(self, service: str, path: str, body: str) -> None:
        """Remember a gateway-level refusal so we stop polling that service.

        A 403 carrying the gateway's own wording means the API key is not
        authorized for the whole micro-service. Retrying is pointless, these
        reads run every polling cycle, so without this they flood the log until
        the next restart. The first one still raises, so diagnostics keep a trace.
        """
        lowered = body.lower()
        if _SERVICE_FORBIDDEN_MARKER not in lowered:
            if _ROUTE_FORBIDDEN_MARKER in lowered:
                self._note_forbidden_route(service, path)
            return
        if service not in self._forbidden_services:
            self._forbidden_services.add(service)
            LOGGER.warning(
                "Enki gateway refuses service %r (GET %s -> 403); skipping its reads "
                "until Home Assistant restarts",
                service,
                path,
            )

    def _note_forbidden_route(self, service: str, path: str) -> None:
        """Remember a route-level refusal: the service works, that endpoint does not.

        One shutter's refused mode read is every shutter's, on every poll, so
        without this it is a handful of log lines per cycle, forever.
        """
        route = (service, self._endpoint(path))
        if route in self._forbidden_routes:
            return
        self._forbidden_routes.add(route)
        LOGGER.warning(
            "Enki gateway refuses %s on service %r (403); skipping that read "
            "until Home Assistant restarts",
            route[1],
            service,
        )

    def _service_api_key(self, service: str) -> str | None:
        api_key = transport_key(service)
        if api_key:
            return api_key
        if service in OPTIONAL_KEY_TRANSPORT_IDS:
            return None
        return api_key

    def _headers(self, service: str, home_id: str | None = None) -> dict[str, str]:
        extra: dict[str, str] = {
            "User-Agent": ENKI_USER_AGENT,
            "Accept": "application/json",
            "X-Correlation-Id": f"iOS_{uuid.uuid4().hex.upper()}",
        }
        api_key = self._service_api_key(service)
        if api_key:
            extra["X-Gateway-APIKey"] = api_key
        if home_id is not None:
            extra["homeId"] = home_id
        return self._auth.auth_headers(extra)

    async def _reauthenticate(self) -> None:
        self._auth.invalidate()
        await self._auth.connect(self._session)

    async def _with_auth_retry(
        self,
        request: Callable[[], Awaitable[aiohttp.ClientResponse]],
    ) -> aiohttp.ClientResponse:
        """Run one HTTP call; on 401 invalidate the session and retry once."""
        await self.ensure_token()
        response = await request()
        if response.status != 401:
            return response
        LOGGER.warning("Enki API returned 401, re-authenticating and retrying once")
        await response.release()
        await self._reauthenticate()
        return await request()

    async def get_json(
        self,
        service: str,
        path: str,
        *,
        home_id: str | None = None,
        params: dict[str, Any] | None = None,
        not_found_ok: bool = False,
    ) -> dict[str, Any]:
        """GET returning parsed JSON; raises on unexpected status."""
        if service in self._forbidden_services:
            return {}
        if (service, self._endpoint(path)) in self._forbidden_routes:
            return {}
        url = f"{ENKI_BASE_URL}{path}"

        async def _get() -> aiohttp.ClientResponse:
            return await self._session.get(
                url,
                headers=self._headers(service, home_id),
                params=params,
            )

        response = await self._with_auth_retry(_get)
        async with response:
            if response.status == 404 and not_found_ok:
                return {}
            if response.status == 404:
                raise EnkiApiNotFoundError(f"GET {path} not found", status=404)
            if response.status in {202, 204}:
                # Accepted / No Content: the value isn't available yet (e.g. the
                # Evology multisensor battery/contact reads, #153). Treat as "no
                # value" rather than a read error so it doesn't spam diagnostics.
                return {}
            if response.status != 200:
                body = await response.text()
                if response.status == 403:
                    # Record the refusal, then raise once so diagnostics and
                    # read-error telemetry keep a trace; later reads on that
                    # service short-circuit above.
                    self._note_forbidden(service, path, body)
                raise EnkiConnectionError(
                    _http_error_message("GET", path, response.status, body),
                    status=response.status,
                    service=service,
                    report=build_request_report(
                        "GET",
                        path,
                        self._headers(service, home_id),
                        params,
                        response.status,
                        body,
                    ),
                )
            # Some Enki GET endpoints occasionally answer 200 with an empty or
            # non-JSON body; response.json() would raise on those, so read text
            # and decode defensively.
            body = (await response.text()).strip()
            if not body:
                return {}
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                LOGGER.warning("Non-JSON body on GET %s (HTTP %s)", path, response.status)
                return {}
            return payload if isinstance(payload, dict) else {}

    async def _read_optional(self, service: str, suffix: str, **kwargs: Any) -> dict[str, Any]:
        """GET under a wired service's prefix; {} when its gateway key isn't shipped."""
        if not self._service_api_key(service):
            return {}
        return await self.get_json(service, f"{WIRED_PATH_PREFIXES[service]}{suffix}", **kwargs)

    async def post_command(
        self,
        service: str,
        path: str,
        *,
        home_id: str | None = None,
        params: dict[str, Any] | None = None,
        json: Any = None,
        not_found_ok: bool = False,
        method: str = "POST",
        ok_statuses: frozenset[int] | None = None,
    ) -> None:
        """Send a command (POST by default); accepts HTTP 202/204 as success.

        ``ok_statuses`` widens that for the rare endpoint that answers 200 with a
        body, the home alarm replies to an arming PATCH with its new state.
        """
        url = f"{ENKI_BASE_URL}{path}"

        async def _post() -> aiohttp.ClientResponse:
            return await self._session.request(
                method,
                url,
                headers=self._headers(service, home_id),
                params=params,
                json=json,
            )

        response = await self._with_auth_retry(_post)
        async with response:
            if response.status == 404 and not_found_ok:
                raise EnkiApiNotFoundError(f"{method} {path} not found", status=404)
            accepted = (
                response.status in ok_statuses
                if ok_statuses is not None
                else is_command_success_status(response.status)
            )
            if not accepted:
                body = await response.text()
                raise EnkiConnectionError(
                    _http_error_message(method, path, response.status, body),
                    status=response.status,
                    service=service,
                    report=build_request_report(
                        method,
                        path,
                        self._headers(service, home_id),
                        json,
                        response.status,
                        body,
                    ),
                )
            # Log the accepted route so command-routing issues (e.g. a wrong
            # endpoint selector on multi-endpoint fans) are visible in debug logs
            # without a proxy capture.
            LOGGER.debug(
                "Enki command accepted: %s %s params=%s json=%s -> HTTP %s",
                method,
                path,
                params,
                json,
                response.status,
            )

    async def get_homes(self) -> list[str]:
        data = await self.get_json("home", "/api-enki-home-prod/v1/homes")
        homes = [home["id"] for home in data.get("items", [])]
        # An empty list here silently skips all discovery (zero devices, success:True);
        # the count tells a "nothing shows up" report whether /homes came back empty (#401).
        LOGGER.debug("Enki discovered %d home(s) on the account", len(homes))
        return homes

    async def get_dashboard(self, home_id: str) -> dict[str, Any]:
        return await self.get_json(
            "bff",
            f"/api-enki-mobile-bff-prod/v1/dashboard/homes/{home_id}?hasGroups=true",
        )

    async def get_node(self, home_id: str, node_id: str) -> dict[str, Any]:
        return await self.get_json(
            "node",
            f"/api-enki-node-agg-prod/v1/nodes/{node_id}",
            home_id=home_id,
        )

    async def get_ota_version(self, home_id: str, node_id: str) -> dict[str, Any]:
        """Firmware version (APK t0i.c → ota/version/{nodeId})."""
        return await self._read_optional(
            "ota", f"/ota/version/{node_id}", home_id=home_id, not_found_ok=True
        )

    async def get_ota_check(self, home_id: str, node_id: str) -> dict[str, Any]:
        """OTA update availability (APK t0i.d → ota/check/{nodeId})."""
        return await self._read_optional(
            "ota",
            f"/ota/check/{node_id}",
            home_id=home_id,
            params={"isBlockingOrNoRetryNeeded": "false"},
            not_found_ok=True,
        )

    async def get_esdk_connectivity(self, home_id: str, node_id: str) -> dict[str, Any]:
        """ESDK fan hub link state (APK sq9.b → states/{nodeId})."""
        return await self._read_optional(
            "esdk", f"/states/{node_id}", home_id=home_id, not_found_ok=True
        )

    async def get_referentiel_device(self, device_id: str) -> dict[str, Any]:
        """Referentiel metadata; ESDK fan nodes may return 404."""
        return await self.get_json(
            "referentiel",
            (
                f"/api-enki-referentiel-agg-prod/v1/devices/{device_id}"
                f"?version={REFERENTIEL_VERSION}"
            ),
            not_found_ok=True,
        )

    # --- domain-specific shortcuts -------------------------------------------

    async def get_light_state(self, home_id: str, node_id: str) -> dict[str, Any]:
        return await self.get_json(
            "lighting",
            f"/api-enki-lighting-prod/v1/lighting/{node_id}/check-light-state",
            home_id=home_id,
        )

    async def change_light_state(
        self,
        home_id: str,
        node_id: str,
        payload: dict[str, Any],
    ) -> None:
        await self.post_command(
            "lighting",
            f"/api-enki-lighting-prod/v1/lighting/{node_id}/change-light-state",
            home_id=home_id,
            json=payload,
        )

    async def get_electrical_power(self, home_id: str, node_id: str) -> dict[str, Any]:
        return await self.get_json(
            "power",
            f"/api-enki-power-prod/v1/power/{node_id}/check-electrical-power",
            home_id=home_id,
            not_found_ok=True,
        )

    async def switch_electrical_power(
        self,
        home_id: str,
        node_id: str,
        value: str,
        *,
        endpoint: int | None = None,
    ) -> None:
        params = {"endpoints": endpoint} if endpoint is not None else None
        await self.post_command(
            "power",
            f"/api-enki-power-prod/v1/power/{node_id}/switch-electrical-power",
            home_id=home_id,
            params=params,
            json={"value": value},
        )

    async def power_on_with_timer(self, home_id: str, node_id: str) -> None:
        """Timed dry-contact impulse (Lexman/Nodon gate receiver, APK mbj.e)."""
        await self.post_command(
            "power",
            f"/api-enki-power-prod/v1/power/{node_id}/power-on-with-timer",
            home_id=home_id,
        )

    async def airflow_get(
        self,
        home_id: str,
        node_id: str,
        action: str,
    ) -> dict[str, Any]:
        return await self.get_json(
            "airflow",
            f"/api-enki-airflow-prod/v1/airflow/{node_id}/{action}",
            home_id=home_id,
        )

    async def airflow_post(
        self,
        home_id: str,
        node_id: str,
        action: str,
        value: Any,
    ) -> None:
        await self.post_command(
            "airflow",
            f"/api-enki-airflow-prod/v1/airflow/{node_id}/{action}",
            home_id=home_id,
            json={"value": value},
        )

    async def motorization_get(
        self,
        home_id: str,
        node_id: str,
        action: str,
    ) -> dict[str, Any]:
        if not self._service_api_key("motorization"):
            raise EnkiConnectionError(
                "Motorization API key is not configured (beta shutters). "
                "Capture X-Gateway-APIKey from the Enki app, see docs/API.md.",
                service="motorization",
            )
        return await self.get_json(
            "motorization",
            f"{self._ROLLING_PATH_PREFIX}/{node_id}/{action}",
            home_id=home_id,
            not_found_ok=True,
        )

    async def motorization_post(
        self,
        home_id: str,
        node_id: str,
        action: str,
        value: Any | None = None,
        *,
        with_value: bool = True,
    ) -> None:
        if not self._service_api_key("motorization"):
            raise EnkiConnectionError(
                "Motorization API key is not configured (beta shutters). "
                "Capture X-Gateway-APIKey from the Enki app, see docs/API.md.",
                service="motorization",
            )
        payload = {"value": value} if with_value else None
        await self.post_command(
            "motorization",
            f"{self._ROLLING_PATH_PREFIX}/{node_id}/{action}",
            home_id=home_id,
            json=payload,
        )

    async def capability_get(
        self,
        service: str,
        home_id: str,
        node_id: str,
        capability: str,
    ) -> dict[str, Any]:
        """GET a check_* capability on a sensor or heating micro-service."""
        if not self._service_api_key(service):
            LOGGER.debug(
                "Skipping %s read for node %s: API key not configured (see docs/API.md)",
                capability,
                node_id,
            )
            return {}
        prefix = WIRED_PATH_PREFIXES[service]
        action = capability_to_path_segment(capability)
        return await self.get_json(
            service,
            f"{prefix}/{node_id}/{action}",
            home_id=home_id,
            not_found_ok=True,
        )

    async def create_thermostat_setpoint_override(
        self,
        home_id: str,
        node_id: str,
        temperature: float,
        *,
        end_time: str | None = None,
    ) -> None:
        """Create a DEROGATION override for thermostat target temperature (APK l66)."""
        if not self._service_api_key("command_override"):
            raise EnkiConnectionError(
                "Command-override API key is not configured. "
                "See docs/API.md and scripts/extract_gateway_keys.py.",
                service="command_override",
            )
        prefix = WIRED_PATH_PREFIXES["command_override"]
        payload = {
            "homeId": home_id,
            "nodeId": node_id,
            "type": OVERRIDE_TYPE_DEROGATION,
            "capabilityId": THERMOSTAT_SETPOINT_CAPABILITY,
            "value": temperature,
            "endTime": end_time or override_end_time_iso(),
        }
        await self.post_command(
            "command_override",
            f"{prefix}/override-commands",
            home_id=home_id,
            json=payload,
        )

    async def get_current_policy(self, home_id: str, node_id: str) -> dict[str, Any]:
        """Active heating-controller policy of a radiator ({} when unknown).

        `type` is MANUAL, FROST_PROTECTION, INDIVIDUAL_SCHEDULE or COLLECTIVE_SCHEDULE.
        """
        return await self._read_optional(
            "heating_controller",
            f"/nodes/{node_id}/policies/current",
            home_id=home_id,
            not_found_ok=True,
        )

    async def post_manual_setpoint_policy(
        self,
        home_id: str,
        node_id: str,
        temperature: float,
    ) -> None:
        """Set a radiator to MANUAL at `temperature`, as the app does outside a schedule."""
        await self.post_command(
            "heating_controller",
            f"{WIRED_PATH_PREFIXES['heating_controller']}/nodes/{node_id}/policies",
            home_id=home_id,
            json={
                "type": POLICY_MANUAL,
                "capabilityId": THERMOSTAT_SETPOINT_CAPABILITY,
                "value": temperature,
            },
        )

    async def post_policy(
        self,
        home_id: str,
        node_id: str,
        capability: str,
        value: Any,
    ) -> None:
        """Set a capability through heating-controller's generic policy (app 2.27.0).

        This is where the water heater's mode went after its own service dropped
        `change-water-heater-mode`: the same capability id, one route for all of them.

        The app's model also carries a `type`, which it fills only for numeric
        policies and leaves empty for a capability value like this one.
        """
        await self.post_command(
            "heating_controller",
            f"{WIRED_PATH_PREFIXES['heating_controller']}/nodes/{node_id}/policies",
            home_id=home_id,
            json={"capabilityId": capability, "value": value},
        )

    async def capability_post(
        self,
        service: str,
        home_id: str,
        node_id: str,
        capability: str,
        value: Any,
        *,
        ok_statuses: frozenset[int] | None = None,
    ) -> None:
        """POST a change_*/switch_*/activate_* capability."""
        if not self._service_api_key(service):
            raise EnkiConnectionError(
                f"Heating/water API key is not configured for {capability}. "
                "Capture X-Gateway-APIKey from the Enki app, see docs/API.md.",
                service=service,
            )
        prefix = WIRED_PATH_PREFIXES[service]
        action = capability_to_path_segment(capability)
        await self.post_command(
            service,
            f"{prefix}/{node_id}/{action}",
            home_id=home_id,
            json={"value": value},
            ok_statuses=ok_statuses,
        )

    async def get_camera_events(self, home_id: str, node_id: str) -> dict[str, Any]:
        """Camera event list (motion / SD) from api-enki-lexman-camera-prod."""
        return await self._read_optional(
            "camera", "/events", home_id=home_id, params={"nodeId": node_id}, not_found_ok=True
        )

    async def get_instant_consumption(self, home_id: str, node_id: str) -> dict[str, Any]:
        """Instant electrical consumption (Edisio / api-enki-consumption-prod)."""
        return await self._read_optional(
            "consumption",
            f"/{node_id}/check-instant-consumption",
            params={"homeId": home_id},
            not_found_ok=True,
        )

    async def get_airconditioner_state(self, home_id: str, node_id: str) -> dict[str, Any]:
        """Full state of an Equation air conditioner (#286)."""
        return await self._read_optional(
            "equation_airco",
            f"/{node_id}/check-airconditioner-state",
            home_id=home_id,
            not_found_ok=True,
        )

    async def change_airconditioner_state(
        self,
        home_id: str,
        node_id: str,
        payload: dict[str, Any],
    ) -> None:
        """Write an Equation air conditioner's whole state (#286)."""
        prefix = WIRED_PATH_PREFIXES["equation_airco"]
        await self.post_command(
            "equation_airco",
            f"{prefix}/{node_id}/change-airconditioner-state",
            home_id=home_id,
            json=payload,
        )

    async def get_energy_history(
        self,
        home_id: str,
        node_id: str,
        start_date: str,
        time_period: str,
    ) -> dict[str, Any]:
        """One period of consumption history (api-enki-consumption-prod, #270).

        `start_date` picks a period rather than a range: the service answers with
        the period enclosing that instant, as buckets.
        """
        return await self._read_optional(
            "consumption",
            f"/nodes/{node_id}",
            params={"startDate": start_date, "timePeriod": time_period},
            home_id=home_id,
            not_found_ok=True,
        )

    async def list_scenarios(self, home_id: str) -> list[dict[str, Any]]:
        """List Enki scenarios for one home (homeId query param, APK rnl.h)."""
        if not self._service_api_key("scenario"):
            return []
        prefix = WIRED_PATH_PREFIXES["scenario"]
        data = await self.get_json(
            "scenario",
            prefix,
            params={"homeId": home_id},
            not_found_ok=True,
        )
        items = data.get("items")
        if isinstance(items, list):
            return [item for item in items if isinstance(item, dict)]
        return []

    async def get_videophone_state(self, home_id: str, node_id: str) -> dict[str, Any]:
        """Connection and wired connectors of a video doorbell (APK phf.d)."""
        return await self._read_optional(
            "videophone", f"/{node_id}/check-videophone-state", home_id=home_id, not_found_ok=True
        )

    async def get_videophone_events(self, home_id: str, node_id: str) -> dict[str, Any]:
        """Calls, captures and openings, newest first (APK phf.g)."""
        return await self._read_optional(
            "videophone", f"/{node_id}/check-videophone-events", home_id=home_id, not_found_ok=True
        )

    async def get_videophone_sdp_info(self, home_id: str, node_id: str) -> dict[str, Any]:
        """Whatever the doorbell's SDP mailbox holds, {} while it is empty (APK phf.i)."""
        return await self._read_optional(
            "videophone",
            f"/{node_id}/check-sdp-candidates-info",
            home_id=home_id,
            not_found_ok=True,
        )

    async def change_videophone_sdp_info(
        self, home_id: str, node_id: str, payload: dict[str, Any]
    ) -> None:
        """Deposit an SDP and its ICE candidates for the doorbell (APK phf.b, #259)."""
        prefix = WIRED_PATH_PREFIXES["videophone"]
        await self.post_command(
            "videophone",
            f"{prefix}/{node_id}/change-sdp-candidates-info",
            home_id=home_id,
            json=payload,
            # The app takes any 2xx here, and 200 is not a command status.
            ok_statuses=OK_WITH_BODY,
        )

    async def get_camera_status(self, home_id: str, node_id: str) -> dict[str, Any]:
        """Every current setting of a meari camera (APK udf.r → check-camera-status)."""
        return await self._read_optional(
            "camera_meari", f"/{node_id}/check-camera-status", home_id=home_id, not_found_ok=True
        )

    async def get_camera_connect_info(self, home_id: str, node_id: str) -> dict[str, Any]:
        """Signaling address and one-shot credentials (APK udf.p → check-camera-connect-wss)."""
        return await self._read_optional(
            "camera_meari",
            f"/{node_id}/check-camera-connect-wss",
            home_id=home_id,
            not_found_ok=True,
        )

    async def wake_camera(self, home_id: str, node_id: str) -> None:
        """Wake a battery camera before a live view (APK udf.e → wake-up)."""
        prefix = WIRED_PATH_PREFIXES["camera_meari"]
        await self.post_command(
            "camera_meari",
            f"{prefix}/{node_id}/wake-up",
            home_id=home_id,
            ok_statuses=OK_WITH_BODY,
        )

    async def get_security_state(self, home_id: str) -> dict[str, Any]:
        """Home alarm state (APK mhm.b → GET security?homeId=)."""
        return await self._read_optional(
            "home_security", "/security", params={"homeId": home_id}, not_found_ok=True
        )

    async def get_security_modes(self, home_id: str) -> dict[str, Any]:
        """Modes configured for the home's alarm (APK mhm.f → GET modes?homeId=)."""
        return await self._read_optional(
            "home_security", "/modes", params={"homeId": home_id}, not_found_ok=True
        )

    async def set_security_mode(self, home_id: str, security_id: str, mode: str) -> None:
        """Arm or disarm (APK mhm.d → PATCH security/{id}/homes/{homeId}/currentMode)."""
        if not self._service_api_key("home_security"):
            raise EnkiConnectionError(
                "Home security API key is not configured.",
                service="home_security",
            )
        prefix = WIRED_PATH_PREFIXES["home_security"]
        await self.post_command(
            "home_security",
            f"{prefix}/security/{security_id}/homes/{home_id}/currentMode",
            json={"currentMode": mode},
            method="PATCH",
            # Answers 200 with the updated state (APK: Response<CheckSecurityStateResponseDTO>).
            ok_statuses=OK_WITH_BODY,
        )

    async def activate_scenario(self, home_id: str, scenario_id: str) -> None:
        """Run one Enki scenario (homeId header, APK rnl.a)."""
        if not self._service_api_key("scenario"):
            raise EnkiConnectionError(
                "Scenario API key is not configured. "
                "Capture X-Gateway-APIKey from the Enki app, see docs/API.md.",
                service="scenario",
            )
        prefix = WIRED_PATH_PREFIXES["scenario"]
        await self.post_command(
            "scenario",
            f"{prefix}/{scenario_id}/activate",
            home_id=home_id,
        )
