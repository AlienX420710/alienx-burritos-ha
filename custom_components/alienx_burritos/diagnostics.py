"""Diagnostics with the key and customer details removed."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant

from .coordinator import BurritoConfigEntry

TO_REDACT = {CONF_API_KEY, "customer", "note", "items"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: BurritoConfigEntry
) -> dict[str, Any]:
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "summary": async_redact_data(entry.runtime_data.data or {}, TO_REDACT),
    }
