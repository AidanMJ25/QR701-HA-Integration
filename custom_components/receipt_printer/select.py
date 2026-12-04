"""QR error-correction control."""

from homeassistant.components.select import SelectEntity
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
    async_add_entities([ReceiptPrinterCorrection(entry.runtime_data, entry)])


class ReceiptPrinterCorrection(ReceiptPrinterEntity, SelectEntity, RestoreEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = ["L", "M", "Q", "H"]

    def __init__(
        self, coordinator: ReceiptPrinterCoordinator, entry: ReceiptPrinterConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "qr_error_correction", "QR error correction")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (state := await self.async_get_last_state()) and state.state in self.options:
            self.coordinator.qr_error_correction = state.state

    @property
    def current_option(self) -> str:
        return self.coordinator.qr_error_correction

    async def async_select_option(self, option: str) -> None:
        self.coordinator.qr_error_correction = option
        self.async_write_ha_state()
