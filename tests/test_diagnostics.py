"""Tests for the Tascam BD-MP4K diagnostics."""

from __future__ import annotations

from pytest_homeassistant.common import MockConfigEntry

from custom_components.tascam_bdmp4k.diagnostics import async_get_config_entry_diagnostics
from homeassistant.core import HomeAssistant
from homeassistant.helpers.json import json_dumps

from .conftest import HOST, MAC, FakePlayer


async def test_diagnostics(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """The file helps with debugging and says nothing about someone's network."""
    player.answers["!7?MST"] = "!7MSTZZ"  # a code the integration does not know
    mock_config_entry_mac.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry_mac.entry_id)
    await hass.async_block_till_done()

    diagnostics = await async_get_config_entry_diagnostics(hass, mock_config_entry_mac)
    assert diagnostics["entry_data"] == {
        "host": "**REDACTED**",
        "port": 9030,
        "mac": "**REDACTED**",
    }
    assert diagnostics["connected"] is True
    assert diagnostics["last_update_success"] is True
    assert diagnostics["state"]["playback_status"] == "playing"
    assert diagnostics["state"]["disc_status"] is None
    assert diagnostics["state"]["raw"] == {"status": "PL", "disc": "ZZ"}

    # Home Assistant has to be able to write it to a file.
    text = json_dumps(diagnostics)
    assert HOST not in text
    assert MAC not in text

    assert await hass.config_entries.async_unload(mock_config_entry_mac.entry_id)
    await hass.async_block_till_done()
