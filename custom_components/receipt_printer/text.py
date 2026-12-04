"""Editable receipt, QR, and barcode drafts. Use actions for long payloads."""

from homeassistant.components.text import TextEntity, TextMode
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
    async_add_entities(
        [
            ReceiptPrinterText(entry.runtime_data, entry, key, name)
            for key, name in (
                ("print_text", "Print text"),
                ("qr_data", "QR data"),
                ("barcode_data", "Barcode data"),
            )
        ]
    )


class ReceiptPrinterText(ReceiptPrinterEntity, TextEntity, RestoreEntity):
    _attr_native_max = 255
    _attr_mode = TextMode.TEXT

    def __init__(
        self,
        coordinator: ReceiptPrinterCoordinator,
        entry: ReceiptPrinterConfigEntry,
        key: str,
        name: str,
    ) -> None:
        super().__init__(coordinator, entry, key, name)
        self.key = key

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (state := await self.async_get_last_state()) and state.state not in (
            "unknown",
            "unavailable",
        ):
            self.coordinator.drafts[self.key] = state.state

    @property
    def native_value(self) -> str:
        return self.coordinator.drafts[self.key]

    async def async_set_value(self, value: str) -> None:
        self.coordinator.drafts[self.key] = value
        self.async_write_ha_state()
