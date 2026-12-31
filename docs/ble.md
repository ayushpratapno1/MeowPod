# V0.9 Phase 2 · Direct Android BLE

The experimental color_ble target routes GATT writes through the same MeowLink parser and display handler used by serial builds. Connect one central at a time, either the Android app or the Python CLI. The Android QR relay remains available for Wokwi and full image support. The USB serial targets remain available. Wokwi does not validate this radio path.

## Hardware-free checks

From the repository root, install the existing Python test dependencies and run:

```sh
python -m pip install -r tools/requirements-v0.6.txt
python -m unittest discover -s tools -p test_meow_ble.py
pio run -e color_ble
```

The fake peripheral checks byte boundaries and reply handling. It cannot validate the radio, pairing dialogs, security negotiation, resource availability or real throughput.

## GATT contract

| Role | UUID | Operation |
| --- | --- | --- |
| Discovery | 3d31ca00-14ba-4c65-93ef-a8b045eda109 | Filter advertisements by service |
| Host to pod | 3d31ca01-14ba-4c65-93ef-a8b045eda109 | Authenticated write with response |
| Pod to host | 3d31ca02-14ba-4c65-93ef-a8b045eda109 | Subscribe to indications before HELLO |

The lab firmware accepts one central. USB carries diagnostics only on this target. Pair with the six-digit PIN printed on the local USB console. Keep the console private. Request authenticated encrypted pairing, with no persistent device bond. A disconnect rotates the PIN, resets the parser and pending transfer state, and resumes advertising. Check OS pairing caches on reconnect. Production pairing needs a physical confirmation flow and a decision on bond storage and removal.

Preserve MeowLink V1 bytes, sequence numbers and CRC. Split writes into ordered chunks of at most min(ATT MTU − 3, 512) bytes. The minimum MTU of 23 allows 20 bytes. Reassemble replies through LF, including events. An ATT response confirms a fragment only. Wait for the matching MP ACK before sending another request. The BLE artwork window is one. Preserve existing photo abort, status and retry commands. End a failed session and reconnect with a new HELLO. Never replay queued commands across connections.

## Bench validation after purchase

1. Verify the board, ST7789 wiring, buttons, power and USB serial functions using color_hw first.
2. Flash color_ble, open the USB monitor at 115200, then install the optional client with `python -m pip install "bleak>=1,<3"`.
3. Run `python tools/meowpod_serial.py --port ble://` with a single nearby pod. For multiple devices use `ble://ADDRESS`. Allow OS Bluetooth access and verify pairing with the local PIN.
4. Check HELLO, display, cats, sample, artwork, photo, cancellation and status. Test a wrong PIN, second central, interrupted frame, mid-photo disconnect and fresh reconnect.
5. Measure free heap during display and radio load, frame stalls during indications, transfer latency at several MTUs and power consumption. Adjust buffers and deadlines only after measurement.

## Phase 2 · Android

In Music access & pairing, enable music access and tap **Find my Pod**. The app requests scan permissions on demand. It scans for the service UUID for six seconds and stops on ambiguous results. A single match starts a direct connection. The central requests MTU 247, discovers the service, subscribes to TX indications, then writes HELLO, firmware query and display state query in order.

Only approve **Share music** after pairing with the PIN on your own USB console. Cancel if Android never asks for a PIN or you cannot verify the device. No media is sent during discovery or confirmation. Confirmation expires after 60 seconds. Each reconnect requires a new confirmation. The laptop reconnect preference applies only to Wi-Fi.

During sharing, MeowPod sends sanitized metadata, duration, position and playing state. It handles display updates, cat selection, Music and Cats modes. It sends a heartbeat after five seconds of inactivity. The UI shows metadata acknowledgement only for the latest acknowledged media revision. Photos and covers remain on the QR relay. Bluetooth is a lab feature and needs real-device validation before release.

### Buffer and traffic limits

- The firmware reserves 532 bytes of RX payload capacity (520 payload + 12 framing), down from 2,048. This saves 1,516 bytes of requested runtime heap before allocator overhead. Static RAM reports do not measure free heap.
- The loop drains up to 64 bytes per receive operation. One indication line has a shared 1.5 second budget. Measure display stalls during slow indications on the board.
- Android keeps one outbound frame, a bounded reply line, one pending display command and the latest phone media revision. Both the ATT write callback and matching MP ACK must arrive before a new request starts. Media changes during pending writes are coalesced.
- The firmware retains the two 33,600-byte photo slots for rollback, independently of the 51,200-byte artwork cache.

### Validation

The companion CI job runs BleWireTest.kt and FramingTest.kt with the standalone Kotlin compiler. Test the no-device timeout, permission denial, manual cancellation and return to QR pairing on a phone before buying hardware. After purchase verify Android PIN negotiation, unexpected disconnects, multiple devices, background playback, protocol timeout and fresh consent after reconnect. Measure peak heap and minimum free heap while the radio and rendering are active.

## Next integration

Add hardware-free reconnection simulations and a Windows playback adapter. Physical validation gates promotion to stable.
