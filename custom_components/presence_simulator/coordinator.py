"""Simulation coordinator for Presence Simulator."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import partial
import logging
import random
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, State, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ENTITIES,
    CONF_HISTORY_DAYS,
    CONF_RANDOM_OFFSET_MINUTES,
    DEFAULT_HISTORY_DAYS,
    DEFAULT_RANDOM_OFFSET_MINUTES,
    DOMAIN,
)

LOGGER = logging.getLogger(__name__)
SIGNAL_UPDATE = f"{DOMAIN}_update"

RESTORABLE_LIGHT_ATTRIBUTES = (
    "brightness",
    "color_temp_kelvin",
    "color_temp",
    "hs_color",
    "rgb_color",
    "xy_color",
    "effect",
    "transition",
)


@dataclass(slots=True)
class SimulationAction:
    """A scheduled simulation action."""

    entity_id: str
    state: str
    attributes: dict[str, Any]
    when: datetime
    source_day: date


class PresenceSimulator:
    """Coordinate simulated presence."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the simulator."""
        self.hass = hass
        self.entry = entry
        self.is_running = False
        self.next_action: SimulationAction | None = None
        self.last_error: str | None = None
        self._previous_states: dict[str, State] = {}
        self._scheduled_actions: list[SimulationAction] = []
        self._unsub_timers: list[CALLBACK_TYPE] = []

    @property
    def entities(self) -> list[str]:
        """Return configured entities."""
        return list(self.entry.options.get(CONF_ENTITIES, []))

    @property
    def history_days(self) -> int:
        """Return configured history lookback days."""
        return int(self.entry.options.get(CONF_HISTORY_DAYS, DEFAULT_HISTORY_DAYS))

    @property
    def random_offset_minutes(self) -> int:
        """Return configured random offset in minutes."""
        return int(
            self.entry.options.get(
                CONF_RANDOM_OFFSET_MINUTES, DEFAULT_RANDOM_OFFSET_MINUTES
            )
        )

    async def async_start(self) -> None:
        """Start simulated presence."""
        if self.is_running:
            return

        self.last_error = None
        self._previous_states = {
            entity_id: state
            for entity_id in self.entities
            if (state := self.hass.states.get(entity_id)) is not None
        }

        actions = await self._async_build_actions()
        if not actions:
            self.last_error = "No usable history found for the configured entities"
            self._previous_states = {}
            self._notify()
            return

        self.is_running = True
        self._schedule_actions(actions)
        self._notify()

    async def async_stop(self) -> None:
        """Stop simulated presence and restore previous states."""
        if not self.is_running:
            return

        self._clear_timers()
        self.is_running = False
        self.next_action = None
        self._scheduled_actions = []

        for state in self._previous_states.values():
            await self._async_apply_state(state.entity_id, state.state, dict(state.attributes))

        self._previous_states = {}
        self._notify()

    async def _async_build_actions(self) -> list[SimulationAction]:
        """Build a replay plan from history."""
        now = dt_util.now()
        today = now.date()
        candidates = self._candidate_source_days(today)
        random.shuffle(candidates)

        for source_day in candidates:
            history = await self._async_get_day_history(source_day)
            actions = self._actions_from_history(history, source_day, now)
            if actions:
                LOGGER.debug(
                    "Built %s simulation actions from source day %s",
                    len(actions),
                    source_day,
                )
                return actions

        return []

    def _candidate_source_days(self, today: date) -> list[date]:
        """Return source-day candidates ordered by quality."""
        days = [today - timedelta(days=offset) for offset in range(1, self.history_days + 1)]
        same_weekday = [day for day in days if day.weekday() == today.weekday()]

        if today.weekday() < 5:
            fallback = [day for day in days if day.weekday() < 5 and day not in same_weekday]
        else:
            fallback = []

        return same_weekday + fallback

    async def _async_get_day_history(self, source_day: date) -> dict[str, list[State]]:
        """Load Home Assistant history for one local day."""
        start = dt_util.start_of_local_day(source_day)
        end = start + timedelta(days=1)
        entity_ids = self.entities

        try:
            return await self.hass.async_add_executor_job(
                partial(
                    _get_significant_states,
                    self.hass,
                    start,
                    end,
                    entity_ids,
                )
            )
        except Exception as err:  # noqa: BLE001
            LOGGER.exception("Unable to load recorder history: %s", err)
            self.last_error = str(err)
            return {}

    def _actions_from_history(
        self,
        history: dict[str, list[State]],
        source_day: date,
        now: datetime,
    ) -> list[SimulationAction]:
        """Convert history rows into scheduled actions."""
        today_start = dt_util.start_of_local_day(now.date())
        source_start = dt_util.start_of_local_day(source_day)
        actions: list[SimulationAction] = []

        for entity_id in self.entities:
            entity_history = [
                state
                for state in history.get(entity_id, [])
                if state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE)
            ]
            if not entity_history:
                continue

            for state in entity_history:
                source_time = dt_util.as_local(state.last_changed)
                offset = source_time - source_start
                when = today_start + offset + self._random_delta()
                if when <= now:
                    continue

                actions.append(
                    SimulationAction(
                        entity_id=entity_id,
                        state=state.state,
                        attributes=dict(state.attributes),
                        when=when,
                        source_day=source_day,
                    )
                )

        actions.sort(key=lambda action: action.when)
        return actions

    def _random_delta(self) -> timedelta:
        """Return a random replay offset."""
        minutes = self.random_offset_minutes
        if minutes <= 0:
            return timedelta()
        return timedelta(minutes=random.randint(-minutes, minutes))

    def _schedule_actions(self, actions: list[SimulationAction]) -> None:
        """Schedule all actions."""
        self._clear_timers()
        self._scheduled_actions = list(actions)
        self.next_action = actions[0] if actions else None

        for action in actions:
            self._unsub_timers.append(
                async_track_point_in_utc_time(
                    self.hass,
                    self._handle_scheduled_action(action),
                    dt_util.as_utc(action.when),
                )
            )

    def _handle_scheduled_action(self, action: SimulationAction):
        """Return callback for a scheduled action."""

        @callback
        def _run_action(_: datetime) -> None:
            self.hass.async_create_task(self._async_run_action(action))

        return _run_action

    async def _async_run_action(self, action: SimulationAction) -> None:
        """Run a scheduled action."""
        if not self.is_running:
            return

        await self._async_apply_state(action.entity_id, action.state, action.attributes)
        upcoming = [item for item in self._scheduled_actions if item.when > dt_util.now()]
        self.next_action = upcoming[0] if upcoming else None
        self._notify()

    async def _async_apply_state(
        self, entity_id: str, state: str, attributes: dict[str, Any]
    ) -> None:
        """Apply a historical or restored state through Home Assistant services."""
        domain = entity_id.split(".", 1)[0]
        service_data: dict[str, Any] = {ATTR_ENTITY_ID: entity_id}

        if domain == "light":
            await self._async_apply_light(state, attributes, service_data)
            return

        if domain == "switch":
            service = SERVICE_TURN_ON if state == STATE_ON else SERVICE_TURN_OFF
            await self.hass.services.async_call(domain, service, service_data, blocking=False)
            return

        if domain == "cover":
            await self._async_apply_cover(state, attributes, service_data)
            return

        if domain == "media_player":
            await self._async_apply_media_player(state, attributes, service_data)
            return

    async def _async_apply_light(
        self, state: str, attributes: dict[str, Any], service_data: dict[str, Any]
    ) -> None:
        """Apply a light state."""
        if state != STATE_ON:
            await self.hass.services.async_call(
                "light", SERVICE_TURN_OFF, service_data, blocking=False
            )
            return

        for attr in RESTORABLE_LIGHT_ATTRIBUTES:
            if attr in attributes:
                service_data[attr] = attributes[attr]

        await self.hass.services.async_call(
            "light", SERVICE_TURN_ON, service_data, blocking=False
        )

    async def _async_apply_cover(
        self, state: str, attributes: dict[str, Any], service_data: dict[str, Any]
    ) -> None:
        """Apply a cover state."""
        position = attributes.get("current_position")
        if isinstance(position, int):
            service_data["position"] = position
            await self.hass.services.async_call(
                "cover", "set_cover_position", service_data, blocking=False
            )
            return

        service = "open_cover" if state == "open" else "close_cover"
        await self.hass.services.async_call("cover", service, service_data, blocking=False)

    async def _async_apply_media_player(
        self, state: str, attributes: dict[str, Any], service_data: dict[str, Any]
    ) -> None:
        """Apply a media player state."""
        if state == STATE_OFF:
            await self.hass.services.async_call(
                "media_player", SERVICE_TURN_OFF, service_data, blocking=False
            )
            return

        await self.hass.services.async_call(
            "media_player", SERVICE_TURN_ON, service_data, blocking=False
        )

        if isinstance(attributes.get("volume_level"), (int, float)):
            await self.hass.services.async_call(
                "media_player",
                "volume_set",
                {**service_data, "volume_level": attributes["volume_level"]},
                blocking=False,
            )

        if attributes.get("source"):
            await self.hass.services.async_call(
                "media_player",
                "select_source",
                {**service_data, "source": attributes["source"]},
                blocking=False,
            )

        if attributes.get("media_content_id") and attributes.get("media_content_type"):
            await self.hass.services.async_call(
                "media_player",
                "play_media",
                {
                    **service_data,
                    "media_content_id": attributes["media_content_id"],
                    "media_content_type": attributes["media_content_type"],
                },
                blocking=False,
            )

        if state in ("playing", "idle", "paused"):
            service = "media_play" if state in ("playing", "idle") else "media_pause"
            await self.hass.services.async_call(
                "media_player", service, service_data, blocking=False
            )

    def _clear_timers(self) -> None:
        """Cancel all scheduled timers."""
        while self._unsub_timers:
            self._unsub_timers.pop()()

    def _notify(self) -> None:
        """Notify entities that simulator data changed."""
        async_dispatcher_send(self.hass, SIGNAL_UPDATE, self.entry.entry_id)


def _get_significant_states(
    hass: HomeAssistant,
    start: datetime,
    end: datetime,
    entity_ids: list[str],
) -> dict[str, list[State]]:
    """Load significant state history while tolerating recorder API differences."""
    from homeassistant.components.recorder.history import get_significant_states

    try:
        return get_significant_states(
            hass,
            start,
            end,
            entity_ids=entity_ids,
            significant_changes_only=False,
            minimal_response=False,
            no_attributes=False,
        )
    except TypeError:
        return get_significant_states(
            hass,
            start,
            end,
            entity_ids,
            None,
            False,
            False,
        )
