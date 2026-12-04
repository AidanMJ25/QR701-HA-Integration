"""Thermal-printer connection lifecycle and polling."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

import serialx
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_BAUDRATE, CONF_MODEL, CONF_STATUS, DEFAULT_MODEL, DOMAIN
from .models import get_model
from .printer import PrinterTransport
from .protocol import PrinterInputError, PrinterStatus
from .types import ReceiptPrinterConfigEntry

LOGGER = logging.getLogger(__name__)


class ReceiptPrinterCoordinator(DataUpdateCoordinator[PrinterStatus | None]):
    def __init__(self, hass: HomeAssistant, entry: ReceiptPrinterConfigEntry) -> None:
        super().__init__(
            hass, LOGGER, name=DOMAIN, config_entry=entry, update_interval=timedelta(seconds=30)
        )
        self.model = entry.data.get(CONF_MODEL, DEFAULT_MODEL)
        self.capabilities = get_model(self.model)
        self.printer = PrinterTransport(
            entry.data["device"],
            entry.data[CONF_BAUDRATE],
            entry.data[CONF_STATUS],
            self.capabilities,
        )
        self.drafts = {"print_text": "", "qr_data": "", "barcode_data": ""}
        self.qr_size = 5
        self.qr_error_correction = "M"

    async def _async_update_data(self) -> PrinterStatus | None:
        try:
            status = await self.printer.check()
        except (
            OSError,
            EOFError,
            ConnectionError,
            TimeoutError,
            ValueError,
            serialx.SerialException,
        ):
            # Exception text may include a proxy URL/API key. Keep it out of logs.
            raise UpdateFailed(
                translation_domain=DOMAIN, translation_key="update_unreachable"
            ) from None
        return status

    async def async_print(self, operation: str, *args: Any, **kwargs: Any) -> None:
        try:
            payload = self.capabilities.encode(operation, *args, **kwargs)
        except PrinterInputError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=err.translation_key
            ) from err
        except ValueError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="invalid_input"
            ) from err
        try:
            await self.printer.send(payload, self._sending)
        except (
            OSError,
            EOFError,
            ConnectionError,
            TimeoutError,
            ValueError,
            serialx.SerialException,
        ):
            self.async_set_update_error(
                UpdateFailed(translation_domain=DOMAIN, translation_key="print_failed")
            )
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="print_failed"
            ) from None
        finally:
            self.sending = False
            self.async_update_listeners()
        await self.async_request_refresh()

    sending = False

    def _sending(self) -> None:
        self.sending = True
        self.async_update_listeners()
