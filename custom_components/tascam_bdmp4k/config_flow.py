"""Config flow for the Tascam BD-MP4K integration."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_MAC, CONF_PORT
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.util.network import is_ip_address

from .const import DEFAULT_NAME, DEFAULT_PORT, DOMAIN, REQ_STATUS
from .protocol import TascamClient, TascamError
from .wol import normalize_mac

_LOGGER = logging.getLogger(__name__)

MAX_HOST_LENGTH = 253  # longest valid DNS name

# A BD-MP4K answers the status request with "!7SST" and a two letter status code.
STATUS_ANSWER = REQ_STATUS.replace("?", "")

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Optional(CONF_PORT, default=DEFAULT_PORT): int,
        vol.Optional(CONF_MAC): str,
    }
)


def valid_host(host: str) -> bool:
    """Return True for something that can be an IP address or host name.

    Spaces, slashes and the like point at a URL or a typo, not at the player.
    IPv6 addresses (with colons) are allowed.
    """
    if not host or len(host) > MAX_HOST_LENGTH:
        return False
    return all(char.isascii() and (char.isalnum() or char in ".-_:") for char in host)


def valid_port(port: int) -> bool:
    """Return True for a usable TCP port."""
    return 1 <= port <= 65535


class TascamConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Tascam BD-MP4K."""

    VERSION = 1

    def __init__(self) -> None:
        """Start without a discovered player."""
        self._discovered: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle a manual setup: address, port and optional MAC address."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]
            data: dict[str, Any] = {CONF_HOST: host, CONF_PORT: port}

            if not valid_host(host):
                errors[CONF_HOST] = "invalid_host"
            if not valid_port(port):
                errors[CONF_PORT] = "invalid_port"
            if raw_mac := user_input.get(CONF_MAC, "").strip():
                if (mac := normalize_mac(raw_mac)) is None:
                    errors[CONF_MAC] = "invalid_mac"
                else:
                    data[CONF_MAC] = mac

            if not errors:
                await self.async_set_unique_id(f"{host}:{port}")
                self._abort_if_unique_id_configured()

                client = TascamClient(host, port)
                try:
                    await client.async_connect()
                except TascamError as err:
                    _LOGGER.debug("Cannot connect to %s:%s: %s", host, port, err)
                    errors["base"] = "cannot_connect"
                except Exception:
                    _LOGGER.exception("Unexpected error while connecting to %s:%s", host, port)
                    errors["base"] = "unknown"
                else:
                    return self.async_create_entry(title=DEFAULT_NAME, data=data)
                finally:
                    await client.async_disconnect()

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(STEP_USER_DATA_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        """Handle a device that Home Assistant found on the local network.

        The manifest matches TEAC's MAC address prefix, which also covers other TEAC,
        Tascam and Esoteric products. A player that is already set up is recognised
        without contacting it; anything else is only offered after it answers a
        BD-MP4K status request.
        """
        host = discovery_info.ip
        mac = normalize_mac(discovery_info.macaddress)
        if mac is None or not valid_host(host):
            return self.async_abort(reason="not_tascam_player")

        entries = self._async_current_entries(include_ignore=False)
        for entry in entries:
            if entry.data.get(CONF_MAC) == mac:
                # A known player on a new address: follow it.
                self._async_update_known_player(entry, {CONF_HOST: host})
                return self.async_abort(reason="already_configured")
            if entry.data[CONF_HOST] == host:
                # A known player without a MAC address: store it for Wake-on-LAN.
                self._async_update_known_player(entry, {CONF_MAC: mac})
                return self.async_abort(reason="already_configured")
        for entry in entries:
            if CONF_MAC not in entry.data and not is_ip_address(entry.data[CONF_HOST]):
                # Set up by host name and without a MAC address, so this may well be
                # the same player. Testing it would compete for the player's single
                # client slot, so leave it alone.
                return self.async_abort(reason="already_configured")

        await self.async_set_unique_id(f"{host}:{DEFAULT_PORT}")
        self._abort_if_unique_id_configured()

        client = TascamClient(host, DEFAULT_PORT)
        try:
            answer = await client.async_send(REQ_STATUS)
        except TascamError as err:
            _LOGGER.debug("No BD-MP4K answer from discovered %s: %s", host, err)
            return self.async_abort(reason="cannot_connect")
        except Exception:
            _LOGGER.exception("Unexpected error while checking discovered %s", host)
            return self.async_abort(reason="unknown")
        finally:
            await client.async_disconnect()
        if answer is None or not answer.startswith(STATUS_ANSWER):
            _LOGGER.debug("Discovered %s is not a BD-MP4K: %s", host, answer)
            return self.async_abort(reason="not_tascam_player")

        self._discovered = {CONF_HOST: host, CONF_PORT: DEFAULT_PORT, CONF_MAC: mac}
        self.context["title_placeholders"] = {"name": DEFAULT_NAME, "host": host}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask whether to add the discovered player."""
        if user_input is not None:
            return self.async_create_entry(title=DEFAULT_NAME, data=self._discovered)
        self._set_confirm_only()
        return self.async_show_form(
            step_id="discovery_confirm",
            description_placeholders={
                "name": DEFAULT_NAME,
                "host": self._discovered[CONF_HOST],
            },
        )

    def _async_update_known_player(self, entry: ConfigEntry, changes: Mapping[str, Any]) -> None:
        """Store what discovery learned about a player that is already set up."""
        data = {**entry.data, **changes}
        if data == dict(entry.data):
            return
        unique_id = f"{data[CONF_HOST]}:{data[CONF_PORT]}"
        if self.hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, unique_id):
            # Another entry already uses this address; keep the old unique ID.
            unique_id = entry.unique_id
        _LOGGER.debug("Discovery updated the address or MAC address of %s", entry.title)
        self.hass.config_entries.async_update_entry(entry, data=data, unique_id=unique_id)
        self.hass.config_entries.async_schedule_reload(entry.entry_id)
