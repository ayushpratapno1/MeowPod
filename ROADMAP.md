# MeowPod development roadmap

[V0.8.2 stable](CHANGELOG.md) · [Getting started and commands](README.md) · [Documentation](docs/README.md) · [Changelog](CHANGELOG.md)

**Current status** — V0.8.2 is stable. V0.9 Phase 5 is on beta with [hardware-free BLE development](docs/ble.md). Physical validation follows component purchase.

## Product direction and scope

MeowPod is a small, portable, read-only music companion and animated cat keychain. It mirrors playback from the user's Windows PC or Android phone. Music continues to play in the original player, not on MeowPod.

- Music: service theme, real cover, title, artist, elapsed/total time, and a smooth wave on the played portion of the progress bar. Pausing freezes progress and retains the artwork.
- Cats: Scuba, Banana and Happy Dance, with source-timed animations. Cat mode is the default at boot. The first playback can select Music once per boot after pairing; later track changes and reconnects respect the chosen view.
- Personalization: one user-selected still image on the Pod at a time; mobile GIF upload is explicitly out of scope. Replacing built-in GIFs remains a firmware asset-conversion workflow.
- Controls: keep playback read-only. The app selects display modes and, when supported, cats, images and settings. One or two physical display-control buttons and a power switch are the product target. Playback icons may be reconsidered purely as decorative elements, not music controls.
- Design target: ESP32-C3 SuperMini-class board, 1.69-inch 240 × 280 ST7789 color display, eventually a rechargeable keychain (approximately 3–4 cm if components and enclosure permit). Final board, panel, power system and dimensions require physical validation.
- Develop in VS Code. Reuse the current firmware, assets and MeowLink rather than rebuilding stable features. Keep Wokwi and serial tools as a reproducible development and troubleshooting path.
- No streaming-service login/API credentials, audio playback hardware, touchscreen, lyrics, cloud account or public backend is required for the planned core experience.

## Completed roadmap

| Version | Milestone | Recorded outcome |
| --- | --- | --- |
| V0.1–V0.2.1 | Monochrome OLED prototype | Initial UI, animation and controls; archived as the legacy build. |
| V0.3–V0.4.1 | Color prototype and rendering | Color music screen, themes, selective redraws and SPI performance work. |
| V0.5–V0.5.1 | GIF-derived cat animations | Three cats, source timing, lossless asset compression and dirty rectangles. |
| V0.6–V0.6.1 | Dynamic media and serial transport | Runtime metadata, RGB565 cover upload, CRC, cache and compression/recovery. |
| V0.6.2 | Engineering foundation | Pinned dependencies, CI, native and Python tests, documentation. |
| V0.6.3 | Modular firmware | Separate state, display, UI, protocol, transport and diagnostics modules. |
| V0.6.4 | Link reliability | Capability negotiation, counters, resumable art and packet-loss testing. |
| V0.6.5 | Read-only UI and customization | Larger art/selected cats, retained times, played-only wave, independent views and simplified GIF conversion. |
| **V0.7** | **Windows companion and stabilization** | Live OS media sessions, themes, metadata/artwork, pause/resume/seek synchronization, rapid skip cancellation, reconnection and optimized transfers/rendering. Stable release tagged. |
| **V0.8** | Cross-platform companion foundation, web preview and Wokwi gateway | Stable |
| V0.8.1 | Native Android media access and APK validation | Stable |
| V0.8.2 | Personalization, QR pairing and signed Android updates | Stable · Build 62 |

See [CHANGELOG.md](CHANGELOG.md) and [historical engineering records](docs/README.md#historical-engineering-records) for details rather than duplicating all past implementation notes.

### V0.7 release baseline

- [Release validation](docs/testing.md): 70 Python tests and eight CI jobs passed. Live Windows/Wokwi regression and 15-minute stability testing were reported successful.
- Simulator build: 75,012 B static RAM (22.9%) and 841,923 B application flash (64.2% of its app partition). Final recorded free heap: 234,840 B.
- Covers are decoded to 160 × 160 RGB565 (51,200 B), displayed at 190 × 190, with cache, CRC and verified resumption.
- Wokwi timing, simulated ILI9341 display and compiled hardware targets do **not** establish real ST7789, BLE or battery performance.
- A rare session that did not initially supply a cover was observed after V0.7. The host subsequently received artwork on a revisit and successfully uploaded it. No repeatable defect has been established; keep the stable code unchanged. If it recurs, collect monitor output and bridge/device logs to distinguish source metadata availability from a transfer or retry defect.

### V0.8 — Companion app foundation (stable)

**Goal:** Develop the Android-oriented companion in VS Code and iterate on it in the laptop browser while driving the actual MeowPod firmware running inside Wokwi. No BLE or hardware purchase needed for this phase.

The app uses React Native, Expo, TypeScript and React Native Web. A local Python WebSocket gateway reuses the Windows media source and MeowLink serial client. V0.8 shipped the web preview. V0.8.1 added native Android media access.

**Delivered work**

- [x] Select hybrid premium/playful styling, dark/light themes and lavender accent.
- [x] Review and approve the [four-screen UI and interaction specification](docs/companion-ui.md).
- [x] Create the app project and a documented [web development workflow](companion/README.md).
- [x] Build the four routes, dark/light/system theme, local cat previews and explicit demo states.
- [x] Separate the UI, media-source adapter, shared application state and transport adapter. Use mocks for independent UI testing.
- [x] Implement a local-only gateway that owns the serial connection to Wokwi and shares live Windows playback and artwork state with the browser.
- [x] Reuse current serial capabilities, window negotiation and transfer recovery. Support acknowledged view commands; distinguish requested/acknowledged state from actual device state when firmware cannot report physical button changes.
- [x] Show connecting, connected, disconnected, retry and unavailable-data states. Keep playback read-only.
- [x] Add automated tests for app state, gateway/transport, stale media/artwork, command acknowledgment, disconnect/reconnect and access boundaries.
- [x] Document exact install, run, test and troubleshooting commands after they are implemented. Do not add hypothetical commands to the existing stable command reference.

Windows and Wokwi architecture

```text
Windows music apps -> Windows media source -> local Python gateway
                                                 |          ^
                                        MeowLink |          | WebSocket
                                                 v          v
                                        Wokwi / ESP32    Browser preview
                                                         (Expo web)
```

The existing bridge and manual serial tester remain standalone alternatives, not concurrent owners of the same port. The gateway should bind to loopback by default and validate client access/origin as appropriate. Do not expose an unauthenticated serial-control endpoint or make an internet service necessary. A browser cannot replace native system-wide media access, so live desktop metadata comes from the Windows adapter.

**Exit criteria:** web preview builds, connection and view switching work against Wokwi, live metadata/artwork and progress are synchronized, recovery and rapid skips work, manual view semantics remain correct, and the V0.7 firmware/test regression remains green. Mobile layout and mocked screens also pass independent UI tests. No claim of native Android playback access, personalization or real BLE acceptance on the basis of web tests.

### V0.8.1 — Android companion (stable)

**Goal:** Run the same app on a real Android device and obtain live media state from installed music apps without controlling them.

- [x] Add an Android native media adapter (Kotlin, MediaSessionManager and user-approved notification-listener access as appropriate), with explicit permission and no-access states.
- [x] Add an on-demand GitHub Actions build for a standalone test APK with bundled JavaScript.
- [x] Implement Android session selection, artwork fallback, timeline updates and listener lifecycle handling.
- [x] Exercise real phone playback and the optional Wokwi relay. See [test coverage](docs/testing.md#android-companion) for remaining manual cases.

**Exit criteria:** APK installs, permission flows and real Android media-source behavior work, the app tolerates unavailable fields and lifecycle changes, native tests/manual checks pass, and the shared app does not regress on web. Physical wireless connection is still pending.

### V0.8.2 — Personalization and display settings (stable)

**Goal** — Let the user frame one temporary photo, pair with the laptop easily and install future Android updates in place.

#### Phases 1–5 · Released

- [x] Design Image mode, gallery picker, resize/crop preview, upload progress and cancellation.
- [x] [Phase 1 design and static RAM/flash measurements](docs/v0.8.2-photo-budget.md). Trial 120 × 140 RGB565, scaled 2× with Fit or Fill. One RAM-only photo. Re-upload manually after restart.
- [x] [Phase 2](docs/v0.8.2-device-state.md) adds negotiated display reports and serial cat selection. The maintainer confirmed button synchronization, reconnects and the Scuba → Banana → Happy → Scuba serial test on Wokwi.
- [x] Phase 3 connects Customize to SET_CAT with device readback. Store an optional favorite locally. Keep preview, application and switching modes separate.
- [x] Remote cat selection and synchronization confirmed by the maintainer on Android and Wokwi.
- [x] [Phase 4 serial upload and stripe renderer](docs/v0.8.2-photo-transfer.md) implemented on color targets.
- [x] Phase 4 Wokwi tests reported passed. Five Fit/Fill transfers took 27.0–43.2 seconds. Clearing correctly blocked Image selection.
- [x] [Phase 5 Android gallery and paired photo upload](companion/ANDROID.md#temporary-photo).
- [x] The maintainer tested the Phase 5 Android feature with Wokwi and reported no issues. See [recorded coverage](docs/testing.md#phase-5-validation).

#### Phase 6 · Touch photo framing

The Android editor keeps the preview fixed at the Pod’s 240 × 280 aspect ratio. The photo moves inside the frame.

- [x] Start with the full photo centered. Pinch out or in to enlarge or shrink the image around the fingers. Drag with one finger to choose any portion, including off-center subjects.
- [x] Preserve proportions and the chosen framing until the user resets it or chooses another photo. Keep borders black. Keep gestures in a separate editor and return to the scrolling page when done.
- [x] Generate the final 120 × 140 RGB565 frame from the oriented source using the selected crop. Upload only on confirmation. Preserve the existing one-photo RAM limit, progress, cancellation and display verification.
- [x] Compare final pixels to prevent repeat uploads and keep the uploaded preview separate from drafts on Home and Customize.
- [x] The maintainer confirmed the framing fixes. See [regression cases](docs/testing.md#planned-android-checks).

#### Phase 7 · Pairing and Android updates

See [Android setup](companion/ANDROID.md#phase-7). No paid distribution service is required.

- [x] QR and manual pairing with private address validation and confirmation.
- [x] Installed app version and build number, negotiated firmware report, protocol and phone relay versions.
- [x] Persistent signing setup, build numbering and certificate verification.
- [x] Provisioned the owner key and verified Build 61 signing.
- [x] Build 62 uses the Build 61 signer and a higher build number. The maintainer confirmed the final workflow. [Release verification](docs/testing.md#v082-release-verification).

## Previous plan and why it changed

The earlier [V0.7-tagged architecture roadmap](https://github.com/ayushpratapno1/MeowPod/blob/v0.7/docs/architecture.md#development-sequence) placed Unicode at V0.7.1, still-image upload at V0.7.2, BLE at V0.8, Android at V0.8.1, the USB hardware prototype at V0.9, battery/enclosure at V0.9.1 and portable release at V1.0. Later planning also considered BLE before the Windows wireless adapter, Android and personalization.

The agreed approach is now **companion app first, BLE later**. We can build and test most UI, application state, media synchronization and protocol behavior using a desktop browser and the working serial simulator. This avoids making hardware availability or BLE a prerequisite for app development. Wokwi does not emulate the ESP32 Bluetooth link; browser testing is not a claim of native Android media access or BLE support.

V0.8.2 supports temporary still images. Full Unicode remains an open decision.

## Active roadmap

| Target | Achievement | Status |
| --- | --- | --- |
| V0.9 | Physical USB prototype and BLE integration (Android and Windows) | Phase 5 · Bench tests pending |
| V0.9.1 | Portable power, controls and enclosure | Planned; physical validation required |
| V1.0 | Complete portable MeowPod release | Planned |

Milestones may be split into smaller beta or patch versions after testing. Do not rename or move the existing v0.7 tag.

### V0.9 — Physical USB prototype and BLE

**Goal:** Make the app communicate wirelessly with real MeowPod hardware. Split physical bring-up and BLE work into separate checkable sub-milestones.

**Phase 1 · Before hardware purchase**

- [x] Define the [experimental GATT contract](docs/ble.md), add an opt-in firmware target and exercise the Python transport with a fake peripheral.
- [x] Bound the firmware RX allocation to a single 532-byte MeowLink frame and batch receive operations.

**Phase 2 · Android BLE beta**

- [x] Add direct scanning, subscription, handshake, explicit sharing consent and disconnect.
- [x] Implement track metadata, playback state, cat selection and view commands.
- [ ] Validate the complete radio path with a physical Pod. Keep the QR relay for artwork and photos.

**Phase 3 · Connection UI and offline pairing practice**

- [x] Show discovery, PIN verification, consent and sharing progress for the Android BLE connection.
- [x] Open **Music & pairing → Practice pairing** without hardware or permissions. Try a wrong sample PIN, cancellation, no Pod nearby, a dropped link and reconnecting with fresh consent. The simulation stays local and never connects to a device.
- [x] The maintainer confirmed the practice flow on a phone. Actual radio pairing, reconnect and performance remain hardware tests.

**Phase 4 · Windows BLE beta**

- [x] Add service discovery and the shared Bluetooth option to the Windows bridge and web gateway. Keep serial and Wokwi available.
- [x] Exercise artwork, playback state, peer selection, cancellation and reconnect behavior with an in-memory Pod. Add optional metadata-only operation.
- [ ] Verify the [Windows bench checklist](docs/ble.md#phase-4--windows-playback-over-bluetooth) with real hardware.

**Phase 5 · Recovery and memory use**

- [x] Confirm Windows metadata, progress and pause in Comet using the maintainer's monitor run. Suppress repeated identical pause reports.
- [x] Exercise interrupted uploads, malformed responses, rapid skips, sequence wrap and session cleanup with a [simulated Pod](docs/ble.md#phase-5--recovery-and-memory-tests).
- [x] Reduce peak host allocations during RGB565 conversion, bound pending events and reject partial BLE writes on overflow.
- [ ] Repeat loss, timeout, recovery and sustained playback tests on an ESP32-C3. Record actual heap and radio behavior.

**Physical bring-up (USB powered)**

- [ ] Confirm board, ST7789 breakout, panel orientation, pinout, voltage/backlight requirements, component availability and provisional GPIO mapping.
- [ ] Bring up the physical display and buttons with the `color_hw` target on a breadboard. Verify SPI timing, colors, animation, clipping, cover drawing, serial, reset, and power stability.
- [ ] Benchmark real frame rate, missed frames, heap, transfer time and backlight/current. Compare against, but do not equate with, simulation figures.

**BLE integration**

- [x] Establish a transport abstraction so serial and BLE share validated MeowLink commands and buffer ownership.
- [ ] Define and document GATT service, characteristic roles, discovery, permission, pairing/bonding policy and MTU-aware fragmentation/reassembly. Preserve logical ACK, CRC, ordering, cancellation, recovery and single-client ownership.
- [ ] Connect the native Android app and test real-device metadata, artwork and photo transfers without a PC gateway.
- [x] Add a Windows BLE transport adapter to the existing read-only Windows companion. Retain serial as fallback; specify ownership when switching host.
- [ ] Test disconnect, out-of-range/reconnect, dropped data, rapid track updates, image uploads and manual view controls on real hardware. Measure BLE memory, throughput and power rather than promising a speedup.

**Exit criteria:** repeatable wired bring-up and real Android/Windows BLE integration, all supported modes and data transfers work with recovery, physical performance/power measurements documented and all automated and manual regressions pass.

### V0.9.1 — Battery, physical controls and enclosure

- [ ] Choose a protected rechargeable power solution and suitable charging/power design based on the actual components. Validate safety with appropriate design review before using a battery.
- [ ] Measure actual power consumption, battery runtime, charging and thermal behavior.
- [ ] Finalize one/two-button gestures for important display actions and a power switch. No physical music controls.
- [ ] Design and prototype enclosure, mounting, screen opening and keychain attachment around actual hardware dimensions.
- [ ] Verify reliability under normal portable use.

**Exit criteria:** independently portable, reliable device with validated power design and practical controls, no unsupported runtime or size claims.

### V1.0 — First complete portable release

- [ ] Validate Android and Windows companion setup, read-only music mirroring, cats, static images, display controls and recovery on actual hardware.
- [ ] Complete device/app/protocol documentation, build instructions, user guides, performance reports and release regression checklist.
- [ ] Publish tested firmware and companion artifacts with accurate platform requirements and known limitations. Tag an exact approved stable commit.

## Open decisions and deferred work

| Item | Decision / next check |
| --- | --- |
| Full Unicode text | Still pending from the old V0.7.1 plan. Evaluate font coverage, UTF-8 decoding, flash/RAM cost and scrolling. Prioritize separately if needed before V1.0; preserve current fallback while unimplemented. |
| Static photo persistence | No persistence in V0.8.2. Select and upload again after restart. |
| Remote cat/status controls and brightness | Require explicit firmware capabilities and physical backlight support where relevant. No invented state or commands. |
| Real hardware parts, BLE parameters, enclosure, power | Confirm with physical components and measurements during V0.9/V0.9.1. |
| Rare missing provider cover | Monitor only. Investigate source/API availability and host retry logic if reproducible. No speculative V0.7 change. |

## Stable development and release rules

1. Work on `beta`. Keep previous stable tags and release notes intact; only merge a tested, approved milestone to `main`.
2. Treat V0.7 as the regression baseline. Run existing Python/native/firmware CI and verify the corresponding manual checks. Add app/gateway/native test coverage as those modules appear.
3. Keep the existing source assets, timing, progress-wave design, playback/view behavior and memory budget unless a specific approved change requires otherwise.
4. Track actual measured performance and explicit validation gaps. Simulator, compile and mock results are not substitutes for Android or real hardware tests.
5. At each milestone: finish acceptance checklist, resolve reproducible regressions, update the roadmap and README commands, record evidence in testing docs, then create a stable release only after approval using the [release checklist](docs/README.md#release-checklist).

**Next step** — Confirm the board, panel, pinout and power requirements before physical bring-up.
