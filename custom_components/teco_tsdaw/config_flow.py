"""Config flow for the TECO TSDAW integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import TsdawClient, TsdawError
from .const import (
    CONF_OVERRIDE_MODE,
    DEFAULT_OVERRIDE_MODE,
    DOMAIN,
    OVERRIDE_PERMANENT,
    OVERRIDE_TEMPORARY,
)
from .coordinator import TsdawConfigEntry

USER_SCHEMA = vol.Schema({vol.Required(CONF_HOST): str})

OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_OVERRIDE_MODE, default=DEFAULT_OVERRIDE_MODE): SelectSelector(
            SelectSelectorConfig(
                options=[OVERRIDE_TEMPORARY, OVERRIDE_PERMANENT],
                mode=SelectSelectorMode.DROPDOWN,
                translation_key=CONF_OVERRIDE_MODE,
            )
        )
    }
)


class TsdawConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            self._async_abort_entries_match({CONF_HOST: host})
            client = TsdawClient(host, async_get_clientsession(self.hass))
            try:
                params = await client.async_get_params(["fw_version"])
            except TsdawError:
                errors["base"] = "cannot_connect"
            else:
                if "fw_version" not in params:
                    errors["base"] = "not_tsdaw"
                else:
                    return self.async_create_entry(
                        title=f"TECO TSDAW ({host})",
                        data={CONF_HOST: host},
                    )
        return self.async_show_form(
            step_id="user", data_schema=USER_SCHEMA, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: TsdawConfigEntry) -> TsdawOptionsFlow:
        return TsdawOptionsFlow()


class TsdawOptionsFlow(OptionsFlow):
    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, self.config_entry.options
            ),
        )
