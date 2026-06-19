"""Binary sensor platform for Presence Simulator."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import SIGNAL_UPDATE, PresenceSimulator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the simulator binary sensor."""
    async_add_entities([PresenceSimulatorActiveBinarySensor(entry.runtime_data)])


class PresenceSimulatorActiveBinarySensor(BinarySensorEntity):
    """Binary sensor exposing whether simulated presence is active."""

    _attr_has_entity_name = True
    _attr_name = "Active"
    _attr_icon = "mdi:home-export-outline"

    def __init__(self, simulator: PresenceSimulator) -> None:
        """Initialize the binary sensor."""
        self._simulator = simulator
        self._attr_unique_id = f"{simulator.entry.entry_id}_active"

    @property
    def is_on(self) -> bool:
        """Return true if simulated presence is active."""
        return self._simulator.is_running

    async def async_added_to_hass(self) -> None:
        """Subscribe to simulator updates."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_UPDATE,
                self._handle_simulator_update,
            )
        )

    @callback
    def _handle_simulator_update(self, entry_id: str) -> None:
        """Handle simulator update."""
        if entry_id == self._simulator.entry.entry_id:
            self.async_write_ha_state()
