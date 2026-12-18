"""Base for the receiver's setting entities."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .client import OnkyoClient
from .const import DOMAIN


class OnkyoSettingEntity(Entity):
    """A receiver setting, available while the receiver is on."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, entry: ConfigEntry, key: str) -> None:
        self._client: OnkyoClient = entry.runtime_data
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    async def async_added_to_hass(self) -> None:
        """Update the entity whenever the receiver's state changes."""
        self.async_on_remove(self._client.add_listener(self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Only while the receiver is on, since standby may not answer."""
        return self._client.connected and bool(self._client.power)

    def _send(self, command: str) -> None:
        try:
            self._client.send(command)
        except ConnectionError as err:
            raise HomeAssistantError(str(err)) from err
