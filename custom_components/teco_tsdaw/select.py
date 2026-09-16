"""Relay mode of the TECO TSDAW as a select."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import RELAYS, RELAY_MODES
from .coordinator import TsdawConfigEntry
from .entity import TsdawParamEntity, TsdawParamMixin, per_relay_entities


@dataclass(frozen=True, kw_only=True)
class TsdawSelectDescription(TsdawParamMixin, SelectEntityDescription):
    options_map: dict[str, str]  # raw device value -> option


# the other enum settings live in the Configure dialog (config_flow.py)
SELECTS: tuple[TsdawSelectDescription, ...] = (
    TsdawSelectDescription(
        key="relay_mode",
        param="mode_R{r}",
        per_relay=True,
        enabled=True,
        options_map=RELAY_MODES,
        options=list(RELAY_MODES.values()),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TsdawConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(per_relay_entities(entry.runtime_data, SELECTS, TsdawSelect, RELAYS))


class TsdawSelect(TsdawParamEntity, SelectEntity):
    entity_description: TsdawSelectDescription

    @property
    def current_option(self) -> str | None:
        return self.entity_description.options_map.get(self.raw_value or "")

    async def async_select_option(self, option: str) -> None:
        raw = next(
            k for k, v in self.entity_description.options_map.items() if v == option
        )
        await self.async_write_param(raw)
