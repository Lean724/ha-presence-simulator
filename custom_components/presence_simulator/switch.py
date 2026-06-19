"""Switch platform for Presence Simulator."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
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
    """Set up the simulator switch."""
    async_add_entities([PresenceSimulatorSwitch(entry.runtime_data)])


class PresenceSimulatorSwitch(SwitchEntity):
    """Switch that starts and stops simulated presence."""

    _attr_has_entity_name = True
    _attr_name = "Presence Simulator"
    _attr_icon = "mdi:home-account"

    def __init__(self, simulator: PresenceSimulator) -> None:
        """Initialize the switch."""
        self._simulator = simulator
        self._attr_unique_id = f"{simulator.entry.entry_id}_switch"

    @property
    def is_on(self) -> bool:
        """Return true if the simulator is active."""
        return self._simulator.is_running

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        """Return diagnostic attributes."""
        if self._simulator.last_error:
            return {"last_error": self._simulator.last_error}
        return None

    async def async_turn_on(self, **kwargs) -> None:
        """Turn on simulated presence."""
        await self._simulator.async_start()
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        """Turn off simulated presence."""
        await self._simulator.async_stop()
        self.async_write_ha_state()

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
