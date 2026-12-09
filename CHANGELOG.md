# Changelog

## V0.6.4 — Protocol reliability (beta, validation pending)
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
