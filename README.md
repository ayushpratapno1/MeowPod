# MeowPod

A tiny cat-themed music companion keychain, built around an ESP32-C3 and a 1.69-inch 240 × 280 ST7789 color display. It mirrors the host's now-playing information as a read-only display; it does not play audio itself.

**Stable firmware baseline:** V0.6.5, validated in Wokwi and CI. V0.7 on `beta` passed both Windows/Wokwi regression runs. The latest host-only artwork changes await a live timing comparison.

[![MeowPod CI](https://github.com/ayushpratapno1/MeowPod/actions/workflows/ci.yml/badge.svg?branch=beta)](https://github.com/ayushpratapno1/MeowPod/actions/workflows/ci.yml)

## What works

- Three source-timed cat animations: Scuba Cat, Banana Cat and Happy Dance.
- Dynamic music metadata, 160 × 160 RGB565 artwork scaled to 190 × 190 on screen, adaptive theme, scrolling titles and a playback-state wave with elapsed/total time.
- Lossless RLE/LZ/Rice artwork transport, CRC checks, single-cover cache and bounded recovery.
- Read-only music display, manual Cat/Music views and simulated playback-state updates via the Python serial test client.
- V0.7 beta: read-only Windows now-playing bridge over the existing serial protocol. No music playback controls, streaming-service tokens, BLE, battery or enclosure yet.

## Quick start: hardware-free development

Install VS Code, PlatformIO and Wokwi extensions, plus Python 3.12 or newer. From the repository root:

```sh
pio run -e color_sim
python -m pip install -r tools/requirements-v0.6.txt
python -m unittest discover -s tools -p "test_*.py"
```

Start **Wokwi: Start Simulator** from the VS Code command palette. The ILI9341 simulator is a 240 × 320 proxy; MeowPod uses the top 280 rows. Close other serial clients before starting:

```sh
python tools/meowpod_serial.py --verbose
```

The default endpoint is `rfc2217://localhost:4000`. Enter `music` to select Music view, then `sample`, `pause`, `seek 120`, `play`, `noart`, `cats` or `demo`. `cats` preserves music state; `idle` clears the track and returns to cats. The diagnostic log is `meowpod-serial.log`. To send a local image:

```text
load "Song" "Artist" 200 spotify "C:/path/cover.jpg"
```

## Windows live music (V0.7 beta)

On Windows 10 1809+ or Windows 11, install the companion dependencies:

```sh
python -m pip install -r tools/requirements-v0.7-windows.txt
python tools/meowpod_windows.py --monitor
```

The monitor reads the Windows media session without connecting to a device. Stop it with Ctrl+C. Rebuild `color_sim` for the V0.7 optimized cat renderer, start Wokwi (V0.6.5 is still protocol-compatible), close the manual serial client, and run:

```sh
python tools/meowpod_windows.py --verbose
```

Play, pause, seek and change music normally on your PC. The bridge mirrors the Windows-selected media session; the device's MODE button still owns the Cat/Music selection after the first playback. Use `--service youtube` for a browser session that does not identify YouTube Music, or `--port COMx` for a future wired device. See [Windows bridge setup, limitations and acceptance tests](docs/v0.7-windows-bridge.md).

## Firmware targets and wiring

| Target | Purpose |
| --- | --- |
| `color_sim` | Wokwi ILI9341, 40 MHz SPI, optional demo |
| `color_hw` | Planned ST7789 hardware, 20 MHz SPI, USB serial |
| `esp32c3` | Archived-in-place monochrome prototype; not the active product |

| Signal | ESP32-C3 GPIO |
| --- | --- |
| SCK | 4 |
| MOSI | 5 |
| CS | 1 |
| DC | 3 |
| RESET (physical, provisional) | 0 |
| Next cat / Mode (simulation) | 6 / 10 |

Physical buttons are not enabled in the current hardware build. Validate the exact board and display power/backlight pinout before connecting anything. Use 3.3 V logic and common ground; prototype power is USB. See [hardware notes](docs/hardware.md).

Build the hardware target without connecting a board:

```sh
pio run -e color_hw
```

Only after confirming the board, wiring, power and serial port, flash with `pio run -e color_hw -t upload --upload-port COMx` (replace COMx with the actual port). Hardware operation has not been verified.

## Performance baseline (V0.6.1, Wokwi)

75,036 B static RAM; 840,737 B application flash; 233,396 B free heap; minimum 226,840 B. Generated cover ~3.5 s, tested photographic cover 27.5–27.9 s, recovered transfer 79.4 s. These are simulator measurements, not physical BLE benchmarks. See [performance history](docs/v0.6-dynamic-media.md).

## Development

Develop on `beta`; keep `main` stable. CI builds all targets and runs host/native regression tests. See [testing](docs/testing.md), [architecture](docs/architecture.md), [documentation index](docs/README.md) and [changelog](CHANGELOG.md).

V0.6.5 adds read-only music UI and runtime cat scaling. See [display redesign and GIF replacement](docs/v0.6.5-display.md). A screenshot or GIF of the actual display can be added once captured from a verified simulation; no fabricated screenshot is included.
