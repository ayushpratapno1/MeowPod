# Testing and reproducibility

## Verified baseline and dependency policy

The user's successful V0.6.1 Windows build reported Espressif32 9.0.0, Arduino 4.0.0 (framework package 4.40000.0), Adafruit GFX 2.0.0 and Adafruit ILI9341 1.7.1. The platform and the two display libraries are pinned in platformio.ini. The exact ST7789, SSD1306, transitive BusIO and PlatformIO Core versions remain to be captured from a successful clean build; do not guess versions or call this a complete lockfile. Python requirements remain compatible with the existing test companion.

CI records resolved packages using `pio pkg list -e <environment>`. If clean installation fails, inspect the registry resolution and the local installed package list rather than silently upgrading or downgrading the stable baseline.

## CI

The workflow runs on pushes, pull requests and manual dispatch. Independent firmware jobs build color_sim, color_hw and esp32c3; Python tests run on 3.12 and 3.14; the native job runs C++ tests under ASan/UBSan and cross-language encoder/decoder checks. No board, simulator license, BLE device or external credentials are required. CI compilation does not prove actual hardware operation. Branch protection is not automatically configured.

## Local checks

```sh
pio run -e color_sim
pio run -e color_hw
pio run -e esp32c3
python -m pip install -r tools/requirements-v0.6.txt
python -m unittest discover -s tools -p "test_*.py"
```

On Linux/WSL2 with g++:

```sh
mkdir -p build/native
for t in codec_test link_test protocol_fuzz_test; do
  g++ -std=c++11 -O1 -g -Wall -Wextra -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie -no-pie -Iinclude tests/$t.cpp -o build/native/$t
  build/native/$t
done
g++ -std=c++11 -O1 -g -Wall -Wextra -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie -no-pie -Iinclude tests/codec_bridge.cpp -o build/native/codec_bridge
python tools/check_native_codecs.py build/native/codec_bridge
```

The cross-language checker compares decoded bytes against Python's exact RGB565 source (including the repository's local test cover if available), not merely encoder/decoder agreement inside Python. The golden fixture is generated from known color bands and requires no downloaded assets.

## Simulator regression gate

Build and start Wokwi. Check each cat for at least 15 seconds, original timing, zero reported skipped frames, stable heap, metadata, long titles, theme, pause/seek/play, cache hits, missing cover, idle/demo, timeout and verified recovery. Use the same image and transport window when comparing transfer times. Record any visual failures; CI alone cannot verify them. Prior baseline: 14 Python tests, no reported animation skips; intermittent serial packet loss is mitigated but root cause unresolved.
