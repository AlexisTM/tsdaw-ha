"""Numeric settings of the TECO TSDAW."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import DEGREE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import RELAYS
from .coordinator import TsdawConfigEntry
from .entity import TsdawParamEntity, TsdawParamMixin, per_relay_entities


@dataclass(frozen=True, kw_only=True)
class TsdawNumberDescription(TsdawParamMixin, NumberEntityDescription):
    pass


def _number(
    key: str,
    param: str,
    minimum: float,
    maximum: float,
    *,
    step: float = 1,
    unit: str | None = None,
    per_relay: bool = False,
    device_class: NumberDeviceClass | None = None,
) -> TsdawNumberDescription:
    return TsdawNumberDescription(
        key=key,
        param=param,
        per_relay=per_relay,
        native_min_value=minimum,
        native_max_value=maximum,
        native_step=step,
        native_unit_of_measurement=unit,
        device_class=device_class,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
    )


# ranges are the limits of the device web UI (offsets are +-5h59 as minutes,
# pulse is stored in seconds, up to 120 h)
NUMBERS: tuple[TsdawNumberDescription, ...] = (
    _number("sunset_offset", "sunset_offset_R{r}", -359, 359, unit=UnitOfTime.MINUTES, per_relay=True, device_class=NumberDeviceClass.DURATION),
    _number("sunrise_offset", "sunrise_offset_R{r}", -359, 359, unit=UnitOfTime.MINUTES, per_relay=True, device_class=NumberDeviceClass.DURATION),
    _number("astro_pulse", "astro_pulse_R{r}", 1, 432000, unit=UnitOfTime.SECONDS, per_relay=True, device_class=NumberDeviceClass.DURATION),
    _number("astro_cycle_on", "astro_cycle_on_R{r}", 1, 120, per_relay=True),
    _number("astro_cycle_off", "astro_cycle_off_R{r}", 1, 120, per_relay=True),
    _number("night_interruption_off_duration", "astro_intr_doff_R{r}", 5, 60, per_relay=True),
    _number("night_interruption_on_duration", "astro_intr_don_R{r}", 5, 60, per_relay=True),
    _number("ntp_update_interval", "ntp_time_update", 2, 2880, unit=UnitOfTime.MINUTES, device_class=NumberDeviceClass.DURATION),
    _number("time_correction", "time_correction", -20, 20),
    _number("latitude", "latitude", -90, 90, step=0.01, unit=DEGREE),
    _number("longitude", "longitude", -180, 180, step=0.01, unit=DEGREE),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TsdawConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(per_relay_entities(entry.runtime_data, NUMBERS, TsdawNumber, RELAYS))


class TsdawNumber(TsdawParamEntity, NumberEntity):
    entity_description: TsdawNumberDescription

    @property
    def native_value(self) -> float | None:
        raw = self.raw_value
        if raw in (None, ""):
            return None
        try:
            return int(raw)
        except ValueError:
            try:
                return float(raw)
            except ValueError:
                return None

    async def async_set_native_value(self, value: float) -> None:
        if float(self.entity_description.native_step or 1).is_integer():
            text = str(int(round(value)))
        else:
            text = f"{value:g}"
        await self.async_write_param(text)
