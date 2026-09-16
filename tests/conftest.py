"""Shared fixtures: a fake TSDAW client with data shaped like a real device."""

from __future__ import annotations

from unittest.mock import AsyncMock, PropertyMock, patch

import pytest

from custom_components.teco_tsdaw.api import ManualChannel
from custom_components.teco_tsdaw.const import POLL_NAMES

LABEL_R1 = "Chauffe eau principal"
LABEL_R2 = "Chauffe eau étage"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def all_entities_enabled():
    """Most entities are disabled by default; tests that read them opt in."""
    with patch(
        "custom_components.teco_tsdaw.entity.TsdawParamEntity.entity_registry_enabled_default",
        new_callable=PropertyMock,
        return_value=True,
    ):
        yield


def device_params() -> dict[str, str]:
    params = {name: "1" for name in POLL_NAMES}
    params.update(
        {
            "label_R1": LABEL_R1,
            "label_R2": LABEL_R2,
            "state_R1": "ON",
            "state_R2": "OFF",
            "mode_active_R1": "4",
            "mode_active_R2": "0",
            "relay_action_R1": "0",
            "relay_action_R2": "0",
            "mode_R1": "1",
            "mode_R2": "3",
            "fw_version": "1.64",
            "current_date": "2026-09-07",
            "current_time": "15:27",
            "battery": "0",
            "ntp_synced": "83802",
            "time_set": "1",
            "device_configured": "true",
            "wifi_client": "true",
            "cloud_enabled": "false",
            "cloud_connected": "false",
            "wifi_name": "ssid",
            "mac_addr": "2C:6A:6F:10:A5:A9",
            "sht_hostname": "TSDAW_44479463",
            "mdns_hostname": "WaterHeaters",
            "ip_addr": "192.168.178.81",
            "latitude": "50.85",
            "longitude": "4.35",
            "language": "14",
            "timezone_region": "8",
            "mode_wifi": "2",
            "mode_pin": "1",
            "sunset_offset_R1": "0",
            "sunrise_offset_R1": "-30",
            "astro_intr_R1": "false",
            "astro_intr_toff_R1": "23:30",
            "astro_intr_ton_R1": "05:00",
            "op_hours_R1": "852",
            "ntp_server": "",
            "ntp_time_update": "1440",
            "astro_intr_doff_R1": "5",
            "astro_intr_don_R1": "5",
        }
    )
    return params


@pytest.fixture
def mock_client():
    client = AsyncMock()
    client.host = "192.168.178.81"
    client.async_get_params.return_value = device_params()
    client.async_get_manual.return_value = {
        1: ManualChannel("ON", "4", "0"),
        2: ManualChannel("OFF", "0", "0"),
    }
    client.async_get_astro.return_value = {
        "sunrise_r1": {"hours": 6, "minutes": 35},
        "sunrise_r2": {"hours": 7, "minutes": 5},
        "sunrise": {"hours": 7, "minutes": 5},
        "sunset_r1": {"hours": 20, "minutes": 14},
        "sunset_r2": {"hours": 20, "minutes": 14},
        "sunset": {"hours": 20, "minutes": 14},
    }
    client.async_get_time_programs.return_value = [
        {"repeat": 1, "action": 2, "channel": 1, "s_time": {"hours": 16, "minutes": 0}},
        {"repeat": 1, "action": 1, "channel": 1, "s_time": {"hours": 13, "minutes": 30}},
        {"repeat": 2, "action": 2, "channel": 2, "s_time": {"hours": 3, "minutes": 0},
         "days": [True, False, False, False, False, False, True]},
    ]
    client.async_get_program_schedule.return_value = [
        {"id": 2, "repeat": 1, "action": 2, "channel": 1,
         "s_time": {"year": 2026, "month": 9, "day": 8, "hours": 12, "minutes": 0}},
        {"id": 1, "repeat": 1, "action": 2, "channel": 1,
         "s_time": {"year": 2026, "month": 9, "day": 7, "hours": 16, "minutes": 0}},
    ]
    client.async_get_program_history.return_value = [
        {"id": 3, "repeat": 1, "action": 1, "channel": 1,
         "s_time": {"year": 2026, "month": 9, "day": 7, "hours": 13, "minutes": 30}},
    ]
    client.async_get_holidays.return_value = []
    client.async_save_program.return_value = None
    client.async_delete_program.return_value = None
    client.async_delete_all_programs.return_value = None
    with patch("custom_components.teco_tsdaw.TsdawClient", return_value=client):
        yield client
