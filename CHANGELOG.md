# Changelog

## [2.0.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.42.0...v2.0.0) (2027-01-01)


### Features

* **api:** log the dashboard shape on discovery ([f4fb5fe](https://github.com/cyrilcolinet/enki-integration-hass/commit/f4fb5fec48b427b40493ecd7ed9d42f1ded87cef))
* **api:** push node state over the Enki MQTT broker ([59a2d95](https://github.com/cyrilcolinet/enki-integration-hass/commit/59a2d952d5cc27e372611ea05fd39c40f7cb7078)), refs [#418](https://github.com/cyrilcolinet/enki-integration-hass/issues/418)
* **config:** add a cloud-push on/off option ([cc1e501](https://github.com/cyrilcolinet/enki-integration-hass/commit/cc1e50119268145a50b5f4147659730517ac93d2)), refs [#418](https://github.com/cyrilcolinet/enki-integration-hass/issues/418)


### Bug Fixes

* **domain:** coerce string fan_speed from the MQTT push ([7497d69](https://github.com/cyrilcolinet/enki-integration-hass/commit/7497d69988933c30d4762df54bc6c81db850cc2c))


### Miscellaneous

* **release:** set 2.0.0b1 and force 2.0.0 graduation ([4b4f744](https://github.com/cyrilcolinet/enki-integration-hass/commit/4b4f74424216ebcf5d0aa6884cc0a0e7d94090ed))

## [1.42.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.41.0...v1.42.0) (2026-12-28)


### Features

* **api:** log the discovered home count ([e6ac8c2](https://github.com/cyrilcolinet/enki-integration-hass/commit/e6ac8c278e508c0c9545774a44272adb9fe3ab4c))

## [1.41.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.40.0...v1.41.0) (2026-12-27)


### Features

* **scope:** claim the Lexman outdoor siren ([c6f9576](https://github.com/cyrilcolinet/enki-integration-hass/commit/c6f9576312adffde866d4697642da9549af5130e))

## [1.40.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.39.0...v1.40.0) (2026-12-14)


### Features

* **scope:** claim Sonoff SNZB-02D/02LD temp sensor ([be54861](https://github.com/cyrilcolinet/enki-integration-hass/commit/be548612e8b9f8d38fc2e9041a8c1b6fcad9c7fe)), refs [#403](https://github.com/cyrilcolinet/enki-integration-hass/issues/403)
* **telemetry:** stop flagging set_weekly_schedule as a capability gap ([265f510](https://github.com/cyrilcolinet/enki-integration-hass/commit/265f510cfd18113a7efa6d987b622eb6dff09e52)), refs [#404](https://github.com/cyrilcolinet/enki-integration-hass/issues/404)

## [1.39.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.38.0...v1.39.0) (2026-12-09)


### Features

* **scope:** surface the Bestherm Lucca 2 thermostat ([42c3db3](https://github.com/cyrilcolinet/enki-integration-hass/commit/42c3db31dfe487eaa06ef2777a8d9ec938c995bd)), closes [#393](https://github.com/cyrilcolinet/enki-integration-hass/issues/393)


### Bug Fixes

* **climate:** use native temperature properties ([9c7ca4e](https://github.com/cyrilcolinet/enki-integration-hass/commit/9c7ca4e175d2875e8fe8c2641c2f717ef05a7100))

## [1.38.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.37.1...v1.38.0) (2026-11-18)


### Features

* **binary-sensor:** surface the Netsecur smoke detector ([e1bd478](https://github.com/cyrilcolinet/enki-integration-hass/commit/e1bd478c2781b316ac5dc690c9bb7a4f9fed2344))
* **scope:** support Avidsen pilot-wire heaters and modules ([1809ef7](https://github.com/cyrilcolinet/enki-integration-hass/commit/1809ef7fd8df7b4cd76b85abf6c7caf6d77533df))
* **scope:** support Nous outlets and modules ([44623a1](https://github.com/cyrilcolinet/enki-integration-hass/commit/44623a1a2af4beec05d71ddb71f86410741a3eec))
* **switch:** accept the one-word child lock spelling ([a7eeac7](https://github.com/cyrilcolinet/enki-integration-hass/commit/a7eeac7a47b07d39fa88d085d5d30c29893de9ee)), closes [#343](https://github.com/cyrilcolinet/enki-integration-hass/issues/343)

## [1.37.1](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.37.0...v1.37.1) (2026-11-12)


### Bug Fixes

* **light:** never send a null colour mode ([f4be50d](https://github.com/cyrilcolinet/enki-integration-hass/commit/f4be50d24b877f38a228ca13a4304fef62dca7ec))

## [1.37.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.36.0...v1.37.0) (2026-11-12)


### Features

* **sensor:** expose the battery a remote reports ([3d8277a](https://github.com/cyrilcolinet/enki-integration-hass/commit/3d8277abbf441511660ae3950bcd9fff2cca4202)), closes [#377](https://github.com/cyrilcolinet/enki-integration-hass/issues/377)


### Bug Fixes

* **telemetry:** stop reporting aliases and scenario-only presses ([df30dc6](https://github.com/cyrilcolinet/enki-integration-hass/commit/df30dc6413fa14779b36932179228c2207f35778))

## [1.36.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.35.0...v1.36.0) (2026-11-03)


### Features

* **scope:** claim Trio2sys thermometers ([ae67c49](https://github.com/cyrilcolinet/enki-integration-hass/commit/ae67c497f38378682ae444239ff4e52de2fe20fa)), closes [#364](https://github.com/cyrilcolinet/enki-integration-hass/issues/364)


### Bug Fixes

* **telemetry:** stop nudging on gaps nobody can close ([570a1d7](https://github.com/cyrilcolinet/enki-integration-hass/commit/570a1d77f9b88185d54ea13f7cb5de385e7ee655))

## [1.35.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.34.3...v1.35.0) (2026-10-27)


### Features

* **sensor:** read the Equation water heater fault code ([c422496](https://github.com/cyrilcolinet/enki-integration-hass/commit/c422496580e5f28c748fe18967700c1cc4a12f96)), closes [#352](https://github.com/cyrilcolinet/enki-integration-hass/issues/352)


### Bug Fixes

* **switch:** gate Evology channel module as supported ([5643d0b](https://github.com/cyrilcolinet/enki-integration-hass/commit/5643d0b239c583c6707dee1d8ef23f8dfa012308)), closes [#355](https://github.com/cyrilcolinet/enki-integration-hass/issues/355)

## [1.34.3](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.34.2...v1.34.3) (2026-10-20)


### Bug Fixes

* **telemetry:** stop inviting reports on a covered capability ([0dfb13f](https://github.com/cyrilcolinet/enki-integration-hass/commit/0dfb13f92849885c09c7589523483c9ac5f034a4)), closes [#344](https://github.com/cyrilcolinet/enki-integration-hass/issues/344)

## [1.34.2](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.34.1...v1.34.2) (2026-10-19)


### Bug Fixes

* **climate:** read the setpoint radiators only advertise writing ([6941c9a](https://github.com/cyrilcolinet/enki-integration-hass/commit/6941c9a2db9148f3c1dc86c9b5df04e19526d9fd)), closes [#335](https://github.com/cyrilcolinet/enki-integration-hass/issues/335)
* **light:** give a bulb whose state read is refused two ways to work ([484ed53](https://github.com/cyrilcolinet/enki-integration-hass/commit/484ed533a1bf2039db5ac0713050c1c2ac418659)), closes [#337](https://github.com/cyrilcolinet/enki-integration-hass/issues/337)

## [1.34.1](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.34.0...v1.34.1) (2026-10-19)


### Bug Fixes

* **auth:** say where the sign-in code actually is ([1f8bd0e](https://github.com/cyrilcolinet/enki-integration-hass/commit/1f8bd0efcb2e676c2e0348285354a77e85bca271)), closes [#329](https://github.com/cyrilcolinet/enki-integration-hass/issues/329)
* **ota:** stop doubling the service segment in the path ([3193801](https://github.com/cyrilcolinet/enki-integration-hass/commit/319380155b7fd4a813ad9807800137d6ed5d6dfd)), closes [#329](https://github.com/cyrilcolinet/enki-integration-hass/issues/329)

## [1.34.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.33.1...v1.34.0) (2026-10-19)


### Features

* **auth:** sign in with Google or Apple ([3468687](https://github.com/cyrilcolinet/enki-integration-hass/commit/3468687c800673e8a5757ae96f54d3603ac3843f)), closes [#325](https://github.com/cyrilcolinet/enki-integration-hass/issues/325)

## [1.33.1](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.33.0...v1.33.1) (2026-10-13)


### Bug Fixes

* **esdk:** drop the path segment the gateway refuses ([3b09b50](https://github.com/cyrilcolinet/enki-integration-hass/commit/3b09b50d3f0bbe8ba82d719dbe07c1edefdda7c6)), closes [#178](https://github.com/cyrilcolinet/enki-integration-hass/issues/178)

## [1.33.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.32.1...v1.33.0) (2026-10-12)


### Features

* **videophone:** add live view over native WebRTC ([d7fe7d3](https://github.com/cyrilcolinet/enki-integration-hass/commit/d7fe7d3a6a3f626a43a52ff9ec341123c61fa18f)), closes [#259](https://github.com/cyrilcolinet/enki-integration-hass/issues/259)

## [1.32.1](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.32.0...v1.32.1) (2026-10-12)


### Bug Fixes

* **airco:** expose only the louvre that moves ([8e8bcc8](https://github.com/cyrilcolinet/enki-integration-hass/commit/8e8bcc8388cb2aab6d6d778e47f2d517c90a015d))
* **diagnostics:** show what a consumption device reports ([d6cb21c](https://github.com/cyrilcolinet/enki-integration-hass/commit/d6cb21c1f4b5157b8f9354e749d4b4720edfced4))
* **sensor:** drop the power sensor a plug never answers for ([267d6f6](https://github.com/cyrilcolinet/enki-integration-hass/commit/267d6f62c796826c4790ed5a4043f7bb1085e6a5))

## [1.32.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.31.3...v1.32.0) (2026-10-07)


### Features

* **airco:** name the oscillation and fan steps ([c5e24b3](https://github.com/cyrilcolinet/enki-integration-hass/commit/c5e24b356ed9ceb2778f647dab906295c19281d4))


### Bug Fixes

* **airco:** offer only the louvres the unit reports ([2932f5e](https://github.com/cyrilcolinet/enki-integration-hass/commit/2932f5e61448614ff83ddaa9a53a6f8551414c34))

## [1.31.3](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.31.2...v1.31.3) (2026-10-06)


### Bug Fixes

* **energy:** read chart buckets sent as {"x", "value"} objects ([8f1312a](https://github.com/cyrilcolinet/enki-integration-hass/commit/8f1312a4553564903c8349bd51134a8adec55c37))
* **state:** tell Home Assistant before the command returns ([2c1e7f5](https://github.com/cyrilcolinet/enki-integration-hass/commit/2c1e7f512930107331f953a1dda3e2662fc10f71))

## [1.31.2](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.31.1...v1.31.2) (2026-10-06)


### Bug Fixes

* **state:** write optimistic state before sending the command ([883dff1](https://github.com/cyrilcolinet/enki-integration-hass/commit/883dff1f39afeb9e96ea4912ac817951fd5e366b))

## [1.31.1](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.31.0...v1.31.1) (2026-10-06)


### Bug Fixes

* **airco:** keep the louvres where the user left them ([fb0940c](https://github.com/cyrilcolinet/enki-integration-hass/commit/fb0940cc16002bfd9bc4462cf87259acfcb55722))

## [1.31.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.30.0...v1.31.0) (2026-10-06)


### Features

* **airco:** control the Equation air conditioner ([e52780e](https://github.com/cyrilcolinet/enki-integration-hass/commit/e52780e32a4c5f15ffc6197a5934f6a7ffc08fa9))
* **water-heater:** set the Equation mode from Home Assistant ([c4a6767](https://github.com/cyrilcolinet/enki-integration-hass/commit/c4a6767421fc3b9739c23b308edc239b724a0767))


### Bug Fixes

* **water-heater:** take the mode values from the heater, not the app's labels ([fe742c7](https://github.com/cyrilcolinet/enki-integration-hass/commit/fe742c73bca6a0ad7fec3ac1b8129cd17d06e416))

## [1.30.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.29.0...v1.30.0) (2026-10-04)


### Features

* **airco:** read what an Equation air conditioner reports ([afe8f77](https://github.com/cyrilcolinet/enki-integration-hass/commit/afe8f77213c8c79cf50b9ed47e50594683c9206e))
* **scripts:** watch the doorbell's WebRTC negotiation ([358cae2](https://github.com/cyrilcolinet/enki-integration-hass/commit/358cae20133be533426726138618365d1fcf9364))
* **water-heater:** expose the Equation operating mode ([3002ee0](https://github.com/cyrilcolinet/enki-integration-hass/commit/3002ee0574648d0fc1c7f866a5ceb6bbe791a5ce))


### Bug Fixes

* **scripts:** read route verbs from the APK, not a guess ([7d071c9](https://github.com/cyrilcolinet/enki-integration-hass/commit/7d071c973fdcf5b73c658cf1a83a8e0cc5b7b849))

## [1.29.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.28.0...v1.29.0) (2026-10-03)


### Features

* **energy:** expose energy used this month ([158c15c](https://github.com/cyrilcolinet/enki-integration-hass/commit/158c15caca5f2d03e5a7977497fea56225ae37b9))


### Bug Fixes

* **sensor:** surface when power was last reported ([69fc748](https://github.com/cyrilcolinet/enki-integration-hass/commit/69fc748ed8d9fbaa6226a2541c70e336699f062b))
* **videophone:** make Media browsing reach the API ([0003142](https://github.com/cyrilcolinet/enki-integration-hass/commit/0003142d5be3f11766e1c7493c61d5fcba2accad))

## [1.28.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.27.1...v1.28.0) (2026-10-02)


### Features

* **videophone:** browse past calls in Media ([455811e](https://github.com/cyrilcolinet/enki-integration-hass/commit/455811e475d107ae723f0058b9f0989a264f9c64))


### Bug Fixes

* **api:** accept 201 Created on command writes ([8ef0387](https://github.com/cyrilcolinet/enki-integration-hass/commit/8ef0387a9bd8b8854dd252886f4f2d6b4b1d06a8))
* **api:** correct consumption, OTA and esdk keys ([4f5fda9](https://github.com/cyrilcolinet/enki-integration-hass/commit/4f5fda92780863bfb90f6115ff8d902a09fa4adb))
* **scripts:** tie gateway keys to their call site ([807431b](https://github.com/cyrilcolinet/enki-integration-hass/commit/807431b95d860853d883704783ada640c31bad48))

## [1.27.1](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.27.0...v1.27.1) (2026-09-29)


### Bug Fixes

* **api:** send the app's key for luminosity ([a4aa54c](https://github.com/cyrilcolinet/enki-integration-hass/commit/a4aa54cb2bbf75e0254677833c7b35b489d4110c))
* **videophone:** show a thumbnail when the capture is a clip ([7d9a110](https://github.com/cyrilcolinet/enki-integration-hass/commit/7d9a110f672ecfbb03f8ecd89904ee34acc9fb74))

## [1.27.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.26.0...v1.27.0) (2026-09-29)


### Features

* **blueprint:** notify with the caller's picture ([bf39b4d](https://github.com/cyrilcolinet/enki-integration-hass/commit/bf39b4de7d0afcea17ea6eff73066a4049cb86b8))

## [1.26.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.25.0...v1.26.0) (2026-09-28)


### Features

* **videophone:** expose calls, snapshot and connection ([8574d37](https://github.com/cyrilcolinet/enki-integration-hass/commit/8574d37ca5d8949d22c77ac79eedc52b0b440621))

## [1.25.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.24.0...v1.25.0) (2026-09-24)


### Features

* **camera:** expose the solar camera's settings ([3e40e2f](https://github.com/cyrilcolinet/enki-integration-hass/commit/3e40e2f109da366682e2cc70ef16cc737f8db7a6)), closes [#216](https://github.com/cyrilcolinet/enki-integration-hass/issues/216)
* **camera:** stream the solar camera through native WebRTC ([f95badc](https://github.com/cyrilcolinet/enki-integration-hass/commit/f95badc7487c9d3a9a08045e7b6fa6db77b33b6c)), closes [#216](https://github.com/cyrilcolinet/enki-integration-hass/issues/216)
* **scope:** add EssentielB to the Enki brands ([10f31d8](https://github.com/cyrilcolinet/enki-integration-hass/commit/10f31d83b08fc2fbc56cff8110f5dbf0e83a1a56))


### Bug Fixes

* **api:** remember route-level gateway refusals ([05866e7](https://github.com/cyrilcolinet/enki-integration-hass/commit/05866e781a6861fe2c06be8afc3de54d479ec18b))
* **camera:** log live view signaling in debug ([7c9d642](https://github.com/cyrilcolinet/enki-integration-hass/commit/7c9d6421ca7c9ae53d6b693490699b5298a8d386))
* **camera:** log when live signaling ends ([ab98344](https://github.com/cyrilcolinet/enki-integration-hass/commit/ab983447e43fe96f3afb597ae1d88bae734be9f2))
* **camera:** offer only H264 packetization mode 1 ([4903131](https://github.com/cyrilcolinet/enki-integration-hass/commit/49031310f3e2122e3035304dfc8714b4b3b49b25))
* **camera:** reject dropped data channel in answer ([14a2427](https://github.com/cyrilcolinet/enki-integration-hass/commit/14a24273eac5ead8c0caef6e5674cf6cbbf4d90e))
* **camera:** renew the live session when it dies ([ef597da](https://github.com/cyrilcolinet/enki-integration-hass/commit/ef597da0d47d7daaa4829bb97032fabfb724a81f))
* **camera:** renew when the reason is in desc ([79c9cd3](https://github.com/cyrilcolinet/enki-integration-hass/commit/79c9cd34ba561c431f046d26b3b2940040101b0d))
* **camera:** request stream on Connect Success ([1fb9f6c](https://github.com/cyrilcolinet/enki-integration-hass/commit/1fb9f6ca6b57c0fd2e42118005a9655e49a9b03c))
* **camera:** slim browser offer to camera codecs ([6d96c68](https://github.com/cyrilcolinet/enki-integration-hass/commit/6d96c685be20923881005c288a37fe18515aa556))
* **camera:** stop clobbering camera property cache ([3439e9f](https://github.com/cyrilcolinet/enki-integration-hass/commit/3439e9fe30699c0e6884cf8b136c7ae92b832f89))
* **camera:** wake the camera before renewing ([3988abe](https://github.com/cyrilcolinet/enki-integration-hass/commit/3988abe416b0cef0c2648d7b1f20741b96429daf))

## [1.24.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.23.0...v1.24.0) (2026-09-21)


### Features

* **alarm:** add the Enki home alarm as an alarm panel ([f4cdcb0](https://github.com/cyrilcolinet/enki-integration-hass/commit/f4cdcb05082517d764502830e935bb72bd412f5c))

## [1.23.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.22.0...v1.23.0) (2026-09-17)


### Features

* **camera:** expose the last sound detection ([c5c0834](https://github.com/cyrilcolinet/enki-integration-hass/commit/c5c0834c3e53e0648c33edb423ac5354056acdf0)), closes [#212](https://github.com/cyrilcolinet/enki-integration-hass/issues/212)

## [1.22.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.21.0...v1.22.0) (2026-09-08)


### Features

* **telemetry:** report brands skipped at discovery ([4808e3a](https://github.com/cyrilcolinet/enki-integration-hass/commit/4808e3a1e046b1c820caf9517e65a1560afbe9af)), closes [#203](https://github.com/cyrilcolinet/enki-integration-hass/issues/203)


### Bug Fixes

* **switch:** hold the last command on write-only outlets ([f3e450b](https://github.com/cyrilcolinet/enki-integration-hass/commit/f3e450b9204bdd2ceeb9a4938bb31dded9e6f235)), closes [#203](https://github.com/cyrilcolinet/enki-integration-hass/issues/203)
* **switch:** let the cloud reclaim a held command ([cd712e6](https://github.com/cyrilcolinet/enki-integration-hass/commit/cd712e6a3a793d97b0fe32021b4413483c5c6c49)), closes [#203](https://github.com/cyrilcolinet/enki-integration-hass/issues/203)

## [1.21.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.20.0...v1.21.0) (2026-09-07)


### Features

* **switch:** support DIO outlets as assumed-state switches ([0b56191](https://github.com/cyrilcolinet/enki-integration-hass/commit/0b5619163f8972b41b1cb820a1ec76af2eb6bc45)), closes [#203](https://github.com/cyrilcolinet/enki-integration-hass/issues/203)

## [1.20.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.19.4...v1.20.0) (2026-09-07)


### Features

* **camera:** probe meari WebRTC live-stream path ([94e5244](https://github.com/cyrilcolinet/enki-integration-hass/commit/94e524413f66dd0b0ecd16e4f6d77bd376d46d0d)), closes [#165](https://github.com/cyrilcolinet/enki-integration-hass/issues/165)

## [1.19.4](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.19.3...v1.19.4) (2026-09-07)


### Bug Fixes

* **binary-sensor:** map OPEN for contact sensors ([0a9a4df](https://github.com/cyrilcolinet/enki-integration-hass/commit/0a9a4dfd2b1f005713dac0f45156dee60c894743)), closes [#198](https://github.com/cyrilcolinet/enki-integration-hass/issues/198)
* **fan:** keep manual light changes over the Cadix restore ([d8343a6](https://github.com/cyrilcolinet/enki-integration-hass/commit/d8343a66354550624b81c308e716abce70a2ee0a)), closes [#196](https://github.com/cyrilcolinet/enki-integration-hass/issues/196)

## [1.19.3](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.19.2...v1.19.3) (2026-09-04)


### Bug Fixes

* **api:** stop polling a service the gateway refuses ([d8ae62a](https://github.com/cyrilcolinet/enki-integration-hass/commit/d8ae62abf08e1989a205eaa57868e2543f12a8bc)), closes [#190](https://github.com/cyrilcolinet/enki-integration-hass/issues/190)

## [1.19.2](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.19.1...v1.19.2) (2026-08-31)


### Bug Fixes

* **telemetry:** mark hue/saturation as covered for RGB lights ([c82d1b7](https://github.com/cyrilcolinet/enki-integration-hass/commit/c82d1b73bc7a2c212c1b6ebb09e73e1be5b340ff)), closes [#187](https://github.com/cyrilcolinet/enki-integration-hass/issues/187)

## [1.19.1](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.19.0...v1.19.1) (2026-08-21)


### Bug Fixes

* **manifest:** drop aiohttp requirement ([9bbd360](https://github.com/cyrilcolinet/enki-integration-hass/commit/9bbd360f3bd7449dc030f1c8e90d72d0aad6e992))

## [1.19.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.18.0...v1.19.0) (2026-08-21)


### Features

* **api:** debug-log accepted outbound commands ([6eeceea](https://github.com/cyrilcolinet/enki-integration-hass/commit/6eeceea8a7b9eb702723efa19d0c1caaebd66154))
* **automation:** expose device triggers for binary sensors ([3781a0a](https://github.com/cyrilcolinet/enki-integration-hass/commit/3781a0a66d44cddc8cfaf71f2c2c60ab03e13b4c))

## [1.18.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.17.0...v1.18.0) (2026-08-21)


### Features

* **auth:** reauth flow + translated repair issues ([43edaf6](https://github.com/cyrilcolinet/enki-integration-hass/commit/43edaf64eed557d7f08bf9c13206185131215e46))
* **blueprints:** add frost, humidity, consumption, tamper, pilot-wire ([808a8fa](https://github.com/cyrilcolinet/enki-integration-hass/commit/808a8fad6aaae6dc3b6f7c3638c526e9d86686c6))
* **blueprints:** add leak, low-battery, window-heating automations ([38751de](https://github.com/cyrilcolinet/enki-integration-hass/commit/38751dee1075c546877054d71c573f15b4d5582e))
* **blueprints:** add motion light, auto fan, covers, contact, siren ([45280f8](https://github.com/cyrilcolinet/enki-integration-hass/commit/45280f85ec16395f5eaaa377772948c5a11e8a41))
* **blueprints:** add vibration, update, offline, solar, away, sunset ([a70ab1a](https://github.com/cyrilcolinet/enki-integration-hass/commit/a70ab1aa25f8c7ba4943573905bec367767d197c))
* **entities:** categorize config and diagnostic entities ([41c33f1](https://github.com/cyrilcolinet/enki-integration-hass/commit/41c33f1e8045206527882a898a5cf19b85e2f5a6))
* **thermostat:** add offset, child-lock, preheating controls ([0b14777](https://github.com/cyrilcolinet/enki-integration-hass/commit/0b1477756b6711b3d7627686733a6d512f95d7de)), closes [#167](https://github.com/cyrilcolinet/enki-integration-hass/issues/167)
* **update:** expose device firmware in Settings → Updates ([d7f3ba0](https://github.com/cyrilcolinet/enki-integration-hass/commit/d7f3ba02268bd8471860bd3379f8907a264475a3))


### Bug Fixes

* **referentiel:** bump version 2.23.0 → 2.26.0 ([daaa915](https://github.com/cyrilcolinet/enki-integration-hass/commit/daaa915e5067e5d4f80d70d6406a2b9dbf9021a0))

## [1.17.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.16.1...v1.17.0) (2026-08-20)


### Features

* **camera:** add motion-notification blueprint + README ([7ece00f](https://github.com/cyrilcolinet/enki-integration-hass/commit/7ece00f040da5bee847577665e7b7696fd5fcba0)), closes [#135](https://github.com/cyrilcolinet/enki-integration-hass/issues/135)
* **camera:** expose Lexman camera events as HA entities ([fa8bfc4](https://github.com/cyrilcolinet/enki-integration-hass/commit/fa8bfc41cee3e0d398f0a91e14b9d45cc2635d60)), closes [#135](https://github.com/cyrilcolinet/enki-integration-hass/issues/135)


### Bug Fixes

* **camera:** distinct FR name for the snapshot entity ([96421ab](https://github.com/cyrilcolinet/enki-integration-hass/commit/96421ab74fcd8e3617725c6348e1ac332057fa78)), closes [#135](https://github.com/cyrilcolinet/enki-integration-hass/issues/135)
* **camera:** mark cameras as supported so discovery creates the device ([006c61b](https://github.com/cyrilcolinet/enki-integration-hass/commit/006c61b9cab2d20629bf30f1e1ed11c47dec5cfb)), closes [#135](https://github.com/cyrilcolinet/enki-integration-hass/issues/135)

## [1.16.1](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.16.0...v1.16.1) (2026-08-19)


### Bug Fixes

* **apk:** auto-detect DI classes and correct camera-meari key ([9d93863](https://github.com/cyrilcolinet/enki-integration-hass/commit/9d938634df2c3a92864c534c70a09871238697e0))
* **fan:** read power-only fan on/off from electrical power ([582521e](https://github.com/cyrilcolinet/enki-integration-hass/commit/582521e78623f18650c6c5255318b343bb06142c)), closes [#157](https://github.com/cyrilcolinet/enki-integration-hass/issues/157)

## [1.16.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.15.1...v1.16.0) (2026-08-17)


### Features

* **sensor:** add brightness and presence to Evology multisensor ([e3fdd95](https://github.com/cyrilcolinet/enki-integration-hass/commit/e3fdd95a91994f888690a1049d8036c0a390759b)), closes [#153](https://github.com/cyrilcolinet/enki-integration-hass/issues/153)
* **switch:** support Evology 2-channel in-wall module ([1852af1](https://github.com/cyrilcolinet/enki-integration-hass/commit/1852af1a5a50e153460f3ba9f698948f346eef07)), closes [#152](https://github.com/cyrilcolinet/enki-integration-hass/issues/152)

## [1.15.1](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.15.0...v1.15.1) (2026-08-13)


### Bug Fixes

* **light:** don't let a failed state read block light commands ([b900d97](https://github.com/cyrilcolinet/enki-integration-hass/commit/b900d97d6174339b277a04f651aaa8b971aa1961)), closes [#143](https://github.com/cyrilcolinet/enki-integration-hass/issues/143)

## [1.15.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.14.0...v1.15.0) (2026-08-10)


### Features

* **diagnostics:** attach anonymized request report on API failures ([4583557](https://github.com/cyrilcolinet/enki-integration-hass/commit/45835579ca7d201f60786b83d15ea4d9aebe585d))


### Bug Fixes

* **api:** surface response body in failed request errors ([333a1e2](https://github.com/cyrilcolinet/enki-integration-hass/commit/333a1e297f6b247e497e62d3d81172eee60cdf26))

## [1.14.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.13.2...v1.14.0) (2026-08-07)


### Features

* **diagnostics:** map uncovered capabilities to APK routes ([9351d5f](https://github.com/cyrilcolinet/enki-integration-hass/commit/9351d5f391b046b92e0caaaa92cca1934b86b0c3)), closes [#135](https://github.com/cyrilcolinet/enki-integration-hass/issues/135)

## [1.13.2](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.13.1...v1.13.2) (2026-08-07)


### Bug Fixes

* **discovery:** skip dashboard items missing deviceId ([85ec525](https://github.com/cyrilcolinet/enki-integration-hass/commit/85ec525548cb40169aa872c6a0b8d1867a9dcf50)), closes [#131](https://github.com/cyrilcolinet/enki-integration-hass/issues/131)

## [1.13.1](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.13.0...v1.13.1) (2026-08-04)


### Bug Fixes

* **telemetry:** mark check_multisensor_state as covered ([b893dfd](https://github.com/cyrilcolinet/enki-integration-hass/commit/b893dfdf6cdfa8580b2c156f2af8cb5e749c415c)), closes [#126](https://github.com/cyrilcolinet/enki-integration-hass/issues/126)

## [1.13.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.12.0...v1.13.0) (2026-08-01)


### Features

* **binary_sensor:** expose dry-contact electric-strike state ([e83a4f7](https://github.com/cyrilcolinet/enki-integration-hass/commit/e83a4f77ee893a321bebd734fad2d4d78478178c)), closes [#121](https://github.com/cyrilcolinet/enki-integration-hass/issues/121)


### Bug Fixes

* **api:** tolerate empty and non-JSON GET responses ([01e553a](https://github.com/cyrilcolinet/enki-integration-hass/commit/01e553a7eb260660a30930426b95fe92c151c0f7))
* **telemetry:** mark check_bulb_state as covered ([3338472](https://github.com/cyrilcolinet/enki-integration-hass/commit/3338472e5dbcc31263b0143fb871ca3bf9237b68)), closes [#122](https://github.com/cyrilcolinet/enki-integration-hass/issues/122)

## [1.12.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.11.0...v1.12.0) (2026-07-30)


### Features

* **fan:** restore Cadix pre-fan light state on stop ([423b57f](https://github.com/cyrilcolinet/enki-integration-hass/commit/423b57fe8bcf16bbbaa7282ef6a836f474d03942))

## [1.11.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.10.0...v1.11.0) (2026-07-30)


### Features

* **fan:** mirror Cadix fan/light coupling optimistically on start ([6cf2ecf](https://github.com/cyrilcolinet/enki-integration-hass/commit/6cf2ecf6639109ea9821d3f5816f990062c4334a))


### Bug Fixes

* **coordinator:** hold optimistic writes against stale cloud polls ([3dd5a36](https://github.com/cyrilcolinet/enki-integration-hass/commit/3dd5a36799b99205f73d55cc4757df11beda5187))

## [1.10.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.9.1...v1.10.0) (2026-07-29)


### Features

* **coordinator:** reconcile firmware side effects after commands ([4ec9c7b](https://github.com/cyrilcolinet/enki-integration-hass/commit/4ec9c7b4809b7d6e172a2043ef65c74ab6b6e5ff))

## [1.9.1](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.9.0...v1.9.1) (2026-07-29)


### Bug Fixes

* **light:** coalesce optimistic writes into one refresh ([8db8d4f](https://github.com/cyrilcolinet/enki-integration-hass/commit/8db8d4ffc6ece945f7632f1952823031edf6c947))
* **light:** keep dual fan light kits state in sync ([f8bd899](https://github.com/cyrilcolinet/enki-integration-hass/commit/f8bd8993b5164b34bbb90a200677782409135ee6))

## [1.9.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.8.0...v1.9.0) (2026-07-29)


### Features

* **light:** expose dual light kits on speed-driven ceiling fans ([926159f](https://github.com/cyrilcolinet/enki-integration-hass/commit/926159f0d0831ea80b8b84743388fef0e254ee0a))
* **switch:** expose water-heater on/off relay as a switch ([0facce5](https://github.com/cyrilcolinet/enki-integration-hass/commit/0facce5e9d69fb4ee8bae5d77a9d09c30b5682d0))

## [1.8.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.7.1...v1.8.0) (2026-07-27)


### Features

* **cover:** support RTS roller shutters without position ([4ad9bf8](https://github.com/cyrilcolinet/enki-integration-hass/commit/4ad9bf86ca14a476550cb0dab688c60d2d83f51a)), closes [#96](https://github.com/cyrilcolinet/enki-integration-hass/issues/96)


### Bug Fixes

* **api:** publish the discovery snapshot atomically ([fab9f15](https://github.com/cyrilcolinet/enki-integration-hass/commit/fab9f15e5ad63b49bb0b08dd8f9fdee5c06ecf93)), closes [#87](https://github.com/cyrilcolinet/enki-integration-hass/issues/87)

## [1.7.1](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.7.0...v1.7.1) (2026-07-26)


### Bug Fixes

* **diagnostics:** keep control hints on the discovery record ([85f6e56](https://github.com/cyrilcolinet/enki-integration-hass/commit/85f6e5696802918185ad8ff73c2a9344532fc088)), closes [#87](https://github.com/cyrilcolinet/enki-integration-hass/issues/87)

## [1.7.0](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.6.21...v1.7.0) (2026-07-26)


### Features

* **diagnostics:** expose control hint and telemetry exclusion ([d2a4849](https://github.com/cyrilcolinet/enki-integration-hass/commit/d2a4849dae9d36089497982867d4e29d82a7f309)), closes [#87](https://github.com/cyrilcolinet/enki-integration-hass/issues/87)

## [1.6.21](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.6.20...v1.6.21) (2026-07-25)


### Bug Fixes

* **ci:** open release PR ready, fix title pattern ([a37bce6](https://github.com/cyrilcolinet/enki-integration-hass/commit/a37bce66c32ce5a407956c79ef64fad2aacf90a1))
* close API session when entry setup fails ([b6bfa65](https://github.com/cyrilcolinet/enki-integration-hass/commit/b6bfa65d479ef055b62eaa4d1e5fe505bb469ed3))
* **diagnostics:** restore Download diagnostics button ([90a6b1b](https://github.com/cyrilcolinet/enki-integration-hass/commit/90a6b1bec237bc208c35a935344d565f85fa03b5))
* **sensor:** drop UnitOfRatio, unsupported before HA 2026.7 ([3eee87f](https://github.com/cyrilcolinet/enki-integration-hass/commit/3eee87fe3249b6f5dd78ed9599668a412ae122df))

## [1.6.20](https://github.com/cyrilcolinet/enki-integration-hass/compare/v1.6.19...v1.6.20) (2026-07-13)


### Bug Fixes

* **ci:** restore release gate, drop default with ([81ee3ed](https://github.com/cyrilcolinet/enki-integration-hass/commit/81ee3ed8c08ed409f278ec05920195c9d3a84b69))
* **light:** honor own endpoint_id in bare power fallback ([89f906f](https://github.com/cyrilcolinet/enki-integration-hass/commit/89f906f10320db7a033c4555edd19a3eb2b7204e))
* **light:** prefer fan_light_endpoints for bare on/off fallback ([1398807](https://github.com/cyrilcolinet/enki-integration-hass/commit/139880777efaba95d4daf56e816bbb1b01567bb3))
* **light:** route bare fan-light on via switch_electrical_power when unschemed ([d2bc56d](https://github.com/cyrilcolinet/enki-integration-hass/commit/d2bc56db5e4e3ba49b4ad1674dc05988422081e4)), closes [#74](https://github.com/cyrilcolinet/enki-integration-hass/issues/74)
* **telemetry:** silence SDK admin capability gaps ([88228a8](https://github.com/cyrilcolinet/enki-integration-hass/commit/88228a8339746394127955b0a719f53173a02038))

## Changelog

All notable changes to this project are documented in this file.

Release notes are generated by [release-please](https://github.com/googleapis/release-please)
from [Conventional Commits](https://www.conventionalcommits.org/) on `main`.
