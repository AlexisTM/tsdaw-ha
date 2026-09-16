"""Setup the integration against the fake client and check the entities."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from homeassistant.const import CONF_HOST, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.teco_tsdaw.const import DOMAIN, SCAN_INTERVAL

from .conftest import LABEL_R1, LABEL_R2, device_params


async def setup_entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_HOST: "192.168.178.81"}, title="TECO TSDAW (test)"
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def local(state: str) -> str:
    """Timestamp state rendered in HA's configured time zone, e.g. 2026-09-07 06:35."""
    return dt_util.as_local(dt_util.parse_datetime(state)).strftime("%Y-%m-%d %H:%M")


def entity_id(hass: HomeAssistant, entry: MockConfigEntry, platform: str, key: str) -> str:
    registry = er.async_get(hass)
    found = registry.async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}_{key}")
    assert found, f"no {platform} entity with unique id suffix {key}"
    return found


async def test_relay_devices_use_backend_labels(hass: HomeAssistant, mock_client) -> None:
    entry = await setup_entry(hass)
    registry = dr.async_get(hass)

    relay1 = registry.async_get_device(identifiers={(DOMAIN, f"{entry.entry_id}_relay_1")})
    relay2 = registry.async_get_device(identifiers={(DOMAIN, f"{entry.entry_id}_relay_2")})
    assert relay1.name == LABEL_R1
    assert relay2.name == LABEL_R2
    main = registry.async_get_device(identifiers={(DOMAIN, entry.entry_id)})
    assert relay1.via_device_id == main.id
    assert main.sw_version == "1.64"
    assert main.serial_number == "TSDAW_44479463"

    switch1 = hass.states.get(entity_id(hass, entry, "switch", "relay_1"))
    assert switch1.state == STATE_ON
    assert switch1.attributes["friendly_name"] == LABEL_R1
    switch2 = hass.states.get(entity_id(hass, entry, "switch", "relay_2"))
    assert switch2.state == STATE_OFF
    assert switch2.attributes["friendly_name"] == LABEL_R2


async def test_active_mode_is_an_enum(hass: HomeAssistant, mock_client) -> None:
    entry = await setup_entry(hass)

    mode1 = hass.states.get(entity_id(hass, entry, "sensor", "mode_active_R1"))
    assert mode1.state == "time_program"
    assert mode1.attributes["device_class"] == "enum"
    assert "manual_temporary_delayed" in mode1.attributes["options"]
    assert mode1.attributes["friendly_name"] == f"{LABEL_R1} Active mode"
    assert mode1.attributes["raw_mode"] == "4"

    mode2 = hass.states.get(entity_id(hass, entry, "sensor", "mode_active_R2"))
    assert mode2.state == "idle"


async def test_api_information_is_exposed(
    hass: HomeAssistant, mock_client, all_entities_enabled
) -> None:
    entry = await setup_entry(hass)
    get = lambda platform, key: hass.states.get(entity_id(hass, entry, platform, key))

    assert get("select", "mode_R2").state == "astro_time_program"
    assert get("binary_sensor", "time_set").state == STATE_ON
    assert get("binary_sensor", "cloud_connected").state == STATE_OFF
    assert get("sensor", "op_hours_R1").state == "852"
    assert get("sensor", "mode_pin").state == "inactive"

    assert local(get("sensor", "relay_sunrise_R1").state) == "2026-09-07 06:35"
    assert local(get("sensor", "sunrise").state) == "2026-09-07 07:05"
    assert local(get("sensor", "current_time").state) == "2026-09-07 15:27"
    next_program = get("sensor", "next_program_R1")
    assert local(next_program.state) == "2026-09-07 16:00"
    assert next_program.attributes["action"] == "off"
    assert next_program.attributes["time"] == "16:00"
    assert next_program.attributes["programs"][0] == {
        "id": 1, "repeat": "daily", "action": "off", "channel": 1,
        "time": "16:00", "date": "2026-09-07",
    }
    programs = get("sensor", "time_programs_R1")
    assert programs.state == "2"
    assert programs.attributes["programs"][1] == {
        "program_id": 2, "repeat": "daily", "action": "on", "channel": 1, "time": "13:30",
    }
    weekly = get("sensor", "time_programs_R2")
    assert weekly.state == "1"
    assert weekly.attributes["programs"] == [{
        "program_id": 3, "repeat": "weekly", "action": "off", "channel": 2,
        "time": "03:00", "weekdays": ["monday", "sunday"],
    }]
    assert get("sensor", "next_program_action_R1").state == "off"
    assert get("sensor", "next_program_action_R1").attributes["device_class"] == "enum"
    assert get("sensor", "next_program_action_R2").state == "unknown"
    last_program = get("sensor", "last_program_R1")
    assert local(last_program.state) == "2026-09-07 13:30"
    assert last_program.attributes["action"] == "on"
    assert get("sensor", "last_program_action_R1").state == "on"
    assert get("sensor", "holidays").state == "0"


async def test_controls_write_to_the_device(hass: HomeAssistant, mock_client) -> None:
    entry = await setup_entry(hass)

    await hass.services.async_call(
        "select", "select_option",
        {"entity_id": entity_id(hass, entry, "select", "mode_R1"), "option": "locked"},
        blocking=True,
    )
    mock_client.async_set_params.assert_awaited_with({"mode_R1": "6"})

    await hass.services.async_call(
        "switch", "turn_off",
        {"entity_id": entity_id(hass, entry, "switch", "relay_1")},
        blocking=True,
    )
    mock_client.async_set_relay.assert_awaited_with(1, False, permanent=False)


async def test_label_change_renames_relay_device(
    hass: HomeAssistant, mock_client, freezer: FrozenDateTimeFactory
) -> None:
    entry = await setup_entry(hass)
    params = device_params()
    params["label_R1"] = "Boiler"
    mock_client.async_get_params.return_value = params

    freezer.tick(SCAN_INTERVAL + timedelta(seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    registry = dr.async_get(hass)
    relay1 = registry.async_get_device(identifiers={(DOMAIN, f"{entry.entry_id}_relay_1")})
    assert relay1.name == "Boiler"


async def test_unlabelled_relay_falls_back_to_entry_title(
    hass: HomeAssistant, mock_client
) -> None:
    params = device_params()
    params["label_R1"] = ""
    mock_client.async_get_params.return_value = params
    entry = await setup_entry(hass)

    registry = dr.async_get(hass)
    relay1 = registry.async_get_device(identifiers={(DOMAIN, f"{entry.entry_id}_relay_1")})
    assert relay1.name == "TECO TSDAW (test) - Relay 1"
    switch1 = hass.states.get(entity_id(hass, entry, "switch", "relay_1"))
    assert switch1.attributes["friendly_name"] == "TECO TSDAW (test) - Relay 1"


async def test_only_essentials_enabled_by_default(hass: HomeAssistant, mock_client) -> None:
    entry = await setup_entry(hass)
    registry = er.async_get(hass)
    entries = er.async_entries_for_config_entry(registry, entry.entry_id)

    enabled = sorted(e.unique_id.removeprefix(f"{entry.entry_id}_") for e in entries if not e.disabled)
    assert enabled == [
        "mode_R1", "mode_R2",
        "mode_active_R1", "mode_active_R2",
        "next_program_R1", "next_program_R2",
        "next_program_action_R1", "next_program_action_R2",
        "relay_1", "relay_2",
        "time_programs_R1", "time_programs_R2",
    ]
    disabled = [e for e in entries if e.disabled]
    assert len(disabled) > 30
    assert all(e.disabled_by is er.RegistryEntryDisabler.INTEGRATION for e in disabled)
    # settings live in the Configure dialog, not as entities
    assert not any(e.domain in ("number", "text", "time") for e in entries)
    assert not any(e.domain == "switch" and "astro" in e.unique_id for e in entries)


async def test_retired_setting_entities_are_removed(hass: HomeAssistant, mock_client) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_HOST: "192.168.178.81"}, title="TECO TSDAW (test)"
    )
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    stale = [
        registry.async_get_or_create(domain, DOMAIN, f"{entry.entry_id}_{key}", config_entry=entry).entity_id
        for domain, key in (
            ("number", "sunset_offset_R1"),
            ("text", "label_R1"),
            ("time", "astro_intr_ton_R1"),
            ("switch", "astro_set_day1_R1"),
            ("select", "language"),
        )
    ]
    kept = registry.async_get_or_create(
        "select", DOMAIN, f"{entry.entry_id}_mode_R1", config_entry=entry
    ).entity_id

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert all(registry.async_get(e) is None for e in stale)
    assert registry.async_get(kept) is not None
