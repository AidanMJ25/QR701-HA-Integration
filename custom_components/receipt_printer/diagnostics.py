"""Privacy-preserving diagnostics for receipt printers."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .const import CONF_BAUDRATE, CONF_MODEL, CONF_STATUS, DEFAULT_MODEL
from .types import ReceiptPrinterConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ReceiptPrinterConfigEntry
) -> dict[str, Any]:
    """Return configuration and status without port URLs or receipt contents."""
    coordinator = entry.runtime_data
    status = coordinator.data
    return {
        "model": entry.data.get(CONF_MODEL, DEFAULT_MODEL),
        "baudrate": entry.data.get(CONF_BAUDRATE),
        "status_enabled": entry.data.get(CONF_STATUS),
        "available": coordinator.last_update_success,
        "status": status.state if status is not None else None,
    }
