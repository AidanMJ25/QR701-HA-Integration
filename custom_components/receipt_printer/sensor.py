"""Printer status; sending is local transmission, not mechanical completion."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_STATUS, STATUS_OPTIONS
from .coordinator import ReceiptPrinterCoordinator
from .entity import ReceiptPrinterEntity
from .types import ReceiptPrinterConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: ReceiptPrinterConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([ReceiptPrinterStatus(entry.runtime_data, entry)])


class ReceiptPrinterStatus(ReceiptPrinterEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUS_OPTIONS

    def __init__(
        self, coordinator: ReceiptPrinterCoordinator, entry: ReceiptPrinterConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "status", "Status")
        self._attr_extra_state_attributes = {"status_enabled": entry.data[CONF_STATUS]}

    @property
    def native_value(self) -> str:
        if self.coordinator.sending:
            return "sending"
        return self.coordinator.data.state if self.coordinator.data is not None else "unknown"
