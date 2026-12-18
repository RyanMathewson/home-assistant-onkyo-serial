"""Speaker level entities for an Onkyo receiver on RS-232."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfSoundPressure
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .client import (
    CENTER_MAX,
    CENTER_MIN,
    SUBWOOFER_MAX,
    SUBWOOFER_MIN,
    format_level,
)
from .entity import OnkyoSettingEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the subwoofer and center level entities."""
    async_add_entities(
        [
            OnkyoLevel(entry, "subwoofer_level", "SWL", SUBWOOFER_MIN, SUBWOOFER_MAX),
            OnkyoLevel(entry, "center_level", "CTL", CENTER_MIN, CENTER_MAX),
        ]
    )


class OnkyoLevel(OnkyoSettingEntity, NumberEntity):
    """A speaker level, in whole dB."""

    _attr_icon = "mdi:speaker"
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfSoundPressure.DECIBEL
    _attr_mode = NumberMode.SLIDER

    def __init__(
        self, entry: ConfigEntry, key: str, command: str, low: int, high: int
    ) -> None:
        super().__init__(entry, key)
        self._key = key
        self._command = command
        self._attr_native_min_value = low
        self._attr_native_max_value = high

    @property
    def native_value(self) -> float | None:
        return getattr(self._client, self._key)

    async def async_set_native_value(self, value: float) -> None:
        self._send(f"{self._command}{format_level(round(value))}")
