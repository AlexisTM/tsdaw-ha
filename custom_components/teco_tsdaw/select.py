"""Enum settings of the TECO TSDAW as selects."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    ASTRO_ACTIONS,
    ASTRO_OUTPUTS,
    CYCLE_STARTS,
    FIRST_DAYS,
    LANGUAGES,
    LOCATION_SOURCES,
    LOCKED_STATES,
    RELAYS,
    RELAY_MODES,
    SUMMER_TIME,
    TIME_FORMATS,
    TIMEZONE_REGIONS,
)
from .coordinator import TsdawConfigEntry
from .entity import TsdawParamEntity, TsdawParamMixin, per_relay_entities


@dataclass(frozen=True, kw_only=True)
class TsdawSelectDescription(TsdawParamMixin, SelectEntityDescription):
    options_map: dict[str, str]  # raw device value -> option


def _select(
    key: str,
    param: str,
    options_map: dict[str, str],
    *,
    per_relay: bool = False,
    enabled: bool = False,
):
    return TsdawSelectDescription(
        key=key,
        param=param,
        per_relay=per_relay,
        enabled=enabled,
        options_map=options_map,
        options=list(options_map.values()),
        entity_category=EntityCategory.CONFIG,
    )


SELECTS: tuple[TsdawSelectDescription, ...] = (
    _select("relay_mode", "mode_R{r}", RELAY_MODES, per_relay=True, enabled=True),
    _select("locked_state", "mode_manual_R{r}", LOCKED_STATES, per_relay=True),
    _select("sunset_action", "astro_set_mode_R{r}", ASTRO_ACTIONS, per_relay=True),
    _select("sunrise_action", "astro_rise_mode_R{r}", ASTRO_ACTIONS, per_relay=True),
    _select("astro_output", "astro_output_R{r}", ASTRO_OUTPUTS, per_relay=True),
    _select("astro_cycle_start", "astro_cycle_start_R{r}", CYCLE_STARTS, per_relay=True),
    _select("location_source", "location", LOCATION_SOURCES),
    _select("time_format", "time_form", TIME_FORMATS),
    _select("first_day_of_week", "first_day_of_week", FIRST_DAYS),
    _select("summer_time", "summer_time", SUMMER_TIME),
    _select("timezone_region", "timezone_region", TIMEZONE_REGIONS),
    _select("language", "language", LANGUAGES),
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
