"""Hardware fault sensors, only exposed when RX queries are enabled."""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_STATUS
from .coordinator import ReceiptPrinterCoordinator
from .entity import ReceiptPrinterEntity
from .types import ReceiptPrinterConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: ReceiptPrinterConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    if entry.data[CONF_STATUS]:
        async_add_entities(
            [
                ReceiptPrinterFault(
                    entry.runtime_data,
                    entry,
                    "paper_out",
                    "Paper out",
                    BinarySensorDeviceClass.PROBLEM,
                ),
                ReceiptPrinterFault(
                    entry.runtime_data,
                    entry,
                    "cover_open",
                    "Cover",
                    BinarySensorDeviceClass.OPENING,
                ),
                ReceiptPrinterFault(
                    entry.runtime_data, entry, "error", "Error", BinarySensorDeviceClass.PROBLEM
                ),
            ]
        )


class ReceiptPrinterFault(ReceiptPrinterEntity, BinarySensorEntity):
    def __init__(
        self,
        coordinator: ReceiptPrinterCoordinator,
        entry: ReceiptPrinterConfigEntry,
        key: str,
        name: str,
        device_class: BinarySensorDeviceClass,
    ) -> None:
        super().__init__(coordinator, entry, key, name)
        self.key = key
        self._attr_device_class = device_class

    @property
    def is_on(self) -> bool | None:
        return (
            getattr(self.coordinator.data, self.key) if self.coordinator.data is not None else None
        )
