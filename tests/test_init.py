"""Tests for setting up, polling and unloading the Tascam BD-MP4K integration."""

from __future__ import annotations

import logging
from unittest.mock import AsyncMock, call, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.tascam_bdmp4k.const import DEFAULT_PORT, DOMAIN
from custom_components.tascam_bdmp4k.coordinator import TascamCoordinator
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    CONF_HOST,
    CONF_MAC,
    CONF_PORT,
    EVENT_HOMEASSISTANT_STOP,
    STATE_OFF,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr

from .conftest import MAC, FakePlayer

MEDIA_PLAYER = "media_player.tascam_bd_mp4k"

# Several tests look at sensors that are disabled by default.
pytestmark = pytest.mark.usefixtures("entity_registry_enabled_by_default")


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


async def _unload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_and_unload(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """The entry loads, creates the device and entities, and unloads cleanly."""
    await _setup(hass, mock_config_entry)

    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, mock_config_entry.entry_id), mock_config_entry.entry_id
    )
    assert device is not None
    assert device.name == "Tascam BD-MP4K"
    assert device.model == "BD-MP4K"
    # Without a MAC address there is nothing to show.
    assert device.connections == set()

    state = hass.states.get(MEDIA_PLAYER)
    assert state.state == "playing"
    assert state.attributes["media_position"] == 4350
    assert state.attributes["media_duration"] == 7050
    assert state.attributes["media_position_updated_at"] is not None

    assert hass.states.get("sensor.tascam_bd_mp4k_disc_status").state == "disc_present"
    assert hass.states.get("sensor.tascam_bd_mp4k_playback_status").state == "playing"
    assert hass.states.get("sensor.tascam_bd_mp4k_time_elapsed").state == "4350"
    assert hass.states.get("sensor.tascam_bd_mp4k_time_remaining").state == "2700"
    assert hass.states.get("sensor.tascam_bd_mp4k_current_chapter").state == "3"
    assert hass.states.get("sensor.tascam_bd_mp4k_current_title").state == "1"
    assert hass.states.get("button.tascam_bd_mp4k_tray_open") is not None

    await _unload(hass, mock_config_entry)
    player.client.async_disconnect.assert_awaited()


async def test_device_shows_mac_address(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """The MAC address set for Wake-on-LAN is shown on the device page."""
    await _setup(hass, mock_config_entry_mac)

    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, mock_config_entry_mac.entry_id), mock_config_entry_mac.entry_id
    )
    assert device is not None
    assert device.connections == {(dr.CONNECTION_NETWORK_MAC, MAC)}

    await _unload(hass, mock_config_entry_mac)


async def test_stop_closes_connection(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """Stopping Home Assistant closes the connection while the entry stays loaded."""
    await _setup(hass, mock_config_entry)
    player.client.async_disconnect.reset_mock()

    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()

    player.client.async_disconnect.assert_awaited_once()
    assert mock_config_entry.state is ConfigEntryState.LOADED

    await _unload(hass, mock_config_entry)


async def test_stop_listener_removed_on_unload(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """After unloading, the stop event no longer reaches the integration."""
    await _setup(hass, mock_config_entry)
    await _unload(hass, mock_config_entry)
    player.client.async_disconnect.reset_mock()

    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()

    player.client.async_disconnect.assert_not_awaited()


@pytest.mark.parametrize(
    ("entry_fixture", "state"),
    [
        # With a MAC address it can be switched on, so it is off.
        ("mock_config_entry_mac", STATE_OFF),
        # Without one nothing can be done with it.
        ("mock_config_entry", STATE_UNAVAILABLE),
    ],
)
async def test_setup_while_player_is_off(
    hass: HomeAssistant,
    player: FakePlayer,
    request: pytest.FixtureRequest,
    entry_fixture: str,
    state: str,
) -> None:
    """An unreachable player still loads, instead of a failed setup."""
    mock_config_entry = request.getfixturevalue(entry_fixture)
    player.reachable = False
    await _setup(hass, mock_config_entry)

    assert hass.states.get(MEDIA_PLAYER).state == state
    assert hass.states.get("sensor.tascam_bd_mp4k_disc_status").state == STATE_UNAVAILABLE
    assert hass.states.get("button.tascam_bd_mp4k_tray_open").state == STATE_UNAVAILABLE
    # The first poll tries once, so Home Assistant does not wait for a player that is off.
    assert player.client.async_send.await_args_list == [call("!7?SST", retry=False)]
    player.client.async_disconnect.assert_not_awaited()

    await _unload(hass, mock_config_entry)


async def test_poll_recovers_after_one_failed_request(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """A dropped connection on a running player is retried before going offline."""
    await _setup(hass, mock_config_entry)
    attempts = 0
    send = player.client.async_send.side_effect

    async def fail_first_status_request(command: str, **kwargs: bool) -> str | None:
        nonlocal attempts
        if command == "!7?SST" and attempts == 0:
            attempts += 1
            player.reachable = False
            try:
                return await send(command)
            finally:
                player.reachable = True
        return await send(command)

    player.client.async_send.side_effect = fail_first_status_request
    player.client.async_disconnect.reset_mock()
    await mock_config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    assert attempts == 1
    player.client.async_disconnect.assert_awaited_once()
    assert hass.states.get(MEDIA_PLAYER).state == "playing"
    await _unload(hass, mock_config_entry)


async def test_poll_while_stopped(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """When stopped, times and chapters are not requested and show as unknown."""
    player.answers["!7?SST"] = "!7SSTST"
    await _setup(hass, mock_config_entry)

    assert hass.states.get(MEDIA_PLAYER).state == "idle"
    assert hass.states.get("sensor.tascam_bd_mp4k_playback_status").state == "stopped"
    assert hass.states.get("sensor.tascam_bd_mp4k_time_elapsed").state == STATE_UNKNOWN
    assert "!7?SET" not in player.sent

    await _unload(hass, mock_config_entry)


async def test_poll_with_unsupported_requests(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """Requests the player answers with NACK or unknown codes show as unknown."""
    player.answers["!7?SST"] = "!7SSTPP"
    player.answers["!7?MST"] = "!7MSTZZ"
    player.answers["!7?STC"] = "!7TNMUNKN"
    del player.answers["!7?SRT"]
    await _setup(hass, mock_config_entry)

    state = hass.states.get(MEDIA_PLAYER)
    assert state.state == "paused"
    assert state.attributes["media_position"] == 4350
    assert "media_duration" not in state.attributes
    assert hass.states.get("sensor.tascam_bd_mp4k_disc_status").state == STATE_UNKNOWN
    assert hass.states.get("sensor.tascam_bd_mp4k_time_remaining").state == STATE_UNKNOWN
    assert hass.states.get("sensor.tascam_bd_mp4k_current_chapter").state == STATE_UNKNOWN

    await _unload(hass, mock_config_entry)


async def test_poll_with_unknown_playback_status(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """An unknown transport code does not break the enum sensor."""
    player.answers["!7?SST"] = "!7SSTZZ"
    await _setup(hass, mock_config_entry)

    assert hass.states.get(MEDIA_PLAYER).state == "idle"
    assert hass.states.get("sensor.tascam_bd_mp4k_playback_status").state == STATE_UNKNOWN

    await _unload(hass, mock_config_entry)


async def test_connection_lost_during_poll(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """Losing the connection halfway keeps what was already read."""
    player.failing.add("!7?MST")
    await _setup(hass, mock_config_entry)

    assert hass.states.get(MEDIA_PLAYER).state == "playing"
    assert hass.states.get("sensor.tascam_bd_mp4k_disc_status").state == STATE_UNKNOWN
    assert hass.states.get("sensor.tascam_bd_mp4k_time_elapsed").state == STATE_UNKNOWN

    await _unload(hass, mock_config_entry)


async def test_push_notifications(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """Status notifications pushed by the player update the entities right away."""
    await _setup(hass, mock_config_entry)
    assert player.notify is not None

    player.answers["!7?SST"] = "!7SSTPP"
    player.notify("!7SSTPP")
    assert hass.states.get(MEDIA_PLAYER).state == "paused"
    await hass.async_block_till_done()
    assert hass.states.get("sensor.tascam_bd_mp4k_playback_status").state == "paused"

    player.answers["!7?MST"] = "!7MSTTO"
    player.notify("!7MSTTO")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.tascam_bd_mp4k_disc_status").state == "tray_open"

    player.notify("!7MSTZZ")
    player.notify("!7SSTZZ")
    player.notify("!7TNM0004")
    await hass.async_block_till_done()

    await _unload(hass, mock_config_entry)


async def test_offline_player_is_polled_once(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """A player in standby gets one connection attempt per poll, without retries."""
    player.reachable = False
    await _setup(hass, mock_config_entry_mac)
    coordinator = mock_config_entry_mac.runtime_data
    player.client.async_send.reset_mock()
    player.client.async_disconnect.reset_mock()

    await coordinator.async_refresh()
    assert player.client.async_send.await_args_list == [call("!7?SST", retry=False)]
    player.client.async_disconnect.assert_not_awaited()
    assert hass.states.get(MEDIA_PLAYER).state == STATE_OFF

    # Once the player is back, the next poll picks it up straight away.
    player.reachable = True
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(MEDIA_PLAYER).state == "playing"

    await _unload(hass, mock_config_entry_mac)


async def test_unchanged_notifications_are_ignored(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """Notifications that repeat the current state cause no state writes."""
    await _setup(hass, mock_config_entry)
    coordinator = mock_config_entry.runtime_data
    assert player.notify is not None

    with patch.object(
        coordinator, "async_set_updated_data", wraps=coordinator.async_set_updated_data
    ) as set_data:
        player.notify("!7SSTPL")
        player.notify("!7MSTCI")
        player.notify("!7TN0003")
        player.notify("!7GNMX0001")
        set_data.assert_not_called()

        player.answers["!7?SST"] = "!7SSTPP"
        player.notify("!7SSTPP")
        set_data.assert_called_once()
    await hass.async_block_till_done()

    await _unload(hass, mock_config_entry)


async def test_unanswered_status_keeps_last_known(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """A status request the player does not answer keeps the last known values."""
    await _setup(hass, mock_config_entry)
    del player.answers["!7?SST"]
    del player.answers["!7?MST"]

    await mock_config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(MEDIA_PLAYER).state == "playing"
    assert hass.states.get("sensor.tascam_bd_mp4k_disc_status").state == "disc_present"
    assert hass.states.get("sensor.tascam_bd_mp4k_time_elapsed").state == "4350"

    await _unload(hass, mock_config_entry)


async def test_firmware_chapter_and_title_format(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """Chapter and title are read in the form the player actually sends."""
    player.answers["!7?STC"] = "!7TN0004"
    player.answers["!7?SGN"] = "!7GNMX0002"
    await _setup(hass, mock_config_entry)

    assert hass.states.get("sensor.tascam_bd_mp4k_current_chapter").state == "4"
    assert hass.states.get("sensor.tascam_bd_mp4k_current_title").state == "2"

    await _unload(hass, mock_config_entry)


async def test_push_chapter_title_and_disc(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """Chapter, title and disc notifications update the sensors without a poll."""
    await _setup(hass, mock_config_entry)
    coordinator = mock_config_entry.runtime_data
    assert player.notify is not None

    with patch.object(coordinator, "async_request_refresh", new=AsyncMock()) as refresh:
        player.notify("!7TN0005")
        player.notify("!7GNMXUNKN")
        player.notify("!7MSTLD")
        # Total chapter and title counts are not shown and need no refresh.
        player.notify("!7TT0002")
        player.notify("!7TGNX0012")
        await hass.async_block_till_done()
        refresh.assert_not_called()

    assert hass.states.get("sensor.tascam_bd_mp4k_current_chapter").state == "5"
    assert hass.states.get("sensor.tascam_bd_mp4k_current_title").state == STATE_UNKNOWN
    assert hass.states.get("sensor.tascam_bd_mp4k_disc_status").state == "loading"

    await _unload(hass, mock_config_entry)


async def test_availability_is_logged_once(
    hass: HomeAssistant,
    player: FakePlayer,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The log says once that the player is gone and once that it is back."""
    caplog.set_level(logging.INFO, logger="custom_components.tascam_bdmp4k")
    gone = "Tascam BD-MP4K is in standby or cannot be reached"
    back = "Tascam BD-MP4K is back online"
    await _setup(hass, mock_config_entry)
    coordinator = mock_config_entry.runtime_data
    # A player that is there from the start is nothing to report.
    assert gone not in caplog.text
    assert back not in caplog.text

    player.reachable = False
    for _ in range(3):
        await coordinator.async_refresh()
    assert caplog.text.count(gone) == 1
    assert back not in caplog.text

    player.reachable = True
    for _ in range(3):
        await coordinator.async_refresh()
    assert caplog.text.count(gone) == 1
    assert caplog.text.count(back) == 1

    await _unload(hass, mock_config_entry)


async def test_notification_brings_player_back(
    hass: HomeAssistant,
    player: FakePlayer,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A notification from a player that seemed gone makes it available again."""
    caplog.set_level(logging.INFO, logger="custom_components.tascam_bdmp4k")
    player.reachable = False
    await _setup(hass, mock_config_entry)
    assert hass.states.get(MEDIA_PLAYER).state == STATE_UNAVAILABLE
    assert player.notify is not None

    player.reachable = True
    player.notify("!7SSTPL")
    assert hass.states.get(MEDIA_PLAYER).state == "playing"
    assert caplog.text.count("Tascam BD-MP4K is back online") == 1
    await hass.async_block_till_done()

    await _unload(hass, mock_config_entry)


async def test_notification_before_the_first_poll(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """A notification that arrives before there is any state is ignored."""
    mock_config_entry.add_to_hass(hass)
    coordinator = TascamCoordinator(hass, mock_config_entry, player.client)
    assert player.notify is not None

    player.notify("!7SSTPL")
    assert coordinator.data is None


async def test_unknown_notification_requests_a_refresh(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """A notification the integration does not know triggers a poll."""
    await _setup(hass, mock_config_entry)
    coordinator = mock_config_entry.runtime_data
    assert player.notify is not None

    with patch.object(coordinator, "async_request_refresh", new=AsyncMock()) as refresh:
        player.notify("!7XYZ01")
        await hass.async_block_till_done()
        refresh.assert_awaited_once()

    await _unload(hass, mock_config_entry)


async def test_request_without_an_answer(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """A request that is acknowledged without an answer keeps the last known status."""
    await _setup(hass, mock_config_entry)
    player.client.async_send.side_effect = None
    player.client.async_send.return_value = None

    await mock_config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(MEDIA_PLAYER).state == "playing"

    await _unload(hass, mock_config_entry)


async def test_reconfigure_running_player(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    player: FakePlayer,
    mock_config_entry_mac: MockConfigEntry,
) -> None:
    """Changing a running player frees its client slot, reloads and updates the device."""
    new_mac = "00:11:22:33:44:66"
    await _setup(hass, mock_config_entry_mac)
    player.client.reset_mock()

    result = await mock_config_entry_mac.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.0.2.21", CONF_PORT: DEFAULT_PORT, CONF_MAC: new_mac}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"

    # The running connection is closed before the new address is tried.
    calls = [name for name, _, _ in player.client.mock_calls]
    assert calls.index("async_disconnect") < calls.index("async_connect")
    assert mock_config_entry_mac.state is ConfigEntryState.LOADED
    assert hass.states.get(MEDIA_PLAYER).state == "playing"

    (device,) = dr.async_entries_for_config_entry(device_registry, mock_config_entry_mac.entry_id)
    assert device.connections == {(dr.CONNECTION_NETWORK_MAC, new_mac)}

    await _unload(hass, mock_config_entry_mac)
