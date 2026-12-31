# MeowPod architecture

The [V0.9 beta BLE path](ble.md) connects Android directly to the ESP32-C3 for metadata and display controls. It shares the media listener with the Wi-Fi relay. Only one transport owns a session. The existing QR path remains available for Wokwi, custom photos and cover transfers.

## Android and the simulator

V0.8.2 stable combines the signed Android companion, laptop relay and color firmware. [Build 62 validation](testing.md#v082-release-verification).

The Android listener observes active media sessions after the user grants notification access. The phone UI can work independently. With explicit pairing, the app sends playback data and scaled artwork over pinned TLS to the laptop relay on TCP 8766. The relay converts artwork to MeowLink packets and shares the same serial endpoint as the Windows tools. Run one client at a time. [Pairing and privacy](../companion/ANDROID.md).

## Personalization through Phase 5

The Android picker produces Fit and Fill previews locally. On upload, the phone sends the chosen 120 × 140 RGB565 frame (33,600 bytes) over the paired connection. The serial worker transfers it separately from album art and checks the active photo ID and display completion. The firmware scales it to 240 × 280. Only one verified photo is selectable. A staging buffer protects it during replacement. See the [wire format](v0.8.2-photo-transfer.md#wire-format).

## Phase 6 framing and Phase 7 pairing

Phase 6 changes how Android composes the frame before transmission. The editor holds a sampled, oriented bitmap in memory (longest edge up to 2048 pixels). Both canvases use the same crop coordinates. Use frame creates a quantized preview and its corresponding RGB565 payload. The photo dimensions and serial commands stay the same.

Phase 7 encodes `MEOWPOD:1:<IPv4>/<certificate fingerprint>/<session token>` in an in-memory QR. Only private IPv4 addresses are accepted. The user confirms the address before the existing pinned TLS handshake. An old session fails authentication. The optional firmware capability 512 enables command 25 with empty payload and response `FW <version>`.

Report app, firmware, relay and protocol versions independently. A capability flag or protocol version cannot establish the firmware release. The [Android signing identity](../companion/ANDROID.md#android-update-plan) must remain separate from the temporary laptop TLS identity.

## V0.7 serial baseline

[Run the Windows bridge](../README.md#windows-bridge) · [Manual serial tests](../README.md#serial-tester) · [Firmware targets](../README.md#platformio) · [Development roadmap](../ROADMAP.md)

## From a song to the screen

1. `WindowsSource` in `tools/meowpod_windows.py` reads the selected Windows media session. It checks the title, artist, album, playback state, timeline and thumbnail. The source ID selects the service theme. A browser can use a manual theme override.
2. `MediaGate` waits briefly for related metadata and duration updates. `Latest` holds one current snapshot. A separate serial worker consumes it, so a rapid skip can replace a queued update. The companion only reads playback.
3. `Mirror` sends metadata and playback before artwork. At each acknowledged batch it can update playback or cancel an obsolete cover. Reconnecting restores the latest track. If a player reports `Not Playing` when its queue ends, that published state can appear on the display.
4. `tools/meowpod_serial.py` provides the shared [MeowLink V1 client](v0.6-dynamic-media.md). The interactive tester also uses it to simulate playback without Windows. Use only one client per port.
5. The ESP32-C3 validates frames, updates state and draws only the affected regions when possible. The first playback can select Music once per boot. Subsequent updates respect Cat mode. See [view rules](v0.6.5-display.md#views).

## Firmware map

| Module | Responsibility |
| --- | --- |
| `src/color.cpp` | Setup, cooperative loop, buttons and demo |
| `src/meow/state.*` | View, independent playback clock, track, cache, theme and redraw flags |
| `src/meow/hardware.*` | Display driver, SPI, serial, simulator buttons and negotiated window |
| `src/meow/display.*` | Stripe and scratch buffers, canvas transfers and drawing primitives |
| `src/meow/ui_music.*` and `progress_bar.h` | Cover, marquee, wave, marker and timestamps |
| `src/meow/ui_idle.*` and `sprite_scale.h` | Source timing, scaling and dirty regions across skipped frames |
| `src/meow/protocol_handler.*` | Command validation, artwork transactions, timeouts and counters |
| `src/meow/serial_transport.*` | Parser input, acknowledgments and events |
| `src/meow/perf_stats.*` | Frame counts, heap and timing diagnostics |
| `include/MeowLink.h`, `MeowCodec.h` and `MeowArtRice.h` | Framing, CRC and lossless decoders |
| `include/animations/` and `include/artwork/` | Generated sprite and demo artwork headers |
| `src/main.cpp` and `legacy/` | Independent [V0.2.1 OLED prototype](../legacy/README.md) |

## Memory and transport

The firmware reuses a 3,840-byte stripe, 2,560-byte scratch buffer and one 51,200-byte live cover. It verifies all 160 × 160 RGB565 pixels before displaying a cover at 190 × 190. The Windows host separately caches eight converted thumbnails and eight encoded packet plans. These caches use PC memory.

`tools/asset_codec.py` handles lossless blocks and generated headers. `tools/art_rice.py` predicts RGB565 channels and sizes Rice blocks to fit the packet limit. Firmware advertises up to four packets in flight in Wokwi and one on the hardware build. The host validates a reported prefix before resuming a transfer. [Recovery details](v0.6.4-reliability.md).

## V0.7 scope

V0.7 uses serial over RFC2217 or a local port. The Windows integration runs on the PC. It requires no streaming-service credentials. Physical timing, BLE, Android, full Unicode rendering and standalone photo storage remain outside the validated release. See the [planned companion-first architecture and milestone sequence](../ROADMAP.md#active-roadmap) for future work. [Wiring and build differences](hardware.md) · [Regression results](testing.md).
