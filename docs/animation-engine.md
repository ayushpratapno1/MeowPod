# MeowPod V0.2 Animation Engine

> Historical record. For current instructions see [OLED setup](../legacy/README.md).

## Scope
Three **original procedural placeholder** cat animations run on the SSD1306 OLED:
- Dance: a bobbing, side-to-side dancing cat (not yet the viral Scuba Cat sprite)
- Sleep: blinking/sleeping cat with floating Z symbols
- Curious: a cat peeking over the bottom edge

The firmware renders roughly 10 frames/sec while the idle screen is active.
Idle cats rotate every 15 seconds by default. All animations are stored in C++ drawing
code and do not require Wi-Fi, Bluetooth, or a battery.

## Source layout
- `include/animations/CatAnimations.h`: Cat drawing functions and names
- `include/animations/AnimationManager.h`: Idle animation selection, timing and rotation
- `src/main.cpp`: OLED boot/music UI, simulation controls, screen state

## Wokwi testing
1. Open VS Code with the MeowPod folder and switch to the `beta` branch.
2. In PlatformIO, **Build** the `esp32c3` environment.
3. Open `diagram.json`, then press Wokwi **Play**.
4. Boot screen appears for ~1.8 seconds; dance animation follows.
5. By default the cat cycles to Sleep, Curious, then Dance each ~15 seconds.

### Optional serial commands
Wokwi's serial terminal must accept input for these shortcuts:

| Command | Action |
| --- | --- |
| `b` | Boot screen |
| `i` | Idle screen |
| `p` | Now Playing (mock) |
| `s` | Paused (mock) |
| `1` | Dance cat and disable auto rotation |
| `2` | Sleepy cat and disable auto rotation |
| `3` | Curious cat and disable auto rotation |
| `n` | Next cat and disable auto rotation |
| `a` | Toggle 15-second automatic rotation |
| `h` | Print help in serial |

## Known limitations
- Scuba Cat recognizable dance frames are not yet sourced or converted.
- OLED is monochrome and not touch-enabled.
- Media metadata and BLE remain mock-only.
- This commit has not been compiled in a local PlatformIO/Wokwi runtime by ChatGPT; verify on your machine.
