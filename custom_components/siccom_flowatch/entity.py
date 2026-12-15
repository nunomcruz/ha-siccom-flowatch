"""Base entity for one pump."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import Pump
from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import FlowatchCoordinator


class FlowatchEntity(CoordinatorEntity[FlowatchCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: FlowatchCoordinator, mac: str, key: str) -> None:
        super().__init__(coordinator)
        self.mac = mac
        self._attr_translation_key = key
        self._attr_unique_id = f"{mac}_{key}"
        pump = coordinator.data[mac]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            connections={(CONNECTION_NETWORK_MAC, mac)},
            name=pump.name.replace("_", " "),
            manufacturer=MANUFACTURER,
            model=MODEL,
            sw_version=pump.home.get("FirmwareVersion"),
        )

    @property
    def pump(self) -> Pump | None:
        return (self.coordinator.data or {}).get(self.mac)

    @property
    def available(self) -> bool:
        return super().available and self.pump is not None


def track_pumps(coordinator: FlowatchCoordinator, add_for_pump) -> None:
    """Call add_for_pump(mac) for every pump now, and for new pumps as they appear."""
    known: set[str] = set()

    def add_new() -> None:
        for mac in set(coordinator.data or {}) - known:
            known.add(mac)
            add_for_pump(mac)

    add_new()
    coordinator.config_entry.async_on_unload(coordinator.async_add_listener(add_new))
