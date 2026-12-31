"""Config and options flows for Onkyo Serial."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SerialPortSelector,
    TextSelector,
    TextSelectorConfig,
)

from .client import async_test_port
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
from .mapping import format_map, parse_map

_LOGGER = logging.getLogger(__name__)


class OnkyoSerialConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle adding a receiver."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return OnkyoSerialOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the serial port and model."""
        errors: dict[str, str] = {}
        if user_input is not None:
            port = user_input[CONF_PORT]
            await self.async_set_unique_id(port)
            self._abort_if_unique_id_configured()
            try:
                await async_test_port(port)
            except Exception:  # noqa: BLE001 - serial backends raise various types
                _LOGGER.warning("Cannot open %s", port, exc_info=True)
                errors["base"] = "cannot_open_port"
            else:
                return self.async_create_entry(title="Onkyo Receiver", data=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PORT): SerialPortSelector(),
                    vol.Optional(CONF_MODEL, default=""): TextSelector(),
                }
            ),
            errors=errors,
        )


class OnkyoSerialOptionsFlow(OptionsFlow):
    """Edit inputs, listening modes and volume settings."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options form."""
        errors: dict[str, str] = {}
        options = self.config_entry.options
        if user_input is not None:
            cleaned = {
                CONF_VOLUME_MAX_RAW: int(user_input[CONF_VOLUME_MAX_RAW]),
                CONF_VOLUME_ZERO_DB_RAW: int(user_input[CONF_VOLUME_ZERO_DB_RAW]),
            }
            for key in (CONF_SOURCES, CONF_SOUND_MODES):
                try:
                    cleaned[key] = parse_map(user_input[key])
                except ValueError:
                    errors[key] = "invalid_map"
            if not errors:
                return self.async_create_entry(data=cleaned)
        sources = options.get(CONF_SOURCES, DEFAULT_SOURCES)
        sound_modes = options.get(CONF_SOUND_MODES, DEFAULT_SOUND_MODES)
        multiline = TextSelector(TextSelectorConfig(multiline=True))
        raw_number = NumberSelector(
            NumberSelectorConfig(min=1, max=127, step=1, mode=NumberSelectorMode.BOX)
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SOURCES, default=format_map(sources)
                    ): multiline,
                    vol.Required(
                        CONF_SOUND_MODES, default=format_map(sound_modes)
                    ): multiline,
                    vol.Required(
                        CONF_VOLUME_MAX_RAW,
                        default=options.get(
                            CONF_VOLUME_MAX_RAW, DEFAULT_VOLUME_MAX_RAW
                        ),
                    ): raw_number,
                    vol.Required(
                        CONF_VOLUME_ZERO_DB_RAW,
                        default=options.get(
                            CONF_VOLUME_ZERO_DB_RAW, DEFAULT_VOLUME_ZERO_DB_RAW
                        ),
                    ): raw_number,
                }
            ),
            errors=errors,
        )
