"""Privacy-preserving diagnostics for receipt printers."""

from __future__ import annotations

from .const import CONF_BAUDRATE, CONF_MODEL, CONF_STATUS, DEFAULT_MODEL


async def async_get_config_entry_diagnostics(hass, entry):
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
