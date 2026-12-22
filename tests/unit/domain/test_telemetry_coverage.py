"""Unit tests for telemetry coverage decisions."""

from __future__ import annotations

from enki.domain.profile import build_discovery_record
from enki.domain.telemetry_coverage import (
    api_read_errors_need_telemetry,
    capability_is_covered,
    discovery_record_needs_telemetry,
    profile_from_record,
)

# Capabilities from issue #14: Inspire AD_TCFL_1 ceiling fan (already fully supported).
_CEILING_FAN_CAPABILITIES = [
    "change_airflow_mode",
    "change_brightness",
    "change_color_temperature",
    "change_esdk_certificate",
    "change_fan_rotation_direction",
    "change_fan_speed",
    "change_light_state",
    "check_airflow_mode",
    "check_certificate_renewal_confirmation",
    "check_current_firmware_version",
    "check_electrical_power",
    "check_esdk_certificate_renewal",
    "check_fan_rotation_direction",
    "check_fan_speed",
    "check_light_state",
    "execute_generic_ota_command",
    "ota_inventory",
    "switch_electrical_power",
]


def _ceiling_fan_record(*, supported: bool = True):
    return build_discovery_record(
        device_type="ceiling_fans",
        bff_device_type="ceiling_fans",
        capabilities=_CEILING_FAN_CAPABILITIES,
        possible_values={
            "change_airflow_mode": {"values": ["BREEZE", "MANUAL"]},
            "change_color_temperature": {"values": ["T3500K", "T4000K"]},
            "change_fan_rotation_direction": {"values": ["CLOCKWISE", "COUNTERCLOCKWISE"]},
        },
        manufacturer="Inspire",
        model="AD_TCFL_1",
        firmware_version="2.21.0",
        supported_by_integration=supported,
    )


def test_ceiling_fan_profile_does_not_need_telemetry() -> None:
    record = _ceiling_fan_record()
    assert discovery_record_needs_telemetry(record) is False


def test_unsupported_device_still_needs_telemetry() -> None:
    record = build_discovery_record(
        device_type="equation_radiator",
        bff_device_type="radiators",
        capabilities=["check_temperature"],
        possible_values={},
        manufacturer="equation",
        model="neo",
        firmware_version=None,
        supported_by_integration=False,
    )
    assert discovery_record_needs_telemetry(record) is True


def test_supported_device_with_unknown_capability_needs_telemetry() -> None:
    record = build_discovery_record(
        device_type="ceiling_fans",
        bff_device_type="ceiling_fans",
        capabilities=["change_fan_speed", "check_fan_speed", "change_setpoint"],
        possible_values={},
        manufacturer="Inspire",
        model="future_fan",
        firmware_version="1.0.0",
        supported_by_integration=True,
    )
    assert discovery_record_needs_telemetry(record) is True


def test_admin_capabilities_are_ignored() -> None:
    profile = profile_from_record(_ceiling_fan_record())
    assert capability_is_covered("ota_inventory", profile) is True
    assert capability_is_covered("change_esdk_certificate", profile) is True


def test_sonoff_plug_not_eligible_for_telemetry() -> None:
    # Only the Sonoff temp/humidity sensor is claimed (#403); every other Sonoff
    # device stays out of scope and must not nudge.
    record = build_discovery_record(
        device_type="outlets",
        bff_device_type="outlets",
        capabilities=["switch_electrical_power"],
        possible_values={},
        manufacturer="Sonoff",
        model="S26R2ZB",
        firmware_version="1.0.0",
        supported_by_integration=False,
    )
    assert discovery_record_needs_telemetry(record) is False


def test_gateway_profile_not_eligible_for_telemetry() -> None:
    record = build_discovery_record(
        device_type="gateways",
        bff_device_type="gateways",
        capabilities=["gateway_reboot", "gateway_inventory", "check_gateway_state"],
        possible_values={},
        manufacturer="Enki",
        model="EnkiConnectGW001",
        firmware_version="2.0.0",
        supported_by_integration=False,
    )
    assert discovery_record_needs_telemetry(record) is False


def test_noirot_consumption_error_does_not_need_telemetry_when_primary_poll_ok() -> None:
    record = build_discovery_record(
        device_type="heaters_and_pilot_wires",
        bff_device_type="heaters_and_pilot_wires",
        capabilities=[
            "change_thermostat_target_temperature",
            "check_thermostat_target_temperature",
            "check_electrical_consumption",
        ],
        possible_values={},
        manufacturer="Noirot",
        model="radiator",
        firmware_version="2.15.0",
        supported_by_integration=True,
    )
    errors = {"consumption/check_electrical_consumption": "HTTP 403"}
    poll_state = {"thermostat_target_temperature": 21.0}
    assert api_read_errors_need_telemetry(record, errors, poll_state) is False
    assert (
        discovery_record_needs_telemetry(
            record,
            api_read_errors=errors,
            poll_state=poll_state,
        )
        is False
    )


def test_module_power_error_needs_telemetry_without_poll_state() -> None:
    record = build_discovery_record(
        device_type="modules",
        bff_device_type="modules",
        capabilities=["switch_electrical_power", "check_electrical_power"],
        possible_values={},
        manufacturer="Equation",
        model="relay",
        firmware_version="1.0.0",
        supported_by_integration=True,
    )
    errors = {"power/check_electrical_power": "HTTP 403"}
    assert api_read_errors_need_telemetry(record, errors, {}) is True


def _lexman_shutter_record():
    """Issue #55: Lexman roller shutter with extended motorization capabilities."""
    return build_discovery_record(
        device_type="access_and_motorizations",
        bff_device_type="access_and_motorizations",
        capabilities=[
            "change_roller_shutter_mode",
            "change_shutter_position",
            "check_roller_shutter_state",
            "check_shutter_position",
            "execute_preset",
            "stop_change_shutter_position",
        ],
        possible_values={
            "change_roller_shutter_mode": {"values": ["NORMAL", "INVERTED"]},
        },
        manufacturer="Lexman",
        model="unknown",
        firmware_version="2.0.0",
        supported_by_integration=True,
    )


def test_lexman_shutter_profile_does_not_need_telemetry() -> None:
    record = _lexman_shutter_record()
    assert discovery_record_needs_telemetry(record) is False


# Capabilities from issue #73: Edisio ED-PLUGSP10-1 smart plug (switch only).
_EDISIO_PLUG_CAPABILITIES = [
    "ack_sdk_device_inventory_update",
    "cancel_electrical_power_switch_in",
    "change_esdk_certificate",
    "check_certificate_renewal_confirmation",
    "check_current_firmware_version",
    "check_electrical_power",
    "check_esdk_certificate_renewal",
    "check_sdk_firmware_upgrade",
    "execute_generic_ota_command",
    "next_electrical_power_switch_in",
    "node_connected",
    "node_disconnected",
    "ota_inventory",
    "ota_inventory_updated",
    "send_sdk_device_inventory",
    "switch_electrical_power",
    "switch_electrical_power_in",
    "update_sdk_firmware",
]


def test_edisio_plug_profile_does_not_need_telemetry() -> None:
    record = build_discovery_record(
        device_type="outlets",
        bff_device_type="outlets",
        capabilities=_EDISIO_PLUG_CAPABILITIES,
        possible_values={
            "check_electrical_power": {"values": ["ON", "OFF"]},
            "switch_electrical_power": {"values": ["ON", "OFF"]},
        },
        manufacturer="Edisio",
        model="ED-PLUGSP10-1",
        firmware_version="2.0.0",
        supported_by_integration=True,
    )
    assert discovery_record_needs_telemetry(record) is False


def test_lexman_shutter_capabilities_are_covered() -> None:
    profile = profile_from_record(_lexman_shutter_record())
    assert capability_is_covered("stop_change_shutter_position", profile) is True
    assert capability_is_covered("check_roller_shutter_state", profile) is True
    assert capability_is_covered("change_roller_shutter_mode", profile) is True
    assert capability_is_covered("execute_preset", profile) is True


def test_check_bulb_state_covered_for_cct_bulb() -> None:
    # Eglo EG-FWCCT8-1 (issue #122): the bulb works as a light, so check_bulb_state
    # is covered by the light entity and must not be flagged as a capability gap.
    record = build_discovery_record(
        device_type="lights",
        bff_device_type="lights",
        capabilities=[
            "switch_electrical_power",
            "change_light_state",
            "check_light_state",
            "change_brightness",
            "change_color_temperature",
            "check_bulb_state",
        ],
        possible_values={},
        manufacturer="Eglo",
        model="EG-FWCCT8-1",
        firmware_version="2.0.0",
        supported_by_integration=True,
    )
    profile = profile_from_record(record)
    assert capability_is_covered("check_bulb_state", profile) is True


def test_check_multisensor_state_covered() -> None:
    # Lexman 4-in-1 multisensor (issue #126): the composite check_multisensor_state
    # has no dedicated entity, its channels are exposed individually, so it must
    # not be flagged as a capability gap.
    record = build_discovery_record(
        device_type="sensors",
        bff_device_type="sensors",
        capabilities=[
            "check_battery_health",
            "check_current_humidity",
            "check_current_temperature",
            "check_illuminance_level",
            "check_motion_detection",
            "check_multisensor_state",
        ],
        possible_values={},
        manufacturer="Lexman",
        model="ref 651eb5245b3a",
        firmware_version="2.0.0",
        supported_by_integration=True,
    )
    profile = profile_from_record(record)
    assert capability_is_covered("check_multisensor_state", profile) is True


def test_netsecur_smoke_detector_has_no_capability_gap() -> None:
    # Netsecur smoke detector (#371): the smoke alarm and the temperature /
    # humidity / battery reads are covered; its server-derived analyses and
    # maintenance reads have no route and are ignored, so once the brand is in
    # scope no install should auto-file a capability gap.
    capabilities = [
        "check_battery_health",
        "check_condition_humidity_analysis",
        "check_condition_maintenance_analysis",
        "check_condition_temperature_analysis",
        "check_current_humidity",
        "check_current_temperature",
        "check_indoor_air_temperature_humidity_analysis",
        "check_maintenance_status",
        "check_remaining_product_life_time",
        "check_sensor_fault_mode_status",
        "check_smoke_alarm_status",
        "check_smoke_detector_state",
    ]
    record = build_discovery_record(
        device_type="sensors",
        bff_device_type="sensors",
        capabilities=capabilities,
        possible_values={"check_smoke_alarm_status": {"values": ["ACTIVE", "INACTIVE"]}},
        manufacturer="Netsecur",
        model="ref 5b69b107b024",
        firmware_version="2.0.0",
        supported_by_integration=True,
    )
    profile = profile_from_record(record)
    for capability in capabilities:
        assert capability_is_covered(capability, profile) is True, capability


def test_indoor_camera_orientation_is_not_a_capability_gap() -> None:
    # Shape reported by #212 (Lexman IPC167KF). Pan/tilt has no HTTP route
    # nudging every owner of this camera to open the same issue helps nobody.
    record = build_discovery_record(
        device_type="cameras",
        bff_device_type="cameras",
        capabilities=[
            "change_camera_orientation",
            "check_camera_events",
            "check_camera_last_event",
            "remove_camera_events",
        ],
        possible_values={
            "check_camera_last_event": {
                "values": ["CAMERA_MOVEMENT", "SD_REMOVED", "SD_WORKING", "SOUND_DETECTED"]
            }
        },
        manufacturer="Lexman",
        model="IPC167KF",
        firmware_version="2.0.0",
        supported_by_integration=True,
    )
    assert discovery_record_needs_telemetry(record) is False


def test_weekly_schedule_is_not_a_capability_gap() -> None:
    # Sauter heaters_and_pilot_wires (#404). The weekly schedule is a programming
    # editor the app drives through its own screen, with no Home Assistant concept,
    # so it must not nudge every heater owner to open the same issue.
    record = build_discovery_record(
        device_type="heaters_and_pilot_wires",
        bff_device_type="heaters_and_pilot_wires",
        capabilities=[
            "change_thermostat_target_temperature",
            "check_thermostat_target_temperature",
            "check_current_temperature",
            "set_weekly_schedule",
        ],
        possible_values={},
        manufacturer="Sauter",
        model="ref 6a1559c1fe0f",
        firmware_version="2.26.0",
        supported_by_integration=True,
    )
    assert discovery_record_needs_telemetry(record) is False


def test_the_water_heater_mode_is_not_reported_as_a_gap() -> None:
    """It has been covered since #285, and the card invited reports anyway (#344)."""
    from enki.domain.capabilities import EnkiCapabilityProfile
    from enki.domain.telemetry_coverage import capability_is_covered

    heater = EnkiCapabilityProfile(
        device_type="water_heaters",
        capabilities=("check_water_heater_mode", "change_water_heater_mode"),
        possible_values={"change_water_heater_mode": {"values": ["AUTO", "BOOST", "PROG"]}},
    )

    assert capability_is_covered("check_water_heater_mode", heater)
    assert capability_is_covered("change_water_heater_mode", heater)


def test_the_error_read_is_covered_but_state_is_still_a_gap() -> None:
    """The fault code is read now (#352); state still answers on no route (#344)."""
    from enki.domain.capabilities import EnkiCapabilityProfile
    from enki.domain.telemetry_coverage import capability_is_covered

    heater = EnkiCapabilityProfile(
        device_type="water_heaters",
        capabilities=("check_water_heater_error", "check_water_heater_state"),
        possible_values={},
    )

    assert capability_is_covered("check_water_heater_error", heater)
    assert not capability_is_covered("check_water_heater_state", heater)


def test_shutter_calibration_mode_is_not_a_gap() -> None:
    record = build_discovery_record(
        device_type="access_and_motorizations",
        bff_device_type="access_and_motorizations",
        capabilities=[
            "change_roller_shutter_mode",
            "change_shutter_calibration_mode",
            "change_shutter_position",
            "check_roller_shutter_mode",
            "check_roller_shutter_state",
            "check_shutter_position",
            "stop_change_shutter_position",
        ],
        possible_values={"change_roller_shutter_mode": {"values": ["NORMAL", "INVERTED"]}},
        manufacturer="Dio",
        model="in_wall_roller_shutter",
        firmware_version="2.7.1",
        supported_by_integration=True,
    )
    assert discovery_record_needs_telemetry(record) is False


def test_lighting_remote_control_does_not_need_telemetry() -> None:
    record = build_discovery_record(
        device_type="remote_controls_and_switches",
        bff_device_type="remote_controls_and_switches",
        capabilities=["check_lighting_remote_state"],
        possible_values={},
        manufacturer="Essentielb",
        model="smart_button",
        firmware_version="2.0.0",
        supported_by_integration=False,
    )
    assert discovery_record_needs_telemetry(record) is False


def test_trio2sys_thermometer_sensor_is_covered() -> None:
    record = build_discovery_record(
        device_type="sensors",
        bff_device_type="sensors",
        capabilities=[
            "check_current_humidity",
            "check_current_temperature",
            "check_thermometer_state",
        ],
        possible_values={},
        manufacturer="Trio2sys",
        model="temperature_humidity",
        firmware_version="1.0.0",
        supported_by_integration=True,
    )
    profile = profile_from_record(record)
    assert profile.is_supported is True
    # Asserted on the capability, not on the nudge: an out-of-scope brand makes
    # discovery_record_needs_telemetry False for the wrong reason.
    assert capability_is_covered("check_thermometer_state", profile) is True
    assert discovery_record_needs_telemetry(record) is False


def test_trio2sys_outdoor_thermometer_is_covered() -> None:
    """#373: check_thermometer_temperature_state is the third name for that read."""
    record = build_discovery_record(
        device_type="sensors",
        bff_device_type="sensors",
        capabilities=[
            "check_current_temperature",
            "check_thermometer_temperature_state",
        ],
        possible_values={},
        manufacturer="Trio2Sys",
        model="thermometer_temperature_exterior",
        firmware_version="2.0.0",
        supported_by_integration=True,
    )
    profile = profile_from_record(record)
    assert capability_is_covered("check_thermometer_temperature_state", profile) is True
    assert discovery_record_needs_telemetry(record) is False


def test_metering_outlet_initial_consumption_is_covered() -> None:
    """#374: the app's consumption block reads it as the consumption we surface."""
    record = build_discovery_record(
        device_type="outlets",
        bff_device_type="outlets",
        capabilities=[
            "cancel_electrical_power_switch_in",
            "check_electrical_consumption",
            "check_electrical_power",
            "check_initial_electrical_consumption",
            "next_electrical_power_switch_in",
            "switch_electrical_power",
            "switch_electrical_power_in",
            "total_supply_charge_consumption",
        ],
        possible_values={
            "check_electrical_power": {"values": ["ON", "OFF"]},
            "switch_electrical_power": {"values": ["ON", "OFF"]},
        },
        manufacturer="Nodon",
        model="outlet_with_metering",
        firmware_version="2.0.0",
        supported_by_integration=True,
    )
    profile = profile_from_record(record)
    assert capability_is_covered("check_initial_electrical_consumption", profile) is True
    assert discovery_record_needs_telemetry(record) is False


def test_four_button_remote_reports_only_its_battery() -> None:
    """#377: the presses are scenario triggers, the battery is a sensor."""
    record = build_discovery_record(
        device_type="remote_controls_and_switches",
        bff_device_type="remote_controls_and_switches",
        capabilities=[
            "check_battery_level",
            "check_first_button_from_left_state",
            "check_fourth_button_from_left_state",
            "check_lighting_remote_state",
            "check_second_button_from_left_state",
            "check_third_button_from_left_state",
        ],
        possible_values={},
        manufacturer="Lexman",
        model="lighting_remote_control",
        firmware_version="2.0.0",
        supported_by_integration=True,
    )
    profile = profile_from_record(record)
    assert profile.is_supported is True
    assert capability_is_covered("check_battery_level", profile) is True
    assert discovery_record_needs_telemetry(record) is False


def test_scenario_button_presses_do_not_need_telemetry() -> None:
    """#372: three press states, RELEASED as their only value, no read route."""
    record = build_discovery_record(
        device_type="remote_controls_and_switches",
        bff_device_type="remote_controls_and_switches",
        capabilities=[
            "check_button_double_press_state",
            "check_button_long_press_state",
            "check_button_simple_press_state",
        ],
        possible_values={},
        manufacturer="Enki",
        model="smart_button",
        firmware_version="2.0.0",
        supported_by_integration=False,
    )
    assert discovery_record_needs_telemetry(record) is False


def test_heater_reference_temperature_mode_is_still_reported() -> None:
    """#375: an open gap, not silenced by the aliases around it."""
    record = build_discovery_record(
        device_type="heaters_and_pilot_wires",
        bff_device_type="heaters_and_pilot_wires",
        capabilities=[
            "change_reference_temperature_mode",
            "change_thermostat_target_temperature",
            "check_current_temperature",
            "check_electrical_consumption",
            "check_heater_state",
            "check_initial_electrical_consumption",
            "check_reference_temperature_mode",
            "total_supply_charge_consumption",
        ],
        possible_values={
            "change_reference_temperature_mode": {"values": ["INTERNAL", "EXTERNAL"]},
        },
        manufacturer="Equation",
        model="heater_alidea_vertical",
        firmware_version="2.0.0",
        supported_by_integration=True,
    )
    assert discovery_record_needs_telemetry(record) is True
