"""Text settings of the TECO TSDAW: relay names and NTP server."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.text import TextEntity, TextEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import RELAYS
from .coordinator import TsdawConfigEntry
from .entity import TsdawParamEntity, TsdawParamMixin, per_relay_entities


@dataclass(frozen=True, kw_only=True)
class TsdawTextDescription(TsdawParamMixin, TextEntityDescription):
    pass


TEXTS: tuple[TsdawTextDescription, ...] = (
    TsdawTextDescription(
        key="name",
        param="label_R{r}",
        per_relay=True,
        enabled=True,
        entity_category=EntityCategory.CONFIG,
    ),
    TsdawTextDescription(
        key="ntp_server",
        param="ntp_server",
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TsdawConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(per_relay_entities(entry.runtime_data, TEXTS, TsdawText, RELAYS))


class TsdawText(TsdawParamEntity, TextEntity):
    entity_description: TsdawTextDescription

    @property
    def native_value(self) -> str | None:
        return self.raw_value

    async def async_set_value(self, value: str) -> None:
        await self.async_write_param(value)
