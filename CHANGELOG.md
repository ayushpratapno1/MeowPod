# Changelog

## MeowPod v0.8.2 — Personalization & Android Updates · 28 December 2026

MeowPod v0.8.2 adds one temporary photo, synchronized cat selection and simpler Android pairing.

- Choose a photo, pinch to zoom, drag to frame it and review the result before uploading. Home shows the confirmed photo during the current connection.
- Select Scuba, Banana or Happy Dance and save a favorite. Switch between Cats, Music and Image without controlling playback.
- Scan the laptop relay’s private QR code or use manual pairing. Settings and Diagnostics show app, firmware, relay and MeowLink versions.
- Install signed Build 62 directly over Build 61. Earlier disposable-key builds require a one-time uninstall that clears local preferences.

For full version reporting, update the laptop relay and rebuild the color firmware. Photos clear on restart. Direct BLE and physical ST7789 validation remain V0.9 work.

Build 62 passed all ten CI jobs and CodeQL. The maintainer confirmed the Android and Wokwi workflow.

[Setup](companion/ANDROID.md) · [Validation](docs/testing.md#v082-release-verification)

## V0.8.1 — Android Companion

- View playback, track progress and available cover art on Android with optional notification access. Demo works offline without permissions.
- Pair one phone with the [Python relay](companion/ANDROID.md) over a trusted private network to mirror music and switch between Cats and Music in Wokwi.
- Recognize Apple Music’s Android package alongside Spotify and YouTube Music. Refresh the launcher icon and web favicon.
- Keep Windows and browser workflows available. Remove generated Gradle caches from version control.

See [validation and limitations](docs/testing.md#android-companion). Actions APKs use disposable signing keys.

## V0.8 — Windows Companion and Wokwi Gateway

- Pair the browser companion with the local Python gateway to mirror Windows playback, artwork and progress. Switch between Cats and Music with device acknowledgements.
- Explore the responsive interface with local demos, cat previews, light and dark themes, reduced motion and connection diagnostics.
- Duration corrections now wait for a matching track acknowledgement. Long titles containing emoji stay connected within the 256-code-point limit.
- Verified with Windows and Wokwi by the maintainer, plus 87 Python tests, 14 companion tests, browser smoke tests and three firmware builds.

**Known limitation** — Artwork can take tens of seconds. The maintainer observed missed acknowledgements with Wokwi in the background. Keep the simulator visible and try `--window 2` if transfers stall. The default remains 4.

This release covers Windows and the browser companion. Native Android, BLE and physical display validation are still ahead. See the [setup guide](companion/README.md).

## [V0.7 — Windows Music Companion](https://github.com/ayushpratapno1/MeowPod/releases/tag/v0.7)
- Read-only Windows Global System Media Transport Controls integration: live title, artist, provider theme, duration, position, playback state and thumbnail.
- Convert real thumbnails into the existing 160 × 160 RGB565 artwork format; metadata first, CRC-verified cache and safe resume reused.
- Poll Windows independently of serial I/O; coalesce updates, synchronize playback during acknowledged artwork windows and cancel superseded covers.
- Reconnect with bounded backoff, restore the latest song and position, and keep the selected display mode under V0.6.5 firmware semantics.
- Add monitor-only diagnostics, optional source/theme overrides, Windows dependency installation and regression tests. Initial Windows + Wokwi acceptance tests passed (12/12; eight CI jobs, 47 Python tests).
- Initial V0.7 firmware unchanged. Post-validation stabilization: coalesce split metadata/timeline changes, delay suspect previous thumbnails, cache eight converted covers on the host, and use browser theme overrides only for unidentified sources.
- Update duration/metadata during same-cover transfers instead of restarting; tighten ACK timeouts inside the host lease, retry one missing heartbeat ACK, and gradually restore the negotiated artwork window after clean transfers.
- Synchronize playback every four seconds; paused tracks use keepalives instead of redundant full state packets.
- Firmware: union traversed dirty bounds after cat frame skips, preserving source timing and existing buffers. No artwork resolution, GIF asset, wave, UI or wire-format changes. The Windows/Wokwi follow-up passed all 12 manual checks.
- Keep the negotiated window after fully verified late batches, resume partial data safely and log ART_METRICS. Cache eight encoded covers and pack more pixels into lossless Rice frames on the host.
- Ignore dormant players between songs in automatic source selection. Retain explicit end-of-queue metadata such as Apple Music’s `Not Playing`.
- The release passed [eight CI jobs](https://github.com/ayushpratapno1/MeowPod/actions/runs/50071591328) and 70 Python tests. The final Windows/Wokwi retest kept window 4 across all seven transfer attempts. Physical display and BLE tests remain future work.

## V0.6.5 — Read-only display and animation customization (validated simulation baseline)
- Independent display view and playback state; Cat is default, Music stays selected through pause, track changes and disconnect.
- 190 × 190 visible album cover from unchanged 160 × 160 source, wave/straight progress, both time labels retained, no playback icons.
- Scuba fits 168 × 168, Happy fits 180 × 180, Banana remains 75 × 164; source assets and delays unchanged.
- Two simulator buttons (Next Cat, Mode); SET_VIEW protocol extension and CLI music/cats commands.
- Simplified GIF replacement command and tests for slot sizing, source delay retention, and independent playback/view state.
- Fix low-color GIF palette length by padding unused entries and retaining atlas indices; add two decoded-pixel regression tests.
- Refine progress animation: played-only gentle wave, elapsed-time marker, fixed elapsed-time phase, 25 FPS target, fractional stroke coverage and smaller partial redraws.
- Improve played-wave edge coverage and contrast without changing animation timing; one-time automatic Music view on first playback after pairing (first HELLO after boot in serial simulation), manual mode thereafter.
- Phone image upload remains planned; phone GIF upload removed from scope.

## V0.6.4 — Protocol reliability (validated simulation baseline)
- Optional structured V1 capabilities, cumulative parser/link counters and artwork displayed event.
- Resume interrupted transfers from a verified decoded prefix and packet boundary; fall back to one complete retry if needed.
- CLI window selection and explicit one-shot dropped-artwork-packet injection for repeatable experiments.
- Eight additional host tests and parser counter assertions. No change to artwork resolution, codec or animation assets.

## V0.6.3 — Modular firmware (CI and Wokwi validated)
- Split color firmware into state, hardware, display, music/idle UI, protocol handler, serial transport and diagnostics modules.
- Group application, host, artwork and UI flags into structs; retain single-loop buffer ownership and existing wire format.
- Add native state/clock regression test; keep original legacy target and assets.
- No intended rendering, timing, controls or protocol changes. CI and Wokwi regression required before release.

## V0.6.2 — Engineering foundation (CI validated)
- CI matrix for all firmware targets and Python versions; sanitizer-enabled native tests.
- Pin locally verified platform and GFX/ILI9341 dependencies, report resolved packages.
- Cross-language codec checks, deterministic parser fuzz regression and golden artwork conversion test.
- Project introduction, architecture, hardware and testing documentation. Historical records retained.
- No changes to runtime firmware, assets, wire protocol or hardware mapping.

- CI run #1: all six jobs green; 436 byte-exact cross-language records. Follow-up pins the remaining resolved display libraries and PlatformIO Core.

## V0.6.1 — Stable simulation baseline
- Predictive lossless Rice artwork compression; cache and bounded retry recovery.
- Verified 14 host tests and live Wokwi recovery. Heap 233396 B, flash 840737 B.
- Normal photographic cover 27.5–27.9 s; generated cover 3.4–3.5 s; recovery run 79.4 s.
- Remaining: underlying intermittent packet loss, real hardware, BLE and final visual checks.

## V0.6 — Dynamic media
Runtime metadata, playback state, artwork cache, CRC-verified MeowLink serial transport, host test tool.

## V0.5.1 — Stable animation engine
Lossless block codec, dirty rectangles, source-timed animation and benchmarked memory/flash.

## Earlier prototypes
V0.1–V0.2 monochrome prototype; V0.3–V0.4.1 color UI, flicker reduction and rendering optimizations; V0.5 three GIF-derived cat sprites. See docs/README.md for historical reports.
