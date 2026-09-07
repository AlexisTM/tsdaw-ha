"""Night interruption times of the TECO TSDAW astro program."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time

from homeassistant.components.time import TimeEntity, TimeEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import RELAYS
from .coordinator import TsdawConfigEntry
from .entity import TsdawParamEntity, TsdawParamMixin, per_relay_entities


@dataclass(frozen=True, kw_only=True)
class TsdawTimeDescription(TsdawParamMixin, TimeEntityDescription):
    pass


TIMES: tuple[TsdawTimeDescription, ...] = (
    TsdawTimeDescription(
        key="night_interruption_off",
        param="astro_intr_toff_R{r}",
        per_relay=True,
        entity_category=EntityCategory.CONFIG,
    ),
    TsdawTimeDescription(
        key="night_interruption_on",
        param="astro_intr_ton_R{r}",
        per_relay=True,
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TsdawConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(per_relay_entities(entry.runtime_data, TIMES, TsdawTime, RELAYS))


class TsdawTime(TsdawParamEntity, TimeEntity):
    entity_description: TsdawTimeDescription

    @property
    def native_value(self) -> time | None:
        return dt_util.parse_time(self.raw_value or "")

    async def async_set_value(self, value: time) -> None:
        await self.async_write_param(value.strftime("%H:%M"))
