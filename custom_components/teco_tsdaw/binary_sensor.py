"""Binary sensors for the TECO TSDAW."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import RELAYS
from .coordinator import TsdawConfigEntry
from .entity import TsdawParamEntity, TsdawParamMixin, per_relay_entities

TRUE_VALUES = ("1", "true")


@dataclass(frozen=True, kw_only=True)
class TsdawBinarySensorDescription(TsdawParamMixin, BinarySensorEntityDescription):
    pass


BINARY_SENSORS: tuple[TsdawBinarySensorDescription, ...] = (
    TsdawBinarySensorDescription(
        key="time_set",
        param="time_set",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsdawBinarySensorDescription(
        key="device_configured",
        param="device_configured",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsdawBinarySensorDescription(
        key="wifi_client",
        param="wifi_client",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsdawBinarySensorDescription(
        key="cloud_enabled",
        param="cloud_enabled",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TsdawBinarySensorDescription(
        key="cloud_connected",
        param="cloud_connected",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TsdawConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(
        per_relay_entities(entry.runtime_data, BINARY_SENSORS, TsdawBinarySensor, RELAYS)
    )


class TsdawBinarySensor(TsdawParamEntity, BinarySensorEntity):
    entity_description: TsdawBinarySensorDescription

    @property
    def is_on(self) -> bool | None:
        raw = self.raw_value
        if raw is None:
            return None
        return raw.lower() in TRUE_VALUES
