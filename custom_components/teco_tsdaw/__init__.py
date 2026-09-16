"""The TECO TSDAW Astro Time Switch integration."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import TsdawClient
from .const import DOMAIN
from .coordinator import TsdawConfigEntry, TsdawCoordinator
from .services import async_setup_services

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: TsdawConfigEntry) -> bool:
    client = TsdawClient(entry.data[CONF_HOST], async_get_clientsession(hass))
    coordinator = TsdawCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    _async_remove_retired_entities(hass, entry)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TsdawConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


@callback
def _async_remove_retired_entities(hass: HomeAssistant, entry: TsdawConfigEntry) -> None:
    """0.3 moved the settings entities into the Configure dialog; drop their rows."""
    registry = er.async_get(hass)
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        key = reg_entry.unique_id.removeprefix(f"{entry.entry_id}_")
        retired = (
            reg_entry.domain in (Platform.NUMBER, Platform.TEXT, Platform.TIME)
            or (reg_entry.domain == Platform.SWITCH and key.startswith("astro_"))
            or (reg_entry.domain == Platform.SELECT and not key.startswith("mode_R"))
        )
        if retired:
            registry.async_remove(reg_entry.entity_id)
