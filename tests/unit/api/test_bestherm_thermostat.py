"""The Bestherm Lucca 2 (BE_ELHE_1) surfaces no entity without a seed (#393).

Its referentiel serves an empty capability list and a null mainChangeCapability,
so the profile saw no capability and discovery dropped the radiator. The reporter
probed the whole thermostat service read-side and wrote back window mode, offset
and child lock. A model-keyed seed, applied only when the referentiel is silent,
feeds those capabilities so the existing climate / switch / number / sensor
machinery lights up.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from enki.api.client import EnkiAPI
from enki.domain.capabilities import EnkiCapabilityProfile, seed_catalogue_capabilities
from enki.domain.telemetry_coverage import discovery_record_telemetry_exclusion
from enki.domain.telemetry_enrichment import telemetry_notification_reason


def _heater_item() -> dict:
    return {
        "metadata": {
            "nodeId": "node-1",
            "deviceId": "dev-1",
            "deviceType": "heaters_and_pilot_wires",
            "mainChangeCapabilityId": None,
            "mainCheckCapabilityId": "check_thermostat_target_temperature",
        },
        "title": {"label": "Radiateur chambre"},
        "isEnabled": False,
    }


def _referentiel(model: str) -> dict:
    return {
        "type": "heaters_and_pilot_wires",
        "capabilities": [],
        "possibleValues": {},
        "modelNumber": model,
        # The referentiel of these models carries no manufacturer at all.
        "manufacturer": None,
    }


def test_seed_only_fills_a_known_model_with_an_empty_referentiel() -> None:
    seeded = seed_catalogue_capabilities("BE_ELHE_1", [])
    assert "check_thermostat_target_temperature" in seeded
    # The setpoint write was the one operation the reporter never exercised.
    assert "change_thermostat_target_temperature" not in seeded


def test_seed_leaves_a_speaking_referentiel_untouched() -> None:
    # A later firmware that declares its own capabilities takes over, no override.
    assert seed_catalogue_capabilities("BE_ELHE_1", ["check_light_state"]) == ["check_light_state"]
    assert seed_catalogue_capabilities("UNKNOWN_MODEL", []) == []


def _profile(capabilities: list[str]) -> EnkiCapabilityProfile:
    return EnkiCapabilityProfile(
        device_type="heaters_and_pilot_wires",
        capabilities=frozenset(capabilities),
        possible_values={},
    )


def test_the_seeded_radiator_is_a_fully_wired_thermostat() -> None:
    profile = _profile(seed_catalogue_capabilities("BE_ELHE_1", []))
    assert profile.is_climate
    assert profile.supports_window_open_detection
    assert profile.supports_window_open_detection_mode
    assert profile.supports_offset_temperature
    assert profile.supports_child_lock
    assert profile.supports_electrical_consumption
    # No separate temperature sensor: the climate entity carries current_temperature.
    assert not profile.is_environment_sensor


@pytest.mark.asyncio
async def test_discovery_returns_the_radiator_although_the_referentiel_is_empty() -> None:
    api = EnkiAPI("user@example.com", "secret")
    http = MagicMock()
    http.get_node = AsyncMock(return_value={})
    http.get_referentiel_device = AsyncMock(return_value=_referentiel("BE_ELHE_1"))

    # isEnabled False keeps the test off the live read path; discovery still
    # decides support from the seeded capabilities.
    device, record = await api._discover_dashboard_item(http, "home", _heater_item())

    assert device is not None, "the radiator used to be dropped as unsupported"
    assert device.profile.is_climate
    assert record is not None and record.supported_by_integration
    await api.async_close()


@pytest.mark.asyncio
async def test_a_claimed_but_unseeded_heater_stays_entity_less() -> None:
    # Widening the scope gate claims any null-manufacturer heaters_and_pilot_wires,
    # but only BE_ELHE_1 is seeded. A different empty-referentiel model must get no
    # entity (never a blank climate) and surface as unsupported, not a capability gap.
    api = EnkiAPI("user@example.com", "secret")
    http = MagicMock()
    http.get_node = AsyncMock(return_value={})
    http.get_referentiel_device = AsyncMock(return_value=_referentiel("AD_OTHER_9"))

    device, record = await api._discover_dashboard_item(http, "home", _heater_item())

    assert device is None, "no capability seeded, so no entity"
    assert record is not None and not record.supported_by_integration
    # Now in scope (native type), so telemetry surfaces the catalogue gap instead
    # of hiding it as third-party — and as unsupported_device, never a capability gap.
    assert discovery_record_telemetry_exclusion(record) is None
    assert telemetry_notification_reason(record) == "unsupported_device"
    await api.async_close()
