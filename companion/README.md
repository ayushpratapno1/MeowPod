# MeowPod companion · V0.8 development

This is the first **UI foundation** milestone: React Native + Expo SDK 58 + TypeScript, with Expo Router, Inter, lavender dark/light/system themes, responsive layout, and local demo states. It intentionally does not connect to a real device or the Wokwi serial port yet. No account or API key is required.

[UI specification](../docs/companion-ui.md) · [Roadmap](../ROADMAP.md) · [Stable V0.7 tools](../README.md)

## Windows setup and browser preview

Use Node.js **24 LTS** (with npm/npx), Git and VS Code. Python is already used by the firmware tools. Java, Android SDK, Android Studio, Expo Go and the Android emulator are not required for this browser milestone.

From Windows Command Prompt:

```bat
cd /d C:\MeowPod
git status
git fetch origin
git switch beta
git pull --ff-only origin beta
cd companion
npm ci
npm run web
```

The app starts a local Metro development server and opens or prints a browser URL (typically http://localhost:8081). Keep the terminal running; Ctrl+C stops it. After source changes it reloads. If you have a conflict or a dirty working tree, save your own changes and resolve it before pulling. Do not overwrite the stable tag.

If Metro has stale cache, stop it and use:

```bat
npx expo start --web --localhost --clear
```

Use the URL printed by the CLI if the default port is already occupied. No Wokwi or serial connection is necessary in the UI phase; continue running the V0.7 Windows bridge separately as before.

## What to test

1. Home starts disconnected and device controls are not enabled. **Try the demo** displays a clearly labeled local sample.
2. Select Cats/Music in Demo mode. This changes only the illustration inside the app.
3. Music shows the sample cover/title, elapsed/total time and gently waving played portion; there are no real music controls.
4. Customize: Scuba, Banana, Happy Dance previews. The selected cat is local; the firmware has not gained remote cat selection. Custom image upload is deferred to V0.8.2.
5. Settings: choose Dark, Light, or System; change reduced motion and auto-reconnect preference. The latter only saves a preference for future gateway use. Refresh the page to verify persistence.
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

The initial Linux/Node 24 verification passed TypeScript, ESLint, 8 demo-state tests, Expo Doctor (20 checks), and the production web export. The desktop/mobile Chromium smoke test checks the interactive demo and theme persistence. The new CI job repeats the typecheck, lint, unit tests and web export. Windows browser, APK, live gateway and hardware tests are separate acceptance steps.

## Scope and next steps

The upcoming Python gateway will be the sole owner of the simulated MeowLink serial port, with separate media source and transport adapters. A verified handshake will determine real device readiness. For now, all demo activity is local, and no link counters, battery level, Bluetooth state, or device artwork transfer is fabricated.

Native Android build/permissions and phone-to-Wokwi LAN validation belong to V0.8.1. Direct BLE still requires real hardware. No firmware/Python bridge behavior is changed by this app foundation.

The included LICENSE records the Expo starter template attribution; it does not change the parent project licensing.
