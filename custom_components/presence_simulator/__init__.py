"""Presence Simulator integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, PLATFORMS
from .coordinator import PresenceSimulator

type PresenceSimulatorConfigEntry = ConfigEntry[PresenceSimulator]


async def async_setup_entry(
    hass: HomeAssistant, entry: PresenceSimulatorConfigEntry
) -> bool:
    """Set up Presence Simulator from a config entry."""
    simulator = PresenceSimulator(hass, entry)
    entry.runtime_data = simulator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: PresenceSimulatorConfigEntry
) -> bool:
    """Unload a config entry."""
    if entry.runtime_data.is_running:
        await entry.runtime_data.async_stop()

    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_listener(
    hass: HomeAssistant, entry: PresenceSimulatorConfigEntry
) -> None:
    """Reload the integration when options change."""
    await hass.config_entries.async_reload(entry.entry_id)
