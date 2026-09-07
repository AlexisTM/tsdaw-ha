"""Time program services: save, delete one, delete all."""

from __future__ import annotations

from datetime import date, time
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.util import dt as dt_util

from .api import TsdawError
from .const import CYCLE_STARTS, DOMAIN, PROGRAM_ACTIONS, PROGRAM_REPEATS, WEEKDAYS
from .coordinator import TsdawCoordinator

SERVICE_SAVE_PROGRAM = "save_program"
SERVICE_DELETE_PROGRAM = "delete_program"
SERVICE_DELETE_ALL_PROGRAMS = "delete_all_programs"

ATTR_DEVICE_ID = "device_id"
ATTR_CHANNEL = "channel"
ATTR_PROGRAM_ID = "program_id"

_REPEAT_INDEX = {name: idx for idx, name in PROGRAM_REPEATS.items()}
_ACTION_INDEX = {name: idx for idx, name in PROGRAM_ACTIONS.items()}
_CYCLE_START_INDEX = {name: idx for idx, name in CYCLE_STARTS.items()}

_TARGET = {
    vol.Required(ATTR_DEVICE_ID): cv.string,
    vol.Optional(ATTR_CHANNEL): vol.All(vol.Coerce(int), vol.In((1, 2))),
}

SAVE_PROGRAM_SCHEMA = vol.Schema(
    {
        **_TARGET,
        vol.Optional(ATTR_PROGRAM_ID, default=0): vol.All(vol.Coerce(int), vol.Range(min=0)),
        vol.Required("repeat"): vol.In(list(_REPEAT_INDEX)),
        vol.Required("action"): vol.In(list(_ACTION_INDEX)),
        vol.Required("time"): cv.time,
        vol.Optional("date"): cv.date,
        vol.Optional("every_year", default=False): cv.boolean,
        vol.Optional("weekdays", default=[]): vol.All(cv.ensure_list, [vol.In(WEEKDAYS)]),
        vol.Optional("pulse", default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=432000)),
        vol.Optional("cycle_on", default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=120)),
        vol.Optional("cycle_off", default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=120)),
        vol.Optional("cycle_start", default="start_on"): vol.In(list(_CYCLE_START_INDEX)),
    }
)

DELETE_PROGRAM_SCHEMA = vol.Schema(
    {
        **_TARGET,
        vol.Required(ATTR_PROGRAM_ID): vol.All(vol.Coerce(int), vol.Range(min=1)),
    }
)

DELETE_ALL_PROGRAMS_SCHEMA = vol.Schema(_TARGET)


def program_form(data: dict[str, Any], channel: int, fallback_date: date) -> dict[str, Any]:
    """Translate service data into the fields the device's web form posts."""
    start: time = data["time"]
    when: date = data.get("date") or fallback_date
    year = "0" if data["every_year"] else f"{when.year:04d}"
    form: dict[str, Any] = {
        "program_id": data[ATTR_PROGRAM_ID],
        "channel": channel,
        "repeat": _REPEAT_INDEX[data["repeat"]],
        "output-action": _ACTION_INDEX[data["action"]],
        "pulse": data["pulse"],
        "on": data["cycle_on"],
        "off": data["cycle_off"],
        "s_with": int(_CYCLE_START_INDEX[data["cycle_start"]]),
        "s_date": f"{year}-{when.month:02d}-{when.day:02d}",
        "s_time": f"{start.hour:02d}:{start.minute:02d}",
    }
    for day in data["weekdays"]:
        form[f"day-{WEEKDAYS.index(day) + 1}"] = "on"
    return form


def _resolve_target(hass: HomeAssistant, call: ServiceCall) -> tuple[TsdawCoordinator, int | None]:
    device_id = call.data[ATTR_DEVICE_ID]
    device = dr.async_get(hass).async_get(device_id)
    if device is None:
        raise ServiceValidationError(f"Unknown device {device_id}")

    relay: int | None = call.data.get(ATTR_CHANNEL)
    entry_id: str | None = None
    for domain, identifier in device.identifiers:
        if domain != DOMAIN:
            continue
        base, sep, suffix = identifier.rpartition("_relay_")
        if sep:
            entry_id = base
            if relay is None:
                relay = int(suffix)
        else:
            entry_id = identifier
    if entry_id is None:
        raise ServiceValidationError(f"Device {device.name} is not a TECO TSDAW")

    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(f"TECO TSDAW {device.name} is not loaded")
    return entry.runtime_data, relay


def _require_channel(relay: int | None) -> int:
    if relay is None:
        raise ServiceValidationError(
            "Pass a relay device, or the TSDAW device together with a channel"
        )
    return relay


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    async def save_program(call: ServiceCall) -> None:
        coordinator, relay = _resolve_target(hass, call)
        today = dt_util.parse_date(coordinator.data.params.get("current_date") or "")
        form = program_form(call.data, _require_channel(relay), today or dt_util.now().date())
        await _run(coordinator, coordinator.client.async_save_program(form))

    async def delete_program(call: ServiceCall) -> None:
        coordinator, _ = _resolve_target(hass, call)
        await _run(coordinator, coordinator.client.async_delete_program(call.data[ATTR_PROGRAM_ID]))

    async def delete_all_programs(call: ServiceCall) -> None:
        coordinator, _ = _resolve_target(hass, call)
        await _run(coordinator, coordinator.client.async_delete_all_programs())

    hass.services.async_register(DOMAIN, SERVICE_SAVE_PROGRAM, save_program, SAVE_PROGRAM_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_DELETE_PROGRAM, delete_program, DELETE_PROGRAM_SCHEMA)
    hass.services.async_register(
        DOMAIN, SERVICE_DELETE_ALL_PROGRAMS, delete_all_programs, DELETE_ALL_PROGRAMS_SCHEMA
    )


async def _run(coordinator: TsdawCoordinator, request) -> None:
    try:
        await request
    except TsdawError as err:
        raise HomeAssistantError(f"TECO TSDAW request failed: {err}") from err
    finally:
        await coordinator.async_request_refresh()
