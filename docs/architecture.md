# Architecture

Current V0.6.1 baseline: a cooperative Arduino loop in src/color.cpp. MeowLink parser and lossless codecs live in include/. The firmware accepts serial packets, manages playback and artwork, and updates dirty UI regions. The Python companion encodes images and sends metadata/commands; no actual OS media sessions yet.

## Current ownership

| Responsibility | Location |
| --- | --- |
| Firmware application, demo, buttons and UI | src/color.cpp |
| Packet framing / CRC | include/MeowLink.h |
| RLE and LZ decoder | include/MeowCodec.h |
| RGB565 Rice decoder | include/MeowArtRice.h |
| Sprite and artwork assets | include/animations, include/artwork |
| Host encoder and CLI | tools/asset_codec.py, tools/art_rice.py, tools/meowpod_serial.py |
| Legacy OLED | src/main.cpp, legacy/ |

One shared stripe buffer (3840 B), scratch buffer (2560 B), one 51200 B live artwork cache. The cat scheduler preserves source frame durations and uses adjacent-frame dirty bounds. Gradient color is already calculated once per row. The device commits artwork only after full decoded CRC and size validation.

## Planned V0.6.3 boundaries (not implemented)

Application controller, state, display abstraction, music UI, idle UI, artwork transaction, protocol handler, serial transport and performance counters. Keep playback, connection and view state distinct. Encapsulate dirty flags rather than removing partial redraws. Keep a single owner for the shared rendering and decoding buffers; no new tasks or DMA until measurements justify them. Keep assets byte-identical through the refactor.

## Planned development sequence

V0.6.2 testing/tooling/docs; V0.6.3 behavior-preserving refactor; V0.6.4 diagnostics and resumable transfers; V0.7 Windows media-session bridge via serial; V0.7.1 Unicode/UX; V0.8 BLE feasibility and integration; V0.8.1 Android; V0.9 physical USB prototype; V0.9.1 battery/enclosure; V1.0 portable device. BLE and physical timing claims require appropriate tests. Hardware purchase, power circuitry and control mapping remain separate decisions.
