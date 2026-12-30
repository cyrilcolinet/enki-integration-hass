"""Cloud-push MQTT subscriber: parsing, dispatch, routing and token refresh (#418)."""

from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from enki.api.cloud_push import (
    EnkiCloudPush,
    NodeStateChange,
    coerce_push_value,
    is_coercion_drop,
    parse_node_state_event,
)
from enki.const import CONF_ENABLE_CLOUD_PUSH
from enki.coordinator import EnkiCoordinator
from enki.domain.models import EnkiDevice
from enki.exceptions import EnkiAuthError


def _event(**overrides) -> str:
    payload = {
        "type": "NodeStateChangeEvent",
        "nodeId": "node-1",
        "key": "check_pilot_wire_state",
        "value": "COMFORT",
    }
    payload.update(overrides)
    return json.dumps(payload)


# --- parse ---------------------------------------------------------------


def test_parse_valid_event() -> None:
    event = parse_node_state_event(_event())
    assert event == NodeStateChange("node-1", "check_pilot_wire_state", "COMFORT")


def test_parse_endpoint_ids_string_to_int() -> None:
    event = parse_node_state_event(
        _event(key="check_light_state", value="ON", endpointIds=["1", "3"])
    )
    assert event is not None
    assert event.endpoint_ids == (1, 3)


def test_parse_drops_non_integer_endpoint_ids() -> None:
    event = parse_node_state_event(_event(endpointIds=["2", "x", None]))
    assert event is not None
    assert event.endpoint_ids == (2,)


def test_parse_ignores_other_event_types() -> None:
    assert parse_node_state_event(_event(type="NodePairingEvent")) is None


def test_parse_ignores_malformed_json() -> None:
    assert parse_node_state_event("}{ not json") is None


def test_parse_requires_node_and_key() -> None:
    assert parse_node_state_event(_event(nodeId=None)) is None
    assert (
        parse_node_state_event(json.dumps({"type": "NodeStateChangeEvent", "nodeId": "n"})) is None
    )


def test_parse_value_bytes_payload() -> None:
    event = parse_node_state_event(_event().encode())
    assert event is not None and event.value == "COMFORT"


def test_parse_non_string_value_is_none() -> None:
    event = parse_node_state_event(_event(value=42))
    assert event is not None and event.value is None


# --- coercion ------------------------------------------------------------


def test_coerce_power_production_parses_float() -> None:
    assert coerce_push_value("check_power_production", "1500") == 1500.0


def test_coerce_power_production_drops_garbage() -> None:
    assert is_coercion_drop(coerce_push_value("check_power_production", "n/a"))


def test_coerce_node_connected_to_bool() -> None:
    assert coerce_push_value("node_connected", "true") is True
    assert coerce_push_value("node_connected", "FALSE") is False


def test_coerce_plain_value_passthrough() -> None:
    assert coerce_push_value("check_current_temperature", "21.5") == "21.5"


# --- apply (coordinator) -------------------------------------------------


def _device(node_id: str = "node-1", **last_reported) -> EnkiDevice:
    return EnkiDevice(
        home_id="home",
        device_id="dev",
        node_id=node_id,
        device_name="Device",
        device_type="sensors",
        is_enabled=True,
        state="ACTIVE",
        last_reported_value=dict(last_reported),
    )


def _coordinator(devices: list[EnkiDevice]) -> EnkiCoordinator:
    hass = MagicMock()
    entry = MagicMock()
    entry.data = {"username": "user@example.com", "password": "secret"}
    entry.options = {}
    coordinator = EnkiCoordinator(hass, entry)
    coordinator.hass = hass
    coordinator.data = devices
    coordinator.async_update_listeners = MagicMock()
    return coordinator


def test_apply_flat_scalar_updates_state_and_notifies() -> None:
    device = _device(pilot_wire_state="ECO")
    coordinator = _coordinator([device])

    assert coordinator.apply_push_event(parse_node_state_event(_event(value="COMFORT")))

    assert device.last_reported_value["pilot_wire_state"] == "COMFORT"
    # The value is held against the next lagging poll.
    assert coordinator._overrides["node-1"][("top", "pilot_wire_state")][0] == "COMFORT"
    coordinator.async_update_listeners.assert_called()


def test_apply_power_production_coerced_to_float() -> None:
    device = _device()
    coordinator = _coordinator([device])

    coordinator.apply_push_event(
        parse_node_state_event(_event(key="check_power_production", value="1500"))
    )

    assert device.last_reported_value["power_production"] == 1500.0


def test_apply_unusable_value_left_to_poll() -> None:
    device = _device()
    coordinator = _coordinator([device])

    applied = coordinator.apply_push_event(
        parse_node_state_event(_event(key="check_power_production", value="n/a"))
    )

    assert applied is False
    assert "power_production" not in device.last_reported_value


def test_apply_light_state_without_endpoints_sets_flat() -> None:
    device = _device()
    coordinator = _coordinator([device])

    coordinator.apply_push_event(
        parse_node_state_event(_event(key="check_light_state", value="ON"))
    )

    assert device.last_reported_value["power"] == "ON"
    assert device.last_reported_value["light_power"] == "ON"


def test_apply_routes_to_named_endpoints() -> None:
    device = _device(
        electrical_endpoints=[
            {"id": 1, "lastReportedValue": "OFF"},
            {"id": 2, "lastReportedValue": "OFF"},
        ]
    )
    coordinator = _coordinator([device])

    coordinator.apply_push_event(
        parse_node_state_event(_event(key="check_light_state", value="ON", endpointIds=["2"]))
    )

    endpoints = {
        ep["id"]: ep["lastReportedValue"]
        for ep in device.last_reported_value["electrical_endpoints"]
    }
    assert endpoints == {1: "OFF", 2: "ON"}


def test_apply_endpoint_key_falls_back_to_flat_when_ids_unknown() -> None:
    device = _device(electrical_endpoints=[{"id": 1, "lastReportedValue": "OFF"}])
    coordinator = _coordinator([device])

    coordinator.apply_push_event(
        parse_node_state_event(_event(key="check_electrical_power", value="ON", endpointIds=["9"]))
    )

    # Endpoint 9 does not exist on this node, so the flat keys are written instead.
    assert device.last_reported_value["electrical_power"] == "ON"
    assert device.last_reported_value["power"] == "ON"
    assert device.last_reported_value["electrical_endpoints"][0]["lastReportedValue"] == "OFF"


def test_apply_unmapped_key_is_noop() -> None:
    device = _device()
    coordinator = _coordinator([device])

    assert (
        coordinator.apply_push_event(NodeStateChange("node-1", "check_dimmer_mode", "AUTO"))
        is False
    )
    assert device.last_reported_value == {}


def test_apply_unknown_node_is_noop() -> None:
    coordinator = _coordinator([_device("node-1")])
    assert (
        coordinator.apply_push_event(NodeStateChange("other", "check_pilot_wire_state", "ECO"))
        is False
    )


# --- dispatch ------------------------------------------------------------


@pytest.mark.asyncio
async def test_dispatch_forwards_parsed_event() -> None:
    seen: list[NodeStateChange] = []
    push = EnkiCloudPush(
        home_ids=[],
        credential_provider=AsyncMock(),
        on_event=seen.append,
        loop=asyncio.get_event_loop(),
    )

    push._dispatch(_event(value="BOOST"))
    push._dispatch("not a state message")

    assert len(seen) == 1
    assert seen[0].value == "BOOST"


# --- reconnect with fresh token ------------------------------------------


class _FakeSession:
    def __init__(self, username: str, password: str, refused: bool) -> None:
        self.username = username
        self.password = password
        self._refused = refused
        self.closed = False

    async def wait_closed(self) -> bool:
        return self._refused

    async def aclose(self) -> None:
        self.closed = True


@pytest.mark.asyncio
async def test_reconnect_uses_fresh_token_and_forces_after_refusal() -> None:
    sessions: list[_FakeSession] = []
    force_flags: list[bool] = []
    calls = {"n": 0}

    push: EnkiCloudPush

    async def provider(home_id: str, *, force_refresh: bool) -> str:
        calls["n"] += 1
        force_flags.append(force_refresh)
        if calls["n"] >= 2:
            push._stopped = True  # stop the loop after the second connect
        return f"token-{calls['n']}"

    async def factory(home_id: str, username: str, password: str) -> _FakeSession:
        session = _FakeSession(username, password, refused=(len(sessions) == 0))
        sessions.append(session)
        return session

    push = EnkiCloudPush(
        home_ids=["home-1"],
        credential_provider=provider,
        on_event=lambda event: None,
        loop=asyncio.get_event_loop(),
        session_factory=factory,
        reconnect_delay=0,
    )

    await push._run_home("home-1")

    # First connect is not forced; the broker refuses it, so the retry forces a refresh.
    assert force_flags == [False, True]
    # Each connect authenticates with the homeId and a token fetched after the last drop.
    assert [s.username for s in sessions] == ["home-1", "home-1"]
    assert [s.password for s in sessions] == ["token-1", "token-2"]
    assert all(s.closed for s in sessions)


# --- start/stop gated by the options toggle ------------------------------


def _push_coordinator(options: dict) -> EnkiCoordinator:
    hass = MagicMock()
    entry = MagicMock()
    entry.data = {"username": "user@example.com", "password": "secret"}
    entry.options = options
    coordinator = EnkiCoordinator(hass, entry)
    coordinator.hass = hass
    coordinator.api = MagicMock()
    coordinator.api.async_list_homes = AsyncMock(return_value=["home-1"])
    return coordinator


@pytest.mark.asyncio
async def test_start_cloud_push_enabled_by_default() -> None:
    coordinator = _push_coordinator({})
    with patch("enki.api.cloud_push.EnkiCloudPush") as FakePush:
        FakePush.return_value.async_start = AsyncMock()
        await coordinator.async_start_cloud_push()

    FakePush.assert_called_once()
    FakePush.return_value.async_start.assert_awaited_once()
    assert coordinator._cloud_push is FakePush.return_value


@pytest.mark.asyncio
async def test_start_cloud_push_noop_when_disabled() -> None:
    coordinator = _push_coordinator({CONF_ENABLE_CLOUD_PUSH: False})
    with patch("enki.api.cloud_push.EnkiCloudPush") as FakePush:
        await coordinator.async_start_cloud_push()

    FakePush.assert_not_called()
    coordinator.api.async_list_homes.assert_not_awaited()
    assert coordinator._cloud_push is None


@pytest.mark.asyncio
async def test_stop_cloud_push_tears_down_client() -> None:
    coordinator = _push_coordinator({})
    fake = MagicMock()
    fake.async_stop = AsyncMock()
    coordinator._cloud_push = fake

    await coordinator.async_stop_cloud_push()

    fake.async_stop.assert_awaited_once()
    assert coordinator._cloud_push is None


def test_toggle_off_is_a_reload_triggering_change() -> None:
    # The coordinator reloads when options move; flipping the toggle must read as one.
    coordinator = _push_coordinator({CONF_ENABLE_CLOUD_PUSH: True})
    coordinator.config_entry.options = {CONF_ENABLE_CLOUD_PUSH: False}
    assert coordinator.options_changed() is True


@pytest.mark.asyncio
async def test_run_home_stops_on_auth_error() -> None:
    provider = AsyncMock(side_effect=EnkiAuthError("no way back"))
    factory = AsyncMock()
    push = EnkiCloudPush(
        home_ids=["home-1"],
        credential_provider=provider,
        on_event=lambda event: None,
        loop=asyncio.get_event_loop(),
        session_factory=factory,
        reconnect_delay=0,
    )

    await push._run_home("home-1")

    factory.assert_not_called()
