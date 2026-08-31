"""Base entity for the TECO TSDAW."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import TsdawCoordinator


class TsdawEntity(CoordinatorEntity[TsdawCoordinator]):
    """Common device info."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TsdawCoordinator) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=MANUFACTURER,
            model=MODEL,
            sw_version=coordinator.data.get("fw_version"),
            configuration_url=f"http://{coordinator.client.host}/TECO_TSDAW_ovr.html",
        )
