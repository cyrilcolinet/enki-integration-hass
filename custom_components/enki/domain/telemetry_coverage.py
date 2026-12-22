"""Decide whether an opt-in telemetry notification is useful."""

from __future__ import annotations

from typing import Any

from ..api.capability_routing import CAPABILITY_READS
from ..lib.enki_scope import device_in_enki_scope
from .camera_settings import CAMERA_SETTING_CAPABILITIES
from .capabilities import EnkiCapabilityProfile
from .models import EnkiDiscoveryRecord

# Device lifecycle / admin / SDK plumbing, plus composite/aggregate states with no
# separate HA entity, not exposed as Home Assistant entities.
# Firmware *check* uses check_current_firmware_version + ota_inventory (binary_sensor).
# SDK inventory / upgrade commands (update_sdk_firmware, …) are not planned as HA actions.
# check_multisensor_state is a bundled read; its temperature / humidity / motion /
# illuminance channels are each already exposed as their own entity.
_TELEMETRY_IGNORED_CAPABILITIES = frozenset(
    {
        "ack_sdk_device_inventory_update",
        "change_esdk_certificate",
        "check_certificate_renewal_confirmation",
        "check_current_firmware_version",
        "check_esdk_certificate_renewal",
        "check_in_wall_plug_2_channels_state",
        # Netsecur smoke detector: server-derived analyses and maintenance reads
        # with no gateway route of their own, nothing to build an entity from
        # (#371). The smoke alarm and the temperature / humidity / battery reads
        # are covered separately.
        "check_condition_humidity_analysis",
        "check_condition_maintenance_analysis",
        "check_condition_temperature_analysis",
        "check_indoor_air_temperature_humidity_analysis",
        "check_maintenance_status",
        "check_remaining_product_life_time",
        "check_sensor_fault_mode_status",
        "check_multisensor_state",
        "remove_camera_events",
        "check_sdk_firmware_upgrade",
        "execute_generic_ota_command",
        "node_connected",
        "node_disconnected",
        "ota_inventory",
        "ota_inventory_updated",
        "send_sdk_device_inventory",
        "update_sdk_firmware",
    }
)

# Map referentiel capability names to EnkiCapabilityProfile probes.
_CAPABILITY_PROBES: dict[str, str] = {
    "activate_contact_detection": "supports_contact_detection_activation",
    "activate_vibration_detection": "supports_vibration_detection_activation",
    "change_airflow_mode": "supports_airflow_mode",
    "change_brightness": "supports_brightness_control",
    "change_color_temperature": "supports_color_temperature",
    "change_hue": "supports_rgb_color",
    "change_saturation": "supports_rgb_color",
    "change_fan_rotation_direction": "supports_fan_rotation",
    "change_fan_speed": "supports_fan_speed",
    "change_light_state": "supports_light_state",
    "change_shutter_position": "supports_shutter_position",
    "stop_change_shutter_position": "supports_shutter_stop",
    "switch_roller_shutter": "supports_roller_shutter_switch",
    "check_roller_shutter_state": "supports_roller_shutter_state",
    "change_roller_shutter_mode": "supports_roller_shutter_mode",
    "check_roller_shutter_mode": "supports_roller_shutter_mode",
    "execute_preset": "supports_shutter_preset",
    "power_on_with_timer": "supports_power_on_with_timer",
    "change_vibration_sensibility_level": "supports_vibration_sensibility",
    "check_airflow_mode": "supports_airflow_mode",
    "check_battery_health": "supports_battery_health",
    "check_battery_level": "supports_battery_health",
    "check_brightness": "supports_brightness_control",
    "check_color_temperature": "supports_color_temperature",
    "check_contact_detection_activation": "supports_contact_detection_activation",
    "check_contact_sensor_state": "supports_contact_sensor",
    "check_dry_contact_for_electric_strike_state": "supports_dry_contact_state",
    "check_current_humidity": "supports_current_humidity",
    "check_current_temperature": "supports_current_temperature",
    # One of the interchangeable names the app accepts for the temperature read
    # (yq.java groups it with check_current_temperature); no route of its own, and
    # the devices declaring it declare check_current_temperature too (#364).
    "check_thermometer_state": "supports_current_temperature",
    # Same alias family, grouped with check_current_temperature in the app's own
    # temperature block, and declared next to it on Trio2Sys thermometers (#373).
    "check_thermometer_temperature_state": "supports_current_temperature",
    "check_illuminance_level": "supports_illuminance_level",
    "check_brightness_level": "supports_illuminance_level",
    "check_presence_detection": "supports_presence_detection",
    "check_electrical_power": "supports_electrical_power",
    "check_electrical_consumption": "supports_electrical_consumption",
    # The app shows its consumption block for any of check_initial_electrical_
    # consumption, check_electrical_consumption and check_electrical_measurement,
    # and the devices declaring it declare check_electrical_consumption too, so the
    # consumption and energy sensors already carry what it feeds (#374, #375).
    "check_initial_electrical_consumption": "supports_electrical_consumption",
    # Covered since #285, and missing here, so every Equation water heater owner
    # was invited to report a gap that is not one (#344).
    "check_water_heater_mode": "supports_water_heater_mode",
    "change_water_heater_mode": "supports_water_heater_mode_change",
    "check_water_heater_error": "supports_water_heater_error",
    # Same instant-consumption datum as check_electrical_consumption, already read
    # via the consumption service; surfaced by the power consumption sensor (#352).
    "check_instant_power_consumption": "supports_electrical_consumption",
    "check_fan_rotation_direction": "supports_fan_rotation",
    "check_fan_speed": "supports_fan_speed",
    "check_bulb_state": "supports_light_state",
    "check_light_state": "supports_light_state",
    "check_motion_detection": "supports_motion_detection",
    "check_motion_detector_state": "supports_motion_detection",
    "check_power_production": "supports_power_production",
    "check_energy_production": "supports_energy_production",
    "check_shutter_opening": "supports_shutter_opening",
    "check_shutter_position": "supports_shutter_position",
    "check_siren_global_state": "supports_siren",
    "check_vibration_detection": "supports_vibration_detection",
    "check_vibration_detection_activation": "supports_vibration_detection_activation",
    "check_vibration_sensibility_level": "supports_vibration_sensibility",
    "switch_electrical_power": "supports_electrical_power",
    "check_channel1_electrical_power": "supports_channel_power",
    "check_channel2_electrical_power": "supports_channel_power",
    "switch_channel1_electrical_power": "supports_channel_power",
    "switch_channel2_electrical_power": "supports_channel_power",
    "switch_channel_electrical_power": "supports_channel_power",
    "switch_siren_status": "supports_siren",
    "switch_pilot_wire_mode": "supports_pilot_wire",
    "check_pilot_wire_state": "supports_pilot_wire",
    "change_thermostat_target_temperature": "supports_thermostat",
    "check_thermostat_target_temperature": "supports_thermostat",
    "check_thermostat_running_state": "supports_thermostat",
    "change_occupancy_mode": "supports_occupancy_mode",
    "check_occupancy_mode": "supports_occupancy_mode",
    "change_window_open_detection_mode": "supports_window_open_detection_mode",
    "check_window_open_detection_mode": "supports_window_open_detection_mode",
    "check_window_open_detection": "supports_window_open_detection",
    "change_offset_temperature": "supports_offset_temperature",
    "check_offset_temperature": "supports_offset_temperature",
    "change_child_lock": "supports_child_lock",
    "check_child_lock": "supports_child_lock",
    # One word on Sedea valves, same LOCK / UNLOCK values (#343).
    "change_childlock": "supports_child_lock",
    "check_childlock": "supports_child_lock",
    "change_preheating_status": "supports_preheating",
    "check_preheating_status": "supports_preheating",
    "check_preheating": "supports_preheating",
    "check_occupancy": "supports_occupancy",
    "check_water_sensor_state": "supports_water_leak",
    "check_smoke_alarm_status": "supports_smoke_alarm",
    "check_smoke_detector_state": "supports_smoke_alarm",
    "check_camera_events": "is_camera",
    "check_camera_last_event": "is_camera",
    # Lexman video doorbell (#233): calls, openings and connection.
    "check_videophone_state": "is_videophone",
    "check_videophone_events": "is_videophone",
    "check_videophone_media_events": "is_videophone",
    "check_videophone_call": "is_videophone",
    "check_videophone_connector": "is_videophone",
    # Meari-generation camera settings (#216).
    "check_camera_state": "supports_camera_settings",
    **{capability: "supports_camera_settings" for capability in CAMERA_SETTING_CAPABILITIES},
    # Known and tracked in #216; no entity until its values are pinned down.
    "change_light_mode": "supports_camera_settings",
}

# Referentiel capabilities with no HA entity planned (timers, energy totals, …).
NOT_PLANNED_CAPABILITIES = frozenset(
    {
        # Pan/tilt on the pre-meari Lexman cameras has no HTTP route: the app
        # drives it through the Kalay P2P tunnel, out of reach here (#212, #165).
        "change_camera_orientation",
        # Meari cameras: the detection zone needs a drawing UI, and the rest is
        # destructive (wiping the SD card, deleting events, flashing firmware).
        # The doorbell's own settings and its gate/strike outputs need a wired
        # installation to validate: nobody has one yet (#233).
        "change_videophone_config",
        "change_portal_state",
        "check_portal_state",
        "change_detection_zone",
        "check_detection_zone",
        "delete_camera_events",
        "format_sd_card",
        "update_firmware_version",
        # Heating weekly schedule: a day-and-slot programming editor the app drives
        # through its own screen, with no Home Assistant concept to carry it (#404).
        "set_weekly_schedule",
        # One-shot end-stop learning (START / STOP / STOP_THEN_START), an
        # installer action with no Home Assistant concept behind it (#366).
        "change_shutter_calibration_mode",
        # api-enki-lighting-remote-control-prod serves three routes only: bind a
        # remote to a light, unbind it, change-remote-mode. There is no read, so a
        # button press never reaches the cloud and no entity can carry it (#363).
        "check_lighting_remote_state",
        # Remote and wall-switch presses: the app lists them only as scenario
        # triggers, with RELEASED as their single value, and no route reads one
        # back. Nothing to poll, so nothing to build an entity on (#372, #377).
        "check_button_double_press_state",
        "check_button_long_press_state",
        "check_button_simple_press_state",
        "check_first_button_from_left_state",
        "check_second_button_from_left_state",
        "check_third_button_from_left_state",
        "check_fourth_button_from_left_state",
        "cancel_electrical_power_switch_in",
        "next_electrical_power_switch_in",
        "switch_electrical_power_in",
        "total_supply_charge_consumption",
    }
)

# Hub / infrastructure, never actionable as HA entity support requests.
_GATEWAY_DEVICE_TYPES = frozenset({"gateways", "gateway"})
_GATEWAY_CAPABILITY_MARKERS = frozenset(
    {
        "gateway_inventory",
        "gateway_reboot",
        "gateway_logs",
        "change_gateway_certificate",
        "check_gateway_state",
    }
)

# Poll keys for optional sensors. API read failures alone should not nag the user.
_OPTIONAL_POLL_STATE_KEYS = frozenset(
    {
        "electrical_consumption",
        "electrical_consumption_unit",
    }
)

_CAPABILITY_TO_POLL_STATE_KEY: dict[str, str] = {
    read.capability: read.state_key for read in CAPABILITY_READS
}
_CAPABILITY_TO_POLL_STATE_KEY.update(
    {
        "check_electrical_power": "electrical_power",
        "check_electrical_consumption": "electrical_consumption",
    }
)

_ALTERNATE_POLL_STATE_KEYS: dict[str, tuple[str, ...]] = {
    "electrical_power": ("power",),
    "power": ("electrical_power",),
}


def profile_from_record(record: EnkiDiscoveryRecord) -> EnkiCapabilityProfile:
    return EnkiCapabilityProfile(
        device_type=record.device_type,
        capabilities=frozenset(record.capabilities or []),
        possible_values=record.possible_values or {},
        bff_device_type=record.bff_device_type or "",
    )


def capability_is_covered(capability: str, profile: EnkiCapabilityProfile) -> bool:
    """Return True when the integration implements this capability or it is admin-only."""
    if capability in _TELEMETRY_IGNORED_CAPABILITIES:
        return True
    probe_name = _CAPABILITY_PROBES.get(capability)
    if probe_name is None:
        return False
    return bool(getattr(profile, probe_name))


def _normalize_type(value: str | None) -> str:
    if not value:
        return ""
    return value.strip().lower().replace(" ", "_")


def discovery_record_telemetry_exclusion(record: EnkiDiscoveryRecord) -> str | None:
    """Why this profile never reaches telemetry, or None when it is eligible.

    Surfaced in diagnostics: without it an out-of-scope device looks identical to
    a supported one that simply had nothing to report.
    """
    if not device_in_enki_scope(
        manufacturer=record.manufacturer,
        device_type=record.device_type,
    ):
        return "out_of_enki_scope"

    if discovery_record_is_gateway(record):
        return "gateway"

    return None


def discovery_record_is_gateway(record: EnkiDiscoveryRecord) -> bool:
    """True for the hub itself, whatever its brand.

    Checked on its own because the out-of-scope test runs first: an unknown-brand
    hub would otherwise look like an unsupported product worth reporting.
    """
    device_type = _normalize_type(record.device_type)
    bff_type = _normalize_type(record.bff_device_type)
    if device_type in _GATEWAY_DEVICE_TYPES or bff_type in _GATEWAY_DEVICE_TYPES:
        return True

    caps = record.capabilities or []
    return bool(caps and any(cap in _GATEWAY_CAPABILITY_MARKERS for cap in caps))


def discovery_record_eligible_for_telemetry(record: EnkiDiscoveryRecord) -> bool:
    """Return False for out-of-scope or hub profiles that should not spam GitHub."""
    return discovery_record_telemetry_exclusion(record) is None


def _poll_state_has_key(poll_state: dict[str, Any], state_key: str) -> bool:
    if state_key in poll_state:
        return True
    for alternate in _ALTERNATE_POLL_STATE_KEYS.get(state_key, ()):
        if alternate in poll_state:
            return True
    return False


def api_read_errors_need_telemetry(
    record: EnkiDiscoveryRecord,
    api_read_errors: dict[str, str],
    poll_state: dict[str, Any] | None,
) -> bool:
    """Return True when API read failures likely mean broken primary entities."""
    if not api_read_errors:
        return False

    poll_state = poll_state or {}
    profile = profile_from_record(record)
    saw_unknown_error = False

    for error_key in api_read_errors:
        capability = error_key.split("/", 1)[-1]
        if capability in NOT_PLANNED_CAPABILITIES:
            continue
        if not capability_is_covered(capability, profile):
            continue

        state_key = _CAPABILITY_TO_POLL_STATE_KEY.get(capability)
        if state_key is None:
            saw_unknown_error = True
            continue
        if state_key in _OPTIONAL_POLL_STATE_KEYS:
            continue
        if not _poll_state_has_key(poll_state, state_key):
            return True

    return bool(saw_unknown_error and not poll_state)


def discovery_record_needs_telemetry(
    record: EnkiDiscoveryRecord,
    *,
    api_read_errors: dict[str, str] | None = None,
    poll_state: dict[str, Any] | None = None,
) -> bool:
    """Return True when the user should be nudged to open a GitHub issue."""
    if not discovery_record_eligible_for_telemetry(record):
        return False

    if not record.supported_by_integration:
        # An unsupported device whose every capability is one we will never wire
        # has nothing to ask for, so it must not nudge (#363).
        return any(
            capability not in NOT_PLANNED_CAPABILITIES for capability in record.capabilities or []
        )

    profile = profile_from_record(record)
    for capability in record.capabilities or []:
        if capability in NOT_PLANNED_CAPABILITIES:
            continue
        if not capability_is_covered(capability, profile):
            return True

    return bool(
        api_read_errors
        and api_read_errors_need_telemetry(
            record,
            api_read_errors,
            poll_state,
        )
    )
