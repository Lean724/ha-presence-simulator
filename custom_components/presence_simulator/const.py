"""Constants for the Presence Simulator integration."""

from __future__ import annotations

DOMAIN = "presence_simulator"

CONF_ENTITIES = "entities"
CONF_HISTORY_DAYS = "history_days"
CONF_RANDOM_OFFSET_MINUTES = "random_offset_minutes"

DEFAULT_HISTORY_DAYS = 14
DEFAULT_RANDOM_OFFSET_MINUTES = 10

SUPPORTED_DOMAINS = ("light", "switch", "media_player", "cover")
PLATFORMS = ("switch", "binary_sensor", "sensor")
