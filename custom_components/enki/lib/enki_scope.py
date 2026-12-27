"""Which devices belong in the Enki cloud integration vs Zigbee2MQTT / ZHA."""

from __future__ import annotations

# Enki / Leroy Merlin ecosystem brands (official catalogue).
# Many use Zigbee radio, that is not an exclusion criterion.
_ENKI_ECOSYSTEM_MANUFACTURERS = frozenset(
    {
        "adeo",
        "acova",
        # Avidsen pilot-wire heaters and modules on the standard thermostat /
        # power services, same as an Equation radiator or a DIO module (#386).
        "avidsen",
        # DIO is an Enki hub partner (433 MHz RF outlets), not third-party Zigbee.
        "dio",
        "edisio",
        "eglo",
        "enki",
        "envertech",
        "equation",
        # Boulanger's own brand, served by the Enki referentiel itself
        # (tr_device_essentielb_… keys) on the same Adeo platform (#237).
        "essentielb",
        "essentiel b",
        "evology",
        "inspire",
        "lexman",
        # Netsecur smoke detectors read on the Enki smoke-detector service, plus
        # the standard temperature / humidity / battery sensor reads (#371).
        "netsecur",
        "nodon",
        "noirot",
        # Nous outlets and modules ride the standard switch_electrical_power +
        # energy-metering service, same as a Lexman plug (#371).
        "nous",
        "sedea",
        # Thermometers declaring the check_current_temperature /
        # check_current_humidity reads already wired here (#364).
        "trio2sys",
    }
)

# Referentiel types reserved for the Enki catalogue (manufacturer sometimes missing from API).
# `boiler` is the Enki "chauffe-eau piloté" module: the app re-types a plain Enki relay to
# this profile when it is wired to a water heater, and the referentiel then serves it with an
# empty manufacturer. It is native Enki (dedicated api-enki-boiler-system-prod service), not
# third-party Zigbee, see EnkiCapabilityProfile.is_boiler_switch.
# `heaters_and_pilot_wires` is the same case: Enki-catalogue radiators (e.g. the
# Bestherm Lucca 2) whose referentiel carries no manufacturer. Third-party Zigbee
# always reports one, so a null manufacturer here is a native unit, not a stray
# TRV (#393).
_ENKI_NATIVE_DEVICE_TYPES = frozenset(
    {
        "access_and_motorizations",
        # Enki-catalogue sirens (e.g. the Lexman outdoor siren) whose referentiel
        # carries no manufacturer. The Lexman indoor siren reports one and is already
        # claimed; third-party Zigbee always reports a manufacturer, so a null one here
        # is a native unit (#411).
        "alarms_and_sirens",
        "boiler",
        "ceiling_fans",
        "heaters_and_pilot_wires",
        "inverters",
    }
)


def _normalize(value: str) -> str:
    return value.strip().lower().replace("_", " ")


def _normalize_device_type(value: str) -> str:
    return value.strip().lower().replace(" ", "_")


def manufacturer_in_enki_ecosystem(manufacturer: str) -> bool:
    """True when the referentiel/BFF manufacturer is an Enki ecosystem brand."""
    normalized = _normalize(manufacturer)
    if not normalized:
        return False
    if normalized in _ENKI_ECOSYSTEM_MANUFACTURERS:
        return True
    return any(brand in normalized for brand in _ENKI_ECOSYSTEM_MANUFACTURERS)


def device_in_enki_scope(
    *,
    manufacturer: str | None,
    device_type: str | None,
) -> bool:
    """Return True only for Enki ecosystem devices (not third-party Zigbee on the box)."""
    if device_type and _normalize_device_type(device_type) in _ENKI_NATIVE_DEVICE_TYPES:
        return True
    if not manufacturer:
        return False
    if "sonoff" in _normalize(manufacturer):
        # Sonoff is third-party Zigbee → Zigbee2MQTT / ZHA, with one exception:
        # the SNZB-02D/02LD temperature + humidity sensor reports temperature,
        # humidity and battery through the standard Enki sensor reads, same as a
        # Trio2sys thermometer (#364). Only that `sensors` profile is claimed;
        # every other Sonoff device (plugs, ZBMINI relays, TRVZB valves, buttons)
        # stays out of scope (#403).
        return bool(device_type and _normalize_device_type(device_type) == "sensors")
    return manufacturer_in_enki_ecosystem(manufacturer)
