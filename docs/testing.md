# Testing and reproducibility

## V0.9 Phase 2 beta

See the [BLE test plan](ble.md) for hardware-free checks, mobile permission tests and physical acceptance criteria. The companion CI job runs standalone JVM tests for the MeowLink client and photo framing. The beta also checks that losing music access clears the active BLE state in the app.

## V0.8.2 release verification

The maintainer confirmed [Build 62](https://github.com/ayushpratapno1/MeowPod/actions/runs/52163632908) after testing on Android and Wokwi. The signed APK came from `94480b5`. Its package `com.meowpod.companion` and signing certificate match Build 61. The build number increased from 808101 to 808201. Android, relay and firmware report 0.8.2.

All ten jobs and CodeQL passed, including 109 Python tests per Linux and Windows interpreter configuration and 25 companion tests. The color simulator used 142,260 bytes static RAM and 843,877 bytes flash. The hardware target compiled at 142,196 and 720,517 bytes respectively. These are build measurements. Physical performance and power testing remain open.

Certificate SHA-256 — `8c93c5afe555fdb155f1e1635ed0d849a76783fc9444638c8cb8776dde533774`. The checks below are repeatable regression cases. Separate results for every interruption and permission scenario were not recorded.

## Phase 5 validation

On 24 December 2026 the maintainer reported testing the Android photo feature with Wokwi and finding no problems. [MeowPod CI run 54](https://github.com/ayushpratapno1/MeowPod/actions/runs/51588101724) passed all ten jobs for `712d3c8`, including the Android test APK and three firmware builds. The local suite passed 106 Python and 22 companion tests. The APK label remained 0.8.1 (801).

The earlier Phase 4 serial session displayed five PNG/JPEG Fit and Fill uploads in 27.0–43.2 seconds. The final status showed the active ID, no pending transfer and display completion. After clearing, selecting Image returned `IMAGE_UNAVAILABLE` as expected. These timings measure serial simulation only.

The Android report covers the feature overall. Individual interruption and reboot results were not recorded separately. Keep the [photo checklist](../companion/ANDROID.md#temporary-photo) for regression testing.

## Planned Android checks

Phase 6 fixes were confirmed by the maintainer. The maintainer also reported successful Phase 7 testing. Individual cases below remain a regression checklist. The JVM checks in `companion/tests/FramingTest.kt` cover focal zoom, limits, edge bounds, reset and independent edit copies. Compile together with `Framing.kt` and run the resulting main function. They do not exercise Android touch dispatch.

| Phase | Exercise | Expected result |
| --- | --- | --- |
| 6 | Pinch in and out, then drag each corner into view with a marked test photo. Repeat with portrait, landscape, rotated and transparent sources. | The Pod shows the chosen region without stretching or a second center crop. |
| 6 | Reset to the whole image, accept the frame, reopen it, cancel edits, check page scrolling, cancel a replacement and restart the Pod. | The full photo returns, scrolling works, cancellation before commit retains the old photo and reboot clears it. |
| 6 | Accept an unchanged crop, then change it and cancel a replacement. Compare Home with Customize. | Identical pixels cannot upload again. Home keeps the confirmed image until a new upload succeeds. |
| 7 | Scan a current relay QR, deny camera access, use manual pairing, then try malformed and previous-session codes. | Only valid confirmed sessions share media. Rejected scans expose no credentials. |
| 7 | Compare package metadata with Settings. Connect, disconnect and reconnect to firmware with missing version data. | Home and Diagnostics distinguish the build, firmware, relay and protocol. No stale version appears. |
| 7 | Check package ID, signer fingerprint and increasing build number. Set a favorite and theme in build A, then install B in place. | Android accepts the update and retains both preferences. Record the one-time disposable-key migration separately. |

## Android companion

[Build 43](https://github.com/ayushpratapno1/MeowPod/actions/runs/51127088197) passed all ten jobs on `2abc369`, including the ARM APK, companion UI, native codecs, Python, Windows and three firmware targets. The release cleanup changes documentation and repository maintenance only.

The maintainer reported successful Android playback, background use, pairing and display updates in Wokwi. The relay regression test covers Apple Music, Spotify, YouTube Music and unknown package IDs. Separate results for permission revocation and every player’s seek and missing-art cases were not recorded. Repeat the [manual checks](../companion/ANDROID.md#real-phone-acceptance-checklist) when testing new builds.

Observed artwork transfers took 36.9–100.7 seconds in one simulator session with earlier acknowledgement timeouts. Keep Wokwi visible and check for competing serial clients. These timings do not establish physical device performance. CI APKs use temporary signing keys.

## Firmware and Windows baseline

[All test commands](../README.md#tests) · [Windows imports and native builds](README.md#developer-commands) · [Manual acceptance checklist](v0.7-windows-bridge.md#acceptance-checklist-manual-windows--wokwi)

## Release baseline

The [V0.7 CI run](https://github.com/ayushpratapno1/MeowPod/actions/runs/50071591328) passed eight jobs. The Python suite has 70 tests. The Windows `color_sim` build used 75,012 bytes of static RAM and 841,923 bytes of application flash. The final simulator retest reported 234,840 bytes free heap, 228,284 minimum and 114,676 largest block. These figures cover the simulator build only.

## Verified baseline and dependency policy

The user's successful V0.6.1 Windows build reported Espressif32 9.0.0, Arduino 4.0.0 (framework package 4.40000.0), Adafruit GFX 2.0.0 and Adafruit ILI9341 1.7.1. The platform and the two display libraries are pinned in platformio.ini. CI run #1 resolved ST7789 1.12.0, SSD1306 2.5.18, BusIO 1.17.4, seesaw 1.7.10, STMPE610 1.1.6, TouchScreen 1.1.6, TSC2007 1.1.2, SH110X 2.1.15 and PlatformIO Core 6.2.0. These versions are now pinned; platform-managed framework/toolchain packages and Python dependencies are not a complete lockfile. Python requirements remain compatible with the existing test companion.

CI records resolved packages using `pio pkg list -e <environment>`. If clean installation fails, inspect the registry resolution and the local installed package list rather than silently upgrading or downgrading the stable baseline.

## CI

The workflow runs on pushes, pull requests and manual dispatch. Independent firmware jobs build color_sim, color_hw and esp32c3; two Linux and two Windows jobs run Python tests on 3.12 and 3.14, with WinRT import checks on Windows; the native job runs C++ tests under ASan/UBSan and cross-language encoder/decoder checks. No board, simulator license, BLE device or external credentials are required. CI compilation does not prove actual hardware operation. Branch protection is not automatically configured.

## Local checks

For the live Windows bridge install `tools/requirements-v0.7-windows.txt` in place of the shared file shown below.

```sh
pio run -e color_sim
pio run -e color_hw
pio run -e esp32c3
python -m pip install -r tools/requirements-v0.6.txt
python -m unittest discover -s tools -p "test_*.py"
```

Run the [native C++ and cross-language commands](README.md#linux-or-wsl-native-tests) from Linux or WSL. The decoder checks decoded bytes against Python's exact RGB565 source, including the local test cover when available. The golden fixture uses known color bands and requires no downloads.

## Simulator regression gate

Build and start Wokwi. Check each cat for at least 15 seconds, original timing, skipped frame counts under idle and transfer load, stable heap, metadata, long titles, theme, pause/seek/play, cache hits, missing cover, idle/demo, timeout and verified recovery. Use the same image and transport window when comparing transfer times. Record any visual failures; CI alone cannot verify them. Use [the recovery experiment](v0.6.4-reliability.md) for packet loss and [the Windows checklist](v0.7-windows-bridge.md#acceptance-checklist-manual-windows--wokwi) for live changes.

## Earlier runs

The following counts, outstanding checks and timings apply to the indicated builds only.

### V0.6.2 acceptance
[CI run #1](https://github.com/ayushpratapno1/MeowPod/actions/runs/48388175218) passed all six jobs: color_sim, color_hw, esp32c3, Python 3.12/3.14 and native sanitizer/cross-language tests. The native job verified 4000 valid frames, 2013 rejected frames, 2000 malformed codec inputs and 436 byte-exact records. CI RAM/flash: color_sim 75036/840729 B, color_hw 74988/717201 B, esp32c3 15476/327171 B. These establish build baselines, not physical display or BLE results. The additional explicit dependency pins are subject to the next CI run.

### V0.6.3 regression
Native state_test checks view transitions, dirty-region invalidation, host playback while viewing cats, duration clamping, pause and demo wrap. The same simulator regression gate applies; compare RAM/flash against the V0.6.2 CI numbers and ensure no new image-sized initialized data allocation. No physical behavior is inferred from CI.

### V0.6.3 acceptance
All six [CI jobs](https://github.com/ayushpratapno1/MeowPod/actions/runs/48392787380) passed. User reported 15/15 visual/functional regression checks and 15 Python tests. Local color_sim static RAM 75020 B, flash 840717 B, free heap 233428 B, min 226872 B, largest block 114676 B; real cover 25.7 s, verified cache hit. One Scuba skip was reported during an interactive interval, not a sustained steady-state regression. V0.6.4 requires revalidation of these properties and controlled recovery tests described in [protocol reliability](v0.6.4-reliability.md).

### V0.6.4 acceptance
All six CI jobs and 23 host tests passed; Wokwi normal cover 25.6 s, deliberate fifth-packet omission recovered from 3840 decoded bytes in 34.4 s. Static RAM 75052 B, flash 841583 B, free heap 233396 B, min 226840 B. Heartbeat and initial HELLO timeouts still observed. Underlying cause and window sweep remain unresolved.

### V0.6.5 regression
Use the [display regression checklist](v0.6.5-display.md) instead of old physical playback button tests. Expect 29 Python tests and updated native state/scaling tests. Measure scaled sprite throughput and wave visual behavior on Wokwi; physical timing still unverified.

Initial V0.6.5 run #48980409358: all three firmware builds and native tests passed; both Python jobs failed the low-color GIF conversion test with palette length. User reported 17/17 functional checks, 74996 B static RAM, 840903 B flash, free heap 234856 B, min 228300 B, largest 114676 B, 22.5 s photographic cover upload and cache hit. Steady Scuba ~24.9–25 FPS, Banana ~25 FPS, observed Happy ~14.6–14.8 FPS; no reported skipped frames. Happy max draw time 66415 us leaves little headroom at the 60–70 ms source delays. Physical performance not verified. Palette correction and two new tests require revalidation.

V0.6.5 palette correction CI run #48982116014: all six jobs passed. Follow-up progress refinement adds native checks for fixed phase/cadence, timer rollover, monotonic marker position, straight remaining rail, coverage bounds and redraw spans. Recheck visual smoothness and both timestamps at start, middle, seek, pause, resume and end; include a long title and an artwork upload. Unknown duration must remain a flat rail without a false marker. Wokwi wall-clock speed and real hardware timing remain unverified.
