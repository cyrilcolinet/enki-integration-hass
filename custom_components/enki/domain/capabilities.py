"""Capability-based Enki device detection (referentiel + BFF metadata)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from ..const import (
    DEVICE_TYPE_ACCESS_MOTORIZATION,
    DEVICE_TYPE_BOILER,
    DEVICE_TYPE_CAMERAS,
    DEVICE_TYPE_FANS,
    DEVICE_TYPE_INVERTERS,
    DEVICE_TYPE_LIGHTS,
    DEVICE_TYPE_VIDEOPHONES,
)
from ..lib.fan_endpoints import (
    endpoint_id_from_entry,
    fan_light_endpoints_from_motor,
    infer_fan_motor_endpoints,
)
from .camera_settings import CAMERA_SETTING_CAPABILITIES
from .models import EnkiDevice

_CHANNEL_SWITCH_RE = re.compile(r"switch_channel(\d+)_electrical_power")

# Catalogue models the referentiel serves with an empty capability list and a
# null mainChangeCapability, keyed to the set a reporter has probed on the real
# hardware. The Bestherm Lucca 2 (BE_ELHE_1) answers the whole thermostat service
# although its referentiel declares nothing and the BFF tile carries only
# mainCheckCapabilityId=check_thermostat_target_temperature, so without a seed it
# surfaces no entity at all (#393). Only the reads the reporter read back, plus
# the three writes they wrote back and restored (window mode, offset, child lock);
# change_thermostat_target_temperature is left out, the setpoint write being the
# one operation they did not exercise.
_CATALOGUE_CAPABILITY_SEED: dict[str, tuple[str, ...]] = {
    "BE_ELHE_1": (
        "check_thermostat_target_temperature",
        "check_thermostat_running_state",
        "check_current_temperature",
        "check_window_open_detection",
        "check_window_open_detection_mode",
        "change_window_open_detection_mode",
        "check_offset_temperature",
        "change_offset_temperature",
        "check_child_lock",
        "change_child_lock",
        "check_electrical_consumption",
    ),
}


def seed_catalogue_capabilities(
    model: str | None,
    capabilities: list[str] | dict[str, Any] | None,
) -> list[str] | dict[str, Any]:
    """Seed a known catalogue model's capabilities when the referentiel is silent.

    Leaves a referentiel that advertises anything untouched, so a later firmware
    that starts declaring its own capabilities takes over without a code change.
    """
    if capabilities:
        return capabilities
    seeded = _CATALOGUE_CAPABILITY_SEED.get((model or "").strip())
    return list(seeded) if seeded else capabilities


def capabilities_set(capabilities: list[str] | dict[str, Any] | None) -> set[str]:
    """Normalize referentiel capabilities to a string set."""
    if isinstance(capabilities, list):
        return {capability for capability in capabilities if isinstance(capability, str)}
    if isinstance(capabilities, dict):
        return set(capabilities.keys())
    return set()


def possible_values_dict(possible_values: dict[str, Any] | None) -> dict[str, Any]:
    if isinstance(possible_values, dict):
        return possible_values
    return {}


def _supports(capabilities: set[str], possible_values: dict[str, Any], *names: str) -> bool:
    """True when any capability name appears in capabilities or possibleValues."""
    return any(name in capabilities or name in possible_values for name in names)


@dataclass(frozen=True, slots=True)
class EnkiCapabilityProfile:
    """Read-only view of what a physical Enki node can do.

    Built from referentiel metadata (authoritative for commands) and optional
    BFF dashboard fields (used for multi-endpoint outlets and solar tiles).
    """

    device_type: str
    capabilities: frozenset[str]
    possible_values: dict[str, Any]
    bff_device_type: str = ""
    main_change_capability_id: str | None = None
    main_change_capability_endpoints: tuple[int, ...] = ()
    endpoint_entries: tuple[int | dict[str, Any], ...] = ()
    reported_endpoint_ids: frozenset[int] = frozenset()
    device_name: str = ""
    referentiel_i18n: str = ""
    referentiel_model: str = ""
    power_production: float | None = None

    @classmethod
    def from_device(cls, device: EnkiDevice) -> EnkiCapabilityProfile:
        """Build a profile snapshot from a discovered device."""
        endpoint_entries = tuple(device.main_change_capability_endpoints)
        endpoints: list[int] = []
        for entry in endpoint_entries:
            endpoint_id = endpoint_id_from_entry(entry)
            if endpoint_id is not None:
                endpoints.append(endpoint_id)
        return cls(
            device_type=device.device_type,
            capabilities=frozenset(capabilities_set(device.capabilities)),
            possible_values=possible_values_dict(device.possible_values),
            bff_device_type=device.bff_device_type,
            main_change_capability_id=device.main_change_capability_id,
            main_change_capability_endpoints=tuple(sorted(set(endpoints))),
            endpoint_entries=endpoint_entries,
            reported_endpoint_ids=device.reported.electrical_endpoint_ids(),
            device_name=device.device_name,
            referentiel_i18n=device.referentiel_i18n,
            referentiel_model=device.referentiel_model,
            power_production=device.power_production,
        )

    # --- capability probes -------------------------------------------------

    @property
    def supports_light_state(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_light_state",
            "check_light_state",
        )

    @property
    def light_state_has_schema(self) -> bool:
        """True when change_light_state/check_light_state has a real writable schema.

        Some fan+light referentiels (e.g. AD_TCFL_1) list these capability names
        without any possibleValues entry, so change-light-state never actually
        applies a bare power change on those models even though the capability
        tag is present. The real bare on/off channel for those is
        switch_electrical_power on the referentiel's declared endpoint.
        """
        return (
            "change_light_state" in self.possible_values
            or "check_light_state" in self.possible_values
        )

    @property
    def supports_electrical_power(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "switch_electrical_power",
            "check_electrical_power",
        )

    @property
    def supports_electrical_power_read(self) -> bool:
        """True when the outlet reports its state, not only accepts commands.

        One-way RF outlets (DIO, …) declare ``switch_electrical_power`` alone:
        the cloud never learns whether the plug actually switched, so Home
        Assistant has to treat their state as assumed (#203).
        """
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_electrical_power",
        )

    @property
    def channel_power_indices(self) -> list[int]:
        """1-based channel numbers of a multi-channel in-wall power module.

        Evology in-wall modules expose per-channel relays as
        ``switch_channel1_electrical_power`` / ``switch_channel2_electrical_power``
        (read back via ``check_channelN_electrical_power``) rather than the plain
        ``switch_electrical_power`` an outlet uses.
        """
        indices = {
            int(match.group(1))
            for capability in self.capabilities
            if (match := _CHANNEL_SWITCH_RE.fullmatch(capability))
        }
        return sorted(indices)

    @property
    def supports_channel_power(self) -> bool:
        return bool(self.channel_power_indices)

    @property
    def supports_airconditioner_state(self) -> bool:
        """Equation air conditioner: mode, fan and setpoint behind one read (#286)."""
        return _supports(self.capabilities, self.possible_values, "check_airconditioner_state")

    @property
    def supports_water_heater_mode(self) -> bool:
        """Equation water heater mode, read from the heater's own service (#285)."""
        return _supports(self.capabilities, self.possible_values, "check_water_heater_mode")

    @property
    def supports_water_heater_mode_change(self) -> bool:
        """Equation water heater mode, written through heating-controller policies (#285)."""
        return self.supports_water_heater_mode and _supports(
            self.capabilities, self.possible_values, "change_water_heater_mode"
        )

    @property
    def supports_water_heater_error(self) -> bool:
        """Equation water heater fault code, read from the heater's own service (#352)."""
        return _supports(self.capabilities, self.possible_values, "check_water_heater_error")

    @property
    def supports_electrical_consumption(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_electrical_consumption",
            "total_supply_charge_consumption",
        )

    @property
    def supports_fan_speed(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_fan_speed",
            "check_fan_speed",
        )

    @property
    def supports_fan_speed_control(self) -> bool:
        """True when referentiel defines a writable fan speed range."""
        return self.supports_fan_speed and self.fan_max_speed is not None

    @property
    def supports_fan_rotation(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_fan_rotation_direction",
            "check_fan_rotation_direction",
        )

    @property
    def supports_airflow_mode(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_airflow_mode",
            "check_airflow_mode",
        )

    @property
    def supports_power_production(self) -> bool:
        return "check_power_production" in self.capabilities

    @property
    def supports_energy_production(self) -> bool:
        return "check_energy_production" in self.capabilities

    @property
    def supports_shutter_position(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_shutter_position",
            "check_shutter_position",
        )

    @property
    def supports_shutter_opening(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_shutter_opening",
        )

    @property
    def supports_roller_shutter_switch(self) -> bool:
        """RTS-style motorizations: OPEN/CLOSED commands, no position at all."""
        return "switch_roller_shutter" in self.capabilities

    @property
    def supports_shutter_stop(self) -> bool:
        return "stop_change_shutter_position" in self.capabilities

    @property
    def supports_roller_shutter_state(self) -> bool:
        return "check_roller_shutter_state" in self.capabilities

    @property
    def supports_roller_shutter_mode(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_roller_shutter_mode",
            "check_roller_shutter_mode",
        )

    @property
    def supports_shutter_preset(self) -> bool:
        return "execute_preset" in self.capabilities

    @property
    def supports_power_on_with_timer(self) -> bool:
        return "power_on_with_timer" in self.capabilities

    @property
    def supports_current_temperature(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_current_temperature",
        )

    @property
    def supports_current_humidity(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_current_humidity",
        )

    @property
    def supports_battery_health(self) -> bool:
        """Battery level, under either of the two names the referentiel uses.

        check_battery_level has no path of its own in the route catalogue, the app
        labels it common_battery_health, and its node event goes through
        BatteryHealthChangeEventHandler, so check-battery-health is the only battery
        read there is. Whether it answers for a remote is unconfirmed (#377).
        """
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_battery_health",
            "check_battery_level",
        )

    @property
    def supports_illuminance_level(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_illuminance_level",
            "check_brightness_level",
        )

    @property
    def supports_motion_detection(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_motion_detection",
            "check_motion_detector_state",
        )

    @property
    def supports_vibration_detection(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_vibration_detection",
        )

    @property
    def supports_contact_sensor(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_contact_sensor_state",
        )

    @property
    def supports_dry_contact_state(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_dry_contact_for_electric_strike_state",
        )

    @property
    def supports_vibration_detection_activation(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "activate_vibration_detection",
            "check_vibration_detection_activation",
        )

    @property
    def supports_contact_detection_activation(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "activate_contact_detection",
            "check_contact_detection_activation",
        )

    @property
    def supports_vibration_sensibility(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_vibration_sensibility_level",
            "check_vibration_sensibility_level",
        )

    @property
    def supports_siren(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "switch_siren_status",
            "check_siren_global_state",
        )

    @property
    def supports_water_leak(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_water_sensor_state",
        )

    @property
    def supports_smoke_alarm(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_smoke_alarm_status",
            "check_smoke_detector_state",
        )

    @property
    def supports_pilot_wire(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "switch_pilot_wire_mode",
            "check_pilot_wire_state",
        )

    @property
    def supports_thermostat(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_thermostat_target_temperature",
            "check_thermostat_target_temperature",
        )

    @property
    def supports_window_open_detection(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_window_open_detection",
        )

    @property
    def supports_occupancy(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_occupancy",
        )

    @property
    def supports_presence_detection(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "check_presence_detection",
        )

    @property
    def supports_window_open_detection_mode(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_window_open_detection_mode",
            "check_window_open_detection_mode",
        )

    @property
    def supports_occupancy_mode(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_occupancy_mode",
            "check_occupancy_mode",
        )

    @property
    def supports_offset_temperature(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_offset_temperature",
            "check_offset_temperature",
        )

    @property
    def supports_child_lock(self) -> bool:
        """Child lock, under either spelling the referentiel uses.

        Sedea thermostatic valves write it as one word, with the same LOCK /
        UNLOCK values as everyone else (#343).
        """
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_child_lock",
            "check_child_lock",
            "change_childlock",
            "check_childlock",
        )

    @property
    def supports_preheating(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_preheating_status",
            "check_preheating_status",
        )

    @property
    def supports_color_temperature(self) -> bool:
        return _supports(
            self.capabilities,
            self.possible_values,
            "change_color_temperature",
            "check_color_temperature",
        )

    @property
    def supports_rgb_color(self) -> bool:
        """RGB bulbs expose an HS color mode when both hue and saturation change."""
        return _supports(self.capabilities, self.possible_values, "change_hue") and _supports(
            self.capabilities, self.possible_values, "change_saturation"
        )

    @property
    def supports_brightness_control(self) -> bool:
        return (
            _supports(
                self.capabilities,
                self.possible_values,
                "change_brightness",
                "check_brightness",
            )
            or self.supports_light_state
        )

    # --- HA platform classification ----------------------------------------

    @property
    def is_fan(self) -> bool:
        """Ceiling fans and VMC nodes (airflow-prod API)."""
        if self.device_type == DEVICE_TYPE_FANS:
            return True
        return self.supports_fan_speed or self.supports_fan_rotation or self.supports_airflow_mode

    @property
    def is_light_controllable(self) -> bool:
        """Lights, dimmers, and fan kits (not power-only outlets)."""
        if self.device_type == DEVICE_TYPE_LIGHTS:
            return True
        if self.is_fan:
            return self.supports_light_state
        if self.uses_power_api_only:
            return False
        return self.supports_light_state or self.supports_electrical_power

    @property
    def is_outlet(self) -> bool:
        """Power-only switches and outlets (Edisio, Equation relays, …)."""
        return self.uses_power_api_only

    @property
    def is_inverter(self) -> bool:
        """Solar inverters (Lexman Envertech, …)."""
        if self.device_type in {DEVICE_TYPE_INVERTERS, "inverters"}:
            return self.supports_power_production or self.supports_energy_production
        return self.supports_power_production or self.supports_energy_production

    @property
    def is_cover(self) -> bool:
        """Roller shutters and similar motorizations (beta)."""
        if self.device_type in {DEVICE_TYPE_ACCESS_MOTORIZATION, "access_and_motorizations"}:
            return (
                self.supports_shutter_position
                or self.supports_shutter_opening
                or self.supports_roller_shutter_switch
            )
        return self.supports_shutter_position

    @property
    def is_impulse_relay(self) -> bool:
        """Dry-contact gate/garage receivers (timed impulse via power-prod)."""
        return self.supports_power_on_with_timer

    @property
    def is_boiler_switch(self) -> bool:
        """Plain on/off relay re-typed as a water heater (Enki `boiler` module).

        When a Nodon/Lexman relay is assigned to a water heater, the app re-types
        it to the `boiler` profile and the referentiel serves an empty catalogue
        entry, no capabilities, no mainChangeCapability. The boiler-system
        micro-service only reads status and manages node linking (APK ic1/dd1);
        the actual on/off still goes through the generic power API on the node.
        So drive it as a bare on/off switch via switch_electrical_power.

        Scoped narrowly (empty capabilities, no mainChangeCapability) so a real
        piloted water heater that declares its own capabilities is never caught
        here and mis-driven.
        """
        return (
            self.device_type == DEVICE_TYPE_BOILER
            and not self.capabilities
            and self.main_change_capability_id is None
        )

    @property
    def supports_camera_sound_events(self) -> bool:
        """The camera reports SOUND_DETECTED events (models with a microphone, #212)."""
        last_event = self.possible_values.get("check_camera_last_event")
        values = last_event.get("values") if isinstance(last_event, dict) else None
        return isinstance(values, list) and "SOUND_DETECTED" in values

    @property
    def supports_camera_settings(self) -> bool:
        """Meari-generation camera exposing its settings (the solar camera, #216)."""
        return self.is_camera and bool(self.capabilities & CAMERA_SETTING_CAPABILITIES)

    @property
    def is_camera(self) -> bool:
        """Lexman cameras: event list (motion / SD) via api-enki-lexman-camera-prod."""
        return self.device_type == DEVICE_TYPE_CAMERAS or _supports(
            self.capabilities,
            self.possible_values,
            "check_camera_events",
        )

    @property
    def is_videophone(self) -> bool:
        """Lexman video doorbell: calls and openings via api-enki-videophone-prod (#233)."""
        return self.device_type == DEVICE_TYPE_VIDEOPHONES or _supports(
            self.capabilities,
            self.possible_values,
            "check_videophone_state",
        )

    @property
    def is_environment_sensor(self) -> bool:
        """Temperature, humidity, illuminance, or battery level sensors (not thermostats)."""
        if self.supports_thermostat:
            return (
                self.supports_current_humidity
                or self.supports_battery_health
                or self.supports_illuminance_level
            )
        return (
            self.supports_current_temperature
            or self.supports_current_humidity
            or self.supports_battery_health
            or self.supports_illuminance_level
        )

    @property
    def is_binary_sensor(self) -> bool:
        """Motion, contact, vibration, water leak, window, or occupancy detectors."""
        return (
            self.supports_motion_detection
            or self.supports_contact_sensor
            or self.supports_vibration_detection
            or self.supports_water_leak
            or self.supports_window_open_detection
            or self.supports_occupancy
            or self.supports_presence_detection
            or self.supports_dry_contact_state
            or self.supports_smoke_alarm
        )

    @property
    def is_climate(self) -> bool:
        """Radiators and thermostats with a target temperature setpoint."""
        return self.supports_thermostat

    @property
    def is_pilot_wire(self) -> bool:
        """Pilot wire controllers (Comfort / Eco / Off)."""
        return self.supports_pilot_wire

    @property
    def is_roller_shutter_mode(self) -> bool:
        """Roller shutter wiring direction (normal / inverted)."""
        return self.is_cover and self.supports_roller_shutter_mode

    @property
    def is_config_switch(self) -> bool:
        """Detection activation toggles, sirens, and heating feature modes."""
        return (
            self.supports_vibration_detection_activation
            or self.supports_contact_detection_activation
            or self.supports_siren
            or self.supports_window_open_detection_mode
            or self.supports_occupancy_mode
            or self.supports_child_lock
            or self.supports_preheating
        )

    @property
    def is_supported(self) -> bool:
        return (
            self.is_fan
            or self.is_light_controllable
            or self.is_outlet
            or self.supports_channel_power
            or self.is_inverter
            or self.is_cover
            or self.is_environment_sensor
            or self.is_binary_sensor
            or self.is_config_switch
            or self.is_climate
            or self.is_pilot_wire
            or self.supports_vibration_sensibility
            or self.supports_offset_temperature
            or self.is_impulse_relay
            or self.is_boiler_switch
            or self.is_camera
            or self.is_videophone
        )

    @property
    def uses_power_api_only(self) -> bool:
        """Pure switches/outlets (e.g. Edisio) without the lighting API."""
        return self.supports_electrical_power and not self.supports_light_state

    @property
    def fan_max_speed(self) -> int | None:
        """Max non-off speed step from referentiel possibleValues."""
        speed_meta = self.possible_values.get("change_fan_speed") or self.possible_values.get(
            "check_fan_speed"
        )
        if isinstance(speed_meta, dict):
            speed_range = speed_meta.get("range")
            if isinstance(speed_range, dict):
                raw_max = speed_range.get("max")
                if isinstance(raw_max, (int, float)) and raw_max > 0:
                    return max(1, int(round(raw_max)))
        return None

    @property
    def power_switch_endpoints(self) -> list[int]:
        """BFF endpoints when mainChangeCapability is switch_electrical_power."""
        if self.main_change_capability_id != "switch_electrical_power":
            return []
        return list(self.main_change_capability_endpoints)

    @property
    def bare_power_fallback_endpoint(self) -> int | None:
        """Endpoint for a bare on/off via switch_electrical_power, or None.

        Returns the switch_electrical_power endpoint to target for a plain
        power toggle when change_light_state has no real schema (see
        light_state_has_schema). On fans, the first power_switch_endpoints
        entry is often the motor circuit rather than the light kit (e.g.
        Siroco+/Cadix, where endpoint 1 is conventionally the motor), prefer
        fan_light_endpoints, which already excludes motor endpoints via
        infer_fan_motor_endpoints, and only fall back to the raw
        power-switch endpoint when no light-kit endpoint can be resolved
        (e.g. a single-endpoint device like AD_TCFL_1, where that one
        endpoint doubles as the light channel because the motor is driven
        separately via change_fan_speed). Returns None when
        change_light_state should be used as usual, or when no endpoint can
        be resolved either way.
        """
        if self.light_state_has_schema:
            return None
        if self.is_fan:
            light_endpoints = self.fan_light_endpoints
            if light_endpoints:
                return light_endpoints[0]
        power_endpoints = self.power_switch_endpoints
        return power_endpoints[0] if power_endpoints else None

    @property
    def _fan_motor_endpoint_ids(self) -> frozenset[int]:
        if self.device_type != DEVICE_TYPE_FANS and not self.is_fan:
            return frozenset()
        if self.main_change_capability_id != "switch_electrical_power":
            return frozenset()
        return infer_fan_motor_endpoints(
            power_endpoints=list(self.main_change_capability_endpoints),
            endpoint_entries=self.endpoint_entries,
            supports_light_state=self.supports_light_state,
            supports_fan_speed=self.supports_fan_speed,
            device_name=self.device_name,
            referentiel_i18n=self.referentiel_i18n,
            referentiel_model=self.referentiel_model,
            reported_endpoint_ids=self.reported_endpoint_ids,
        )

    @property
    def fan_light_endpoints(self) -> list[int]:
        """Light kit endpoints on ceiling fans (excludes the motor endpoint)."""
        if self.device_type != DEVICE_TYPE_FANS and not self.is_fan:
            return []
        return fan_light_endpoints_from_motor(
            list(self.power_switch_endpoints),
            self._fan_motor_endpoint_ids,
        )

    @property
    def fan_motor_endpoints(self) -> list[int]:
        """Power-prod endpoints that are not light kit circuits."""
        if self.main_change_capability_id != "switch_electrical_power":
            return []
        motor_ids = self._fan_motor_endpoint_ids
        return [endpoint for endpoint in self.power_switch_endpoints if endpoint in motor_ids]

    @property
    def fan_motor_endpoint(self) -> int | None:
        """Single motor endpoint when unambiguous, else global power API."""
        motor_endpoints = self.fan_motor_endpoints
        if len(motor_endpoints) == 1:
            return motor_endpoints[0]
        return None


# --- Backward-compatible module functions (used by tests and legacy imports) ---


def supports_light_state(capabilities: set[str], possible_values: dict[str, Any]) -> bool:
    return _supports(capabilities, possible_values, "change_light_state", "check_light_state")


def supports_electrical_power(capabilities: set[str], possible_values: dict[str, Any]) -> bool:
    return _supports(
        capabilities,
        possible_values,
        "switch_electrical_power",
        "check_electrical_power",
    )


def supports_fan_speed(capabilities: set[str], possible_values: dict[str, Any]) -> bool:
    return _supports(capabilities, possible_values, "change_fan_speed", "check_fan_speed")


def supports_fan_speed_control(capabilities: set[str], possible_values: dict[str, Any]) -> bool:
    profile = EnkiCapabilityProfile(
        device_type=DEVICE_TYPE_FANS,
        capabilities=frozenset(capabilities),
        possible_values=possible_values,
    )
    return profile.supports_fan_speed_control


def supports_fan_rotation(capabilities: set[str], possible_values: dict[str, Any]) -> bool:
    return _supports(
        capabilities,
        possible_values,
        "change_fan_rotation_direction",
        "check_fan_rotation_direction",
    )


def supports_airflow_mode(capabilities: set[str], possible_values: dict[str, Any]) -> bool:
    return _supports(
        capabilities,
        possible_values,
        "change_airflow_mode",
        "check_airflow_mode",
    )


def supports_power_production(capabilities: set[str]) -> bool:
    return "check_power_production" in capabilities


def supports_shutter_position(capabilities: set[str], possible_values: dict[str, Any]) -> bool:
    return _supports(
        capabilities,
        possible_values,
        "change_shutter_position",
        "check_shutter_position",
    )


def is_cover_device(device: EnkiDevice) -> bool:
    return device.profile.is_cover


def is_fan_device(device: EnkiDevice) -> bool:
    return device.profile.is_fan


def is_light_controllable(device: EnkiDevice) -> bool:
    return device.profile.is_light_controllable


def is_inverter_device(device: EnkiDevice) -> bool:
    return device.profile.is_inverter


def device_is_supported(device: EnkiDevice) -> bool:
    return device.profile.is_supported


def device_uses_power_api_only(device: EnkiDevice) -> bool:
    return device.profile.uses_power_api_only


def fan_max_speed(device: EnkiDevice) -> int | None:
    return device.profile.fan_max_speed


def main_change_capability_endpoints(device: EnkiDevice) -> list[int]:
    return device.profile.power_switch_endpoints


def fan_light_endpoints(device: EnkiDevice) -> list[int]:
    return device.profile.fan_light_endpoints
