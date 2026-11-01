"""Config and options flows for Onkyo Serial."""

from __future__ import annotations

import os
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
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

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

BY_ID = "/dev/serial/by-id"


def _list_ports() -> list[str]:
    """Return serial ports, stable by-id paths first."""
    try:
        by_id = sorted(os.path.join(BY_ID, name) for name in os.listdir(BY_ID))
    except OSError:
        by_id = []
    resolved = {os.path.realpath(path) for path in by_id}
    try:
        devices = sorted(
            f"/dev/{name}"
            for name in os.listdir("/dev")
            if name.startswith(("ttyUSB", "ttyACM"))
        )
    except OSError:
        devices = []
    return by_id + [path for path in devices if path not in resolved]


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
            if await self.hass.async_add_executor_job(os.path.exists, port):
                return self.async_create_entry(title="Onkyo Receiver", data=user_input)
            errors["base"] = "port_not_found"
        ports = await self.hass.async_add_executor_job(_list_ports)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PORT): SelectSelector(
                        SelectSelectorConfig(
                            options=ports,
                            custom_value=True,
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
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
