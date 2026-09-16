"""The Configure dialog: menu, Home Assistant option, device and relay settings."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, section

from custom_components.teco_tsdaw.api import TsdawConnectionError
from custom_components.teco_tsdaw.const import WEEKDAYS

from .conftest import LABEL_R1, LABEL_R2, device_params
from .test_entities import entity_id, setup_entry


def suggested(result) -> dict[str, Any]:
    """Flatten the pre-filled form values, section fields as "section.key"."""
    values: dict[str, Any] = {}
    for key, validator in result["data_schema"].schema.items():
        if isinstance(validator, section):
            for inner in validator.schema.schema:
                if inner.description:
                    values[f"{key}.{inner}"] = inner.description["suggested_value"]
        elif key.description:
            values[str(key)] = key.description["suggested_value"]
    return values


def device_input(**overrides) -> dict[str, Any]:
    """A full device form submission matching the fixture, like the frontend sends."""
    data = {
        "language": "fr",
        "location": {"location_source": "city_list", "latitude": 50.85, "longitude": 4.35},
        "clock": {
            "time_format": "24h",
            "first_day_of_week": "monday",
            "summer_time": "auto",
            "timezone_region": "europe",
            "time_correction": 1,
        },
        "ntp": {"ntp_server": "", "ntp_update_interval": 1440},
    }
    for key, value in overrides.items():
        if isinstance(value, dict):
            data[key].update(value)
        else:
            data[key] = value
    return data


async def open_step(hass: HomeAssistant, entry, step: str):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": step}
    )


async def test_menu_lists_relays_by_name(hass: HomeAssistant, mock_client) -> None:
    entry = await setup_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["integration", "device", "relay_1", "relay_2"]
    assert result["description_placeholders"] == {"relay_1": LABEL_R1, "relay_2": LABEL_R2}


async def test_override_mode_is_stored_and_applied(hass: HomeAssistant, mock_client) -> None:
    entry = await setup_entry(hass)
    result = await open_step(hass, entry, "integration")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "integration"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"override_mode": "permanent"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {"override_mode": "permanent"}

    await hass.services.async_call(
        "switch", "turn_off",
        {"entity_id": entity_id(hass, entry, "switch", "relay_1")},
        blocking=True,
    )
    mock_client.async_set_relay.assert_awaited_with(1, False, permanent=True)


async def test_device_form_shows_device_values_and_writes_only_changes(
    hass: HomeAssistant, mock_client
) -> None:
    entry = await setup_entry(hass)
    mock_client.async_get_params.reset_mock()

    result = await open_step(hass, entry, "device")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "device"
    names = mock_client.async_get_params.await_args.args[0]
    assert {"language", "location", "latitude", "time_form", "ntp_time_update"} <= set(names)
    assert "label_R1" not in names

    values = suggested(result)
    assert values["language"] == "fr"
    assert values["location.location_source"] == "city_list"
    assert values["location.latitude"] == 50.85
    assert values["clock.timezone_region"] == "europe"
    assert values["clock.first_day_of_week"] == "monday"
    assert values["ntp.ntp_server"] == ""

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        device_input(
            language="de",
            location={"location_source": "coordinates"},
            ntp={"ntp_server": "pool.ntp.org"},
        ),
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    mock_client.async_set_params.assert_awaited_once_with(
        {"language": "8", "location": "2", "ntp_server": "pool.ntp.org"}
    )
    # device settings are not Home Assistant options
    assert entry.options == {}


async def test_relay_form_maps_weekdays_times_and_name(hass: HomeAssistant, mock_client) -> None:
    params = device_params()
    for d in range(1, 8):
        params[f"astro_set_day{d}_R1"] = "true"
        params[f"astro_rise_day{d}_R1"] = "true" if d >= 6 else "false"
    mock_client.async_get_params.return_value = params
    entry = await setup_entry(hass)

    result = await open_step(hass, entry, "relay_1")
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "relay"
    assert result["description_placeholders"] == {"relay": LABEL_R1}

    values = suggested(result)
    assert values["name"] == LABEL_R1
    assert values["locked_state"] == "off"
    assert values["astro.sunset_action"] == "on"
    assert values["astro.sunset_days"] == list(WEEKDAYS)
    assert values["astro.sunrise_days"] == ["saturday", "sunday"]
    assert values["astro.sunrise_offset"] == -30
    assert values["night.night_interruption"] is False
    assert values["night.off_time"] == "23:30:00"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "name": "Boiler",
            "locked_state": "off",
            "astro": {
                "sunset_action": "on",
                "sunset_days": ["monday", "friday"],
                "sunset_offset": 0,
                "sunrise_action": "on",
                "sunrise_days": ["saturday", "sunday"],
                "sunrise_offset": -30,
            },
            "output": {
                "astro_output": "on_off",
                "astro_pulse": 1,
                "astro_cycle_on": 1,
                "astro_cycle_off": 1,
                "astro_cycle_start": "start_on",
            },
            "night": {
                "night_interruption": True,
                "off_time": "22:15:00",
                "off_duration": 5,
                "on_time": "05:00:00",
                "on_duration": 5,
            },
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    mock_client.async_set_params.assert_awaited_once_with(
        {
            "label_R1": "Boiler",
            "astro_set_day2_R1": "false",
            "astro_set_day3_R1": "false",
            "astro_set_day4_R1": "false",
            "astro_set_day6_R1": "false",
            "astro_set_day7_R1": "false",
            "astro_intr_R1": "true",
            "astro_intr_toff_R1": "22:15",
        }
    )


async def test_second_relay_uses_its_own_params(hass: HomeAssistant, mock_client) -> None:
    entry = await setup_entry(hass)
    mock_client.async_get_params.reset_mock()
    result = await open_step(hass, entry, "relay_2")
    assert result["description_placeholders"] == {"relay": LABEL_R2}
    names = mock_client.async_get_params.await_args.args[0]
    assert "label_R2" in names and "astro_set_day7_R2" in names
    assert not any(n.endswith("_R1") for n in names)


async def test_write_failure_keeps_the_form_open(hass: HomeAssistant, mock_client) -> None:
    entry = await setup_entry(hass)
    mock_client.async_set_params.side_effect = TsdawConnectionError("boom")
    result = await open_step(hass, entry, "device")

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], device_input(language="de")
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert suggested(result)["language"] == "de"


async def test_unreachable_device_aborts_settings(hass: HomeAssistant, mock_client) -> None:
    entry = await setup_entry(hass)
    mock_client.async_get_params.side_effect = TsdawConnectionError("boom")
    result = await open_step(hass, entry, "relay_2")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "cannot_connect"
