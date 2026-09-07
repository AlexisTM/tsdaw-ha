"""Diagnostics download: everything the device reported on the last poll."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .coordinator import TsdawConfigEntry

TO_REDACT = {"wifi_name", "mac_addr", "ip_addr", "gateway", "dns1", "dns2", "cloud_domain"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: TsdawConfigEntry
) -> dict[str, Any]:
    data = entry.runtime_data.data
    return {
        "params": async_redact_data(data.params, TO_REDACT),
        "manual": {relay: asdict(ch) for relay, ch in data.manual.items()},
        "astro": data.astro,
        "time_programs": data.programs,
        "schedule": data.schedule,
        "history": data.history,
        "holidays": data.holidays,
    }
