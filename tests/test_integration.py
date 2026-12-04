"""Home Assistant config flow, entity, service and unload coverage."""

import hashlib
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_component

from custom_components.receipt_printer.button import ReceiptPrinterButton
from custom_components.receipt_printer.const import DOMAIN
from custom_components.receipt_printer.diagnostics import async_get_config_entry_diagnostics
from custom_components.receipt_printer.protocol import PrinterStatus

DATA = {
    "model": "qr701",
    "name": "Receipt printer",
    "device": "esphome-hass://printer/?port_name=QR701",
    "baudrate": 9600,
    "status_enabled": True,
}
IDLE = PrinterStatus(False, False, False, False)


async def test_diagnostics_excludes_sensitive_data(hass: HomeAssistant, printer):
    entry = await load(hass)
    entry.runtime_data.drafts["print_text"] = "private receipt"
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["model"] == "qr701"
    assert result["status"] == "idle"
    assert DATA["device"] not in str(result)
    assert "private receipt" not in str(result)


@pytest.fixture(autouse=True)
def enable_integration(enable_custom_integrations):
    """Load custom components in the Home Assistant test harness."""


@pytest.fixture
def printer(hass: HomeAssistant):
    # The serial transport is mocked below. Mark USB as loaded without importing
    # its platform-specific discovery dependencies into this test environment.
    mock_component(hass, "usb")
    with (
        patch(
            "custom_components.receipt_printer.printer.PrinterTransport.check",
            new_callable=AsyncMock,
            return_value=IDLE,
        ) as check,
        patch(
            "custom_components.receipt_printer.printer.PrinterTransport.close",
            new_callable=AsyncMock,
        ) as close,
        patch(
            "custom_components.receipt_printer.printer.PrinterTransport.send",
            new_callable=AsyncMock,
        ) as send,
    ):
        yield {"check": check, "close": close, "send": send}


async def load(hass, data=None):
    entry = MockConfigEntry(domain=DOMAIN, title="Receipt printer", data=data or DATA)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_user_flow(hass: HomeAssistant, printer):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    with patch("custom_components.receipt_printer.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], DATA)
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == DATA
    assert result["result"].unique_id == hashlib.sha256(DATA["device"].encode()).hexdigest()
    printer["close"].assert_awaited()


async def test_status_timeout_returns_form(hass: HomeAssistant, printer):
    printer["check"].side_effect = TimeoutError
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data=DATA
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "no_response"}
    printer["close"].assert_awaited_once()
    printer["check"].side_effect = None
    with patch("custom_components.receipt_printer.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], DATA)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == hashlib.sha256(DATA["device"].encode()).hexdigest()


@pytest.mark.parametrize(
    ("failure", "error"),
    [
        (ConfigEntryNotReady(), "proxy_not_ready"),
        (ValueError(), "invalid_response"),
        (OSError(), "cannot_connect"),
    ],
)
async def test_flow_errors_can_recover(hass: HomeAssistant, printer, failure, error):
    printer["check"].side_effect = failure
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data=DATA
    )
    assert result["errors"] == {"base": error}
    printer["check"].side_effect = None
    with patch("custom_components.receipt_printer.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], DATA)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == hashlib.sha256(DATA["device"].encode()).hexdigest()


async def test_duplicate_port_is_rejected(hass: HomeAssistant, printer):
    entry = MockConfigEntry(domain=DOMAIN, data=DATA)
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data=DATA
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    printer["check"].assert_not_awaited()


async def test_local_port_symlink_duplicate_is_rejected(hass: HomeAssistant, printer, tmp_path):
    port = tmp_path / "ttyUSB0"
    port.touch()
    alias = tmp_path / "printer"
    alias.symlink_to(port)
    MockConfigEntry(domain=DOMAIN, data=DATA | {"device": str(alias)}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data=DATA | {"device": str(port)}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    printer["check"].assert_not_awaited()


async def test_tx_only_flow_checks_connection_and_reports_failure(hass: HomeAssistant, printer):
    printer["check"].side_effect = OSError("port unavailable")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data=DATA | {"status_enabled": False}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    printer["close"].assert_awaited_once()
    printer["check"].side_effect = None
    with patch("custom_components.receipt_printer.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], DATA | {"status_enabled": False}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == hashlib.sha256(DATA["device"].encode()).hexdigest()


async def test_connection_loss_and_recovery(hass: HomeAssistant, printer, caplog):
    entry = await load(hass)
    coordinator = entry.runtime_data
    printer["check"].side_effect = OSError("private proxy URL")
    await coordinator.async_refresh()
    assert not coordinator.last_update_success
    assert all(state.state == "unavailable" for state in hass.states.async_all())
    await coordinator.async_refresh()
    printer["check"].side_effect = None
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    messages = [record.getMessage() for record in caplog.records]
    assert sum("Error fetching receipt_printer data" in message for message in messages) == 1
    assert sum("Fetching receipt_printer data recovered" in message for message in messages) == 1
    assert not any("private proxy URL" in message for message in messages)


async def test_failed_print_reports_partial_receipt_and_recovers(hass: HomeAssistant, printer):
    entry = await load(hass)
    printer["send"].side_effect = OSError("private proxy URL")
    with pytest.raises(HomeAssistantError) as exc_info:
        await entry.runtime_data.async_print("print_text", "hello")
    assert exc_info.value.translation_key == "print_failed"
    assert not entry.runtime_data.last_update_success
    assert not entry.runtime_data.sending
    printer["send"].side_effect = None
    await entry.runtime_data.async_refresh()
    assert entry.runtime_data.last_update_success


async def test_model_validation_fallback_is_translated(hass: HomeAssistant, printer):
    entry = await load(hass)
    with patch.object(type(entry.runtime_data.capabilities), "encode", side_effect=ValueError):
        with pytest.raises(ServiceValidationError) as exc_info:
            await entry.runtime_data.async_print("print_text", "hello")
    assert exc_info.value.translation_key == "invalid_input"
    printer["send"].assert_not_awaited()


async def test_setup_entities_print_action_and_unload(hass: HomeAssistant, printer):
    entry = await load(hass)
    states = hass.states.async_all()
    assert len(states) == 15
    assert any(state.state == "idle" for state in states if state.domain == "sensor")
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert len(devices) == 1
    device = devices[0]
    await hass.services.async_call(
        DOMAIN, "print_text", {"device_id": device.id, "text": "Hello"}, blocking=True
    )
    assert printer["send"].await_args.args[0] == b"\x1b@Hello\n\n\n\n"
    await hass.config_entries.async_unload(entry.entry_id)
    printer["close"].assert_awaited_once()


async def test_print_button_uses_model_text_operation(hass: HomeAssistant, printer):
    entry = await load(hass)
    entry.runtime_data.drafts["print_text"] = "Hello"
    await ReceiptPrinterButton(entry.runtime_data, entry, "print", "Print").async_press()
    assert printer["send"].await_args.args[0] == b"\x1b@Hello\n\n\n\n"


@pytest.mark.parametrize(
    ("key", "operation", "args"),
    [
        ("print_markdown", "print_markdown", ("receipt",)),
        ("print_qr", "print_qr", ("qr", 5, "M")),
        ("print_barcode", "print_barcode", ("1234",)),
        ("feed", "feed", (3,)),
        ("cut", "cut", (3,)),
    ],
)
async def test_buttons_dispatch_operations(hass: HomeAssistant, printer, key, operation, args):
    entry = await load(hass)
    coordinator = entry.runtime_data
    coordinator.drafts.update(print_text="receipt", qr_data="qr", barcode_data="1234")
    with patch.object(coordinator, "async_print", new_callable=AsyncMock) as send:
        await ReceiptPrinterButton(coordinator, entry, key, key).async_press()
    send.assert_awaited_once_with(operation, *args)


async def test_refresh_button_and_action(hass: HomeAssistant, printer):
    entry = await load(hass)
    device = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)[0]
    with patch.object(
        entry.runtime_data, "async_request_refresh", new_callable=AsyncMock
    ) as refresh:
        await ReceiptPrinterButton(
            entry.runtime_data, entry, "refresh_status", "Refresh"
        ).async_press()
        await hass.services.async_call(
            DOMAIN, "refresh_status", {"device_id": device.id}, blocking=True
        )
    assert refresh.await_count == 2


async def test_editable_controls(hass: HomeAssistant, printer):
    entry = await load(hass)
    entities = {
        state.domain: state.entity_id
        for state in hass.states.async_all()
        if state.domain in {"number", "select", "text"}
    }
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entities["number"], "value": 7}, blocking=True
    )
    await hass.services.async_call(
        "select", "select_option", {"entity_id": entities["select"], "option": "H"}, blocking=True
    )
    await hass.services.async_call(
        "text", "set_value", {"entity_id": entities["text"], "value": "hello"}, blocking=True
    )
    assert entry.runtime_data.qr_size == 7
    assert entry.runtime_data.qr_error_correction == "H"
    assert "hello" in entry.runtime_data.drafts.values()


async def test_invalid_saved_size_falls_back_to_default(hass: HomeAssistant, printer):
    with patch(
        "custom_components.receipt_printer.number.ReceiptPrinterSize.async_get_last_state",
        new_callable=AsyncMock,
        return_value=State("number.old_size", "not-a-number"),
    ):
        entry = await load(hass)
    assert entry.runtime_data.qr_size == 5


async def test_sensor_reports_sending_during_print(hass: HomeAssistant, printer):
    entry = await load(hass)
    sensor = hass.states.async_all("sensor")[0].entity_id

    async def send(payload, on_sending):
        on_sending()
        assert hass.states.get(sensor).state == "sending"

    printer["send"].side_effect = send
    await entry.runtime_data.async_print("print_text", "hello")
    assert hass.states.get(sensor).state == "idle"


async def test_tx_only_has_no_fault_sensors(hass: HomeAssistant, printer):
    printer["check"].return_value = None
    await load(hass, DATA | {"status_enabled": False})
    assert not hass.states.async_all("binary_sensor")
    assert hass.states.async_all("sensor")[0].state == "unknown"


async def test_unknown_device_and_invalid_barcode(hass: HomeAssistant, printer):
    entry = await load(hass)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "print_text", {"device_id": "missing", "text": "Hello"}, blocking=True
        )
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert len(devices) == 1
    device = devices[0]
    with pytest.raises(ServiceValidationError) as exc_info:
        await hass.services.async_call(
            DOMAIN,
            "print_barcode",
            {"device_id": device.id, "text": "123", "format": "ITF"},
            blocking=True,
        )
    assert exc_info.value.translation_key == "barcode_itf"
    printer["send"].assert_not_awaited()


async def test_setup_failure_closes_port(hass: HomeAssistant, printer):
    printer["check"].side_effect = TimeoutError
    entry = MockConfigEntry(domain=DOMAIN, title="Receipt printer", data=DATA)
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is config_entries.ConfigEntryState.SETUP_RETRY
    printer["close"].assert_awaited_once()


async def test_reconfigure_releases_exclusive_port(hass: HomeAssistant, printer):
    entry = await load(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], DATA | {"baudrate": 19200}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert entry.data["baudrate"] == 19200
    assert printer["close"].await_count >= 2


async def test_reconfigure_rejects_port_owned_by_another_entry(hass: HomeAssistant, printer):
    entry = await load(hass)
    other = MockConfigEntry(domain=DOMAIN, data=DATA | {"device": "/dev/other"})
    other.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], DATA | {"device": "/dev/other"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data == DATA
    assert entry.state is config_entries.ConfigEntryState.LOADED


async def test_reconfigure_unload_failure(hass: HomeAssistant, printer):
    entry = await load(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    with patch.object(hass.config_entries, "async_unload", return_value=False):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], DATA)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "cannot_unload"
    assert entry.state is config_entries.ConfigEntryState.LOADED


async def test_reconfigure_failure_restores_original_entry(hass: HomeAssistant, printer):
    entry = await load(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    printer["check"].side_effect = [TimeoutError(), IDLE]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], DATA | {"baudrate": 19200}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "no_response"}
    assert entry.data == DATA
    assert entry.state is config_entries.ConfigEntryState.LOADED
    printer["check"].side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], DATA | {"baudrate": 19200}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["baudrate"] == 19200


async def test_model_dropdown(hass: HomeAssistant, printer):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    fields = {key.schema: value for key, value in result["data_schema"].schema.items()}
    selector = fields["model"]
    assert selector.config["mode"] == "dropdown"
    assert selector.config["options"] == [
        {"value": "qr701", "label": "QR701"},
        {"value": "rp326", "label": "Rongta RP326"},
    ]


async def test_rp326_model_print_and_cut(hass: HomeAssistant, printer):
    entry = await load(hass, DATA | {"model": "rp326"})
    assert len(hass.states.async_all()) == 16
    device = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)[0]
    assert device.manufacturer == "Rongta"
    assert device.model == "RP326 80 mm RS-232"
    await hass.services.async_call(
        DOMAIN, "print_text", {"device_id": device.id, "text": "X" * 49}, blocking=True
    )
    assert b"X" * 48 + b"\nX\n" in printer["send"].await_args.args[0]
    await hass.services.async_call(
        DOMAIN, "cut", {"device_id": device.id, "lines": 2}, blocking=True
    )
    assert printer["send"].await_args.args[0] == b"\x1bd\x02\x1dV\x01"


async def test_qr701_rejects_cutter(hass: HomeAssistant, printer):
    entry = await load(hass)
    device = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)[0]
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "cut", {"device_id": device.id}, blocking=True)
    printer["send"].assert_not_awaited()


async def test_missing_model_defaults_to_qr701(hass: HomeAssistant, printer):
    entry = await load(hass, {key: value for key, value in DATA.items() if key != "model"})
    assert entry.runtime_data.model == "qr701"
    assert len(hass.states.async_all()) == 15


async def test_rp326_rejects_unsupported_baud(hass: HomeAssistant, printer):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data=DATA | {"model": "rp326", "baudrate": 57600}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "unsupported_baudrate"}
    printer["check"].assert_not_awaited()
    with patch("custom_components.receipt_printer.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], DATA)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == hashlib.sha256(DATA["device"].encode()).hexdigest()


async def test_unknown_model_is_rejected_before_opening_port(hass: HomeAssistant, printer):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data=DATA | {"model": "not-a-printer"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "unsupported_model"}
    printer["check"].assert_not_awaited()
    with patch("custom_components.receipt_printer.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], DATA)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == hashlib.sha256(DATA["device"].encode()).hexdigest()


async def test_reconfigure_model(hass: HomeAssistant, printer):
    entry = await load(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], DATA | {"model": "rp326"}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert entry.runtime_data.model == "rp326"
    assert len(hass.states.async_all()) == 16
