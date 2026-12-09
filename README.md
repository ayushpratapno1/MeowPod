# MeowPod

A tiny cat-themed music companion keychain, built around an ESP32-C3 and a 1.69-inch 240 × 280 ST7789 color display. It mirrors the host's now-playing information and sends playback controls; it does not play audio itself.

**Stable baseline:** V0.6.1, tested in Wokwi. V0.6.2 engineering foundation passed all six CI jobs; V0.6.3 modular firmware passed CI and Wokwi regression; V0.6.4 reliability is in validation on `beta`.

[![MeowPod CI](https://github.com/ayushpratapno1/MeowPod/actions/workflows/ci.yml/badge.svg?branch=beta)](https://github.com/ayushpratapno1/MeowPod/actions/workflows/ci.yml)

## What works

- Three source-timed cat animations: Scuba Cat, Banana Cat and Happy Dance.
- Dynamic music metadata, 160 × 160 RGB565 artwork, adaptive theme and scrolling titles.
- Lossless RLE/LZ/Rice artwork transport, CRC checks, single-cover cache and bounded recovery.
- Playback-state updates, seeking and simulator button events via the Python serial test client.
- USB-powered development plan; no BLE, live OS media bridge, battery or enclosure yet.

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

The default endpoint is `rfc2217://localhost:4000`. Enter `sample`, `pause`, `seek 120`, `play`, `noart`, `idle` or `demo`. The diagnostic log is `meowpod-serial.log`. To send a local image:

```text
load "Song" "Artist" 200 spotify "C:/path/cover.jpg"
```

## Firmware targets and wiring

| Target | Purpose |
| --- | --- |
| `color_sim` | Wokwi ILI9341, 40 MHz SPI, automatic demo |
| `color_hw` | Planned ST7789 hardware, 20 MHz SPI, USB serial |
| `esp32c3` | Archived-in-place monochrome prototype; not the active product |

| Signal | ESP32-C3 GPIO |
| --- | --- |
| SCK | 4 |
| MOSI | 5 |
| CS | 1 |
| DC | 3 |
| RESET (physical, provisional) | 0 |
| Next / Play / Mode (simulation) | 6 / 7 / 10 |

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

V0.6.3 splits the color firmware into dedicated modules without deliberately changing runtime behavior. A screenshot or GIF of the actual display can be added once captured from a verified simulation; no fabricated screenshot is included.
