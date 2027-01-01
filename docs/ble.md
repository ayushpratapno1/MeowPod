# V0.9 · Android and Windows BLE

The experimental color_ble target routes GATT writes through the same MeowLink parser and display handler used by serial builds. Connect one central at a time, either Android, the Windows bridge, the gateway or the Python CLI. The Android QR relay remains available for Wokwi and full image support. The USB serial targets remain available. Wokwi does not validate this radio path.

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

## Phase 4 · Windows playback over Bluetooth

Use the beta checkout. Install the optional Windows dependencies in your MeowPod Python environment. Serial and Wokwi users can keep their current installation.

### Before hardware arrives

```powershell
python -m pip install -r tools/requirements-v0.9-windows-ble.txt
python -m unittest discover -s tools -p test_windows_ble.py -v
python tools/meowpod_windows.py --monitor --metadata-only
```

The test uses an in-memory peripheral. It checks real MeowLink frames, fragmented acknowledgements, a 51,200-byte cover, pause, cancellation and reconnect selection. Monitor mode reads the active Windows media session without connecting. Start playback to check the title, artist and progress. Press Ctrl+C to exit.

### With a physical Pod

1. Flash `color_ble`, leave its USB monitor open for the PIN and disconnect Android or any other central. A disconnected Pod should advertise again.
2. Run `python tools/meowpod_windows.py --list-ble` for a six-second discovery pass. It lists service addresses without pairing or reading media.
3. Use `python tools/meowpod_windows.py --ble AA:BB:CC:DD:EE:FF --metadata-only` with the actual address. For a single advertising Pod, `--ble` alone also works. Verify the PIN on your own Pod in the Windows pairing prompt. Cancel if you cannot verify the device.
4. Test track changes, pause, seek, reconnect and stopping with Ctrl+C. Restart without `--metadata-only` to include cover transfers. Test a skip during upload. Compare CPU, memory and transfer time on real hardware.
5. For the web controls, stop the standalone bridge and use `python tools/meowpod_gateway.py --ble ADDRESS` with the existing web gateway dependencies and pairing flow. Run only one host at a time.

A Windows bridge process sticks to the first connected address. After a failure it closes the old session and negotiates again before sending the latest playback snapshot. If the address changes, stop the process, rescan and explicitly select the new address. To switch to Android, stop Windows first to prevent automatic reconnection. To return to serial, stop BLE, use the corresponding serial firmware and restart with `--port COM3` or use the default Wokwi endpoint. No automatic fallback sends playback to a different transport.

BLE limits artwork to one outstanding request even when a Pod advertises a larger window. Metadata-only mode skips thumbnail reads and conversion entirely. Discovery, Windows pairing prompts, radio performance and long-running reconnects still require a physical Pod.

## Phase 5 · Recovery and memory tests

From a beta checkout with the Python test dependencies installed, run these checks without a radio.

```powershell
python -m unittest discover -s tools -p test_ble_faults.py -v
python -m unittest discover -s tools -p test_protocol_resume.py -v
python tools/meowpod_windows.py --monitor --metadata-only
```

In monitor mode, pause playback for ten seconds. Expect one pause report. Seek while paused and check that the new second appears. Resume playback to restore periodic updates. Metadata-only mode skips artwork, so `artwork=False` is expected.

The simulated peripheral uses MTU 23, fragmented replies and a sequence counter near wraparound. It drops acknowledgements, rejects two separate chunks, disconnects during upload and publishes 10,000 track changes during one transfer. The native parser test resets the session at every split of a 532-byte frame.

- A missing start acknowledgement triggers an artwork status query on resume-capable devices. Only an absent transaction permits a new start. An existing transaction must have a verified zero offset or be cached.
- Resume requires a matching CRC at a submitted packet boundary. A second failed attempt at the same boundary aborts the transaction. Completion requires `ART_READY` or a matching cache confirmation.
- The host limits pending events to 64. An overflow fails the session. Reconnect with a fresh HELLO and the latest track. The BLE firmware checks space before accepting a fragment and disconnects an active host that exceeds the 15-second lease.

### Local measurements

On Linux with Python 3.12 and Pillow 13, one warmed-up `prepare_art()` call on the generated cover peaked at 3,294,224 Python-traced bytes before the change and 157,223 after it. The 51,200 output bytes matched exactly. To repeat, warm up once, run `gc.collect()`, start `tracemalloc`, call `prepare_art()` and read `tracemalloc.get_traced_memory()[1]`. This measures Python allocations for that conversion only.

In a separate simulated run, 100 connection cycles after warm-up completed 200 PINGs each. After closing and collecting garbage, only the main thread remained and no old port or simulated peripheral remained reachable. The board still needs a sustained playback test, interruption during a real indication, lease expiry with a silent central, reconnection to the same Pod, and minimum free heap and transfer timing measurements.
