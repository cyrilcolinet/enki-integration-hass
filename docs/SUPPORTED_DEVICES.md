# Supported devices and features

Detail by device type and Home Assistant entities created. The integration detects devices via API **capabilities** (like the mobile app), not model names alone.

| | |
|---|---|
| **Latest GitHub release** | [releases](https://github.com/cyrilcolinet/enki-integration-hass/releases/latest) |
| **Version** | see [`manifest.json`](../custom_components/enki/manifest.json) |

Summary: [ROADMAP.md](ROADMAP.md)

## Scope

This integration covers **only the Enki / Leroy Merlin ecosystem**: Lexman, Equation, Inspire, Noirot, Edisio, Eglo, Sedea, Evology, Nodon, ACOVA, Envertech, Meari, DIO, EssentielB, Trio2sys, Nous, Netsecur, Avidsen, etc. (exact list: [`lib/enki_scope.py`](../custom_components/enki/lib/enki_scope.py)).

**In scope:** anything **visible and working in the Enki app**: Wi‑Fi devices (no hub required) and Zigbee devices paired on the Enki hub.

**Setup order:** pair and configure devices in the **Enki app first**, then add this integration in Home Assistant. HA does not replace Enki pairing or device configuration.

**Skipped at discovery:** **third-party Zigbee** on the hub (Tuya, Aqara, IKEA, and Sonoff except its temp/humidity sensor, …) or any node **without a known Enki manufacturer**: integrate them via **Zigbee2MQTT** or **ZHA**, not this repo. The one exception is the **Sonoff SNZB-02D / SNZB-02LD** temperature + humidity sensor ([#403](https://github.com/cyrilcolinet/enki-integration-hass/issues/403)).

## Inspire ceiling fans (Siroco+, Aruba+, Cadix, Radix, …)

**HA entities:** `fan` + `light` (LED kit)

| Function | Detail |
|----------|--------|
| On / off | Speed 0 or motor power cut |
| Speed | Up to 6 levels (HA percentage mapping; max from referentiel) |
| Rotation direction | Summer / winter if `change_fan_rotation_direction` (API `CLOCKWISE` / `COUNTERCLOCKWISE`) |
| Modes | HA presets from referentiel: `manual`, `breeze`, and per model `ventilation`, `boost`, `auto`, `sleep` (UI label “Night”) |

Fan and light kit are **independent**: turning one on does not turn the other on. The **Cadix** exposes its main light and ambient ring as **two separate lights** with optimistic fan/light coupling (since **v1.11**).

## Enki lights (Eglo, Lexman, …)

**HA entity:** `light`

| Function | Detail |
|----------|--------|
| On / off | ON / OFF |
| Brightness | If `change_brightness` or `change_light_state` |
| Tunable white | Color temperature (`colorTemperature`, e.g. `T3500K`) when advertised |
| RGB color | HS mode if `change_hue` + `change_saturation` (since manifest **1.4.0**) |

## Outlets, relays, and switches (Edisio, Equation, Evology …)

**HA entity:** `switch` (API `switch-electrical-power`, not the lighting API), one per channel on multi-channel modules.

| Model / type | Status |
|---------------|--------|
| Edisio outlets | ✅ ON/OFF, energy this month (kWh), instant consumption (W) when the plug answers for it |
| Equation ON/OFF relay | ✅ ON/OFF stable v1.6.8+, energy this month (kWh), instant consumption (W) when the device answers for it |
| Evology 2-channel in-wall module | ✅ one `switch` per channel (`check_channel1_electrical_power`, `check_channel2_electrical_power`) |
| DIO outlets (433 MHz RF) | ✅ ON/OFF, ⚠️ **assumed state**: the RF is one-way, so nothing reports back and Home Assistant shows on/off buttons instead of a toggle |

Multi-circuit nodes may create **one entity per circuit** (BFF endpoint). Timers (`switch_electrical_power_in`, …): not exposed yet.

## Water heater relay (Lexman / Nodon 83424574)

**HA entity:** `switch`, the on/off relay SKU re-typed as `boiler` in the referentiel.

Same power API as outlets (`ENKI_POWER_API_KEY`). Field-confirmed ([#87](https://github.com/cyrilcolinet/enki-integration-hass/issues/87)).

## Equation air conditioner (AD-WMACKC-U1 and kin)

**HA entities:** `climate` (mode, setpoint, fan speed), `switch` (power), `sensor` (temperature)

Mode, target temperature and fan speed, from the unit's own service `api-enki-equation-airco-prod`. Heat, cool,
dry, fan only and auto are all available, with four fan speeds.

**A write carries the whole state.** The Enki app rebuilds the entire object every time rather than sending the
one setting that changed, so the integration does the same: it takes what the last poll read, applies the change
and sends it all back. Setting only a temperature would otherwise clear the mode and the fan speed.

**Only the vertical louvre is exposed**, as auto plus four positions. The service answers for both
orientations whatever the hardware has, both sit at `AUTO` at rest, and nothing in the app tells them apart, so
there is no way to know which one a given unit really has. On the only unit measured, moving the oscillation
from the Enki app changed the vertical value and never the horizontal one. The horizontal value is still read
and kept across writes, so the control can come back the day someone has that louvre.

The comfort flags the unit also carries (night, quiet, health, self-clean, frost protection) are preserved
across writes but have no entity yet
([#286](https://github.com/cyrilcolinet/enki-integration-hass/issues/286)).

## Equation connected water heater (AD-HEWH3-1 and kin)

**HA entities:** `climate` (setpoint), `select` (**mode**), `sensor` (instant power, energy this month, **fault**)

The mode, whatever the heater declares, `AUTO`, `MANUAL`, `BOOST`, `BOOST_PLUS`, `PROG`, `CLEAN` on an AD-HEWH3-1, is read from the heater's own service `api-enki-equation-water-heater-prod` and written through `api-enki-heating-controller-prod`, where app 2.27.0 sends it ([#285](https://github.com/cyrilcolinet/enki-integration-hass/issues/285)). A heater that declares the read but not the write keeps a read-only `sensor`.

**A mode brings its own setpoint.** Entering one rewrites the target temperature: `CLEAN` took it to 80 °C on an AD-HEWH3-1, above the 75 °C the `climate` entity lets you set, and a temperature set while it runs is overridden. `MANUAL` returns with the setpoint it last held rather than the one you set before, so an automation that changes the mode should set the temperature again afterwards. The heater takes a few minutes to report a new mode; the `select` shows your choice in the meantime.

Setting a temperature creates a derogation server-side, which answers `201` ([#269](https://github.com/cyrilcolinet/enki-integration-hass/issues/269)). It does not change the mode (seen on an AD-HEWH3-1 in `MANUAL`, [#285](https://github.com/cyrilcolinet/enki-integration-hass/issues/285)).

A diagnostic `sensor` reports the heater's fault code from the same service, `NO_ERROR`, `NO_WATER`, or a left/right tank sensor malfunction on an AD-HEWH3-1 ([#352](https://github.com/cyrilcolinet/enki-integration-hass/issues/352)).

## Enki scenarios (v1.6.0+)

**HA entities:** `button` (one button per cloud scenario)

| Function | Detail |
|----------|--------|
| List | `GET /api-enki-scenario-prod/v1/scenarios?homeId=…` |
| Run | `POST …/scenarios/{id}/activate` |

Scenarios refresh on each coordinator poll. They appear under the virtual device **Enki scenarios**.

## Solar panels (Envertech-Lexman)

**HA entity:** `sensor` (production W)

| Function | Detail |
|----------|--------|
| Instant production | Value from BFF dashboard (`description.value`) |

## Enki sensors (Lexman, Sedea, Evology …)

Gateway keys in `gateway_keys_data.py`.

### Motion / contact / vibration / presence

**HA entities:** `binary_sensor`

| API capability | Entity |
|----------------|--------|
| `check_motion_detection` / `check_motion_detector_state` | Motion |
| `check_presence_detection` | Presence (Evology multisensor, …) |
| `check_contact_sensor_state` | Contact (open / closed) |
| `check_vibration_detection` | Vibration |
| `check_dry_contact_for_electric_strike_state` | Electric-strike dry contact (**v1.13**) |
| `check_smoke_alarm_status` | Smoke (Netsecur detector): `ACTIVE` = smoke detected |

### Temperature / humidity / battery / brightness

**HA entities:** `sensor`

| API capability | Entity |
|----------------|--------|
| `check_current_temperature` | Temperature (°C): except thermostats (temperature on `climate`) |
| `check_current_humidity` | Humidity (%) |
| `check_battery_health` / `check_battery_level` | Battery (%, Enki mapping) |
| `check_illuminance_level` / `check_brightness_level` | Brightness / illuminance (Evology multisensor, Lexman 4-in-1, …) |

**Sedea** thermometers (display): temperature, humidity, battery.

**Sonoff SNZB-02D / SNZB-02LD** temperature + humidity sensor paired on the Enki
hub: temperature and battery confirmed from the cloud reads; humidity is wired
but awaits field confirmation ([#403](https://github.com/cyrilcolinet/enki-integration-hass/issues/403)).
This is the only Sonoff device imported, every other Sonoff product stays
third-party Zigbee (see Scope above).

**Netsecur** smoke detector: temperature, humidity, battery, plus a `smoke`
binary sensor from the Enki smoke-detector service. The server-derived air-quality
and maintenance analyses it also advertises have no gateway route and stay out.

**Remotes and wall switches**: a battery sensor when the remote declares
`check_battery_level` or `check_battery_health`, nothing otherwise. The button
presses are Enki scenario triggers, no route reads one back, so they cannot become
entities or Home Assistant triggers. Drive something the integration already sees
from an Enki scenario and automate on that change.

### Lexman siren

**HA entity:** `switch` (ON/OFF via `switch_siren_status`)

Covers the indoor multisound siren and the outdoor siren. The outdoor siren is served by
the referentiel without a manufacturer, so it is claimed by its `alarms_and_sirens` type
([#411](https://github.com/cyrilcolinet/enki-integration-hass/issues/411)).

### Contact / presence sensor settings

**HA entities:** `switch` (detection enable, occupancy mode), `number` (vibration sensitivity 1–5)

### Water leak (Lexman), beta

**HA entities:** `binary_sensor` (leak), `sensor` (battery)

**Profile:** referentiel `651eada55b3a798ef6b6bc5c` (Lexman) · Field validation: [#36](https://github.com/cyrilcolinet/enki-integration-hass/issues/36)

| Capability | Service | Current status |
|------------|---------|---------------|
| `check_battery_health` | `battery-health` | ✅ stable |
| `check_water_sensor_state` | `water-leak-detector` | 🔬 beta: reads OK remotely; on-site wet test pending |

## Cameras (Lexman / Meari)

**HA entities:** `camera` (last-event snapshot), `sensor` (last event type, last motion, last sound on models that report `SOUND_DETECTED`), `binary_sensor` (SD-card removed)

Events come from `api-enki-lexman-camera-prod` (`GET /events?nodeId=…`), snapshots from the last event's image URL. **No live video on the Lexman IPC1xxKF cameras**: the app streams them over a proprietary P2P tunnel (ThroughTek Kalay), a native SDK with no Python path. The solar camera uses another backend whose live view is WebRTC, and it works ([#216](https://github.com/cyrilcolinet/enki-integration-hass/issues/216)).

Config controls (night vision, motion detection, indicator light, …) exist only on the Meari service, for the Meari generation (e.g. the solar camera). The Lexman IPC1xxKF cameras are not in that backend: settings, pan/tilt and live video all go through the Kalay P2P tunnel, with no HTTP route, measured in [#165](https://github.com/cyrilcolinet/enki-integration-hass/issues/165), details in [API.md](API.md#lexman-cameras-api-enki-lexman-camera-meari-prod). Field work: [#135](https://github.com/cyrilcolinet/enki-integration-hass/issues/135).

### Lexman solar camera (meari)

**HA entities**, created from what the camera's referentiel declares:

| Setting | Entity | Values |
|---------|--------|--------|
| Night vision | `select` | adaptive / color / black and white |
| Motion detection | `select` | any motion / human shape only / off |
| Recording duration | `select` | 10 s … 3 min, auto |
| Motion / human-shape sensitivity | `number` | bounds from the referentiel; no entity without them |
| Status light, image flip | `switch` | |
| Battery, Wi-Fi, charging, SD card | `sensor` (diagnostic) | |
| Live view | `camera` | WebRTC, with the last event's snapshot as the still image |

Settings are read from `check-camera-status` at most every 5 minutes: the camera runs on a battery, and re-read right after a change.

**Live view:** Home Assistant's frontend is the WebRTC peer; the integration only relays signaling to the camera, no video goes through it. The camera is woken first (it sleeps between events). The browser's offer is trimmed to the codecs the camera speaks, and the stream is requested once the camera reports the connection up, see [API.md](API.md#live-video--meari-webrtc-signaling). The camera's own TURN credentials are not handed to the browser, they only exist after authentication, while the browser is configured before it makes its offer, so the browser relies on Home Assistant's ICE servers and on the camera's relay candidates.

**The live view lasts about two minutes**, then the camera goes back to sleep and the picture stops. The Enki app behaves the same way and offers to reload the video; reopening the camera in Home Assistant starts a new session.

Reads, writes and the live view are confirmed on a real camera ([#216](https://github.com/cyrilcolinet/enki-integration-hass/issues/216)).

**Blueprint:** motion → notify with the last snapshot, `blueprints/automation/enki/camera_motion_notification.yaml`.

## Video doorbell (Lexman visiophone), beta

**HA entities:** `event` (doorbell), `camera` (live view + last call snapshot), `binary_sensor` (connection, diagnostic)
**Media:** past calls and captures, under **Media › Enki › \<your doorbell\>**

The doorbell has its own service, `api-enki-videophone-prod`, and its own event list:

| Event | Carries a snapshot |
|-------|--------------------|
| `ACCEPTED_CALL`, `REJECTED_CALL`, `MISSED_CALL` | yes |
| `CAPTURED_MEDIA` | yes |
| `GATE_OPENED`, `STRIKE_OPENED` | no |

The doorbell's own settings decide whether a capture is a picture or a short clip. A clip comes with a thumbnail, which is what the `camera` shows; the clip's own URL stays available as an event attribute.

The `event` entity fires when a newer entry appears, with the snapshot URL as an attribute, good for a notification with the caller's picture, or any automation. **It is not instant:** there is no push channel, so a ring shows up within a polling cycle, and the Enki app itself rings after the indoor handset.

**Browsing past calls.** The doorbell also shows up in **Media**, listing every call and capture it still holds, newest first, each one opens its picture or plays its clip. The list is fetched when you open it, not kept in an entity attribute, so the recorder stays out of it. How far back it goes is the API's decision, not ours, the one unit we have seen held about two weeks, and an entry that has dropped out stops opening. Openings are left out of Media, they carry no media at all, and would only be entries that cannot be opened ([#267](https://github.com/cyrilcolinet/enki-integration-hass/issues/267)).

**Live view.** The `camera` entity streams through Home Assistant's native WebRTC: open it and the browser talks to the doorbell directly, no media passes through the integration. A ring is not needed, the doorbell answers an offer with nobody at the door. Negotiation is a mailbox on the Enki side rather than a signaling socket, so opening the stream takes a few seconds, and the doorbell is given ten of them to answer before the view gives up. One viewer at a time per doorbell: the mailbox has a single slot, and two streams opening at once would overwrite each other's offer.

The peer is the browser you are watching from, not Home Assistant, so what matters is whether *that* device can reach the doorbell: on the same network it connects directly. From outside, it falls back to the relay the doorbell offers, and the integration does not yet hand the doorbell's own TURN credentials to the browser, so a phone on mobile data may fail to connect. Say so on [#259](https://github.com/cyrilcolinet/enki-integration-hass/issues/259) if that is your case.

Gate and door opening (`change-portal-state`) and the doorbell's settings are left out until someone has one wired: the reporter's unit drives nothing yet, and it reports `connectors: none` ([#233](https://github.com/cyrilcolinet/enki-integration-hass/issues/233)).

Reads are confirmed on a real doorbell, snapshots included; the pictures open without signing in. The live view follows the app's own sequence, read out of the Android app, and is waiting on a first report from real hardware.

**Blueprint:** someone rings → notify with the caller's picture, `blueprints/automation/enki/videophone_call_notification.yaml`.

## Heating, stable (v1.6.8+)

Validated on real hardware (Noirot radiator, Equation pilot wire, Equation relay) since v1.6.8.

| Model | HA entities | Referentiel deviceId |
|--------|------------|----------------------|
| Equation pilot wire | `select` (COMFORT, ECO, FROST_PROTECTION, OFF, …) | `63a054c81a423d4a245a877e` |
| Noirot radiator | `climate`, `binary_sensor` (window, presence), `switch` (detection modes) | `67a4b12bae1eca4709a45680` |
| Bestherm Lucca 2 (`BE_ELHE_1`) | `climate`, `binary_sensor` (window), `switch` (window mode, child lock), `number` (offset), `sensor` (instant power, energy this month) | `69afe427ff026cdfae6352cd` |

The Bestherm Lucca 2 referentiel declares no capabilities and a null `mainChangeCapability`, so its capabilities are seeded by model from the reads a reporter probed on the hardware ([#393](https://github.com/cyrilcolinet/enki-integration-hass/issues/393)). The setpoint read and the window-mode / offset / child-lock writes were verified; the setpoint **write** was not, so adjusting the target temperature is expected to work but unconfirmed.

### Thermostat config knobs (v1.18)

Extra referentiel controls, exposed when the thermostat advertises them. Routes and enum values decoded from the app; **real-hardware validation welcome**.

| Function | HA entity | API |
|----------|-----------|-----|
| Temperature offset (calibration) | `number` (°C) | `change/check-offset-temperature`, float |
| Child lock | `switch` | `change/check-child-lock`, `LOCK` / `UNLOCK`. Sedea valves declare it as one word (`childlock`) and the write follows that spelling; whether their gateway serves the one-word path is unconfirmed ([#343](https://github.com/cyrilcolinet/enki-integration-hass/issues/343)) |
| Preheating | `switch` | `change/check-preheating-status`, `ENABLED` / `DISABLED` |

**API routing:** `api-enki-thermostat-prod` for setpoint / pilot wire / window detection / config knobs; `api-enki-presence-detector-prod` for occupancy. Keys in `gateway_keys_data.py`: update: [DEVELOPMENT.md](DEVELOPMENT.md) · API detail: [API.md](API.md#heating-and-water-sensors-manifest--150).

## Roller shutters (Evology, Nodon, Lexman RTS, …)

**HA entity:** `cover` “Shutter”

| Function | Detail |
|----------|--------|
| Open / close | HA cover commands |
| Position | 0–100 % via `change-shutter-position` when advertised |
| Stop | Mid-travel stop via `stop-change-shutter-position` (Lexman, …) |
| RTS (no position) | Open / close / stop only: position-less motors are handled without a percentage |
| Wiring direction | `select` entity: `NORMAL` / `INVERTED` |
| Presets | `button` per referentiel preset when `execute_preset` lists values |

**Current state:** `ENKI_ACCESS_MOTORIZATION_API_KEY` included. Micro-service: `api-enki-rolling-prod` (not `access-and-motorizations`). **“Shutter”** entity if the shutter is active in the Enki app.

Validating the gateway key with mitmproxy: [DEVELOPMENT.md](DEVELOPMENT.md#capturing-a-gateway-key-with-mitmproxy-fallback).

### For testers (covers)

1. Update the Enki integration via HACS, then restart Home Assistant.
2. Check the **“Shutter”** entity under Enki.
3. Test open / close / position vs the Enki mobile app.
4. Report results (model, HA version, integration version, `enki` log excerpt if it fails).

## Dry-contact gate / garage receiver (Lexman, Nodon)

**HA entities:** `button` “Trigger” / “Déclencher” + `binary_sensor` (electric-strike contact state, **v1.13**)

| Product | Notes |
|---------|--------|
| [Lexman 83424576](https://www.leroymerlin.fr/produits/module-connecte-portail-porte-de-garage-lexman-83424576.html) | Rebaged Nodon SIN-4-1-20; referentiel type `access_and_motorizations` |
| Capability | `power_on_with_timer` only (no position/opening: **not** a `cover`) |
| Enki app mode | **Mpulse**: contact closes for a few seconds then reopens (timed impulse) |

**API:** `POST api-enki-power-prod/v1/power/{nodeId}/power-on-with-timer`: no body. Same gateway key as outlets (`ENKI_POWER_API_KEY`). Detail: [API.md](API.md#dry-contact-gate--garage-receiver-lexman-83424576-nodon-sin-4-1-20).

**Stable since v1.6.17**: field-confirmed ([#56](https://github.com/cyrilcolinet/enki-integration-hass/issues/56)).

## Cross-cutting features

- **OAuth auth**: email and password, or **Google / Apple** through Keycloak's identity brokering, both confirmed on real accounts ([#325](https://github.com/cyrilcolinet/enki-integration-hass/issues/325)). A provider account has no Enki password, so its refresh token is the credential and a sign-in that stops working opens Home Assistant's **reauthentication** flow
- **Opt-in telemetry**: a repair card for unsupported profiles, and one aggregated card for unrecognized brands, each with a pre-filled GitHub link (nothing sent without a click), [TELEMETRY.md](TELEMETRY.md)
- **Operational alerts**: gateway key rejected, cloud unreachable, Enki maintenance, as **repair issues** ([API.md](API.md#operational-notifications))
- **Diagnostics**: anonymized JSON export from Enki UI, with an anonymized request report attached on API failures

## Device info (firmware, connectivity)

Since **1.6.11**, metadata from the Enki app device screen is exposed when the referentiel advertises the capability:

| Info | Source API | HA surface |
|------|------------|------------|
| Firmware version | `ota/version/{nodeId}` when `check_current_firmware_version` | Device `sw_version`, diagnostics poll state |
| Update available | `ota/check/{nodeId}` when `ota_inventory` | `binary_sensor` (update) |
| ESDK fan online | `esdk/states/{nodeId}` for ceiling fans | `binary_sensor` (connectivity) |

Reads are best-effort (404 skipped) and driven by referentiel capabilities, not hard-coded per model.

## In progress / not supported

| Status | Topic |
|--------|--------|
| ✅ Stable | Heating (Noirot, pilot wire, Equation relay) since v1.6.8 |
| ✅ Stable | Dry-contact gate / garage receiver (Lexman 83424576) since v1.6.17 |
| ✅ Stable | Water-heater relay, Evology 2-channel module, Evology multisensor |
| ✅ Stable | Cameras (event snapshot; live video on the solar camera only) and covers |
| 🔬 Beta | Enki alarm: arm away / home / night and disarm, only the modes configured in the app; not yet validated on a real installation ([#218](https://github.com/cyrilcolinet/enki-integration-hass/issues/218)) |
| 🔬 Beta | Lexman water leak, scenarios and the video doorbell: feedback welcome |
| 🔬 Beta | Thermostat config knobs (offset, child-lock, preheating): decoded, real-hardware validation welcome |
| 🔬 Beta | ACOVA radiators: discovered and driven through the shared heating API (towel rail reported in [#190](https://github.com/cyrilcolinet/enki-integration-hass/issues/190)) |
| ✅ Stable | Lexman solar camera: settings, diagnostics and live view: confirmed on hardware ([#216](https://github.com/cyrilcolinet/enki-integration-hass/issues/216)) |
| Not planned | Camera live video and pan/tilt on Lexman IPC1xxKF cameras (Kalay P2P only, no HTTP route) |
| Out of scope | Enki pairing and device setup, Leroy Merlin account management → [Enki support](https://support.enki-home.com/) (configure devices in the app before HA) |

API documentation: [API.md](API.md)
