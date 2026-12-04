# Thermal Receipt Printer for Home Assistant

A custom Home Assistant integration for QR701 and Rongta RP326 thermal receipt printers.
Choose your model from the **Printer model** dropdown during setup.
Home Assistant renders receipts and sends ESC/POS commands through **ESPHome Serial
Proxy**. The ESP32 exposes the printer UART using the stock `serial_proxy`
component.

The integration uses [`serialx`](https://github.com/puddly/serialx) for serial
transport. It generates ESC/POS bytes itself; it does not use a separate ESC/POS
printing library.

## Supported printers

| Model | Connection | Text width | Cutter |
| --- | --- | --- | --- |
| QR701 | TTL UART | 32 columns | No |
| Rongta RP326 | RS-232 through a MAX3232 or RS-232 adapter | 48 columns | Yes |

Both models use the same installation and setup screen. For RP326 wiring, see
[the RP326 guide](docs/rp326.md).

The drivers are based on the available protocol information; physical output and
status still need verification on each model and firmware revision. Other printer
models, USB printer-class devices, and network printers have not been verified
and are not currently supported. ESC/POS compatibility alone is not a guarantee
of compatibility with either driver.

## Requirements

- Home Assistant **2026.11 or newer**. This targets its `SerialPortSelector`,
  `probatio`, and `serialx` APIs, following the LG TV via Serial integration.
- ESPHome firmware with `serial_proxy` support, already added to Home Assistant.
- Your printer's correct power supply and serial wiring. Start with **9600 baud,
  8-N-1** unless its self-test page says otherwise.
- Printer RX is required. Printer TX is optional; enable hardware status only if
  printer TX is connected to ESP RX at a safe logic voltage.

## ESPHome configuration

The following configuration has been tested with the QR701 and this integration:

```yaml
uart:
  id: printer_uart
  tx_pin: GPIO17       # ESP32 TX → QR701 RXD
  rx_pin: GPIO16       # ESP32 RX ← QR701 TXD
  baud_rate: 9600
  data_bits: 8
  parity: NONE
  stop_bits: 1

serial_proxy:
  - id: printer_serial
    uart_id: printer_uart
    name: "Receipt Printer TTL"
    port_type: TTL
```

Merge this into your existing ESPHome configuration, keeping your board, Wi-Fi,
API, OTA and logger settings. The UART uses **9600 baud, 8 data bits, no parity,
and 1 stop bit**. `printer_serial` is the ESPHome component ID;
**Receipt Printer TTL** is the port name shown in Home Assistant.

For transmit-only wiring, omit `rx_pin` and disable hardware status in the
integration. With printer TXD connected safely to GPIO16, hardware status can be
enabled if the printer firmware supports the status commands.

The same configuration is available in [examples/esphome.yaml](examples/esphome.yaml).

## Install

1. Copy `custom_components/receipt_printer` into `/config/custom_components/receipt_printer` on Home
   Assistant. Restart Home Assistant.
2. Add the UART and serial proxy configuration above to your ESPHome device,
   then flash it. If `printer_uart` already exists, update that block instead of
   defining it twice.
3. Confirm the ESPHome device is connected in Home Assistant.
4. Open **Settings → Devices & services → Add integration → Thermal Receipt Printer**.
5. Choose **QR701** or **Rongta RP326** in **Printer model**, select its serial port,
   and match the baud rate to your printer. Choose whether hardware status is
   enabled. Setup opens the port and, when enabled, verifies
   all four status replies. With hardware status disabled, setup can verify only
   that the serial connection opens, not that the printer is connected or ready.
   Setup does not print anything.

The serial selector supplies an `esphome-hass://...` URL. `serialx` uses Home
Assistant's existing ESPHome API connection, including its authentication; there
is no TCP-to-UART server, MQTT broker, or manually copied encryption key involved.
The `usb` dependency registers the transport while ESPHome starts. The integration
also accepts local serial paths and other serialx URLs through the selector.

The original QR701 ESPHome external component can remain configured alongside
`serial_proxy` on `printer_uart`; removing it is not required. Coordinate print
jobs and status polling so the two control paths do not send commands or consume
status replies at the same time. Keep UART logging off this printer UART.

This is a breaking rename: previous `qr701` and standalone `rp326` config
entries and automations do not migrate. Remove those integrations, add the
printer again through **Thermal Receipt Printer**, and update automations to use
the `receipt_printer.*` actions and new device ID.

For HACS, add `https://github.com/AidanMJ25/QR701-HA-Integration` as a custom
repository with category **Integration**, then install and restart. The original
ESPHome external-component repository is separate and remains available.

## Controls

Each printer appears as a device with the following entities. Use **Reconfigure**
to change its model, port, baud rate, or hardware-status setting.

| Entity | Type | Function |
| --- | --- | --- |
| Print text | Text input | Receipt draft used by **Print** and **Print Markdown**. |
| QR data | Text input | Draft used by **Print QR**. |
| Barcode data | Text input | Draft used by **Print barcode**. |
| Print | Button | Prints the Print text draft as plain text. |
| Print Markdown | Button | Prints the Print text draft with supported Markdown formatting. |
| Print QR | Button | Prints the QR data draft using the QR size and error correction settings. |
| Print barcode | Button | Prints the Barcode data draft as a Code 128 barcode. |
| Feed paper | Button | Feeds three lines of paper. |
| Cut paper | Button | Feeds three lines and cuts the paper; available for the Rongta RP326 only. |
| Refresh status | Button | Checks the connection and refreshes hardware status when enabled. |
| QR size | Setting | Sets the QR module size from 1 to 16 for the Print QR button; default 5. |
| QR error correction | Setting | Sets error correction to L, M, Q, or H for the Print QR button; default M. |
| Status | Sensor | Shows printer status, or `sending` while data is being transmitted. `sending` does not confirm that printing has mechanically finished. |
| Paper out | Binary sensor | Indicates that the printer reports a paper fault. |
| Cover open | Binary sensor | Indicates that the printer reports an open cover. |
| Error | Binary sensor | Indicates that the printer reports an error. |

The three fault sensors are created only when hardware status is enabled and
require a working return connection from the printer. With hardware status
disabled, the Status sensor shows `unknown` when it is not sending. Entities
become unavailable if the connection check fails.

Text inputs hold up to 255 characters. For longer receipts or explicit barcode
and QR parameters, use the [automation actions](#automation-actions).

## Removal

In **Settings → Devices & services**, open Thermal Receipt Printer and delete
each printer entry. Remove the integration through HACS, or delete
`custom_components/receipt_printer` if installed manually, then restart Home
Assistant. If the serial proxy is no longer needed, remove its ESPHome
configuration and flash the device again. Removing the entry does not remove
automations that refer to its devices or actions; update or delete those separately.

## Troubleshooting

- If setup cannot open the port, check that the ESPHome device is online and
  another integration is not using the same serial port.
- If status times out, check printer power, baud rate and RX wiring. For
  transmit-only wiring, disable hardware status in Reconfigure.
- If a print fails, inspect the paper before retrying: part of the receipt may
  already have printed. Check power, wiring and the selected model.

## Use cases

Use the print actions in automations to print shopping lists, order tickets or
QR codes. The examples below can be placed in an automation's action sequence.

## Adding a printer model

Each model has its own driver module under `custom_components/receipt_printer/models/`.
The driver holds its display/device metadata, text width, baud rates, cutter
capability, status queries, and ESC/POS encoding hook. The integration does not
auto-detect these characteristics: take them from the printer manual and
self-test page, then confirm them on the actual hardware.

To support another printer:

1. Add a driver module, such as `models/example_model.py`, defining its
   `PrinterModel` record.
2. Register that model in `models/__init__.py`; it then appears in the setup
   dropdown and is saved in the config entry by its model ID.
3. Override `encode()` for command or text-encoding differences, and
   `parse_status()` for a different status-reply format.
4. Add protocol/transport tests and test the port, baud rate, printing, status,
   cutter, and flow-control behaviour on the real printer.

The shared config flow, entities, transport, and actions select the driver, so
model-specific work stays isolated. ESC/POS support is a useful starting point,
but it is not by itself a guarantee that an untested printer is supported.

The device exposes:

- Text drafts for receipts, QR data, and barcode data.
- Buttons to print literal text, Markdown, QR codes, or Code 128 barcodes.
- QR module size (1–16) and error correction (L/M/Q/H), restored after restart.
- Feed paper (three lines) and refresh status buttons; RP326 also has Cut paper.
- A status sensor, plus paper-out, cover-open and error sensors when status is on.

`sending` means Home Assistant is transmitting data; it is **not** a physical
printing-complete signal. With status disabled, the status sensor is `unknown`
outside transmission; a connected proxy cannot prove that the printer is powered.

## Automation actions

Choose the **printer device** in Developer Tools → Actions. Replace
`YOUR_PRINTER_DEVICE_ID` below with that device's ID. These actions take `device_id`
in `data`; they do not use a `target` entity ID.

```yaml
action: receipt_printer.print_markdown
data:
  device_id: YOUR_PRINTER_DEVICE_ID
  text: |-
    # Shopping list
    **Remember the paper!**
    - Coffee
    - Milk
    ---
    Printed by Home Assistant
```

```yaml
action: receipt_printer.print_qr
data:
  device_id: YOUR_PRINTER_DEVICE_ID
  text: https://blog.aidanmaurinjones.com
  size: 5
  error_correction: M
```

```yaml
action: receipt_printer.print_barcode
data:
  device_id: YOUR_PRINTER_DEVICE_ID
  text: "123456789012"
  format: CODE128
  height: 80
  width: 2
  show_text: true
```

| Action | Other fields |
| --- | --- |
| `receipt_printer.print_text` | `text`: literal text, wraps at 32 columns (QR701) or 48 (RP326) |
| `receipt_printer.print_markdown` | `text`: headings, inline styles, lists, quotes, links, rules, fenced code |
| `receipt_printer.print_qr` | `text`: 1–7092 UTF-8 bytes; `size`: 1–16; `error_correction`: L/M/Q/H |
| `receipt_printer.print_barcode` | `text`: up to 252 printable ASCII bytes; `format`, `height`: 1–255, `width`: 2–6, `show_text` |
| `receipt_printer.feed` | `lines`: 0–255, default 3 |
| `receipt_printer.refresh_status` | No additional fields |
| `receipt_printer.cut` | Models with cutter support only; `lines`: 0–255, default 3, then partial cut |

All actions require `device_id`. Text and Markdown actions accept up to 32,768
characters. Barcode formats: UPC_A, UPC_E, EAN13, EAN8, CODE39, ITF, CODABAR,
CODE93, CODE128. Code 128 uses Code Set B and treats braces literally; unlike the
original component it does not interpret `{A`, `{B`, or `{C` as code-set overrides.
UPC/EAN check digits are handled by the printer. Oversized symbols may not fit
the 384-dot print area; reduce module/bar width or payload length.

## Behaviour and limitations

- Literal text and Markdown use portable **ASCII**. Other characters become `?`;
  this does not claim UTF-8 text support on an ESC/POS printer. QR data uses UTF-8.
- Control characters in printable text are sanitized. Raw ESC/POS submission is
  intentionally not exposed as an action.
- H1 headings wrap at 16/24 columns for QR701/RP326; other text wraps at 32/48. Bold/italic/underline
  and font changes depend on the printer's firmware. Strikethrough uses underline.
  Images, tables, HTML and CSS are not rendered.
- Native QR and barcode commands match the original component. Firmware support
  varies by QR701 revision. There is no raster graphics fallback.
- Jobs and status polls are serialized. Writes are chunked and paced for small
  printer buffers; there is no DTR flow control. Start with short receipts and
  test long jobs on your unit before relying on them unattended.
- Current drivers use `DLE EOT 1..4` with two seconds per reply. A future driver
  can define different status queries and decoding. Disable status when a printer
  does not support its configured queries.
- Status is polled every 30 seconds. Broken connections are reopened on the next
  poll/action. A status timeout closes the port to discard untagged late replies.
  This interval balances timely paper and connection fault updates against serial
  traffic; jobs and polls share a lock, and a manual refresh is available when
  an immediate update is needed. Transmit-only mode checks the connection without
  sending status queries.
- A failed or partially transmitted print is **never automatically replayed**.
- Serial ports are selected manually. The serial connection does not provide a
  reliable printer identity, so the integration cannot discover a printer or
  track it when its port changes. Reconfigure the entry if the port changes.
  Duplicate checks resolve local filesystem symlinks and compare proxy URLs as
  selected. Different proxy URLs or adapters for the same printer cannot be
  reliably identified as duplicates. Configure each physical printer only once.
- Use the integration's **Reconfigure** menu to change the port, baud, or status
  option. Existing ESPHome entity IDs will not migrate; update your automations.

## Development and validation

### Quality-scale applicability

- There are no integration-specific conditions or triggers, options flow, or
  credentials to reauthenticate. Serialx does not use an HTTP web session.
- Each entry represents one manually selected printer. The serial proxy or
  adapter does not identify the attached printer model, so discovering the
  proxy alone cannot reliably discover a printer or follow it to a new port.
  There is no collection of dynamically added or stale child devices.
- QR size and error correction are configuration entities. The receipt drafts,
  print and paper controls, and status/fault entities are normal printer
  functions. None are disabled by default: the available evidence does not
  establish that any is rarely needed or noisy.
- Connection failures are retried and shown through unavailable entities.
  They do not identify a specific permanent configuration problem, so the
  integration does not create a repair for an ordinary disconnection.

The integration requires `serialx>=1.15.1`; version 1.15.1 uses the Apache-2.0 license. Its
[tagged source release](https://github.com/puddly/serialx/releases/tag/v1.15.1),
[public publishing workflow](https://github.com/puddly/serialx/blob/ca384a0522c4980f802c88a09e9537c3f671fef1/.github/workflows/publish-to-pypi.yml),
and [PyPI release and verified provenance](https://pypi.org/project/serialx/1.15.1/#provenance)
are available for review. The configured port identifier is not a physical
printer identifier. The custom integration includes its own Home Assistant brand
images. Physical testing across supported hardware revisions remains necessary.

```sh
python3 -m unittest discover -s tests -p 'test_standalone.py' -v
```

The standalone suite checks receipt bytes, Markdown wrapping, input validation,
status decoding, in-memory async streams, and the real serialx socket transport
against a simulated printer, including concurrent jobs and failure recovery.
Socket tests skip when the execution environment forbids TCP listeners; the
in-memory transport tests still run. Install `serialx==1.15.1`
first. It does not require Home Assistant or physical printer hardware.

For Home Assistant tests, install `.[test]` in a separate environment and run
`pytest tests/test_integration.py`. CI runs both suites. Hardware testing remains
necessary before calling this release production-ready.

Current local validation: 17 standalone tests passed; six socket tests were
skipped because the environment forbids TCP listeners. Ruff and Python
compilation passed. CI runs the Home Assistant lifecycle suite. Physical printer
output still needs verification for every supported model and firmware revision.

## Sources

- [Original QR701 external component](https://github.com/AidanMJ25/QR701-ESPHome-External-Component),
  protocol reference at `e09da678a603e2266d961da6965eabb7c35f1178`.
- [Home Assistant LG TV via Serial](https://github.com/home-assistant/core/tree/2026.11.1/homeassistant/components/lg_tv_rs232),
  reference for config-entry setup, serial selection, and connection handling.
- [serialx](https://github.com/puddly/serialx), the asynchronous serial transport.
- [ESPHome Serial Proxy](https://esphome.io/components/serial_proxy/).
