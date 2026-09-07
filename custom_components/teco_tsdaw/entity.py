"""Base entities for the TECO TSDAW."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import (
    CONNECTION_NETWORK_MAC,
    DeviceInfo,
    format_mac,
)
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import TsdawError
from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import TsdawCoordinator, relay_device_identifier


@dataclass(frozen=True, kw_only=True)
class TsdawParamMixin:
    """Ties an entity description to a get_params name.

    `{r}` in `param` is replaced by the relay number for per-relay entities.
    """

    param: str = ""
    per_relay: bool = False
    enabled: bool = False  # most settings stay out of the registry until enabled


class TsdawEntity(CoordinatorEntity[TsdawCoordinator]):
    """Entity on the main device, or on a relay child device when relay is set."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: TsdawCoordinator, key: str, relay: int | None = None
    ) -> None:
        super().__init__(coordinator)
        self.relay = relay
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        if relay is None:
            self._attr_device_info = self._main_device_info()
        else:
            self._attr_device_info = DeviceInfo(
                identifiers={relay_device_identifier(entry.entry_id, relay)},
                name=coordinator.relay_label(relay),
                manufacturer=MANUFACTURER,
                model=f"{MODEL} relay {relay}",
                via_device=(DOMAIN, entry.entry_id),
            )

    def _main_device_info(self) -> DeviceInfo:
        coordinator = self.coordinator
        entry = coordinator.config_entry
        params = coordinator.data.params
        info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=MANUFACTURER,
            model=MODEL,
            sw_version=params.get("fw_version"),
            serial_number=params.get("sht_hostname") or None,
            configuration_url=f"http://{coordinator.client.host}/TECO_TSDAW_ovr.html",
        )
        mac = params.get("mac_addr")
        if mac and len(mac) == 17:
            info["connections"] = {(CONNECTION_NETWORK_MAC, format_mac(mac))}
        return info

    def param(self, name: str) -> str | None:
        return self.coordinator.data.params.get(name)

    async def async_set_param(self, name: str, value: str) -> None:
        try:
            await self.coordinator.client.async_set_params({name: value})
        except TsdawError as err:
            raise HomeAssistantError(f"Could not set {name}: {err}") from err
        finally:
            await self.coordinator.async_request_refresh()


class TsdawParamEntity(TsdawEntity):
    """Entity described by a TsdawParamMixin description."""

    entity_description: EntityDescription

    def __init__(
        self,
        coordinator: TsdawCoordinator,
        description: EntityDescription,
        relay: int | None = None,
    ) -> None:
        param = getattr(description, "param", "")
        self.param_name = param.format(r=relay) if relay is not None else param
        key = self.param_name or (
            f"{description.key}_R{relay}" if relay is not None else description.key
        )
        super().__init__(coordinator, key, relay)
        self.entity_description = description
        self._attr_translation_key = description.translation_key or description.key

    @property
    def entity_registry_enabled_default(self) -> bool:
        return getattr(self.entity_description, "enabled", False)

    @property
    def raw_value(self) -> str | None:
        return self.param(self.param_name) if self.param_name else None

    async def async_write_param(self, value: str) -> None:
        await self.async_set_param(self.param_name, value)


def per_relay_entities(coordinator, descriptions, cls, relays):
    """Instantiate `cls` once per relay for per_relay descriptions, once otherwise."""
    for description in descriptions:
        if getattr(description, "per_relay", False):
            for relay in relays:
                yield cls(coordinator, description, relay)
        else:
            yield cls(coordinator, description)
