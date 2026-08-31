"""Data update coordinator for the TECO TSDAW."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TsdawClient, TsdawConnectionError
from .const import DOMAIN, POLL_NAMES, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type TsdawConfigEntry = ConfigEntry[TsdawCoordinator]


class TsdawCoordinator(DataUpdateCoordinator[dict[str, str]]):
    """Polls the device params."""

    config_entry: TsdawConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: TsdawConfigEntry,
        client: TsdawClient,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, str]:
        try:
            return await self.client.async_get_params(POLL_NAMES)
        except TsdawConnectionError as err:
            raise UpdateFailed(str(err)) from err
