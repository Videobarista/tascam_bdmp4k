"""Config flow for the Tascam BD-MP4K integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
)
from homeassistant.const import CONF_HOST, CONF_MAC, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr

from .const import DEFAULT_NAME, DEFAULT_PORT, DOMAIN
from .protocol import TascamClient, TascamError
from .wol import normalize_mac

_LOGGER = logging.getLogger(__name__)

MAX_HOST_LENGTH = 253  # longest valid DNS name

# The same fields for adding a player and for changing one afterwards.
PLAYER_SCHEMA = vol.Schema(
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


def validate_input(user_input: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """Return the entry data for what was filled in, and the errors per field."""
    errors: dict[str, str] = {}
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
    return data, errors


async def async_test_connection(host: str, port: int) -> str | None:
    """Connect to the player once; return the error to show, or None if it worked."""
    client = TascamClient(host, port)
    try:
        await client.async_connect()
    except TascamError as err:
        _LOGGER.debug("Cannot connect to %s:%s: %s", host, port, err)
        return "cannot_connect"
    except Exception:
        _LOGGER.exception("Unexpected error while connecting to %s:%s", host, port)
        return "unknown"
    finally:
        await client.async_disconnect()
    return None


class TascamConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Tascam BD-MP4K."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle a manual setup: address, port and optional MAC address."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = validate_input(user_input)
            if not errors:
                host, port = data[CONF_HOST], data[CONF_PORT]
                await self.async_set_unique_id(f"{host}:{port}")
                self._abort_if_unique_id_configured()

                if (error := await async_test_connection(host, port)) is None:
                    return self.async_create_entry(title=DEFAULT_NAME, data=data)
                errors["base"] = error

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(PLAYER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address, port or MAC address of a player that is already set up."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = validate_input(user_input)
            if not errors:
                host, port = data[CONF_HOST], data[CONF_PORT]
                # Only a new address is tested, so the MAC address can also be changed
                # while the player is in standby.
                if (host, port) != (entry.data[CONF_HOST], entry.data[CONF_PORT]):
                    self._async_abort_entries_match({CONF_HOST: host, CONF_PORT: port})
                    if entry.state is ConfigEntryState.LOADED:
                        # The new address may lead to the same player, which accepts one
                        # client at a time. If the test fails, the next poll reconnects.
                        await entry.runtime_data.client.async_disconnect()
                    if error := await async_test_connection(host, port):
                        errors["base"] = error
                if not errors:
                    self._async_remove_old_mac(entry, data.get(CONF_MAC))
                    return self.async_update_reload_and_abort(
                        entry, unique_id=f"{host}:{port}", data=data
                    )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                PLAYER_SCHEMA, entry.data if user_input is None else user_input
            ),
            errors=errors,
        )

    @callback
    def _async_remove_old_mac(self, entry: ConfigEntry, new_mac: str | None) -> None:
        """Take a replaced MAC address off the device page.

        Home Assistant only ever adds connections to a device by itself.
        """
        old_mac = entry.data.get(CONF_MAC)
        if old_mac is None or old_mac == new_mac:
            return
        registry = dr.async_get(self.hass)
        for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
            registry.async_update_device(
                device.id,
                new_connections=device.connections - {(dr.CONNECTION_NETWORK_MAC, old_mac)},
            )
