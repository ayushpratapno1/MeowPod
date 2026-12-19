# V0.7 hardware and simulation

[Build, monitor and upload commands](../README.md#platformio) · [Simulator controls](simulator-controls.md)

The planned product uses an ESP32-C3 SuperMini-class board and a 1.69-inch 240 × 280 SPI ST7789 display. Wokwi currently uses ESP32-C3 DevKitM-1 with ILI9341 240 × 320 proxy. See diagram.json for the exact simulated wiring. Only the upper 280 display rows are active.

| Signal | GPIO | Status |
| --- | --- | --- |
| SCK | 4 | Sim tested; physical provisional |
| MOSI | 5 | Sim tested; physical provisional |
| CS | 1 | Sim tested; physical provisional |
| DC | 3 | Sim tested; physical provisional |
| RESET | 0 | Physical provisional, not simulated |
| Next cat | 6 | Simulator only; physical provisional |
| Reserved (former play/pause) | 7 | Unused in color V0.7 |
| Mode | 10 | Simulator only; physical provisional |

Simulation uses internal pull-ups and active-low buttons to common ground. Display power in the simulator is 3.3 V. Confirm the physical breakout supply and backlight requirements, board pin labels and boot/USB pin restrictions before wiring. Do not assume every ST7789 module exposes CS, reset or a PWM-capable backlight. Start with USB power; battery and charging circuitry are not part of this stage.

color_sim uses 40 MHz SPI; color_hw defaults to 20 MHz and excludes demo covers. Actual transfer timing, tearing, signal integrity, backlight, buttons and power are pending physical validation. Do not raise SPI speed solely on the basis of Wokwi.

V0.7 uses two simulator buttons: Next Cat and Mode. No music playback controls. Final one/two-button hardware gestures and power switch remain to be decided.
