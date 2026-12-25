"""Base entity for the Tascam BD-MP4K integration."""

from __future__ import annotations

import logging

from homeassistant.const import CONF_MAC
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CMD_POWER_OFF, DEFAULT_NAME, DOMAIN, MANUFACTURER, MODEL
from .coordinator import TascamCoordinator
from .protocol import TascamBusyError, TascamError, TascamNackError

_LOGGER = logging.getLogger(__name__)


class TascamEntity(CoordinatorEntity[TascamCoordinator]):
    """Base class for all Tascam BD-MP4K entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TascamCoordinator, key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=DEFAULT_NAME,
            manufacturer=MANUFACTURER,
            model=MODEL,
        )
        # The MAC address, when set for Wake-on-LAN, is shown on the device page. It
        # was validated and normalized to aa:bb:cc:dd:ee:ff in the config flow.
        if mac := entry.data.get(CONF_MAC):
            self._attr_device_info["connections"] = {(CONNECTION_NETWORK_MAC, mac)}

    @property
    def available(self) -> bool:
        """Return True if the device responded to the last poll."""
        return super().available and self.coordinator.data.available

    async def _async_send_command(self, command: str) -> None:
        """Send a command and refresh the state.

        A command that fails raises a translated error, so whoever pressed the button
        sees why and an automation does not carry on as if it worked.
        """
        try:
            await self.coordinator.client.async_send(command)
        except TascamError as err:
            _LOGGER.debug("Command %s failed: %s", command, err)
            # Refresh in the background: with an unreachable player this takes a
            # while, and the error should not have to wait for it.
            self.coordinator.config_entry.async_create_task(
                self.hass, self.coordinator.async_request_refresh()
            )
            if isinstance(err, TascamBusyError):
                key = "player_busy"
            elif isinstance(err, TascamNackError):
                key = "command_refused"
            elif command == CMD_POWER_OFF:
                # A player that cannot be reached is off already, or it dropped the
                # connection on its way to standby: just what was asked for.
                return
            else:
                key = "player_unreachable"
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key=key) from err
        await self.coordinator.async_request_refresh()
