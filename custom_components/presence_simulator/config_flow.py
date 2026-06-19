"""Config flow for Presence Simulator."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.helpers import selector

from .const import (
    CONF_ENTITIES,
    CONF_HISTORY_DAYS,
    CONF_RANDOM_OFFSET_MINUTES,
    DEFAULT_HISTORY_DAYS,
    DEFAULT_RANDOM_OFFSET_MINUTES,
    DOMAIN,
    SUPPORTED_DOMAINS,
)


def _schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    """Build the user/options schema."""
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_ENTITIES, default=defaults.get(CONF_ENTITIES, [])
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain=list(SUPPORTED_DOMAINS),
                    multiple=True,
                )
            ),
            vol.Required(
                CONF_HISTORY_DAYS,
                default=defaults.get(CONF_HISTORY_DAYS, DEFAULT_HISTORY_DAYS),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1,
                    max=90,
                    mode=selector.NumberSelectorMode.BOX,
                    unit_of_measurement="days",
                )
            ),
            vol.Required(
                CONF_RANDOM_OFFSET_MINUTES,
                default=defaults.get(
                    CONF_RANDOM_OFFSET_MINUTES, DEFAULT_RANDOM_OFFSET_MINUTES
                ),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0,
                    max=60,
                    mode=selector.NumberSelectorMode.BOX,
                    unit_of_measurement="min",
                )
            ),
        }
    )


class PresenceSimulatorConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Presence Simulator."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial step."""
        if user_input is not None:
            await self.async_set_unique_id(DOMAIN)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=user_input.get(CONF_NAME, "Presence Simulator"),
                data={},
                options={
                    CONF_ENTITIES: user_input[CONF_ENTITIES],
                    CONF_HISTORY_DAYS: int(user_input[CONF_HISTORY_DAYS]),
                    CONF_RANDOM_OFFSET_MINUTES: int(
                        user_input[CONF_RANDOM_OFFSET_MINUTES]
                    ),
                },
            )

        return self.async_show_form(
            step_id="user",
            data_schema=_schema(),
        )

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> PresenceSimulatorOptionsFlow:
        """Create the options flow."""
        return PresenceSimulatorOptionsFlow(config_entry)


class PresenceSimulatorOptionsFlow(config_entries.OptionsFlow):
    """Handle options for Presence Simulator."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Manage options."""
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    CONF_ENTITIES: user_input[CONF_ENTITIES],
                    CONF_HISTORY_DAYS: int(user_input[CONF_HISTORY_DAYS]),
                    CONF_RANDOM_OFFSET_MINUTES: int(
                        user_input[CONF_RANDOM_OFFSET_MINUTES]
                    ),
                },
            )

        return self.async_show_form(
            step_id="init",
            data_schema=_schema(dict(self._config_entry.options)),
        )
