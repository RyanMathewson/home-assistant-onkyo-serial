"""Media player entity for an Onkyo receiver on RS-232."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_platform
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .client import OnkyoClient
from .const import (
    CONF_MODEL,
    CONF_SOUND_MODES,
    CONF_SOURCES,
    CONF_VOLUME_MAX_RAW,
    CONF_VOLUME_ZERO_DB_RAW,
    DEFAULT_SOUND_MODES,
    DEFAULT_SOURCES,
    DEFAULT_VOLUME_MAX_RAW,
    DEFAULT_VOLUME_ZERO_DB_RAW,
    DOMAIN,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the receiver entity and its send_command action."""
    async_add_entities([OnkyoReceiver(entry)])
    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        "send_command",
        {
            vol.Required("command"): vol.All(
                cv.string, vol.Match(r"^[A-Z0-9]{3}[A-Za-z0-9/-]{1,10}$")
            )
        },
        "async_send_command",
    )


class OnkyoReceiver(MediaPlayerEntity):
    """An Onkyo receiver whose state comes from its serial port."""

    _attr_should_poll = False
    _attr_name = "Onkyo Receiver"
    _attr_device_class = MediaPlayerDeviceClass.RECEIVER
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_MUTE
        | MediaPlayerEntityFeature.SELECT_SOURCE
        | MediaPlayerEntityFeature.SELECT_SOUND_MODE
    )

    def __init__(self, entry: ConfigEntry) -> None:
        options = entry.options
        self._client: OnkyoClient = entry.runtime_data
        self._sources: dict[str, str] = options.get(CONF_SOURCES, DEFAULT_SOURCES)
        self._sound_modes: dict[str, str] = options.get(
            CONF_SOUND_MODES, DEFAULT_SOUND_MODES
        )
        self._source_codes = {name: code for code, name in self._sources.items()}
        self._mode_codes = {name: code for code, name in self._sound_modes.items()}
        self._volume_max_raw: int = options.get(
            CONF_VOLUME_MAX_RAW, DEFAULT_VOLUME_MAX_RAW
        )
        self._volume_zero_db_raw: int = options.get(
            CONF_VOLUME_ZERO_DB_RAW, DEFAULT_VOLUME_ZERO_DB_RAW
        )
        self._attr_source_list = list(self._sources.values())
        self._attr_sound_mode_list = list(self._sound_modes.values())
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            manufacturer="Onkyo",
            model=entry.data.get(CONF_MODEL) or None,
            name="Onkyo Receiver",
        )

    async def async_added_to_hass(self) -> None:
        """Update the entity whenever the receiver's state changes."""
        self.async_on_remove(self._client.add_listener(self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return self._client.connected

    @property
    def state(self) -> MediaPlayerState | None:
        if self._client.power is None:
            return None
        return MediaPlayerState.ON if self._client.power else MediaPlayerState.OFF

    @property
    def volume_level(self) -> float | None:
        if self._client.volume_raw is None:
            return None
        return min(self._client.volume_raw / self._volume_max_raw, 1.0)

    @property
    def is_volume_muted(self) -> bool | None:
        return self._client.muted

    @property
    def source(self) -> str | None:
        code = self._client.source_code
        if code is None:
            return None
        return self._sources.get(code, code)

    @property
    def sound_mode(self) -> str | None:
        code = self._client.listening_mode
        if code is None:
            return None
        return self._sound_modes.get(code, code)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        raw = self._client.volume_raw
        return {
            "receiver_volume": (
                None if raw is None else f"{raw - self._volume_zero_db_raw:+.1f} dB"
            ),
            "volume_raw": raw,
            "source_code": self._client.source_code,
            "listening_mode_code": self._client.listening_mode,
        }

    def _send(self, command: str) -> None:
        try:
            self._client.send(command)
        except ConnectionError as err:
            raise HomeAssistantError(str(err)) from err

    async def async_turn_on(self) -> None:
        self._send("PWR01")

    async def async_turn_off(self) -> None:
        self._send("PWR00")

    async def async_volume_up(self) -> None:
        self._send("MVLUP")

    async def async_volume_down(self) -> None:
        self._send("MVLDOWN")

    async def async_set_volume_level(self, volume: float) -> None:
        self._send(f"MVL{round(volume * self._volume_max_raw):02X}")

    async def async_mute_volume(self, mute: bool) -> None:
        self._send("AMT01" if mute else "AMT00")

    async def async_select_source(self, source: str) -> None:
        code = self._source_codes.get(source)
        if code is None:
            raise ServiceValidationError(f"Unknown input: {source}")
        self._send(f"SLI{code}")

    async def async_select_sound_mode(self, sound_mode: str) -> None:
        code = self._mode_codes.get(sound_mode)
        if code is None:
            raise ServiceValidationError(f"Unknown listening mode: {sound_mode}")
        self._send(f"LMD{code}")

    async def async_send_command(self, command: str) -> None:
        """Send an ISCP command, such as LMDMOVIE."""
        self._send(command)
