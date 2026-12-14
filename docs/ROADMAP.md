# Roadmap (detailed view)

Short version: [README](../README.md) · detailed view below.

| | |
|---|---|
| **Latest GitHub release** | [releases](https://github.com/cyrilcolinet/enki-integration-hass/releases/latest) |
| **Version** | see [`manifest.json`](../custom_components/enki/manifest.json) |

## Status by device

| Status | Device | Features |
|--------|----------|-------------------|
| ✅ Supported | Inspire fans (Siroco+, Cadix, Radix, …) | `fan`, LED kit `light`, speed, direction, modes (per referentiel); Cadix exposes main + ambient ring as separate lights with optimistic fan/light coupling (**v1.11**) |
| ✅ Supported | Enki lights (Eglo, Lexman, EssentielB, …) | ON/OFF, brightness, tunable white, RGB (HS) if `change_hue` + `change_saturation` |
| ✅ Supported | Outlets / switches (Edisio, Equation, …) | `switch` ON/OFF via `switch-electrical-power`, instant consumption (W) and energy this month (kWh) |
| ✅ Supported | DIO outlets (433 MHz RF) | `switch` with assumed state: one-way RF, nothing reports back ([#203](https://github.com/cyrilcolinet/enki-integration-hass/issues/203)) |
| ✅ Supported | Evology 2-channel in-wall module | one `switch` per channel (`check_channel1/2_electrical_power`) |
| ✅ Supported | Water-heater on/off relay (Lexman/Nodon 83424574) | `switch` re-typed as boiler ([#87](https://github.com/cyrilcolinet/enki-integration-hass/issues/87)) |
| ✅ Supported | Equation water heater (AD-HEWH3-1) | `climate` setpoint, mode `select` via heating-controller policies ([#285](https://github.com/cyrilcolinet/enki-integration-hass/issues/285)), power and energy `sensor` |
| ✅ Supported | Envertech-Lexman solar panels | production (W) via BFF dashboard |
| ✅ Supported | Motion / contact / vibration sensors (Lexman, …) | `binary_sensor` (+ activation `switch`, vibration sensitivity `number`) |
| ✅ Supported | Equation air conditioners | `climate` with mode, setpoint and fan speed ([#286](https://github.com/cyrilcolinet/enki-integration-hass/issues/286)) |
| ✅ Supported | Evology multisensor | motion/presence `binary_sensor`, brightness `sensor` (`check_brightness_level`) |
| ✅ Supported | Enki thermometers (Sedea, …) | temperature, humidity, battery `sensor` |
| ✅ Supported | Lexman sirens | `switch` ON/OFF |
| ✅ Supported | Equation pilot wire | `select` (comfort / eco / frost / off); stable since **v1.6.8** (`thermostat-prod`) |
| ✅ Supported | Noirot radiator | `climate` + window / presence `binary_sensor`; stable since **v1.6.8** (`thermostat-prod` + `presence-detector-prod`) |
| ✅ Supported | Thermostat config knobs | temperature offset `number`, child-lock + preheating `switch` (**v1.18**, decoded from the app: real-hardware validation welcome) |
| ✅ Supported | Lexman / Nodon dry-contact gate receiver | `button` “Trigger” via `power_on_with_timer` (`api-enki-power-prod`); Mpulse mode; stable since **v1.6.17** ([#56](https://github.com/cyrilcolinet/enki-integration-hass/issues/56)); electric-strike contact `binary_sensor` (**v1.13**) |
| ✅ Supported | Cameras (Lexman/Meari) | last-event snapshot `camera`, last motion / event / sound `sensor`, SD-card `binary_sensor` ([#135](https://github.com/cyrilcolinet/enki-integration-hass/issues/135)) |
| ✅ Supported | Roller shutters (Evology, Nodon, Lexman RTS, …) | `cover` “Shutter”; position when advertised, otherwise open/close/stop (RTS); `select` wiring direction; `ENKI_ACCESS_MOTORIZATION_API_KEY` |
| 🔬 Beta | Lexman water leak detector | leak `binary_sensor` + battery `sensor`; reads OK remotely: on-site wet test pending ([#36](https://github.com/cyrilcolinet/enki-integration-hass/issues/36)) |
| 🔬 Beta | Enki scenarios (“Open living room”, …) | `button` (v1.6.0+) |
| 🔬 Beta | ACOVA radiators | discovered and driven through the shared heating API (towel rail reported in [#190](https://github.com/cyrilcolinet/enki-integration-hass/issues/190)) |
| ✅ Supported | Lexman solar camera (meari) | settings as `select` / `switch` / `number` (night vision, motion detection, sensitivities, status light, flip, recording duration) + battery, Wi-Fi, charging and SD-card sensors; live view over Home Assistant's native WebRTC, confirmed on hardware and capped at about two minutes by the camera ([#216](https://github.com/cyrilcolinet/enki-integration-hass/issues/216)) |
| 🔬 Beta | Lexman video doorbell | `event` for calls and openings, `camera` with the last call's snapshot and a live view over Home Assistant's native WebRTC, connection `binary_sensor`, past calls browsable in Media; gate/strike opening still to come ([#233](https://github.com/cyrilcolinet/enki-integration-hass/issues/233)) |
| ⏳ Not planned | Live video, settings and pan/tilt on Lexman IPC1xxKF cameras | proprietary P2P tunnel, no HTTP route ([#165](https://github.com/cyrilcolinet/enki-integration-hass/issues/165)) |
| 🔬 Beta | Enki alarm | `alarm_control_panel`: arm away / home / night and disarm, only the modes configured in the app; not yet validated on a real installation ([#218](https://github.com/cyrilcolinet/enki-integration-hass/issues/218)) |
| ✅ Published | Default HACS store | listed in the default store: install from HACS directly (see [HACS.md](HACS.md)) |

## Tooling

- **Capability coverage report**: `scripts/capability_coverage.py` cross-references the APK route catalogue against what the integration handles, so a new capability the app gains surfaces as an auto-discovered gap ([#167](https://github.com/cyrilcolinet/enki-integration-hass/issues/167)). See [DEVELOPMENT.md](DEVELOPMENT.md).

**In scope:** devices visible in the Enki app (Wi‑Fi or via the Enki hub). **Setup:** configure them in the Enki app before adding this integration in Home Assistant.

**Out of scope:** third-party Zigbee on the hub (Tuya, Aqara, IKEA, Sonoff, …) → [Zigbee2MQTT](https://www.zigbee2mqtt.io/) or ZHA. Only **Enki / Leroy Merlin** brands in [`lib/enki_scope.py`](../custom_components/enki/lib/enki_scope.py) are imported, plus the **Sonoff SNZB-02D / SNZB-02LD** temperature + humidity sensor as a narrow exception ([#403](https://github.com/cyrilcolinet/enki-integration-hass/issues/403)).
