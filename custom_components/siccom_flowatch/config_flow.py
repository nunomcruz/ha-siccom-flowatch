"""Config flow: the only setting is the list of addresses to scan."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import parse_hosts, scan
from .const import CONF_HOSTS, DEFAULT_HOSTS, DOMAIN


async def validate_hosts(hass, user_input: dict[str, Any]) -> dict[str, str]:
    """Return form errors; an empty dict means at least one pump answered."""
    try:
        hosts = parse_hosts(user_input[CONF_HOSTS])
    except ValueError:
        return {CONF_HOSTS: "invalid_hosts"}
    if not await scan(async_get_clientsession(hass), hosts):
        return {"base": "no_pumps"}
    return {}


class FlowatchConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> "FlowatchOptionsFlow":
        return FlowatchOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await validate_hosts(self.hass, user_input)
            if not errors:
                return self.async_create_entry(title="Condensate pumps", data=user_input)
        schema = vol.Schema({vol.Required(CONF_HOSTS, default=DEFAULT_HOSTS): str})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)


class FlowatchOptionsFlow(OptionsFlowWithReload):
    """Change the addresses to scan; the entry reloads when saved."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await validate_hosts(self.hass, user_input)
            if not errors:
                return self.async_create_entry(data=user_input)
        current = self.config_entry.options.get(CONF_HOSTS, self.config_entry.data[CONF_HOSTS])
        schema = vol.Schema({vol.Required(CONF_HOSTS, default=current): str})
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
