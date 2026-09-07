"""Relay and boolean-setting switches for the TECO TSDAW."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import (
    SwitchDeviceClass,
    SwitchEntity,
    SwitchEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import TsdawError
from .const import (
    CONF_OVERRIDE_MODE,
    DEFAULT_OVERRIDE_MODE,
    OVERRIDE_PERMANENT,
    RELAYS,
    WEEKDAYS,
)
from .coordinator import TsdawConfigEntry, TsdawCoordinator
from .entity import TsdawEntity, TsdawParamEntity, TsdawParamMixin, per_relay_entities


@dataclass(frozen=True, kw_only=True)
class TsdawSwitchDescription(TsdawParamMixin, SwitchEntityDescription):
    pass


def _config(key: str, param: str) -> TsdawSwitchDescription:
    return TsdawSwitchDescription(
        key=key,
        param=param,
        per_relay=True,
        entity_category=EntityCategory.CONFIG,
        device_class=SwitchDeviceClass.SWITCH,
    )


SETTING_SWITCHES: tuple[TsdawSwitchDescription, ...] = (
    *[_config(f"sunset_{day}", f"astro_set_day{d}_R{{r}}") for d, day in enumerate(WEEKDAYS, 1)],
    *[_config(f"sunrise_{day}", f"astro_rise_day{d}_R{{r}}") for d, day in enumerate(WEEKDAYS, 1)],
    _config("night_interruption", "astro_intr_R{r}"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TsdawConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        [
            *(TsdawRelaySwitch(coordinator, relay) for relay in RELAYS),
            *per_relay_entities(coordinator, SETTING_SWITCHES, TsdawSettingSwitch, RELAYS),
        ]
    )


class TsdawRelaySwitch(TsdawEntity, SwitchEntity):
    """One relay channel; named after the device label."""

    _attr_device_class = SwitchDeviceClass.SWITCH
    _attr_name = None

    def __init__(self, coordinator: TsdawCoordinator, relay: int) -> None:
        super().__init__(coordinator, f"relay_{relay}", relay)

    @property
    def is_on(self) -> bool | None:
        manual = self.coordinator.data.manual.get(self.relay)
        state = manual.state if manual else self.param(f"state_R{self.relay}")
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
            options.get(CONF_OVERRIDE_MODE, DEFAULT_OVERRIDE_MODE) == OVERRIDE_PERMANENT
        )
        try:
            await self.coordinator.client.async_set_relay(
                self.relay, target_on, permanent=permanent
            )
        except TsdawError as err:
            raise HomeAssistantError(
                f"Could not switch {self.coordinator.relay_label(self.relay)}: {err}"
            ) from err
        finally:
            # refresh even on failure so we show the real state
            await self.coordinator.async_request_refresh()


class TsdawSettingSwitch(TsdawParamEntity, SwitchEntity):
    """A true/false device setting."""

    entity_description: TsdawSwitchDescription

    @property
    def is_on(self) -> bool | None:
        raw = self.raw_value
        if raw is None:
            return None
        return raw.lower() == "true"

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.async_write_param("true")

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.async_write_param("false")
