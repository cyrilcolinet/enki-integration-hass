"""Enki integration for Home Assistant."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr

from .const import LOGGER
from .exceptions import EnkiAuthError, EnkiConnectionError
from .notifications import EnkiNotifier, notify_for_connection_error

if TYPE_CHECKING:
    from .coordinator import EnkiCoordinator

__version__ = json.loads((Path(__file__).parent / "manifest.json").read_text(encoding="utf-8"))[
    "version"
]

PLATFORMS: list[Platform] = [
    Platform.ALARM_CONTROL_PANEL,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CAMERA,
    Platform.CLIMATE,
    Platform.COVER,
    Platform.EVENT,
    Platform.FAN,
    Platform.LIGHT,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.UPDATE,
]

type EnkiConfigEntry = ConfigEntry[EnkiCoordinator]


async def async_migrate_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Migrate config entries (required on this module for HA 2026.x+)."""
    from .migration import async_migrate_entry as migrate_entry

    return await migrate_entry(hass, config_entry)


async def async_setup_entry(hass: HomeAssistant, entry: EnkiConfigEntry) -> bool:
    from .coordinator import EnkiCoordinator

    coordinator = EnkiCoordinator(hass, entry)
    notifier = EnkiNotifier(hass, entry)

    # The API owns its aiohttp session; HA retries a failed setup, so every
    # abandoned coordinator must close it or sessions pile up.
    try:
        await coordinator.api.async_connect()
    except EnkiAuthError as err:
        await coordinator.api.async_close()
        # Trigger HA's reauth flow so the user re-enters the password inline.
        raise ConfigEntryAuthFailed(f"Invalid Enki credentials: {err}") from err
    except EnkiConnectionError as err:
        await coordinator.api.async_close()
        notify_for_connection_error(notifier, err)
        raise ConfigEntryNotReady(f"Cannot reach Enki cloud: {err}") from err

    entry.runtime_data = coordinator

    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await coordinator.api.async_close()
        raise

    # Real-time node state over the Enki broker (#418); polling stays on as the
    # slow fallback. Best-effort start so a broker hiccup never fails setup, and
    # the stop runs on unload and on a failed setup after this point.
    entry.async_on_unload(coordinator.async_stop_cloud_push)
    try:
        await coordinator.async_start_cloud_push()
    except Exception as err:  # noqa: BLE001 - cloud push must never break setup
        LOGGER.debug("Enki cloud push not started: %s", err)

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: EnkiConfigEntry) -> None:
    """Reload on a settings change, and only on a settings change.

    Every write to the entry lands here, including the one an ordinary poll makes
    when Keycloak rotates a federated account's refresh token (#325). Reloading
    on that would restart the integration on the first poll after every restart,
    and the reload would rotate the token again.
    """
    coordinator = getattr(entry, "runtime_data", None)
    if coordinator is None or coordinator.options_changed():
        await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: EnkiConfigEntry) -> bool:
    EnkiNotifier(hass, entry).dismiss_all()
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.api.async_close()
    return unload_ok


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    config_entry: EnkiConfigEntry,
    device_entry: dr.DeviceEntry,
) -> bool:
    """Allow removing orphaned devices from the UI."""
    return True
