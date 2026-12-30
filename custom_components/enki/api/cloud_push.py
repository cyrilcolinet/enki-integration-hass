"""Enki cloud push: real-time node state over the Enki MQTT broker (#418).

The Enki app keeps a live MQTT connection to a cloud broker and receives a
message whenever a node reports new state, which removes the polling latency: the
broker pushes the change the moment it happens, where a 30 s poll shows it up to
half a minute late. Polling stays on as a slow fallback for reconnects and for
the state that has no push (alarm, cameras, scenarios, firmware).

Confirmed from the Enki Android app 2.26.3:

- broker ``mobile-broker.iot.leroymerlin.fr:8883`` over TLS, 45 s keep-alive;
- the MQTT username is the ``homeId`` and the password is the same access token
  the REST gateways use, so one connection authenticates one home;
- the client subscribes to ``home/<homeId>`` and receives an ``MqttPayload`` JSON
  whose ``type`` is ``NodeStateChangeEvent`` for a state change, carrying
  ``nodeId``, ``key`` (the referentiel ``check_*`` capability) and a string
  ``value`` (plus ``endpointIds``, string ids, for a multi-gang device).

The access token expires and it is the MQTT password, so a reconnect must use a
freshly refreshed token, not the stale one the first connect used. Each home runs
a supervisor loop that fetches a fresh credential before every (re)connect and,
when the broker refuses the credential, forces a refresh before the next try. The
credential comes from the REST layer's own refresh path, so the two never fight.

This module stays free of Home Assistant imports, like the rest of ``api/``: it
talks to the caller through plain callables and an event-loop handle. ``paho`` is
imported lazily inside the connect path so the parse/translate helpers, and their
tests, need neither the broker nor the dependency installed.
"""

from __future__ import annotations

import asyncio
import json
import secrets
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ..const import (
    ENKI_MQTT_HOST,
    ENKI_MQTT_KEEPALIVE,
    ENKI_MQTT_PORT,
    ENKI_MQTT_TOPIC,
    LOGGER,
)
from ..exceptions import EnkiAuthError, EnkiConnectionError
from ..lib.production import parse_production_value
from .capability_routing import CAPABILITY_READS

if TYPE_CHECKING:
    import paho.mqtt.client as mqtt

NODE_STATE_CHANGE_EVENT = "NodeStateChangeEvent"

# MQTT check_* key -> flat state_key(s) written into EnkiDevice.last_reported_value,
# mirroring what the REST poll writes. The sensor and heating keys come straight
# from the capability routing table; the rest are read by bespoke paths in the
# client and are mapped here to the same state keys those paths use.
_FLAT_STATE_KEYS: dict[str, tuple[str, ...]] = {
    read.capability: (read.state_key,) for read in CAPABILITY_READS
}
_FLAT_STATE_KEYS.update(
    {
        "check_fan_speed": ("fan_speed",),
        "check_airflow_mode": ("airflow_mode",),
        "check_fan_rotation_direction": ("airflow_rotation",),
        "check_instant_power_consumption": ("electrical_consumption",),
        "check_siren_global_status": ("siren_global_state",),
        "check_siren_state": ("siren_global_state",),
        "node_connected": ("node_connected",),
    }
)

# Keys whose value is routed to the matching electrical endpoints when the event
# carries endpointIds (multi-gang), and to these flat keys otherwise.
_ENDPOINT_KEYS: dict[str, tuple[str, ...]] = {
    "check_light_state": ("power", "light_power"),
    "check_electrical_power": ("electrical_power", "power"),
}

# Sentinel for a value that could not be coerced into our model.
_DROP = object()


@dataclass(frozen=True, slots=True)
class NodeStateChange:
    """A NodeStateChangeEvent decoded from an MQTT message."""

    node_id: str
    key: str
    value: str | None
    endpoint_ids: tuple[int, ...] = ()


def parse_node_state_event(payload: str | bytes) -> NodeStateChange | None:
    """Decode a broker message into a NodeStateChange, or None to ignore it.

    Returns None for anything that is not a well-formed NodeStateChangeEvent with
    a node id and a key: other event types, pairing or connection notices we do
    not map, and malformed JSON. endpointIds are string ids on the wire; only the
    ones that parse as integers are kept, since endpoint ids are matched as ints.
    """
    try:
        data = json.loads(payload)
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict) or data.get("type") != NODE_STATE_CHANGE_EVENT:
        return None
    node_id = data.get("nodeId")
    key = data.get("key")
    if not isinstance(node_id, str) or not isinstance(key, str):
        return None
    value = data.get("value")
    endpoint_ids: list[int] = []
    for raw in data.get("endpointIds") or []:
        try:
            endpoint_ids.append(int(raw))
        except (ValueError, TypeError):
            continue
    return NodeStateChange(
        node_id=node_id,
        key=key,
        value=value if isinstance(value, str) else None,
        endpoint_ids=tuple(endpoint_ids),
    )


def coerce_push_value(key: str, value: str) -> Any:
    """Turn a string event value into what the state key expects.

    Most keys store the string as-is (the typed accessors coerce on read), but a
    few need shaping to match the REST poll: power production is a parsed float,
    and node connectivity is a boolean. Returns the drop sentinel when the value
    cannot be used, so the caller skips it rather than storing a bad shape.
    """
    if key in ("check_power_production", "check_energy_production"):
        parsed = parse_production_value(value)
        return parsed if parsed is not None else _DROP
    if key == "node_connected":
        return value.strip().lower() == "true"
    return value


def is_coercion_drop(value: Any) -> bool:
    """True when :func:`coerce_push_value` rejected the value."""
    return value is _DROP


def mapped_keys() -> frozenset[str]:
    """Every MQTT key this module translates (for tests and diagnostics)."""
    return frozenset(_FLAT_STATE_KEYS) | frozenset(_ENDPOINT_KEYS)


def flat_state_keys(key: str) -> tuple[str, ...]:
    """Flat state keys an MQTT key writes, empty when it is endpoint-routed/unmapped."""
    return _FLAT_STATE_KEYS.get(key, ())


def endpoint_state_keys(key: str) -> tuple[str, ...]:
    """Flat fallback keys for an endpoint-routed MQTT key, empty when it is not one."""
    return _ENDPOINT_KEYS.get(key, ())


CredentialProvider = Callable[..., Awaitable[str]]
EventHandler = Callable[[NodeStateChange], Any]


@dataclass
class _Session:
    """One live broker connection, bridging paho's thread to the event loop."""

    client: mqtt.Client
    closed: asyncio.Future[bool]
    loop: asyncio.AbstractEventLoop

    async def wait_closed(self) -> bool:
        """Resolve when the broker disconnects; True when it refused the credential."""
        return await self.closed

    async def aclose(self) -> None:
        """Stop paho's network thread and drop the connection."""
        if not self.closed.done():
            self.closed.set_result(False)

        def _stop() -> None:
            try:
                self.client.disconnect()
            finally:
                self.client.loop_stop()

        await self.loop.run_in_executor(None, _stop)


# CONNACK reason codes that mean the credential was rejected (v3 4/5, v5 134/135).
_AUTH_REFUSED_CODES = frozenset({4, 5, 134, 135})


class EnkiCloudPush:
    """Subscribes to the Enki broker and feeds node state changes to a callback.

    One supervisor task per home owns a connection, refreshes the token before
    every (re)connect, and retries with backoff on a drop. ``session_factory`` is
    injected so the connection can be faked in tests without paho or a broker.
    """

    def __init__(
        self,
        *,
        home_ids: list[str],
        credential_provider: CredentialProvider,
        on_event: EventHandler,
        loop: asyncio.AbstractEventLoop | None = None,
        session_factory: Callable[[str, str, str], Awaitable[_Session]] | None = None,
        reconnect_delay: float = 10.0,
    ) -> None:
        self._home_ids = list(home_ids)
        self._credential_provider = credential_provider
        self._on_event = on_event
        self._loop = loop or asyncio.get_event_loop()
        self._session_factory = session_factory or self._make_session
        self._reconnect_delay = reconnect_delay
        self._client_ids: dict[str, str] = {}
        self._tasks: list[asyncio.Task[None]] = []
        self._sessions: dict[str, _Session] = {}
        self._stopped = False

    async def async_start(self) -> None:
        """Begin a supervisor task for every home."""
        self._stopped = False
        self._tasks = [
            self._loop.create_task(self._run_home(home_id)) for home_id in self._home_ids
        ]
        LOGGER.debug("Enki cloud push started for %d home(s)", len(self._tasks))

    async def async_stop(self) -> None:
        """Stop every supervisor and close every open connection."""
        self._stopped = True
        for session in list(self._sessions.values()):
            await session.aclose()
        for task in self._tasks:
            task.cancel()
        for task in self._tasks:
            # Shutdown is best-effort: a cancelled or faulted supervisor is fine.
            with suppress(asyncio.CancelledError, Exception):
                await task
        self._tasks = []
        self._sessions = {}

    async def _run_home(self, home_id: str) -> None:
        force_refresh = False
        while not self._stopped:
            try:
                token = await self._credential_provider(home_id, force_refresh=force_refresh)
            except EnkiAuthError:
                # No way back in without the user: stop pushing, the REST poll
                # raises Home Assistant's reauth flow.
                LOGGER.warning("Enki cloud push stopped for a home: credential refused")
                return
            except EnkiConnectionError as err:
                LOGGER.debug("Enki cloud push cannot fetch a token: %s", err)
                if await self._sleep_backoff():
                    return
                continue
            force_refresh = False
            try:
                session = await self._session_factory(home_id, home_id, token)
            except Exception as err:  # noqa: BLE001 - any connect fault falls back to a retry
                LOGGER.debug("Enki cloud push connection failed: %s", err)
                if await self._sleep_backoff():
                    return
                continue
            self._sessions[home_id] = session
            try:
                refused = await session.wait_closed()
            except asyncio.CancelledError:
                await session.aclose()
                raise
            finally:
                self._sessions.pop(home_id, None)
            await session.aclose()
            if self._stopped:
                return
            # A refused credential is sent again only after a forced refresh.
            force_refresh = refused
            if await self._sleep_backoff():
                return

    async def _sleep_backoff(self) -> bool:
        """Wait before reconnecting; True when a stop happened during the wait."""
        try:
            await asyncio.sleep(self._reconnect_delay)
        except asyncio.CancelledError:
            return True
        return self._stopped

    def _client_id(self, home_id: str) -> str:
        return self._client_ids.setdefault(home_id, f"ha-enki-{secrets.token_hex(8)}")

    async def _make_session(self, home_id: str, username: str, password: str) -> _Session:
        """Open a real paho connection subscribed to the home's topic."""
        import paho.mqtt.client as mqtt

        loop = self._loop
        closed: asyncio.Future[bool] = loop.create_future()
        state = {"refused": False}
        topic = ENKI_MQTT_TOPIC.format(home_id=home_id)

        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=self._client_id(home_id),
        )
        # tls_set loads the system trust store from disk: keep it off the loop.
        await loop.run_in_executor(None, client.tls_set)
        client.username_pw_set(username, password)

        def on_connect(
            _client: Any, _userdata: Any, _flags: Any, reason_code: Any, _props: Any
        ) -> None:
            if getattr(reason_code, "is_failure", False):
                state["refused"] = getattr(reason_code, "value", 0) in _AUTH_REFUSED_CODES
                return
            client.subscribe(topic, qos=1)

        def on_message(_client: Any, _userdata: Any, message: Any) -> None:
            loop.call_soon_threadsafe(self._dispatch, message.payload)

        def on_disconnect(
            _client: Any, _userdata: Any, _flags: Any, _reason_code: Any, _props: Any
        ) -> None:
            loop.call_soon_threadsafe(_resolve)

        def _resolve() -> None:
            if not closed.done():
                closed.set_result(state["refused"])

        client.on_connect = on_connect
        client.on_message = on_message
        client.on_disconnect = on_disconnect
        client.connect_async(ENKI_MQTT_HOST, ENKI_MQTT_PORT, keepalive=ENKI_MQTT_KEEPALIVE)
        client.loop_start()
        return _Session(client=client, closed=closed, loop=loop)

    def _dispatch(self, payload: str | bytes) -> None:
        """Parse one message and hand a decoded event to the callback (on the loop)."""
        event = parse_node_state_event(payload)
        if event is None:
            LOGGER.debug("Enki cloud push: ignored a non-state message")
            return
        try:
            self._on_event(event)
        except Exception as err:  # noqa: BLE001 - a bad event must never kill the subscriber
            LOGGER.debug("Enki cloud push: event handler failed: %s", err)
