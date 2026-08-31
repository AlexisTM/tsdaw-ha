"""Relay switches for the TECO TSDAW."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import TsdawError
from .const import (
    CONF_OVERRIDE_MODE,
    DEFAULT_OVERRIDE_MODE,
    OVERRIDE_PERMANENT,
    RELAYS,
)
from .coordinator import TsdawConfigEntry, TsdawCoordinator
from .entity import TsdawEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TsdawConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(TsdawRelaySwitch(coordinator, relay) for relay in RELAYS)


class TsdawRelaySwitch(TsdawEntity, SwitchEntity):
    """One relay channel."""

    _attr_device_class = SwitchDeviceClass.SWITCH

    def __init__(self, coordinator: TsdawCoordinator, relay: int) -> None:
        super().__init__(coordinator)
        self._relay = relay
        self._attr_name = f"Relay {relay}"
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_relay_{relay}"

    @property
    def is_on(self) -> bool | None:
        state = self.coordinator.data.get(f"state_R{self._relay}")
        if state is None:
            return None
        return state.upper() == "ON"

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._async_set_relay(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._async_set_relay(False)

    async def _async_set_relay(self, target_on: bool) -> None:
        options = self.coordinator.config_entry.options
        permanent = (
            options.get(CONF_OVERRIDE_MODE, DEFAULT_OVERRIDE_MODE)
            == OVERRIDE_PERMANENT
        )
        try:
            await self.coordinator.client.async_set_relay(
                self._relay, target_on, permanent=permanent
            )
        except TsdawError as err:
            raise HomeAssistantError(
                f"Could not switch relay {self._relay}: {err}"
            ) from err
        finally:
            # refresh even on failure so we show the real state
            await self.coordinator.async_request_refresh()
