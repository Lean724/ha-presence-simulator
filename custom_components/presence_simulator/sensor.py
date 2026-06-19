"""Sensor platform for Presence Simulator."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import SIGNAL_UPDATE, PresenceSimulator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up simulator sensors."""
    async_add_entities([PresenceSimulatorNextActionSensor(entry.runtime_data)])


class PresenceSimulatorNextActionSensor(SensorEntity):
    """Sensor exposing the next scheduled action."""

    _attr_has_entity_name = True
    _attr_name = "Next Action"
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, simulator: PresenceSimulator) -> None:
        """Initialize the sensor."""
        self._simulator = simulator
        self._attr_unique_id = f"{simulator.entry.entry_id}_next_action"

    @property
    def native_value(self) -> str | None:
        """Return the next action time."""
        action = self._simulator.next_action
        if action is None:
            return None
        return dt_util.as_local(action.when).isoformat()

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        """Return next action details."""
        action = self._simulator.next_action
        if action is None:
            return None

        return {
            "entity_id": action.entity_id,
            "state": action.state,
            "source_day": action.source_day.isoformat(),
        }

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
