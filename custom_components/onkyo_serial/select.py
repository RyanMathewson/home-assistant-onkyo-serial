"""Select entities for an Onkyo receiver on RS-232."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import OnkyoSettingEntity

# Option -> code. The option names are translation keys.
LATE_NIGHT = {"off": "00", "low": "01", "high": "02", "auto": "03"}
DIMMER = {"bright": "00", "dim": "01", "dark": "02"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the Late Night and dimmer entities."""
    async_add_entities(
        [
            OnkyoSelect(entry, "late_night", "LTN", LATE_NIGHT, "mdi:weather-night"),
            OnkyoSelect(
                entry,
                "dimmer",
                "DIM",
                DIMMER,
                "mdi:brightness-6",
                EntityCategory.CONFIG,
            ),
        ]
    )


class OnkyoSelect(OnkyoSettingEntity, SelectEntity):
    """A setting with a fixed list of codes."""

    def __init__(
        self,
        entry: ConfigEntry,
        key: str,
        command: str,
        codes: dict[str, str],
        icon: str,
        category: EntityCategory | None = None,
    ) -> None:
        super().__init__(entry, key)
        self._key = key
        self._command = command
        self._codes = codes
        self._options_by_code = {code: option for option, code in codes.items()}
        self._attr_options = list(codes)
        self._attr_icon = icon
        self._attr_entity_category = category

    @property
    def current_option(self) -> str | None:
        """The current option, or None for a code this list doesn't know."""
        return self._options_by_code.get(getattr(self._client, self._key))

    async def async_select_option(self, option: str) -> None:
        code = self._codes.get(option)
        if code is None:
            raise ServiceValidationError(f"Unknown option: {option}")
        self._send(f"{self._command}{code}")
