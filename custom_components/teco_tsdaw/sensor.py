"""Sensors for the TECO TSDAW."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, time
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.util import dt as dt_util

from .const import (
    ACTIVE_MODES,
    PIN_MODES,
    PROGRAM_ACTIONS,
    PROGRAM_REPEATS,
    RELAYS,
    WEEKDAYS,
    WIFI_MODES,
)
from .coordinator import TsdawConfigEntry, TsdawData
from .entity import TsdawParamEntity, TsdawParamMixin, per_relay_entities

type ValueFn = Callable[[TsdawData, str | None, int | None], StateType | datetime]
type AttrsFn = Callable[[TsdawData, int | None], dict[str, Any]]


@dataclass(frozen=True, kw_only=True)
class TsdawSensorDescription(TsdawParamMixin, SensorEntityDescription):
    value_fn: ValueFn | None = None
    attrs_fn: AttrsFn | None = None
    enum: dict[str, str] | None = None


def _number(raw: str | None) -> int | float | None:
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except ValueError:
        try:
            return float(raw)
        except ValueError:
            return None


def _device_date(data: TsdawData):
    return dt_util.parse_date(data.params.get("current_date") or "") or dt_util.now().date()


def _clock(data: TsdawData, hours: Any, minutes: Any) -> datetime | None:
    if not isinstance(hours, int) or not isinstance(minutes, int):
        return None
    if not (0 <= hours < 24 and 0 <= minutes < 60):
        return None  # device reports -1 when the sun never rises/sets
    return datetime.combine(
        _device_date(data), time(hours, minutes), tzinfo=dt_util.get_default_time_zone()
    )


def _device_time(data: TsdawData, raw: str | None, relay: int | None) -> datetime | None:
    clock = dt_util.parse_time(data.params.get("current_time") or "")
    if clock is None:
        return None
    return datetime.combine(_device_date(data), clock, tzinfo=dt_util.get_default_time_zone())


def _ntp_synced(data: TsdawData, raw: str | None, relay: int | None) -> int | None:
    seconds = _number(raw)
    return seconds if isinstance(seconds, int) and seconds >= 0 else None


def _active_mode_code(data: TsdawData, raw: str | None, relay: int | None) -> str | None:
    manual = data.manual.get(relay) if relay is not None else None
    return manual.mode if manual is not None else raw


def _active_mode(data: TsdawData, raw: str | None, relay: int | None) -> str | None:
    return ACTIVE_MODES.get(_active_mode_code(data, raw, relay) or "")


def _active_mode_attrs(data: TsdawData, relay: int | None) -> dict[str, Any]:
    manual = data.manual.get(relay) if relay is not None else None
    attrs: dict[str, Any] = {
        "raw_mode": _active_mode_code(data, data.params.get(f"mode_active_R{relay}"), relay)
    }
    if manual is not None and manual.duration is not None:
        attrs["override_duration"] = manual.duration
        attrs["override_elapsed"] = manual.elapsed
    return attrs


def _astro(field: str) -> ValueFn:
    def value(data: TsdawData, raw: str | None, relay: int | None) -> datetime | None:
        key = field.format(r=relay) if relay is not None else field
        entry = data.astro.get(key) or {}
        return _clock(data, entry.get("hours"), entry.get("minutes"))

    return value


def _program_datetime(entry: dict[str, Any]) -> datetime | None:
    t = entry.get("s_time") or {}
    try:
        return datetime(
            t["year"], t["month"], t["day"], t["hours"], t["minutes"],
            tzinfo=dt_util.get_default_time_zone(),
        )
    except (KeyError, TypeError, ValueError):
        return None


def _describe_program(entry: dict[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in entry.items() if k not in ("s_time", "days")}
    days = entry.get("days")
    if isinstance(days, list) and len(days) == len(WEEKDAYS):
        out["weekdays"] = [day for day, on in zip(WEEKDAYS, days) if on]
    out["repeat"] = PROGRAM_REPEATS.get(entry.get("repeat"), entry.get("repeat"))
    out["action"] = PROGRAM_ACTIONS.get(entry.get("action"), entry.get("action"))
    t = entry.get("s_time") or {}
    if isinstance(t.get("hours"), int) and isinstance(t.get("minutes"), int):
        out["time"] = f"{t['hours']:02d}:{t['minutes']:02d}"
    if all(isinstance(t.get(k), int) for k in ("year", "month", "day")):
        out["date"] = f"{t['year']:04d}-{t['month']:02d}-{t['day']:02d}"
    return out


def _relay_programs(entries: list[dict[str, Any]], relay: int | None) -> list[dict[str, Any]]:
    return [e for e in entries if relay is None or e.get("channel") == relay]


def _numbered_programs(data: TsdawData, relay: int | None) -> list[dict[str, Any]]:
    # program_id is the 1-based position in the device's full list, the id
    # the save_program / delete_program services take
    numbered = [{"program_id": i, **e} for i, e in enumerate(data.programs, 1)]
    return _relay_programs(numbered, relay)


def _upcoming(data: TsdawData, relay: int | None) -> list[dict[str, Any]]:
    """Scheduled runs of the relay, soonest first."""
    entries = [e for e in _relay_programs(data.schedule, relay) if _program_datetime(e)]
    entries.sort(key=_program_datetime)
    return entries


def _past(data: TsdawData, relay: int | None) -> list[dict[str, Any]]:
    """Past runs of the relay, most recent first."""
    entries = [e for e in _relay_programs(data.history, relay) if _program_datetime(e)]
    entries.sort(key=_program_datetime, reverse=True)
    return entries


def _program_time(entries: list[dict[str, Any]]) -> datetime | None:
    return _program_datetime(entries[0]) if entries else None


def _program_action(entries: list[dict[str, Any]]) -> str | None:
    return PROGRAM_ACTIONS.get(entries[0].get("action")) if entries else None


def _run_attrs(entries: list[dict[str, Any]]) -> dict[str, Any]:
    # the first run flat (action, time, ...) so it's usable without digging
    # into the list, then every run
    first = _describe_program(entries[0]) if entries else {}
    return {**first, "programs": [_describe_program(e) for e in entries]}


def _next_program(data: TsdawData, raw: str | None, relay: int | None) -> datetime | None:
    return _program_time(_upcoming(data, relay))


def _next_program_action(data: TsdawData, raw: str | None, relay: int | None) -> str | None:
    return _program_action(_upcoming(data, relay))


def _next_program_attrs(data: TsdawData, relay: int | None) -> dict[str, Any]:
    return _run_attrs(_upcoming(data, relay))


def _last_program(data: TsdawData, raw: str | None, relay: int | None) -> datetime | None:
    return _program_time(_past(data, relay))


def _last_program_action(data: TsdawData, raw: str | None, relay: int | None) -> str | None:
    return _program_action(_past(data, relay))


def _last_program_attrs(data: TsdawData, relay: int | None) -> dict[str, Any]:
    return _run_attrs(_past(data, relay))


def _program_count(data: TsdawData, raw: str | None, relay: int | None) -> int:
    return len(_numbered_programs(data, relay))


def _program_attrs(data: TsdawData, relay: int | None) -> dict[str, Any]:
    return {"programs": [_describe_program(e) for e in _numbered_programs(data, relay)]}


def _holiday_count(data: TsdawData, raw: str | None, relay: int | None) -> int:
    return len(data.holidays)


def _holiday_attrs(data: TsdawData, relay: int | None) -> dict[str, Any]:
    return {"holidays": data.holidays}


def _diag(key: str, param: str | None = None, **kwargs) -> TsdawSensorDescription:
    return TsdawSensorDescription(
        key=key,
        param=param or key,
        entity_category=EntityCategory.DIAGNOSTIC,
        **kwargs,
    )


SENSORS: tuple[TsdawSensorDescription, ...] = (
    # relay
    TsdawSensorDescription(
        key="active_mode",
        enabled=True,
        param="mode_active_R{r}",
        per_relay=True,
        device_class=SensorDeviceClass.ENUM,
        options=list(ACTIVE_MODES.values()),
        value_fn=_active_mode,
        attrs_fn=_active_mode_attrs,
    ),
    TsdawSensorDescription(
        key="relay_action",
        param="relay_action_R{r}",
        per_relay=True,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsdawSensorDescription(
        key="operating_hours",
        param="op_hours_R{r}",
        per_relay=True,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsdawSensorDescription(
        key="relay_sunrise",
        per_relay=True,
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_astro("sunrise_r{r}"),
    ),
    TsdawSensorDescription(
        key="relay_sunset",
        per_relay=True,
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_astro("sunset_r{r}"),
    ),
    TsdawSensorDescription(
        key="next_program",
        enabled=True,
        per_relay=True,
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_next_program,
        attrs_fn=_next_program_attrs,
    ),
    TsdawSensorDescription(
        key="next_program_action",
        enabled=True,
        per_relay=True,
        device_class=SensorDeviceClass.ENUM,
        options=list(PROGRAM_ACTIONS.values()),
        value_fn=_next_program_action,
    ),
    TsdawSensorDescription(
        key="last_program",
        per_relay=True,
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_last_program,
        attrs_fn=_last_program_attrs,
    ),
    TsdawSensorDescription(
        key="last_program_action",
        per_relay=True,
        device_class=SensorDeviceClass.ENUM,
        options=list(PROGRAM_ACTIONS.values()),
        value_fn=_last_program_action,
    ),
    TsdawSensorDescription(
        key="time_programs",
        enabled=True,
        per_relay=True,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_program_count,
        attrs_fn=_program_attrs,
    ),
    # device
    TsdawSensorDescription(
        key="sunrise",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_astro("sunrise"),
    ),
    TsdawSensorDescription(
        key="sunset",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_astro("sunset"),
    ),
    TsdawSensorDescription(
        key="holidays",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_holiday_count,
        attrs_fn=_holiday_attrs,
    ),
    _diag("device_time", "current_time", device_class=SensorDeviceClass.TIMESTAMP, value_fn=_device_time),
    _diag(
        "time_since_ntp_sync",
        "ntp_synced",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=_ntp_synced,
    ),
    _diag("battery"),
    _diag("wifi_ssid", "wifi_name"),
    _diag("wifi_mode", "mode_wifi", device_class=SensorDeviceClass.ENUM, options=list(WIFI_MODES.values()), enum=WIFI_MODES),
    _diag("pin_mode", "mode_pin", device_class=SensorDeviceClass.ENUM, options=list(PIN_MODES.values()), enum=PIN_MODES),
    _diag("ip_address", "ip_addr"),
    _diag("mdns_hostname"),
    _diag("subnet_mask", "mask"),
    _diag("gateway"),
    _diag("dns1"),
    _diag("dns2"),
    _diag("cloud_domain"),
    _diag("cloud_port"),
    _diag("astro_country"),
    _diag("astro_province"),
    _diag("astro_city"),
    _diag("timezone_city"),
    _diag("date_format", "date_form"),
    _diag("backlight"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TsdawConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(per_relay_entities(entry.runtime_data, SENSORS, TsdawSensor, RELAYS))


class TsdawSensor(TsdawParamEntity, SensorEntity):
    entity_description: TsdawSensorDescription

    @property
    def native_value(self) -> StateType | datetime:
        description = self.entity_description
        raw = self.raw_value
        if description.value_fn is not None:
            return description.value_fn(self.coordinator.data, raw, self.relay)
        if description.enum is not None:
            return description.enum.get(raw or "")
        if description.state_class is not None or description.device_class in (
            SensorDeviceClass.DURATION,
        ):
            return _number(raw)
        return raw or None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data, self.relay)
