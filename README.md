# MeowPod · Android and Windows companion

[V0.9 Phase 4 · Windows and Android BLE beta and tests](docs/ble.md)

[V0.8.2 release notes](CHANGELOG.md) · [Documentation](docs/README.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [CI](https://github.com/ayushpratapno1/MeowPod/actions/workflows/ci.yml)

MeowPod is an ESP32-C3 music display with three animated cats. MeowPod mirrors music from Android or Windows. Keep using your music app for playback. MeowPod shows the title, artist, cover and timestamps. The played portion of the progress bar waves during playback and goes flat on pause.

## V0.8.2 stable

[Build 62](docs/testing.md#v082-release-verification) adds synchronized cat selection, one temporary photo, private QR pairing and signed Android updates.

On the paired Android app, open **Customize → Custom image → Choose photo**. Pinch and drag, then select **Use frame**. Review the result before uploading. Use **Show image** to return to it from Cats or Music. Clearing the photo or restarting the Pod removes it. See the [photo guide](companion/ANDROID.md#temporary-photo).

Phase 7 adds [QR pairing, live version details and signed Android updates](companion/ANDROID.md#phase-7). The signing identity is already configured.

## Android companion

[Install and pair the Android app](companion/ANDROID.md) or review the [test results](docs/testing.md#android-companion). Try Demo first. For live music, exit Demo and enable notification access under **Music access & pairing**. The app reads playback on the phone without a laptop. Use the matching V0.8.2 relay and color firmware for version reporting.

To mirror the phone to Wokwi, start the color simulator and stop other serial clients. On trusted private Wi-Fi, run these commands from the repository root. Replace the example address with the laptop’s Wi-Fi IPv4 address from `ipconfig`.

```bat
python -m pip install -r tools/requirements-v0.8.1-phone.txt
python tools/meowpod_phone.py --bind 192.168.1.23
```

Open **Music access & pairing → Scan QR code**, scan the laptop window and confirm its IP. For text pairing add `--manual` to the relay command. Keep Wokwi visible during uploads. The beta includes direct BLE metadata and controls for color_ble. Radio and ST7789 validation require physical hardware.

## Windows and web companion

The [companion project](companion/README.md) is a separate Expo/React Native app. Use Node.js 24 LTS. After updating `main`, run the following from Command Prompt:

```bat
cd /d C:\MeowPod\companion
npm ci
npm run web
```

Open http://localhost:8081. The local demo remains available. To connect the app to Wokwi, stop the standalone Windows bridge and serial tester, start Wokwi, then run in a second Command Prompt at the root:

```bat
cd /d C:\MeowPod
python -m pip install -r tools/requirements-v0.8-gateway.txt
python tools/meowpod_gateway.py --verbose
```

Copy the gateway pairing code from the terminal into Home → Set up connection → Pairing code. Click Connect gateway. Wait for both Gateway connected and MeowLink handshake verified. The browser can mirror Windows media and select Cats/Music. Keep the gateway and Metro running. See the [companion README](companion/README.md#live-windows--wokwi-connection) for flags, commands and troubleshooting. The V0.7 standalone firmware/bridge workflow below is unchanged.

## Everyday start

Already set up? Open `C:\MeowPod` in VS Code. In a **PlatformIO terminal**, build the simulator after firmware or asset changes.

```bat
pio run -e color_sim
```

Press **Ctrl+Shift+P → Wokwi: Start Simulator**. Play a song in Windows, then run this in **Command Prompt** at the project root.

```bat
cd /d C:\MeowPod
python tools/meowpod_windows.py --verbose
```

For YouTube Music in a browser, use this instead.

```bat
python tools/meowpod_windows.py --service youtube --verbose --log-file meowpod-v07-retest.log
```

Stop the bridge with **Ctrl+C**. Only one client can own `rfc2217://localhost:4000`. Close the bridge, serial tester or device monitor before starting another. Python-only changes need a client restart. Rebuild and restart Wokwi for C++ or generated header changes.

| I want to… | Go to |
| --- | --- |
| Install, clone or update | [Setup](#setup) |
| Run or test the V0.8 app and gateway | [Companion README](companion/README.md) |
| Select a music service, app or port | [Windows bridge](#windows-bridge) |
| Load a song or test a cover manually | [Serial tester](#serial-tester) |
| Check ACKs, logs, caching or packet loss | [Diagnostics and recovery](#diagnostics-and-recovery) |
| Replace a GIF or built-in cover | [Asset tools](#asset-tools) |
| Build, clean, monitor or upload | [PlatformIO](#platformio) |
| Run Python, native and CI checks | [Tests](#tests) |
| Run the old OLED simulator | [Legacy OLED](#legacy-oled) |
| Check versions and prepare a release | [Git and releases](#git-and-releases) |
| Fix common errors | [Troubleshooting](#troubleshooting) |

## Setup

Use VS Code with **PlatformIO IDE** and **Wokwi Simulator**, Git, and Python 3.12 or 3.14. The live bridge requires Windows 10 version 1809+ or Windows 11. Examples use Windows **Command Prompt**. In PowerShell use `Set-Location C:\MeowPod` instead of `cd /d`. Substitute your own checkout path if needed.

**First clone only** into an unused directory.

```bat
git clone https://github.com/ayushpratapno1/MeowPod.git C:\MeowPod
cd /d C:\MeowPod
code .
```

For an existing checkout, skip the clone. Check `git status` and save any local work before switching. For development use the following.

```bat
cd /d C:\MeowPod
git status
git fetch origin --tags
git switch beta
git pull --ff-only origin beta
```

For stable development use `git switch main` and `git pull --ff-only origin main` instead. To reproduce the exact release, use `git switch --detach v0.8.2` after fetching tags. Return with `git switch beta` before editing.

**Python setup** from the repository root. A dedicated virtual environment is optional. If you use one, activate it in each new terminal.

```bat
python --version
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r tools/requirements-v0.8-gateway.txt
python -m unittest discover -s tools -p "test_*.py"
```

PowerShell activation uses `.\.venv\Scripts\Activate.ps1`. Use `deactivate` to exit. If `code .` is unavailable, use **File → Open Folder** in VS Code. The V0.8 gateway requirements include the Windows requirements, PySerial, Pillow and websockets. At the older v0.7 tag install tools/requirements-v0.7-windows.txt instead. For manual serial testing, asset conversion and native codec tests alone, the original shared file is enough.

```bat
python -m pip install -r tools/requirements-v0.6.txt
```

The `v0.6` filename is intentional. PlatformIO has its own Python environment. Use **PlatformIO: New Terminal** for `pio` commands or use the full executable path [below](#platformio).

## Windows bridge

Run **one** of these at a time. `--monitor` prints the source application ID and media details without opening a serial connection. Check this first if a music app is missing.

```bat
python tools/meowpod_windows.py --help
python tools/meowpod_windows.py --monitor
python tools/meowpod_windows.py --monitor --source Spotify
python tools/meowpod_windows.py
python tools/meowpod_windows.py --source Spotify --verbose
python tools/meowpod_windows.py --source AppleMusic --verbose
python tools/meowpod_windows.py --source Comet --service youtube --verbose
python tools/meowpod_windows.py --service apple --verbose
python tools/meowpod_windows.py --service spotify --verbose
python tools/meowpod_windows.py --service other --verbose
python tools/meowpod_windows.py --port rfc2217://localhost:4000 --window 4 --verbose
python tools/meowpod_windows.py --window 2 --verbose
python tools/meowpod_windows.py --window 1 --verbose
python tools/meowpod_windows.py --port COM3 --verbose
```

| Option | Meaning |
| --- | --- |
| `--source TEXT` | Filter by a case-insensitive substring of the Windows app ID. Replace `Comet` with the ID seen in monitor mode. This cannot select a particular browser tab. |
| `--service auto` | Default detection. Use `spotify`, `youtube`, `apple` or `other` for an ambiguous source. Identified apps keep their own theme. This option does not select an app. |
| `--list-ble` | Discover advertising Pods without pairing or opening a Windows media session. |
| `--ble [ADDRESS]` | Mirror over Bluetooth using the [optional Windows BLE setup](docs/ble.md#phase-4--windows-playback-over-bluetooth). Use one host at a time. BLE uses a one-packet window. |
| `--metadata-only` | Skip thumbnail retrieval, conversion and cover transfer. Works with monitor, BLE and serial. |
| `--monitor` | Windows media only. No Wokwi, device or serial diagnostic log required. |
| `--port PORT` | Both clients default to `rfc2217://localhost:4000`. Replace `COM3` with the actual wired port. |
| `--window N` | Both clients accept `1`, `2` or `4` outstanding artwork packets. Default ceiling 4. The device can negotiate less. |
| `--verbose` and `--log-file PATH` | Both clients append device diagnostics to a file when verbose. Default files are `meowpod-windows.log` and `meowpod-serial.log`. Quote paths with spaces. |

The bridge sends metadata first, then the cover. Skipping cancels obsolete artwork at an acknowledged boundary. Reconnection restores current playback. Pausing retains the cover. When Apple Music publishes `Not Playing` after the queue ends, MeowPod mirrors that state. If Windows exposes no session, the bridge freezes the last track while connected. [More on session selection and timing](docs/v0.7-windows-bridge.md).

**Buttons and views** — Boot starts in Cat mode. First playback after the first serial handshake can select Music once per firmware boot. Reconnecting does not rearm it. After that, **MODE** switches views and **NEXT CAT** cycles Scuba, Banana and Happy Dance in Cat mode. A track change keeps your view. The Windows bridge never controls your player.

## Serial tester

For photo commands, see the [serial photo walkthrough](docs/v0.8.2-photo-transfer.md#try-it-on-windows). Exit the tester before connecting the Android relay.

Start Wokwi, close the bridge and run **one** command in the terminal.

```bat
python tools/meowpod_serial.py --help
python tools/meowpod_serial.py
python tools/meowpod_serial.py --verbose
python tools/meowpod_serial.py --port rfc2217://localhost:4000 --window 4 --verbose --log-file serial-test.log
python tools/meowpod_serial.py --port COM3 --verbose
```

**Wait for `meowpod>`.** Only type the following lines inside that prompt. Do not include the prompt itself. This example uses the repository's `cover.jpg`. Repeating the load checks the device cache.

```text
music
stats
load "Iraaday" "Abdul Hannan, Rovalio" 200 spotify "cover.jpg"
status
seek 120
pause
play
load "Iraaday" "Abdul Hannan, Rovalio" 200 spotify "cover.jpg"
stats
cats
music
quit
```

### Complete prompt reference

| Input at `meowpod>` | What happens |
| --- | --- |
| `help` | Print the command list. |
| `load "Title" "Artist" 200 spotify "C:/MeowPod/cover.jpg"` | Start a simulated track with a local image. Quote both text fields and paths. Use forward slashes. |
| `load "Husn" "Anuv Jain" 217 youtube` | Generate a test cover when the path is omitted. Service choices are `spotify`, `youtube`, `apple` and `other`. Duration is in seconds, 0–86400. Zero means unknown. |
| `sample` | Load the generated cover and long scrolling title. |
| `noart` | Load a track with the fallback cover. |
| `play` / `pause` | Simulate playback on a loaded track. No control of real music apps. |
| `seek 120` / `seek 0` | Jump to an absolute time in seconds, clamped to the track. |
| `status` | Show local playback state and position. |
| `stats` | Request firmware link counters. |
| `cats` / `music` | Change only the view. The track continues in the background. |
| `idle` | Clear the track and select Cat mode. There is no `stop` command. |
| `demo` | Release serial control and start the built-in automatic showcase. |
| `hello` | Reclaim control, clear the active track and renegotiate capabilities. Load a track again after this. |
| `quit` / `q` / `exit` | Disconnect. After 15 seconds without accepted host commands the firmware clears host metadata and keeps the selected view. |

## Diagnostics and recovery

Run each experiment separately with the **same image** and a fresh simulator to avoid cache hits. Enter `music`, `stats`, the `load` example above, `stats`, then `quit` at each prompt.

```bat
python tools/meowpod_serial.py --verbose --window 4
python tools/meowpod_serial.py --verbose --window 2
python tools/meowpod_serial.py --verbose --window 1
python tools/meowpod_serial.py --verbose --window 4 --drop-art-packet 5
```

The last command is **test only**. It skips the fifth outgoing artwork data packet once per process. The client checks the accepted byte offset and CRC. A verified full batch keeps its window. A partial batch resumes at window 1. A cache hit sends no data packets. Repeat the same load after recovery to check for `CACHED`.

Inspect the log matching your command in Command Prompt.

```bat
findstr /C:"ART_METRICS" /C:"ART_DISPLAYED" /C:"ACK delayed" meowpod-v07-retest.log
findstr /C:"ART_READY" /C:"CACHED" /C:"OFFSET" /C:"STATS" meowpod-serial.log
```

`ART_READY` confirms verified bytes. `ART_DISPLAYED` records a display write, which can wait until Music is visible. In `ART_METRICS` compare `plan_ms` and `transfer_ms` for `completed=1` only. A superseded transfer can have `completed=0`. Logs append across sessions, so use a unique filename for each comparison. [Protocol and recovery details](docs/v0.6.4-reliability.md).

## Asset tools

Use images and GIFs you have permission to distribute. **These tools write C++ headers.** Save local edits first. For a temporary song cover, use `load` instead. The repository already includes the three sprite headers. No sprite pack download is required.

### Replace a cat

Supply your own GIF path and run just the command for your chosen slot. The preview example writes a header outside the active slots.

```bat
python tools/gif_to_sprite.py --help
python tools/gif_to_sprite.py "C:/MeowPod/newcat.gif" Scuba .pio/preview/Scuba.h --width 120 --height 120 --colors 16
```

| Command to replace a slot | Default source box | Colors | Display box |
| --- | --- | --- | --- |
| `python tools/gif_to_sprite.py "C:/MeowPod/newcat.gif" Scuba` | 120 × 120 | 16 | 168 × 168 |
| `python tools/gif_to_sprite.py "C:/MeowPod/newcat.gif" Banana` | 75 × 164 | 32 | 75 × 164 |
| `python tools/gif_to_sprite.py "C:/MeowPod/newcat.gif" Happy` | 96 × 96 | 16 | 180 × 180 |

Omitting the optional output path replaces `include/animations/<Slot>.h`. The converter fits the GIF automatically, preserves aspect ratio and keeps source delays with a 10 ms minimum. Use 1–95 frames. A missing delay defaults to 100 ms. Delays above 65,535 ms are rejected. Custom dimensions allow up to 164 rows and 160 columns, capped at 80 columns for 32 colors. Rebuild, restart Wokwi and check flash, clipping and skipped frames. [Sizing and timing](docs/v0.6.5-display.md).

### Replace a built-in demo cover

Choose one slot. The `--name` must match the header's C++ identifier. These examples use the bundled image as input. Replace it with your image as needed.

```bat
python tools/image_to_rgb565.py --help
python tools/image_to_rgb565.py cover.jpg .pio/preview/Sunset.h --name Sunset
```

Each command below overwrites one built-in demo cover. Run only the row you want.

| Slot | Command |
| --- | --- |
| Spotify | `python tools/image_to_rgb565.py cover.jpg include/artwork/Sunset.h --name Sunset` |
| YouTube Music | `python tools/image_to_rgb565.py cover.jpg include/artwork/Rose.h --name Rose` |
| Apple Music | `python tools/image_to_rgb565.py cover.jpg include/artwork/Midnight.h --name Midnight` |

Each image is fitted to 160 × 160 RGB565. After changing an active header run `pio run -e color_sim`, restart Wokwi and enter `demo` in the serial tester. The hardware build excludes the demo images.

## PlatformIO

Use **PlatformIO IDE → Build** for the default `color_sim` build or run individual commands in a PlatformIO terminal.

```bat
pio --version
pio run
pio run -e color_sim
pio run -e color_hw
pio run -e esp32c3
pio run -e color_sim -e color_hw -e esp32c3
pio run -e color_sim -v
pio run -e color_sim -t size
pio pkg list -e color_sim
pio pkg list -e color_hw
pio pkg list -e esp32c3
```

| Target | Purpose |
| --- | --- |
| `color_sim` | Default Wokwi ILI9341 at 40 MHz. Uses the top 280 rows of a 240 × 320 panel. Root `diagram.json` and `wokwi.toml` select this target. |
| `color_hw` | Planned 1.69-inch ST7789, 240 × 280 at 20 MHz. USB serial, physical buttons disabled. |
| `esp32c3` | Archived monochrome SSD1306 simulator with a separate control scheme. |

To clear stale build outputs and rebuild, run both lines.

```bat
pio run -e color_sim -t clean
pio run -e color_sim
```

If `pio` is missing in Command Prompt, the VS Code extension's usual Windows executable is available through the following path. For a standalone installation, use `python -m pip install "platformio==6.2.0"` in a Python 3.12 environment to match CI.

```bat
"%USERPROFILE%\.platformio\penv\Scripts\platformio.exe" run -e color_sim
```

**Monitoring only** — select one port. Exit with Ctrl+C before opening a Python serial client.

```bat
pio device list
pio device monitor --port rfc2217://localhost:4000 --baud 115200
pio device monitor --port COM3 --baud 115200
```

**Physical board only** — verify the [provisional wiring and power requirements](docs/hardware.md) and choose the correct port first. This command writes firmware to the selected board. Skip it for Wokwi.

```bat
pio run -e color_hw -t upload --upload-port COM3
```

## Tests

From the project root, install the gateway requirements for V0.8, then run all Python tests or isolate a suite. The release passed 87 Python tests, 14 companion tests and nine CI jobs. Recovery tests deliberately print missing ACK, omitted packet and reconnect messages. Check the final `OK` or failure summary.

```bat
python -m pip install -r tools/requirements-v0.8-gateway.txt
python -m unittest discover -s tools -p "test_*.py"
python -m unittest discover -s tools -p "test_gateway.py" -v
python -m unittest discover -s tools -p "test_windows_bridge.py" -v
python -m unittest discover -s tools -p "test_meowpod_serial.py" -v
python -m unittest discover -s tools -p "test_protocol_resume.py" -v
python -m unittest discover -s tools -p "test_display_modes.py" -v
python -m unittest discover -s tools -p "test_artwork_golden.py" -v
```

For Windows dependency checks and Linux/WSL sanitizer builds, see the [developer commands](docs/README.md#developer-commands). The cross-language command `python tools/check_native_codecs.py build/native/codec_bridge` requires the compiled C++ test program. [Regression checklist and results](docs/testing.md) · [CI workflow](.github/workflows/ci.yml).

## Legacy OLED

`pio run -e esp32c3` builds the old SSD1306 sketch. The root Wokwi configuration still starts the color build. Follow the [separate OLED workspace instructions](legacy/README.md) to run the old simulator without replacing your main workspace configuration.

The legacy serial terminal accepts `h` help, `b` boot, `i` idle, `p` playing, `s` paused, `1` dance, `2` sleep, `3` curious, `n` next, `a` auto-rotate and `d` demo. These single characters belong to the OLED firmware only.

## Git and releases

`beta` is the development branch. `main` tracks stable releases. Review local changes and compare branches before publishing anything.

```bat
git status
git diff
git fetch origin --tags
git log --oneline origin/main..origin/beta
git diff --stat origin/main...origin/beta
git tag --list
git show --no-patch v0.8
```

For future merges, annotated tags and GitHub release checks see the [maintainer commands](docs/README.md#release-checklist). The existing `v0.7` tag is already published.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `load` is not recognized | You are at the Windows prompt. Start the serial tester, wait for `meowpod>` and enter the command there. |
| `Missing ACK(s): HELLO` or connection refused | Start the correct Wokwi build, let it boot, close competing serial clients and confirm port 4000. Restart the manual tester if it exited. The live bridge retries automatically. |
| `Missing ACK(s): PING` | Check that the simulator is running and responsive. The bridge retries once before reconnecting. Inspect the verbose log. |
| Missing Python module | Run `python -m pip --version` and install the appropriate requirements in that same environment. |
| Wrong app or browser theme | Check `--monitor`, then set `--source` to the observed ID substring and `--service` for an ambiguous browser. |
| No artwork yet | Check `artwork=True` in the bridge terminal. Metadata can arrive first. Some apps publish no image. For a known test use `music` then `sample` in the manual client. |
| Still seeing cats during a song | Press MODE or enter `music` in the tester. Later song changes respect your selected view. |
| Wokwi cannot find firmware | Build `color_sim` from the project root. Confirm `.pio/build/color_sim/firmware.bin` and `firmware.elf` exist. |
| No live music on the OLED | The Windows bridge requires the color firmware. Use the root Wokwi configuration for V0.7. |
