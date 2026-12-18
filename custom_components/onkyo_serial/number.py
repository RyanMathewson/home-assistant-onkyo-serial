"""Number entities for an Onkyo receiver on RS-232."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfSoundPressure
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .client import SUBWOOFER_MAX, SUBWOOFER_MIN, OnkyoClient, format_level
from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the subwoofer level entity."""
    async_add_entities([OnkyoSubwooferLevel(entry)])


class OnkyoSubwooferLevel(NumberEntity):
    """The subwoofer level, in whole dB."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "subwoofer_level"
    _attr_icon = "mdi:speaker"
    _attr_native_min_value = SUBWOOFER_MIN
    _attr_native_max_value = SUBWOOFER_MAX
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfSoundPressure.DECIBEL
    _attr_mode = NumberMode.SLIDER

    def __init__(self, entry: ConfigEntry) -> None:
        self._client: OnkyoClient = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_subwoofer_level"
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

    @property
    def native_value(self) -> float | None:
        return self._client.subwoofer_level

    async def async_set_native_value(self, value: float) -> None:
        try:
            self._client.send(f"SWL{format_level(round(value))}")
        except ConnectionError as err:
            raise HomeAssistantError(str(err)) from err
