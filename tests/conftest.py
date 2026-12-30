"""Shared pytest fixtures."""

from __future__ import annotations

import inspect
import sys
from enum import IntFlag
from pathlib import Path
from unittest.mock import MagicMock, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "custom_components"))


def _patch_aiohttp_client_response_for_aioresponses() -> None:
    """aioresponses 0.7.8 omits stream_writer required by aiohttp 3.14+."""
    import aiohttp.client_reqrep

    original_init = aiohttp.client_reqrep.ClientResponse.__init__
    if "stream_writer" not in inspect.signature(original_init).parameters:
        return

    def patched_init(self, *args, **kwargs):
        if "stream_writer" not in kwargs:
            kwargs["stream_writer"] = Mock(output_size=0)
        original_init(self, *args, **kwargs)

    aiohttp.client_reqrep.ClientResponse.__init__ = patched_init  # type: ignore[method-assign]


_patch_aiohttp_client_response_for_aioresponses()

_voluptuous = MagicMock()
_voluptuous.Schema = MagicMock(side_effect=lambda schema: schema)
_voluptuous.Required = MagicMock(side_effect=lambda key, **kwargs: key)
sys.modules.setdefault("voluptuous", _voluptuous)

_HA_STUBS = [
    "homeassistant",
    "homeassistant.config_entries",
    "homeassistant.const",
    "homeassistant.core",
    "homeassistant.exceptions",
    "homeassistant.helpers",
    "homeassistant.helpers.device_registry",
    "homeassistant.helpers.entity_registry",
    "homeassistant.helpers.entity_platform",
    "homeassistant.helpers.update_coordinator",
    "homeassistant.helpers.selector",
    "homeassistant.helpers.storage",
    "homeassistant.components",
    "homeassistant.components.fan",
    "homeassistant.components.light",
    "homeassistant.components.light.const",
    "homeassistant.components.diagnostics",
    "homeassistant.components.persistent_notification",
    "homeassistant.components.sensor",
    "homeassistant.components.cover",
    "homeassistant.components.button",
    "homeassistant.components.climate",
    "homeassistant.components.climate.const",
    "homeassistant.components.switch",
    "homeassistant.components.binary_sensor",
    "homeassistant.components.camera",
    "homeassistant.components.event",
    "homeassistant.components.number",
    "homeassistant.components.select",
    "homeassistant.components.alarm_control_panel",
    "homeassistant.helpers.aiohttp_client",
    "homeassistant.util",
]

for module_name in _HA_STUBS:
    sys.modules.setdefault(module_name, MagicMock())

# Real package so submodule imports like homeassistant.components.climate work.
_components = sys.modules["homeassistant.components"]
_components.__path__ = []  # type: ignore[attr-defined]
_config_entries = sys.modules["homeassistant.config_entries"]


class _ConfigFlow:
    """Minimal ConfigFlow stand-in so EnkiConfigFlow is a real class in tests."""

    VERSION = 1
    domain: str | None = None

    def __init_subclass__(cls, domain: str | None = None, **kwargs) -> None:
        super().__init_subclass__(**kwargs)
        if domain is not None:
            cls.domain = domain

    @staticmethod
    async def async_migrate_entry(hass, config_entry):
        return True


class _OptionsFlow:
    """Minimal OptionsFlow stand-in for config_flow imports."""


# Real strings, not mocks: the flow branches on which source asked for it, and a
# MagicMock would make every comparison False (#325).
_config_entries.SOURCE_REAUTH = "reauth"
_config_entries.SOURCE_RECONFIGURE = "reconfigure"
_config_entries.ConfigFlow = _ConfigFlow
_config_entries.OptionsFlow = _OptionsFlow
_config_entries.ConfigFlowResult = dict

_ha_const = sys.modules["homeassistant.const"]
_ha_const.CONF_USERNAME = "username"
_ha_const.CONF_PASSWORD = "password"
_ha_const.CONF_SCAN_INTERVAL = "scan_interval"
_ha_const.__version__ = "test"
_ha_const.ATTR_TEMPERATURE = "temperature"
_ha_const.LIGHT_LUX = "lx"
_ha_const.PERCENTAGE = "%"
_ha_const.UnitOfEnergy = MagicMock()
_ha_const.UnitOfPower = MagicMock()
_ha_const.UnitOfTemperature = MagicMock()
_ha_const.UnitOfTemperature.CELSIUS = "°C"
_ha_const.UnitOfPower.WATT = "W"
_ha_const.UnitOfEnergy.KILO_WATT_HOUR = "kWh"


class _HaEntity:
    """Minimal HA Entity stand-in for unit tests."""

    _attr_assumed_state = False

    def async_write_ha_state(self) -> None:
        return None

    @property
    def assumed_state(self) -> bool:
        return self._attr_assumed_state


class _CoordinatorEntity(_HaEntity):
    def __init__(self, coordinator):
        self.coordinator = coordinator

    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()

    def __class_getitem__(cls, _item):
        return cls


class _FanEntity(_HaEntity):
    pass


class _FanEntityFeature:
    SET_SPEED = 1
    TURN_ON = 2
    TURN_OFF = 4
    DIRECTION = 8
    PRESET_MODE = 16


class _DataUpdateCoordinator:
    """Minimal DataUpdateCoordinator stand-in so EnkiCoordinator is a real class."""

    def __init__(self, *args, **kwargs) -> None:
        self.data = None

    def __class_getitem__(cls, _item):
        return cls

    def async_set_updated_data(self, data) -> None:
        self.data = data

    def async_update_listeners(self) -> None:
        return None


class _UpdateFailed(Exception):
    """Minimal UpdateFailed stand-in, must stay raisable."""


_update_coordinator = sys.modules["homeassistant.helpers.update_coordinator"]
_update_coordinator.CoordinatorEntity = _CoordinatorEntity
_update_coordinator.DataUpdateCoordinator = _DataUpdateCoordinator
_update_coordinator.UpdateFailed = _UpdateFailed

_fan = sys.modules["homeassistant.components.fan"]
_fan.FanEntity = _FanEntity
_fan.FanEntityFeature = _FanEntityFeature
_fan.DIRECTION_FORWARD = "forward"
_fan.DIRECTION_REVERSE = "reverse"

_core = sys.modules["homeassistant.core"]
_core.callback = lambda fn: fn


class _HomeAssistantError(Exception):
    """Minimal HomeAssistantError stand-in, must stay raisable."""


class _ConfigEntryNotReady(_HomeAssistantError):
    """Minimal ConfigEntryNotReady stand-in, must stay raisable."""


class _ConfigEntryAuthFailed(_HomeAssistantError):
    """Minimal ConfigEntryAuthFailed stand-in, must stay raisable."""


_ha_exceptions = sys.modules["homeassistant.exceptions"]
_ha_exceptions.HomeAssistantError = _HomeAssistantError
_ha_exceptions.ConfigEntryNotReady = _ConfigEntryNotReady
_ha_exceptions.ConfigEntryAuthFailed = _ConfigEntryAuthFailed

_device_registry = sys.modules["homeassistant.helpers.device_registry"]
_device_registry.DeviceInfo = dict


def _ordered_list_item_to_percentage(speeds: list[int], speed: int) -> int:
    if not speeds:
        return 0
    try:
        index = speeds.index(speed)
    except ValueError:
        return 0
    return round((index + 1) * 100 / len(speeds))


def _percentage_to_ordered_list_item(speeds: list[int], percentage: int) -> int:
    if not speeds or percentage <= 0:
        return 0
    index = max(0, min(len(speeds) - 1, round(percentage * len(speeds) / 100) - 1))
    return speeds[index]


_percentage = MagicMock()
_percentage.ordered_list_item_to_percentage = _ordered_list_item_to_percentage
_percentage.percentage_to_ordered_list_item = _percentage_to_ordered_list_item
sys.modules["homeassistant.util.percentage"] = _percentage

_cover = sys.modules["homeassistant.components.cover"]


class _CoverEntityFeature:
    OPEN = 1
    CLOSE = 2
    SET_POSITION = 4
    STOP = 8


class _CoverDeviceClass:
    SHUTTER = "shutter"


_cover.CoverEntity = _HaEntity
_cover.CoverEntityFeature = _CoverEntityFeature
_cover.CoverDeviceClass = _CoverDeviceClass

_button = sys.modules["homeassistant.components.button"]
_button.ButtonEntity = _HaEntity

_light = sys.modules["homeassistant.components.light"]
_light.LightEntity = _HaEntity
_light.ColorMode = MagicMock()
_light.ATTR_HS_COLOR = "hs_color"
_light.ATTR_BRIGHTNESS = "brightness"
_light.ATTR_COLOR_TEMP_KELVIN = "color_temp_kelvin"

_light_const = sys.modules["homeassistant.components.light.const"]
_light_const.DEFAULT_MAX_KELVIN = 6500
_light_const.DEFAULT_MIN_KELVIN = 2000

_sensor = sys.modules["homeassistant.components.sensor"]
_sensor.SensorEntity = _HaEntity
_sensor.SensorDeviceClass = MagicMock()
_sensor.SensorStateClass = MagicMock()

_climate = sys.modules["homeassistant.components.climate"]
_climate.ClimateEntity = _HaEntity

_climate_const = sys.modules["homeassistant.components.climate.const"]


class _ClimateEntityFeature(IntFlag):
    """Real flags, so code that combines them can actually be asserted on."""

    TARGET_TEMPERATURE = 1
    FAN_MODE = 8
    SWING_MODE = 32
    TURN_OFF = 128
    TURN_ON = 256
    SWING_HORIZONTAL_MODE = 1024


_climate_const.ClimateEntityFeature = _ClimateEntityFeature
_climate_const.HVACAction = MagicMock()
_climate_const.HVACMode = MagicMock()

_switch = sys.modules["homeassistant.components.switch"]
_switch.SwitchEntity = _HaEntity
_switch.SwitchDeviceClass = MagicMock()

_binary_sensor = sys.modules["homeassistant.components.binary_sensor"]
_binary_sensor.BinarySensorEntity = _HaEntity
_binary_sensor.BinarySensorDeviceClass = MagicMock()

_event = sys.modules["homeassistant.components.event"]
_event.EventEntity = _HaEntity

_camera = sys.modules["homeassistant.components.camera"]
_camera.Camera = _HaEntity

# Real value types for the WebRTC messages the live camera sends: tests compare
# them, which a MagicMock would accept whatever the content.
import dataclasses as _dataclasses  # noqa: E402
import enum as _camera_enum  # noqa: E402


class _CameraEntityFeature(_camera_enum.IntFlag):
    ON_OFF = 1
    STREAM = 2


@_dataclasses.dataclass(frozen=True)
class _WebRTCAnswer:
    answer: str


@_dataclasses.dataclass(frozen=True)
class _WebRTCCandidate:
    candidate: object


@_dataclasses.dataclass(frozen=True)
class _WebRTCError:
    code: str
    message: str


_camera.CameraEntityFeature = _CameraEntityFeature
_camera.WebRTCAnswer = _WebRTCAnswer
_camera.WebRTCCandidate = _WebRTCCandidate
_camera.WebRTCError = _WebRTCError
_camera.WebRTCSendMessage = object


# webrtc_models ships with Home Assistant, which CI does not install.
@_dataclasses.dataclass(frozen=True)
class _RTCIceCandidateInit:
    candidate: str
    sdp_mid: str | None = None
    sdp_m_line_index: int | None = None


sys.modules["webrtc_models"] = MagicMock(RTCIceCandidateInit=_RTCIceCandidateInit)

# Real enums, not mocks: the alarm entity combines feature flags and compares
# states, and a MagicMock would make every such assertion pass.
import enum as _enum  # noqa: E402


class _AlarmControlPanelEntityFeature(_enum.IntFlag):
    ARM_HOME = 1
    ARM_AWAY = 2
    ARM_NIGHT = 4
    TRIGGER = 8
    ARM_CUSTOM_BYPASS = 16
    ARM_VACATION = 32


class _AlarmControlPanelState(_enum.StrEnum):
    DISARMED = "disarmed"
    ARMED_HOME = "armed_home"
    ARMED_AWAY = "armed_away"
    ARMED_NIGHT = "armed_night"
    ARMED_VACATION = "armed_vacation"
    ARMED_CUSTOM_BYPASS = "armed_custom_bypass"
    PENDING = "pending"
    ARMING = "arming"
    DISARMING = "disarming"
    TRIGGERED = "triggered"


_alarm = sys.modules["homeassistant.components.alarm_control_panel"]
_alarm.AlarmControlPanelEntity = _HaEntity
_alarm.AlarmControlPanelEntityFeature = _AlarmControlPanelEntityFeature
_alarm.AlarmControlPanelState = _AlarmControlPanelState

# Give homeassistant.util.dt a real-ish parse_datetime so timestamp sensors work.
import datetime as _datetime  # noqa: E402


def _parse_datetime(value: object) -> _datetime.datetime | None:
    try:
        return _datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


_util = sys.modules["homeassistant.util"]
_util.dt = MagicMock()
_util.dt.parse_datetime = _parse_datetime

_number = sys.modules["homeassistant.components.number"]
_number.NumberEntity = _HaEntity

_select = sys.modules["homeassistant.components.select"]
_select.SelectEntity = _HaEntity

_update = MagicMock()
_update.UpdateEntity = _HaEntity
_update.UpdateDeviceClass = MagicMock()
sys.modules["homeassistant.components.update"] = _update

# --- device automation triggers (device_trigger.py) ---
_ha_const.CONF_DEVICE_ID = "device_id"
_ha_const.CONF_DOMAIN = "domain"
_ha_const.CONF_ENTITY_ID = "entity_id"
_ha_const.CONF_PLATFORM = "platform"
_ha_const.CONF_TYPE = "type"
_ha_const.STATE_ON = "on"
_ha_const.STATE_OFF = "off"
_binary_sensor.DOMAIN = "binary_sensor"

for _name in (
    "homeassistant.components.device_automation",
    "homeassistant.components.homeassistant",
    "homeassistant.components.homeassistant.triggers",
    "homeassistant.components.homeassistant.triggers.state",
    "homeassistant.helpers.trigger",
    "homeassistant.helpers.typing",
    "homeassistant.helpers.config_validation",
):
    sys.modules.setdefault(_name, MagicMock())

sys.modules["homeassistant.components.device_automation"].DEVICE_TRIGGER_BASE_SCHEMA = MagicMock()
_state_trigger = sys.modules["homeassistant.components.homeassistant.triggers.state"]
_state_trigger.CONF_FROM = "from"
_state_trigger.CONF_TO = "to"
# Wire submodule attributes so `from ...triggers import state` yields the stub above.
sys.modules["homeassistant.components.homeassistant"].triggers = sys.modules[
    "homeassistant.components.homeassistant.triggers"
]
sys.modules["homeassistant.components.homeassistant.triggers"].state = _state_trigger


# --- media source (media_source.py): browse the doorbell's captures (#267) ---
class _BrowseMediaSource:
    """Keeps what the integration passed, so tests can read the tree back."""

    def __init__(self, **kwargs) -> None:
        self.__dict__.update(kwargs)


class _MediaSource:
    name: str | None = None

    def __init__(self, domain: str) -> None:
        self.domain = domain
        if not self.name:
            self.name = domain


class _MediaSourceItem:
    """Field order follows HA's dataclass, so tests pass `identifier=`."""

    def __init__(self, hass=None, domain=None, identifier="", target_media_player=None) -> None:
        self.hass = hass
        self.domain = domain
        self.identifier = identifier
        self.target_media_player = target_media_player


class _PlayMedia:
    def __init__(self, url: str, mime_type: str) -> None:
        self.url = url
        self.mime_type = mime_type


class _Unresolvable(_HomeAssistantError):
    """Minimal Unresolvable stand-in, must stay raisable."""


class _MediaClass:
    DIRECTORY = "directory"
    IMAGE = "image"
    VIDEO = "video"


_media_source = MagicMock()
_media_source.BrowseMediaSource = _BrowseMediaSource
_media_source.MediaSource = _MediaSource
_media_source.MediaSourceItem = _MediaSourceItem
_media_source.PlayMedia = _PlayMedia
_media_source.Unresolvable = _Unresolvable
sys.modules["homeassistant.components.media_source"] = _media_source


class _BrowseError(_HomeAssistantError):
    """Minimal BrowseError stand-in, must stay raisable."""


_media_player = MagicMock()
_media_player.BrowseError = _BrowseError
_media_player.MediaClass = _MediaClass
sys.modules["homeassistant.components.media_player"] = _media_player
