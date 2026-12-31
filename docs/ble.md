# V0.9 Phase 1 · BLE prototype

The experimental path is Python Link → Bleak central → ESP32-C3 GATT peripheral → existing MeowLink parser → protocol handler → display. Android still uses the QR relay. Native Android and Windows media integration are separate milestones. The USB serial targets remain available. Wokwi does not validate this radio path.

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

## Next integration

Implement an Android GATT central using the same contract. Request Bluetooth scan and connect permissions as appropriate for the OS, serialize operations, require explicit user consent and support disconnect. Keep the QR relay as an alternative. Exercise the Windows playback adapter separately. Physical validation gates promotion to stable.
