"""Tests for the Tascam BD-MP4K media player and button entities."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.tascam_bdmp4k.const import DOMAIN
from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, SERVICE_PRESS
from homeassistant.components.media_player import (
    DOMAIN as MEDIA_PLAYER_DOMAIN,
    MediaPlayerEntityFeature,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_SUPPORTED_FEATURES,
    SERVICE_MEDIA_NEXT_TRACK,
    SERVICE_MEDIA_PAUSE,
    SERVICE_MEDIA_PLAY,
    SERVICE_MEDIA_PREVIOUS_TRACK,
    SERVICE_MEDIA_STOP,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    EntityCategory,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .conftest import MAC, FakePlayer

MEDIA_PLAYER = "media_player.tascam_bd_mp4k"


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


async def _unload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("service", "command"),
    [
        (SERVICE_MEDIA_PLAY, "!7PLY"),
        (SERVICE_MEDIA_PAUSE, "!7PAS"),
        (SERVICE_MEDIA_STOP, "!7STP"),
        (SERVICE_MEDIA_NEXT_TRACK, "!7SKPNX"),
        (SERVICE_MEDIA_PREVIOUS_TRACK, "!7SKPPV"),
        (SERVICE_TURN_OFF, "!7PWR00"),
    ],
)
async def test_media_player_commands(
    hass: HomeAssistant,
    player: FakePlayer,
    mock_config_entry: MockConfigEntry,
    service: str,
    command: str,
) -> None:
    """Media player actions send the matching protocol command."""
    await _setup(hass, mock_config_entry)

    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN, service, {ATTR_ENTITY_ID: MEDIA_PLAYER}, blocking=True
    )
    assert command in player.sent

    await _unload(hass, mock_config_entry)


async def test_turn_on_with_wake_on_lan(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """With a MAC address the player can be switched on with a magic packet."""
    player.reachable = False
    await _setup(hass, mock_config_entry_mac)

    state = hass.states.get(MEDIA_PLAYER)
    assert state.attributes[ATTR_SUPPORTED_FEATURES] & MediaPlayerEntityFeature.TURN_ON

    with patch(
        "custom_components.tascam_bdmp4k.media_player.async_send_magic_packet",
        new=AsyncMock(),
    ) as send_magic_packet:
        await hass.services.async_call(
            MEDIA_PLAYER_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: MEDIA_PLAYER}, blocking=True
        )
    send_magic_packet.assert_awaited_once_with(hass, MAC)

    await _unload(hass, mock_config_entry_mac)


async def test_turn_on_not_offered_without_mac(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """Without a MAC address there is no way to switch the player on."""
    await _setup(hass, mock_config_entry)

    state = hass.states.get(MEDIA_PLAYER)
    assert not state.attributes[ATTR_SUPPORTED_FEATURES] & MediaPlayerEntityFeature.TURN_ON

    await _unload(hass, mock_config_entry)


@pytest.mark.parametrize(
    ("entity_id", "command"),
    [
        ("button.tascam_bd_mp4k_tray_open", "!7OPCOP"),
        ("button.tascam_bd_mp4k_arrow_up", "!7OSD3"),
        ("button.tascam_bd_mp4k_arrow_down", "!7OSD4"),
        ("button.tascam_bd_mp4k_arrow_left", "!7OSD1"),
        ("button.tascam_bd_mp4k_arrow_right", "!7OSD2"),
        ("button.tascam_bd_mp4k_tray_close", "!7OPCCL"),
        ("button.tascam_bd_mp4k_menu_home", "!7HOM"),
        ("button.tascam_bd_mp4k_mute_on", "!7MUT00"),
        ("button.tascam_bd_mp4k_power_off_standby", "!7PWR00"),
    ],
)
@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_buttons(
    hass: HomeAssistant,
    player: FakePlayer,
    mock_config_entry: MockConfigEntry,
    entity_id: str,
    command: str,
) -> None:
    """Pressing a button sends its protocol command."""
    await _setup(hass, mock_config_entry)

    await hass.services.async_call(
        BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True
    )
    assert command in player.sent

    await _unload(hass, mock_config_entry)


@pytest.mark.parametrize(
    ("domain", "service", "entity_id", "command"),
    [
        (MEDIA_PLAYER_DOMAIN, SERVICE_MEDIA_PAUSE, MEDIA_PLAYER, "!7PAS"),
        (BUTTON_DOMAIN, SERVICE_PRESS, "button.tascam_bd_mp4k_tray_open", "!7OPCOP"),
    ],
)
@pytest.mark.parametrize(
    ("problem", "translation_key"),
    [
        ("failing", "player_unreachable"),
        ("refusing", "command_refused"),
        ("busy", "player_busy"),
    ],
)
async def test_failed_command_raises(
    hass: HomeAssistant,
    player: FakePlayer,
    mock_config_entry: MockConfigEntry,
    domain: str,
    service: str,
    entity_id: str,
    command: str,
    problem: str,
    translation_key: str,
) -> None:
    """A command that fails tells the user why, and the state is refreshed."""
    await _setup(hass, mock_config_entry)
    getattr(player, problem).add(command)
    player.answers["!7?SST"] = "!7SSTPP"

    with pytest.raises(HomeAssistantError) as error:
        await hass.services.async_call(domain, service, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    assert error.value.translation_domain == DOMAIN
    assert error.value.translation_key == translation_key
    # The message comes from the translations.
    assert str(error.value).startswith("The player")

    await hass.async_block_till_done()
    assert hass.states.get(MEDIA_PLAYER).state == "paused"

    await _unload(hass, mock_config_entry)


async def test_command_while_off_raises(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """Playing on a player in standby fails with a clear message."""
    player.reachable = False
    await _setup(hass, mock_config_entry_mac)

    with pytest.raises(HomeAssistantError) as error:
        await hass.services.async_call(
            MEDIA_PLAYER_DOMAIN, SERVICE_MEDIA_PLAY, {ATTR_ENTITY_ID: MEDIA_PLAYER}, blocking=True
        )
    assert error.value.translation_key == "player_unreachable"

    await _unload(hass, mock_config_entry_mac)


async def test_turn_off_while_off(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """Switching off a player that is already off is not an error."""
    player.reachable = False
    await _setup(hass, mock_config_entry_mac)

    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: MEDIA_PLAYER}, blocking=True
    )
    assert hass.states.get(MEDIA_PLAYER).state == STATE_OFF

    await _unload(hass, mock_config_entry_mac)


async def test_turn_off_drops_the_connection(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """A player that goes to standby without replying has done what was asked."""
    await _setup(hass, mock_config_entry_mac)
    assert hass.states.get(MEDIA_PLAYER).state == "playing"
    player.reachable = False

    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: MEDIA_PLAYER}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get(MEDIA_PLAYER).state == STATE_OFF

    await _unload(hass, mock_config_entry_mac)


async def test_turn_off_refused(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """A player that refuses to go to standby is still an error."""
    await _setup(hass, mock_config_entry)
    player.refusing.add("!7PWR00")

    with pytest.raises(HomeAssistantError) as error:
        await hass.services.async_call(
            MEDIA_PLAYER_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: MEDIA_PLAYER}, blocking=True
        )
    assert error.value.translation_key == "command_refused"

    await _unload(hass, mock_config_entry)


async def test_wake_on_lan_failure_raises(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """A magic packet that cannot be sent is reported with the reason."""
    await _setup(hass, mock_config_entry_mac)

    with (
        patch(
            "custom_components.tascam_bdmp4k.media_player.async_send_magic_packet",
            new=AsyncMock(side_effect=OSError("Network is unreachable")),
        ),
        pytest.raises(HomeAssistantError) as error,
    ):
        await hass.services.async_call(
            MEDIA_PLAYER_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: MEDIA_PLAYER}, blocking=True
        )
    assert error.value.translation_key == "wake_on_lan_failed"
    assert "Network is unreachable" in str(error.value)

    await _unload(hass, mock_config_entry_mac)


async def test_turn_on_without_mac_raises(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """Even when called directly, power on without a MAC address is an error."""
    await _setup(hass, mock_config_entry)
    entity = hass.data["entity_components"][MEDIA_PLAYER_DOMAIN].get_entity(MEDIA_PLAYER)

    with pytest.raises(HomeAssistantError) as error:
        await entity.async_turn_on()
    assert error.value.translation_key == "no_mac_address"

    await _unload(hass, mock_config_entry)


async def test_entity_registry_defaults(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    player: FakePlayer,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Noisy, duplicate and rarely used entities are off by default."""
    await _setup(hass, mock_config_entry)
    entries = er.async_entries_for_config_entry(entity_registry, mock_config_entry.entry_id)
    assert len(entries) == 24

    disabled = {entry.entity_id for entry in entries if entry.disabled_by is not None}
    assert disabled == {
        "button.tascam_bd_mp4k_display_info",
        "button.tascam_bd_mp4k_menu_setup",
        "button.tascam_bd_mp4k_power_off_standby",
        "sensor.tascam_bd_mp4k_current_title",
        "sensor.tascam_bd_mp4k_time_elapsed",
    }
    categories = {
        entry.entity_id: entry.entity_category
        for entry in entries
        if entry.entity_category is not None
    }
    assert categories == {
        "button.tascam_bd_mp4k_menu_setup": EntityCategory.CONFIG,
        "sensor.tascam_bd_mp4k_playback_status": EntityCategory.DIAGNOSTIC,
    }

    await _unload(hass, mock_config_entry)
