"""Data update coordinator for the TECO TSDAW."""

from __future__ import annotations

from collections.abc import Awaitable
from dataclasses import dataclass, field
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import ManualChannel, TsdawClient, TsdawError
from .const import DOMAIN, POLL_NAMES, RELAYS, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type TsdawConfigEntry = ConfigEntry[TsdawCoordinator]


@dataclass
class TsdawData:
    params: dict[str, str]
    manual: dict[int, ManualChannel] = field(default_factory=dict)
    astro: dict[str, Any] = field(default_factory=dict)
    programs: list[dict[str, Any]] = field(default_factory=list)
    schedule: list[dict[str, Any]] = field(default_factory=list)
    history: list[dict[str, Any]] = field(default_factory=list)
    holidays: list[dict[str, Any]] = field(default_factory=list)


def relay_device_identifier(entry_id: str, relay: int) -> tuple[str, str]:
    return (DOMAIN, f"{entry_id}_relay_{relay}")


class TsdawCoordinator(DataUpdateCoordinator[TsdawData]):
    """Polls the device params and the JSON status endpoints."""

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

    def relay_label(self, relay: int) -> str:
        return self._relay_label(self.data.params, relay)

    def _relay_label(self, params: dict[str, str], relay: int) -> str:
        label = (params.get(f"label_R{relay}") or "").strip()
        return label or f"{self.config_entry.title} - Relay {relay}"

    async def _async_update_data(self) -> TsdawData:
        try:
            params = await self.client.async_get_params(POLL_NAMES)
        except TsdawError as err:
            raise UpdateFailed(str(err)) from err

        previous = self.data or TsdawData(params={})
        date = params.get("current_date") or dt_util.now().date().isoformat()
        data = TsdawData(
            params=params,
            manual=await self._optional(self.client.async_get_manual(), previous.manual),
            astro=await self._optional(self.client.async_get_astro(date), previous.astro),
            programs=await self._optional(
                self.client.async_get_time_programs(), previous.programs
            ),
            schedule=await self._optional(
                self.client.async_get_program_schedule(), previous.schedule
            ),
            history=await self._optional(
                self.client.async_get_program_history(), previous.history
            ),
            holidays=await self._optional(
                self.client.async_get_holidays(), previous.holidays
            ),
        )
        self._sync_relay_device_names(params)
        return data

    async def _optional[T](self, call: Awaitable[T], previous: T) -> T:
        # secondary endpoints must not take the whole device unavailable
        try:
            return await call
        except TsdawError as err:
            _LOGGER.debug("secondary poll failed, keeping last value: %s", err)
            return previous

    def _sync_relay_device_names(self, params: dict[str, str]) -> None:
        registry = dr.async_get(self.hass)
        for relay in RELAYS:
            device = registry.async_get_device(
                identifiers={relay_device_identifier(self.config_entry.entry_id, relay)}
            )
            if device is None:
                continue
            label = self._relay_label(params, relay)
            if device.name != label:
                registry.async_update_device(device.id, name=label)
