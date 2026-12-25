"""Tests for the Tascam BD-MP4K config flow."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.tascam_bdmp4k.const import DEFAULT_PORT, DOMAIN
from custom_components.tascam_bdmp4k.protocol import TascamConnectionError
from homeassistant.config_entries import SOURCE_DHCP, SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_MAC, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.loader import async_get_dhcp

from .conftest import HOST, MAC, FakePlayer

pytestmark = pytest.mark.usefixtures("mock_setup_entry")

MANIFEST = Path(__file__).resolve().parents[1] / "custom_components" / DOMAIN / "manifest.json"
NEW_HOST = "192.0.2.21"

# What Home Assistant reports for a device on the network: address, host name and a
# MAC address without separators. Documentation address and made-up values only.
DISCOVERY = DhcpServiceInfo(ip=HOST, hostname="bd-mp4k", macaddress=MAC.replace(":", ""))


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


def test_manifest_matches_teac_mac_prefix() -> None:
    """The manifest asks for devices with TEAC's MAC address prefix only."""
    manifest = json.loads(MANIFEST.read_text())
    assert manifest["dhcp"] == [{"macaddress": "00022E*"}]


async def test_home_assistant_loads_the_dhcp_matcher(hass: HomeAssistant) -> None:
    """Home Assistant's own loader picks up the matcher from the manifest."""
    matchers = await async_get_dhcp(hass)
    assert {"domain": DOMAIN, "macaddress": "00022E*"} in matchers


async def test_dhcp_discovery(hass: HomeAssistant, player: FakePlayer) -> None:
    """A discovered player is checked, confirmed and added with its MAC address."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=DISCOVERY
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "discovery_confirm"
    assert result["description_placeholders"] == {"name": "Tascam BD-MP4K", "host": HOST}
    assert player.sent == ["!7?SST"]
    player.client.async_disconnect.assert_awaited_once()

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Tascam BD-MP4K"
    assert result["data"] == {CONF_HOST: HOST, CONF_PORT: DEFAULT_PORT, CONF_MAC: MAC}
    assert result["result"].unique_id == f"{HOST}:{DEFAULT_PORT}"


@pytest.mark.parametrize(
    ("discovery", "answer"),
    [
        # Another TEAC product that happens to answer on port 9030.
        (DISCOVERY, "!7MSTCI"),
        # Data no real discovery would send.
        (DhcpServiceInfo(ip=HOST, hostname="", macaddress="notamac"), "!7SSTPL"),
        (DhcpServiceInfo(ip="http://x", hostname="", macaddress=DISCOVERY.macaddress), "!7SSTPL"),
    ],
)
async def test_dhcp_not_a_player(
    hass: HomeAssistant, player: FakePlayer, discovery: DhcpServiceInfo, answer: str
) -> None:
    """Anything that is not a BD-MP4K is not offered."""
    player.answers["!7?SST"] = answer
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=discovery
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_tascam_player"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ("unreachable", "cannot_connect"),
        ("nack", "cannot_connect"),
        ("crash", "unknown"),
    ],
)
async def test_dhcp_no_answer(
    hass: HomeAssistant, player: FakePlayer, change: str, reason: str
) -> None:
    """A device that does not answer the status request is not offered."""
    if change == "unreachable":
        player.reachable = False
    elif change == "nack":
        del player.answers["!7?SST"]
    else:
        player.client.async_send.side_effect = RuntimeError("boom")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=DISCOVERY
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason
    player.client.async_disconnect.assert_awaited_once()


async def test_dhcp_follows_new_address(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """A player that is set up with its MAC address is followed to a new address."""
    mock_config_entry_mac.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_DHCP},
        data=DhcpServiceInfo(ip=NEW_HOST, hostname="", macaddress=MAC.replace(":", "")),
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert mock_config_entry_mac.data[CONF_HOST] == NEW_HOST
    assert mock_config_entry_mac.unique_id == f"{NEW_HOST}:{DEFAULT_PORT}"
    # A known player is recognised without contacting it.
    player.client.async_send.assert_not_awaited()


async def test_dhcp_adds_mac_to_known_player(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry: MockConfigEntry
) -> None:
    """A player set up without a MAC address gets it, so Wake-on-LAN works."""
    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=DISCOVERY
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert mock_config_entry.data == {CONF_HOST: HOST, CONF_PORT: DEFAULT_PORT, CONF_MAC: MAC}
    assert mock_config_entry.unique_id == f"{HOST}:{DEFAULT_PORT}"
    player.client.async_send.assert_not_awaited()


async def test_dhcp_known_player_unchanged(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """Seeing a known player at its known address changes nothing."""
    mock_config_entry_mac.add_to_hass(hass)
    before = dict(mock_config_entry_mac.data)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=DISCOVERY
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert dict(mock_config_entry_mac.data) == before
    player.client.async_send.assert_not_awaited()


async def test_dhcp_new_address_taken_by_other_entry(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """Following a new address keeps the unique ID if another entry already has it."""
    mock_config_entry_mac.add_to_hass(hass)
    other = MockConfigEntry(
        domain=DOMAIN,
        unique_id=f"{NEW_HOST}:{DEFAULT_PORT}",
        data={CONF_HOST: "192.0.2.22", CONF_PORT: DEFAULT_PORT, CONF_MAC: "00:11:22:33:44:66"},
    )
    other.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_DHCP},
        data=DhcpServiceInfo(ip=NEW_HOST, hostname="", macaddress=MAC.replace(":", "")),
    )
    await hass.async_block_till_done()
    assert result["reason"] == "already_configured"
    assert mock_config_entry_mac.data[CONF_HOST] == NEW_HOST
    assert mock_config_entry_mac.unique_id == f"{HOST}:{DEFAULT_PORT}"


async def test_dhcp_player_set_up_by_host_name(hass: HomeAssistant, player: FakePlayer) -> None:
    """A player set up by host name without a MAC address is not disturbed."""
    MockConfigEntry(
        domain=DOMAIN,
        unique_id=f"bd-mp4k.local:{DEFAULT_PORT}",
        data={CONF_HOST: "bd-mp4k.local", CONF_PORT: DEFAULT_PORT},
    ).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=DISCOVERY
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    player.client.async_send.assert_not_awaited()


async def test_dhcp_second_player(
    hass: HomeAssistant, player: FakePlayer, mock_config_entry_mac: MockConfigEntry
) -> None:
    """A second player next to a known one is offered as well."""
    mock_config_entry_mac.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_DHCP},
        data=DhcpServiceInfo(ip=NEW_HOST, hostname="", macaddress="00112233aa01"),
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "discovery_confirm"


async def test_dhcp_ignored_player(hass: HomeAssistant, player: FakePlayer) -> None:
    """A discovery the user chose to ignore is not offered again."""
    MockConfigEntry(
        domain=DOMAIN,
        source="ignore",
        unique_id=f"{HOST}:{DEFAULT_PORT}",
        data={},
    ).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=DISCOVERY
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    player.client.async_send.assert_not_awaited()
