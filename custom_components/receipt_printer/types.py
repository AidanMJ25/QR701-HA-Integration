"""Shared Home Assistant integration types."""

from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry

if TYPE_CHECKING:
    from .coordinator import ReceiptPrinterCoordinator

type ReceiptPrinterConfigEntry = ConfigEntry[ReceiptPrinterCoordinator]
