# MeowPod companion · V0.8.1 stable and V0.8.2 beta

**Android phone** · [Install the test APK and check live playback](ANDROID.md).

## V0.8 Windows and web companion

This is the V0.8 web companion: React Native + Expo SDK 58 + TypeScript, with Expo Router, Inter, lavender dark/light/system themes, responsive layout, and local demo states. The local gateway now supports Windows media and Wokwi serial integration. No streaming-service account or API key is required.

[UI specification](../docs/companion-ui.md) · [Roadmap](../ROADMAP.md) · [Standalone tools](../README.md)

## Windows setup and browser preview

Use Node.js **24 LTS** (with npm/npx), Git and VS Code. Python is already used by the firmware tools. Java, Android SDK, Android Studio, Expo Go and the Android emulator are not required for this browser milestone.

From Windows Command Prompt:

```bat
cd /d C:\MeowPod
git status
git fetch origin
git switch main
git pull --ff-only origin main
cd companion
npm ci
npm run web
```

The app starts a local Metro development server and opens or prints a browser URL (typically http://localhost:8081). Keep the terminal running; Ctrl+C stops it. After source changes it reloads. If you have a conflict or a dirty working tree, save your own changes and resolve it before pulling. Do not overwrite the stable tag.

If Metro has stale cache, stop it and use:

```bat
npx expo start --web --localhost --clear
```

No Wokwi or serial connection is necessary for the local demo. The gateway allows only http://localhost:8081 and http://127.0.0.1:8081 as browser origins. Free port 8081 rather than using a different Metro port for live connections.

## Live Windows + Wokwi connection

1. Stop any running `meowpod_windows.py`, `meowpod_serial.py` or serial monitor that owns the simulator port. The gateway replaces the standalone bridge for this test; it does not run alongside it.
2. In VS Code, build and start Wokwi using the existing `color_sim` workflow if it is not running.
3. In a separate Command Prompt at the root, install Python requirements **once** and start the gateway:

```bat
cd /d C:\MeowPod
python -m pip install -r tools/requirements-v0.8-gateway.txt
python tools/meowpod_gateway.py --verbose
```

4. Keep Metro running at port 8081 (`npm run web` in `companion`). Open http://localhost:8081 → Home → Set up connection. Paste the 32-character pairing code printed by the gateway, then press **Connect gateway**.
5. Verify **Gateway connected** and **MeowLink handshake verified** separately. Open MeowPod and play any song in Windows. Music shows source title, artist, provider, cover and progress; transfer status is separate from the source cover. Select Cats or Music to send an acknowledged SET_VIEW command. The current physical mode and cat are not reported by V0.7, so the preview is illustrative; the app highlights only its last acknowledged mode command. Real playback stays in the music player.
6. Stop/restart Wokwi to verify the serial retry. The browser may remain connected to the gateway while the device is offline. If the gateway itself is restarted, copy its new pairing code and connect again. Disconnect in the app to stop browser retries; this does not stop Windows mirroring. Ctrl+C in the Python terminal stops the gateway and releases the serial port.

### Gateway commands

```bat
python tools/meowpod_gateway.py --help
python tools/meowpod_gateway.py --service youtube --verbose --log-file meowpod-gateway.log
python tools/meowpod_gateway.py --source Spotify --verbose
python tools/meowpod_gateway.py --window 1 --verbose
python tools/meowpod_gateway.py --port COM3 --verbose
```

`--service` overrides the provider theme for ambiguous browser media sessions (auto by default); `--source` filters Windows app IDs; `--window 1|2|4` limits artwork batching (default 4); `--port` selects the serial transport (default rfc2217://localhost:4000; COM3 is an example for later actual USB testing). The gateway binds only to 127.0.0.1:8765, accepts one authenticated browser, requires the printed ephemeral pairing code, validates origins and accepts only display-mode commands. It does not take arbitrary serial payloads, music controls, or image uploads. Do not expose it to LAN or internet. Pairing is held in browser memory only; reload requires pairing again. No Java/Android SDK or extra JS packages required.

Troubleshooting: if Gateway is disconnected, check the Python process/code, use port 8081 and close any second paired tab. If Gateway is connected but MeowLink is not, check Wokwi and release port 4000 from the other bridge. Slow artwork transfers remain governed by the existing V0.7 link; the browser receives the source cover without waiting for the serial transfer. No new firmware build is needed unless you changed firmware independently.

## What to test

1. Home starts disconnected and device controls are not enabled. **Try the demo** displays a clearly labeled local sample.
2. Select Cats/Music in Demo mode. This changes only the illustration inside the app.
3. Music shows the sample cover/title, elapsed/total time and gently waving played portion; there are no real music controls.
4. Customize lets you preview Scuba, Banana and Happy Dance. On beta, apply a cat when the connected firmware supports it. The [photo picker](ANDROID.md#temporary-photo) is Android-only.
5. Settings: choose Dark, Light, or System; change reduced motion and auto-reconnect preference. Automatic reconnect retries a lost browser connection while the tab stays open. Refresh the page to verify persistence.
6. Settings → Diagnostics → Demo scenarios: test playing, paused, absent session, artwork unavailable and unknown duration. These are synthetic source states, not playback commands.
7. Exit Demo and confirm all sample media disappears. Verify mobile layout using browser responsive/device mode; narrow layout has bottom tabs, wide layout has a sidebar.

## Developer commands

Run inside `companion`:

```bat
npm run typecheck
npm run lint
npm test
npm run build:web
npx expo-doctor
```

`npm run build:web` generates the web bundle in `dist/`, not an APK. Use `npm run web` for ordinary local testing. `node_modules/`, `.expo/`, generated native projects and web exports are ignored. Keep `package-lock.json` in Git; do not manually upgrade Expo packages. When adding a dependency, use `npx expo install <package>` to select compatible versions and commit the lockfile.

Optional browser smoke test (only if you want automated UI interaction checks):

```bat
python -m pip install playwright
python -m playwright install chromium
npm run build:web
python scripts/smoke_web.py
```

The test starts a temporary loopback server, checks navigation, demo scenarios, preference persistence and mobile-width overflow, and saves screenshots in a temporary directory.

## Asset previews

Cat previews are derived from the exact generated firmware sprite headers and preserve their encoded timing. These are app-only files, not firmware buffers. They include still PNGs for reduced motion. The sample cover is a downsized copy of the repository's existing `cover.jpg`. When replacing a built-in GIF, update the firmware through the documented asset workflow and regenerate companion previews separately (Pillow via the existing Python requirements):

```bat
python scripts/export_previews.py
```

## UI foundation validation

The initial Linux/Node 24 verification passed TypeScript, ESLint, 8 demo-state tests, Expo Doctor (20 checks), and the production web export. The desktop/mobile Chromium smoke test checks the interactive demo and theme persistence. The new CI job repeats the typecheck, lint, unit tests and web export. Windows/Wokwi live tests, APK and hardware tests are separate acceptance steps.

## Gateway validation

From the repository root, after installing gateway requirements:

```bat
python -m unittest discover -s tools -p "test_*.py"
```

Optional end-to-end browser smoke using the real local WebSocket server with synthetic media and simulated serial ACKs (stop Metro/gateway first; both ports must be free):

```bat
cd companion
npm run build:web
python scripts/smoke_gateway.py
```

Requires Playwright/Chromium as installed above. This checks pairing, device handshake state, mode ACK, source cover, new-track artwork clearing, device reconnect and disconnect. It is not a physical device test.

## Scope and next steps

Phase 6 adds [touch framing](ANDROID.md#photo-framing) for one temporary photo via the phone relay. The [planned changes](ANDROID.md#planned-android-changes) cover QR pairing, version details and signed Android updates. The browser continues to use the local Windows gateway.

The Python gateway is the sole owner of the simulated MeowLink serial port, using the existing Windows source and transfer recovery. The browser distinguishes source metadata/cover, track ACK, artwork verified/cached, and observed display events; verified artwork need not be visible. V0.7 firmware cannot report physical mode or cat button changes. Local demo is independent. The maintainer completed live Windows and Wokwi testing.

**Artwork timing** — All four covers in the two-packet test reached the display without recovery probes. Transfers took 17–33 seconds excluding preparation. One four-packet attempt needed a restart. Missed acknowledgements were reported when Wokwi was hidden. Keep the simulator visible and try `python tools/meowpod_gateway.py --window 2 --verbose` from the repository root if needed. These timings are specific to the simulator setup.

The [Android companion](ANDROID.md) adds native music access and an optional phone relay. See [phone test results](../docs/testing.md#android-companion). Direct BLE still requires real hardware.

The included LICENSE records the Expo starter template attribution; it does not change the parent project licensing.
