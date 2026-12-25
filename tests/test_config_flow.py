"""Tests for the Tascam BD-MP4K config flow."""

from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.tascam_bdmp4k.const import DEFAULT_PORT, DOMAIN
from custom_components.tascam_bdmp4k.protocol import TascamConnectionError
from homeassistant.config_entries import SOURCE_USER, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_MAC, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .conftest import HOST, MAC, FakePlayer

pytestmark = pytest.mark.usefixtures("mock_setup_entry")

NEW_HOST = "192.0.2.21"


async def test_user_flow(hass: HomeAssistant, player: FakePlayer) -> None:
    """A manual setup tests the connection and creates an entry keyed by address."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: f" {HOST} ", CONF_MAC: "00-11-22-33-44-55"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Tascam BD-MP4K"
    assert result["data"] == {CONF_HOST: HOST, CONF_PORT: DEFAULT_PORT, CONF_MAC: MAC}
    assert result["result"].unique_id == f"{HOST}:{DEFAULT_PORT}"
    player.client.async_connect.assert_awaited_once()
    player.client.async_disconnect.assert_awaited_once()


@pytest.mark.parametrize("mac", [None, "", "   "])
async def test_user_flow_without_mac(
    hass: HomeAssistant, player: FakePlayer, mac: str | None
) -> None:
    """Leaving the MAC address out stores no MAC address."""
    user_input = {CONF_HOST: HOST, CONF_PORT: 9031}
    if mac is not None:
        user_input[CONF_MAC] = mac

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_HOST: HOST, CONF_PORT: 9031}
    assert result["result"].unique_id == f"{HOST}:9031"


async def test_user_flow_invalid_mac(hass: HomeAssistant, player: FakePlayer) -> None:
    """An invalid MAC address is shown on the form, without a connection attempt."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HOST, CONF_MAC: "not-a-mac"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_MAC: "invalid_mac"}
    player.client.async_connect.assert_not_awaited()

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HOST, CONF_MAC: MAC}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_MAC] == MAC


@pytest.mark.parametrize(
    ("side_effect", "error"),
    [
        (TascamConnectionError("refused"), "cannot_connect"),
        (RuntimeError("boom"), "unknown"),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant, player: FakePlayer, side_effect: Exception, error: str
) -> None:
    """Connection errors are shown on the form and the flow recovers afterwards."""
    player.client.async_connect.side_effect = side_effect

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    player.client.async_disconnect.assert_awaited_once()

    player.client.async_connect.side_effect = None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_already_configured(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """The same player cannot be added twice."""
    mock_config_entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    player.client.async_connect.assert_not_awaited()


@pytest.mark.parametrize(
    "host", ["http://192.0.2.20", "192.0.2.20/setup", "my player", "", "   ", "a" * 254]
)
async def test_user_flow_invalid_host(hass: HomeAssistant, player: FakePlayer, host: str) -> None:
    """Anything that is not an address or host name is refused before connecting."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: host})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_HOST: "invalid_host"}
    player.client.async_connect.assert_not_awaited()

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("host", ["player.local", "tascam-bd_mp4k", "2001:db8::20"])
async def test_user_flow_host_names(hass: HomeAssistant, player: FakePlayer, host: str) -> None:
    """Host names and IPv6 addresses are accepted."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: host})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_HOST] == host


@pytest.mark.parametrize("port", [0, -1, 65536, 70000])
async def test_user_flow_invalid_port(hass: HomeAssistant, player: FakePlayer, port: int) -> None:
    """A port outside 1-65535 is refused before connecting."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HOST, CONF_PORT: port}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_PORT: "invalid_port"}
    player.client.async_connect.assert_not_awaited()


async def _reconfigure(
    hass: HomeAssistant, entry: MockConfigEntry, user_input: dict[str, Any]
) -> ConfigFlowResult:
    """Open the reconfigure form of an entry and submit it."""
    if hass.config_entries.async_get_entry(entry.entry_id) is None:
        entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    assert result["errors"] == {}
    return await hass.config_entries.flow.async_configure(result["flow_id"], user_input)


async def test_reconfigure_address(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """A new address is tested and stored, and the unique ID follows it."""
    result = await _reconfigure(
        hass, mock_config_entry_mac, {CONF_HOST: f" {NEW_HOST} ", CONF_PORT: 9031, CONF_MAC: MAC}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry_mac.data == {CONF_HOST: NEW_HOST, CONF_PORT: 9031, CONF_MAC: MAC}
    assert mock_config_entry_mac.unique_id == f"{NEW_HOST}:9031"
    player.client.async_connect.assert_awaited_once()
    player.client.async_disconnect.assert_awaited_once()


async def test_reconfigure_mac_while_in_standby(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """With an unchanged address the player is not contacted, so it may be in standby."""
    result = await _reconfigure(
        hass,
        mock_config_entry,
        {CONF_HOST: HOST, CONF_PORT: DEFAULT_PORT, CONF_MAC: "00-11-22-33-44-55"},
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data[CONF_MAC] == MAC
    assert mock_config_entry.unique_id == f"{HOST}:{DEFAULT_PORT}"
    player.client.async_connect.assert_not_awaited()


async def test_reconfigure_removes_mac(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """Leaving the MAC address empty removes it."""
    result = await _reconfigure(
        hass, mock_config_entry_mac, {CONF_HOST: HOST, CONF_PORT: DEFAULT_PORT}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry_mac.data == {CONF_HOST: HOST, CONF_PORT: DEFAULT_PORT}


async def test_reconfigure_to_address_of_other_player(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """An address that another entry uses is refused."""
    MockConfigEntry(
        domain=DOMAIN,
        unique_id=f"{NEW_HOST}:{DEFAULT_PORT}",
        data={CONF_HOST: NEW_HOST, CONF_PORT: DEFAULT_PORT},
    ).add_to_hass(hass)
    result = await _reconfigure(
        hass, mock_config_entry, {CONF_HOST: NEW_HOST, CONF_PORT: DEFAULT_PORT}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert mock_config_entry.data[CONF_HOST] == HOST
    player.client.async_connect.assert_not_awaited()


@pytest.mark.parametrize(
    ("side_effect", "error"),
    [(TascamConnectionError("refused"), "cannot_connect"), (RuntimeError("boom"), "unknown")],
)
async def test_reconfigure_connection_errors(
    hass: HomeAssistant,
    player: FakePlayer,
    mock_config_entry: MockConfigEntry,
    side_effect: Exception,
    error: str,
) -> None:
    """A new address that does not answer changes nothing, and can be tried again."""
    player.client.async_connect.side_effect = side_effect
    user_input = {CONF_HOST: NEW_HOST, CONF_PORT: DEFAULT_PORT}
    result = await _reconfigure(hass, mock_config_entry, user_input)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    assert mock_config_entry.data[CONF_HOST] == HOST

    player.client.async_connect.side_effect = None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input)
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data[CONF_HOST] == NEW_HOST


async def test_reconfigure_invalid_input(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """The same checks apply as when adding a player."""
    result = await _reconfigure(
        hass,
        mock_config_entry,
        {CONF_HOST: "http://player/", CONF_PORT: 0, CONF_MAC: "not-a-mac"},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {
        CONF_HOST: "invalid_host",
        CONF_PORT: "invalid_port",
        CONF_MAC: "invalid_mac",
    }
    player.client.async_connect.assert_not_awaited()
