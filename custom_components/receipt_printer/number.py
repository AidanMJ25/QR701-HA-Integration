"""QR module-size control."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .coordinator import ReceiptPrinterCoordinator
from .entity import ReceiptPrinterEntity
from .types import ReceiptPrinterConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: ReceiptPrinterConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([ReceiptPrinterSize(entry.runtime_data, entry)])


class ReceiptPrinterSize(ReceiptPrinterEntity, NumberEntity, RestoreEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 1
    _attr_native_max_value = 16
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX

    def __init__(
        self, coordinator: ReceiptPrinterCoordinator, entry: ReceiptPrinterConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "qr_size", "QR size")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if state := await self.async_get_last_state():
            try:
                self.coordinator.qr_size = max(1, min(16, int(float(state.state))))
            except ValueError, OverflowError:
                pass

    @property
    def native_value(self) -> int:
        return self.coordinator.qr_size

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.qr_size = int(value)
        self.async_write_ha_state()
