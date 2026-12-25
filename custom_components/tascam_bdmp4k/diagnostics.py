"""Diagnostics for the Tascam BD-MP4K integration."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_MAC
from homeassistant.core import HomeAssistant

from .coordinator import TascamConfigEntry

# Diagnostics end up in public issue reports, so nothing in them may point at someone's
# network or player.
TO_REDACT = {CONF_HOST, CONF_MAC}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: TascamConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry.

    The state includes the raw status codes, so a code the integration does not know yet
    can be read from the file.
    """
    coordinator = entry.runtime_data
    return {
        "entry_data": async_redact_data(entry.data, TO_REDACT),
        "connected": coordinator.client.connected,
        "last_update_success": coordinator.last_update_success,
        "state": asdict(coordinator.data),
    }
