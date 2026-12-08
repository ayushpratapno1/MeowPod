# MeowPod 🐱🎵

A tiny 3–4 cm music-companion keychain, designed around an ESP32-C3 and 128×64 monochrome SSD1306 OLED.

## Status
**Hardware-free prototype V0.1:** VS Code + PlatformIO + Wokwi. No physical parts needed for the initial firmware/UI experiment.

### Planned features
- Idle cat animations, including a future recognizable **Scuba Cat dancing** sprite (not a diving cat)
- Boot, idle, now-playing, and paused OLED screens
- Windows and Android companion apps for supported media sessions
- BLE GATT track metadata transport (not yet implemented)
- USB-powered breadboard prototype before battery/charging/enclosure work
- Optional playback controls via physical buttons, not OLED touch

## Run in VS Code
1. Install the **PlatformIO IDE** and **Wokwi Simulator** extensions.
2. Open this repository folder as your VS Code workspace.
3. Build using PlatformIO's **Build** task (or `pio run -e esp32c3` if the PlatformIO CLI is on PATH).
4. Open Command Palette (`Ctrl+Shift+P`) → **Wokwi: Start Simulator**.
5. The virtual 128×64 OLED should show the boot screen, then an original placeholder dancing cat.

**Note:** Wokwi requires compiled firmware. Running Wokwi before building results in a missing-firmware error. Depending on your Wokwi installation, first-time activation/license setup may be required.

## Controls (simulation)
Serial input commands, when a compatible simulated serial terminal is available: `b` boot, `i` idle, `p` playing, `s` paused, `h` help. Display track metadata is mocked; Bluetooth is deliberately out of scope for this first commit.

## Configuration
- PlatformIO board: `esp32-c3-devkitm-1` (same MCU family as planned SuperMini)
- OLED: SSD1306, I2C address `0x3C`, 128×64
- GPIO4: SDA, GPIO5: SCL
- OLED uses 3.3V and GND
- Display library: Adafruit GFX + Adafruit SSD1306
- Wokwi simulated board uses ESP32-C3 DevKitM-1; physical SuperMini pinout must be verified when parts arrive.

## Roadmap
1. ✅ Initial code layout, Wokwi OLED simulation configuration, basic interface, placeholder cat loop
2. ⬜ Create recognizable original/custom Scuba Cat dance frames and other cats
3. ⬜ Add structured metadata models and renderer tests
4. ⬜ Windows media session companion, initially with mock transport
5. ⬜ Android companion and BLE protocol
6. ⬜ USB-powered breadboard testing
7. ⬜ Safe LiPo/charging and compact enclosure

## Hardware status
No battery, charger or physical components are required for this stage.

## References
- [Wokwi + PlatformIO](https://docs.wokwi.com/vscode/platformio)
- [PlatformIO ESP32-C3 board](https://docs.platformio.org/en/latest/boards/espressif32/esp32-c3-devkitm-1.html)
