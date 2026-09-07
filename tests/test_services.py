"""Program services resolve the target device and post the web-form fields."""

from __future__ import annotations

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr

from custom_components.teco_tsdaw.const import DOMAIN

from .test_entities import setup_entry


def relay_device_id(hass: HomeAssistant, entry, relay: int) -> str:
    registry = dr.async_get(hass)
    return registry.async_get_device(identifiers={(DOMAIN, f"{entry.entry_id}_relay_{relay}")}).id


def main_device_id(hass: HomeAssistant, entry) -> str:
    return dr.async_get(hass).async_get_device(identifiers={(DOMAIN, entry.entry_id)}).id


async def test_save_weekly_program_on_relay_device(hass: HomeAssistant, mock_client) -> None:
    entry = await setup_entry(hass)
    await hass.services.async_call(
        DOMAIN, "save_program",
        {
            "device_id": relay_device_id(hass, entry, 2),
            "repeat": "weekly",
            "action": "off",
            "time": "22:00:00",
            "weekdays": ["monday", "friday"],
        },
        blocking=True,
    )
    mock_client.async_save_program.assert_awaited_once_with(
        {
            "program_id": 0,
            "channel": 2,
            "repeat": 2,
            "output-action": 2,
            "pulse": 1,
            "on": 1,
            "off": 1,
            "s_with": 1,
            "s_date": "2026-09-07",  # device's current_date fills the unused date
            "s_time": "22:00",
            "day-1": "on",
            "day-5": "on",
        }
    )


async def test_save_yearly_cycle_program_via_main_device(hass: HomeAssistant, mock_client) -> None:
    entry = await setup_entry(hass)
    await hass.services.async_call(
        DOMAIN, "save_program",
        {
            "device_id": main_device_id(hass, entry),
            "channel": 1,
            "program_id": 3,
            "repeat": "yearly",
            "action": "cycle",
            "time": "06:30:00",
            "date": "2026-12-24",
            "every_year": True,
            "cycle_on": 10,
            "cycle_off": 20,
            "cycle_start": "start_off",
        },
        blocking=True,
    )
    form = mock_client.async_save_program.await_args.args[0]
    assert form["program_id"] == 3
    assert form["channel"] == 1
    assert form["repeat"] == 3
    assert form["output-action"] == 4
    assert form["s_date"] == "0-12-24"
    assert form["s_time"] == "06:30"
    assert (form["on"], form["off"], form["s_with"]) == (10, 20, 2)
    assert not any(k.startswith("day-") for k in form)


async def test_main_device_needs_channel(hass: HomeAssistant, mock_client) -> None:
    entry = await setup_entry(hass)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "save_program",
            {"device_id": main_device_id(hass, entry), "repeat": "daily", "action": "on", "time": "08:00:00"},
            blocking=True,
        )
    mock_client.async_save_program.assert_not_awaited()


async def test_delete_services(hass: HomeAssistant, mock_client) -> None:
    entry = await setup_entry(hass)
    await hass.services.async_call(
        DOMAIN, "delete_program",
        {"device_id": relay_device_id(hass, entry, 1), "program_id": 2},
        blocking=True,
    )
    mock_client.async_delete_program.assert_awaited_once_with(2)

    await hass.services.async_call(
        DOMAIN, "delete_all_programs", {"device_id": main_device_id(hass, entry)}, blocking=True
    )
    mock_client.async_delete_all_programs.assert_awaited_once()
    # services request a refresh so the program sensors follow (refreshes are debounced)
    assert mock_client.async_get_time_programs.await_count >= 2


async def test_unknown_device_is_rejected(hass: HomeAssistant, mock_client) -> None:
    await setup_entry(hass)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "delete_program", {"device_id": "nope", "program_id": 1}, blocking=True
        )
