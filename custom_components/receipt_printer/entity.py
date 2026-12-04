"""Shared device identity and availability."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ReceiptPrinterCoordinator
from .types import ReceiptPrinterConfigEntry


class ReceiptPrinterEntity(CoordinatorEntity[ReceiptPrinterCoordinator]):
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ReceiptPrinterCoordinator,
        entry: ReceiptPrinterConfigEntry,
        key: str,
        name: str,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=coordinator.capabilities.manufacturer,
            model=coordinator.capabilities.device_model,
        )
