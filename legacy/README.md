# Legacy OLED simulator · V0.2.1

This directory preserves the 128 × 64 SSD1306 prototype shipped alongside [MeowPod V0.7](../README.md). It runs the mock player in `src/main.cpp`. For live Windows music use [the color simulator](../README.md#everyday-start).

## Run in a separate VS Code folder

The root `wokwi.toml` and `diagram.json` select the color target. Building `esp32c3` alone leaves that selection unchanged. To keep your normal workspace intact, create a separate detached worktree once. Use an unused destination and stop if worktree creation fails.

```bat
cd /d C:\MeowPod
git worktree add --detach ..\MeowPod-OLED HEAD
```

In **Command Prompt**, enter the new worktree and copy the archived configuration over its color defaults. Only do this inside the new OLED worktree. The two configuration changes are local to that worktree.

```bat
cd /d C:\MeowPod-OLED
copy /Y legacy\diagram.json diagram.json
copy /Y legacy\wokwi.toml wokwi.toml
code .
```

In the new window's **PlatformIO terminal**, explicitly build the OLED target every time you edit the sketch.

```bat
pio run -e esp32c3
```

Press **Ctrl+Shift+P → Wokwi: Start Simulator**. For later sessions reopen `C:\MeowPod-OLED` directly. To return to V0.7, open `C:\MeowPod` and build `pio run -e color_sim`. No files in the original checkout need restoring.

## Controls

The automatic demo cycles through boot, three cats and mock playback screens. **NEXT CAT** (GPIO6), **PLAY/PAUSE** (GPIO7) and **MODE** (GPIO10) stop the automatic sequence. These buttons only affect the demo.

If your simulator terminal accepts serial input, send a single lowercase character or digit at 115200 baud. The Python MeowLink clients use the color firmware.

| Input | OLED action |
| --- | --- |
| `h` | Print help |
| `b` / `i` | Boot / idle screen |
| `p` / `s` | Mock playing / paused |
| `1` / `2` / `3` | Dance / Sleep / Curious |
| `n` | Select next cat |
| `a` | Toggle automatic cat rotation and show idle |
| `d` | Restart the automatic demo |

The expected banner is `MeowPod V0.2.1`. The OLED uses address `0x3C`, SDA GPIO4 and SCL GPIO5. Its [animation code](../docs/animation-engine.md) is separate from the color GIF slots. [Wokwi and PlatformIO](https://docs.wokwi.com/vscode/platformio) · [Board reference](https://docs.platformio.org/en/latest/boards/espressif32/esp32-c3-devkitm-1.html)
