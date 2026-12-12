# Architecture

V0.6.3 modular color firmware (CI and Wokwi validated). The app retains the cooperative Arduino loop, source-timed animations, dirty-region rendering, a single live cover and MeowLink V1.

| Module | Responsibility |
| --- | --- |
| src/color.cpp | Setup, cooperative loop, demo and button actions |
| src/meow/state.* | AppState, HostState, ArtCache, UiFlags, themes, transitions, playback clock |
| src/meow/hardware.* | Driver selection, SPI, serial initialization, debounced simulation buttons, capability string |
| src/meow/display.* | Shared stripe/scratch buffers, canvas transfers, basic drawing |
| src/meow/ui_music.* | Read-only music screen, scaled cover, marquee, wave and timestamps |
| src/meow/ui_idle.* | Sprite decoding, scaled dirty rectangle and source-time scheduler |
| src/meow/protocol_handler.* | Validated MeowLink commands, artwork transactions and host timeout |
| src/meow/serial_transport.* | Parser input, ACK and event output |
| src/meow/perf_stats.* | Frame counters, heap and timing diagnostics |
| include/MeowLink.h, MeowCodec.h, MeowArtRice.h | Unchanged framing/CRC and decoders |
| include/animations, include/artwork | Unchanged asset headers |
| tools/ | Host CLI, encoders and slot-aware GIF conversion |

Hardware selection remains compile-time; the HAL exposes the concrete Adafruit driver so existing SPI calls remain unchanged. Protocol logic calls the serial adapter's reply functions; a general transport interface is a later step. Demo artwork inclusion remains a compile-time rendering choice; hardware buttons remain disabled. The legacy OLED target remains separate in src/main.cpp and legacy/.

The cooperative loop remains the sole owner of the 3840 B stripe, 2560 B scratch and 51200 B artwork bytes. The artwork object is zero-initialized to avoid embedding a large initialized buffer in flash; setup restores the original CRC seed. Music/idle state remains independent from host playback; dirty flags stay distinct. Native state tests verify transitions, pause, progress while in idle, duration clamping and demo wrapping.

No gradient/corner changes, DMA, RTOS tasks, new cache slots, Unicode, BLE or OS media session bridge in this behavior-preserving refactor. V0.6.3 user regression passed 15/15, with one reported Scuba skip during an interactive interval; steady-state animation timing and heap remained consistent.

## Development sequence

V0.6.2 testing/tooling/docs (CI validated); V0.6.3 modular refactor (validated); V0.6.4 diagnostics and resumable transfers (validated); V0.6.5 display redesign (beta, validation pending); V0.7 read-only Windows media-session bridge via serial; V0.7.1 Unicode; V0.7.2 static image upload/storage via serial; V0.8 BLE feasibility and integration; V0.8.1 Android; V0.9 physical USB prototype; V0.9.1 battery/enclosure; V1.0 portable device. BLE and physical timing claims require appropriate tests. Hardware purchase, power circuitry and control mapping remain separate decisions.

V0.6.4 extends the protocol handler and serial adapter with optional capability/statistics/offset queries and a post-display-transfer event. See [protocol reliability](v0.6.4-reliability.md). Transport remains serial; no BLE yet.

V0.6.5 separates Boot/Idle/Music view from host playing state, with a separate explicit demo state. SET_VIEW selects a view without altering playback. Custom phone GIF upload is out of scope; static image upload remains planned. See [display redesign](v0.6.5-display.md).
