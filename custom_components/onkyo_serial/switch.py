"""Switch entities for an Onkyo receiver on RS-232."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import OnkyoSettingEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the Re-EQ entity."""
    async_add_entities([OnkyoReEq(entry)])


class OnkyoReEq(OnkyoSettingEntity, SwitchEntity):
    """Re-EQ, which softens harsh movie soundtracks."""

    _attr_icon = "mdi:tune-vertical"

    def __init__(self, entry: ConfigEntry) -> None:
        super().__init__(entry, "re_eq")

    @property
    def is_on(self) -> bool | None:
        return self._client.re_eq

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._send("RAS01")

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._send("RAS00")
