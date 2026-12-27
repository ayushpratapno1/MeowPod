# MeowPod companion — UI and interaction specification

[Roadmap](../ROADMAP.md) · [Current firmware architecture](architecture.md) · [V0.7 baseline](v0.7-windows-bridge.md)

**Current beta** — The [Android app](../companion/ANDROID.md) supports demo, read-only playback, simulator pairing, cat selection and one temporary photo. The [web companion](../companion/README.md) uses the Windows gateway. Touch framing is in the Phase 6 beta. QR pairing remains planned.

## Design system

The companion is a device app, not a music player. Prioritize device readiness, display selection and read-only music information. Use playful cat imagery in the device preview and personalization, not decorative copy everywhere.

| Token | Dark (default) | Light |
| --- | --- | --- |
| Background | `#101014` | `#F7F7FA` |
| Card | `#1C1C24` | `#FFFFFF` |
| Primary text | `#F5F5F7` | `#191922` |
| Secondary text | `#A8A8B4` | `#626270` |
| Border | `#34343E` | `#DDDDE6` |
| Brand accent | `#B49AFF` | `#7651C7` (deeper lavender for contrast) |
| Text on filled accent | `#101014` | `#FFFFFF` |
| Connected/status success | `#4ADE80` | `#167D43` |
| Warning | `#F5BE68` | `#925500` |
| Error | `#FF919C` | `#B42335` |

The lavender family is the same brand in both themes; use a deeper shade for light-mode text and controls. Confirm actual contrast in implementation (WCAG AA target). Use status text and icons in addition to color.

- Inter typography; 24–28 sp screen titles, 16 sp section titles and main labels, 14 sp supporting content. Respect device font size.
- Spacing scale: 4/8/12/16/24/32. Cards have approximately 16–20 dp corners; controls at least 48 dp touch size. No dense decorative badges, fake telemetry or oversized headings.
- Lucide-style consistent outline icons; simple cat-themed branding. Use the project's existing cat artwork/animations as permitted, and use a generic fallback for absent album art.
- Dark by default on first launch. Settings: Dark / Light / System. Persist choice locally, no account required.
- Subtle transitions (~150–250 ms proposed); honor reduced-motion preference. Do not animate unrelated cards on every playback tick. All content must remain usable without animations.
- Mobile-first: bottom tabs and safe areas. Wide web: left sidebar with the same routes, centered readable content; adapt between rather than stretching phone UI. Support keyboard navigation, visible focus, screen-reader labels, scroll, long titles, unknown duration, and text scaling.

## Navigation and first run

Four destinations: Home, Music, Customize, Settings. Home is the initial route. Settings contains Connect/Manage connection and Diagnostics subpages. These are not extra main tabs.

First launch opens Home with a real disconnected state and a Connect action. No sign-up, onboarding carousel, cloud dependency or streaming-service authentication. In V0.8, Connect opens a local simulator connection form; the Android dev build later supports opt-in LAN testing. In the production BLE milestone, a device discovery/pairing flow replaces the development connection as the default. Remember non-sensitive preferences locally; credentials are not stored in plain logs. Returning users may reconnect automatically if enabled.

Navigation or opening a screen never sends a display-mode command, and switching tabs never changes audio playback.

## Screen 1 — Home: device dashboard

Mobile layout, top to bottom:

1. Header: MeowPod wordmark and connection status (not a marketing greeting).
2. Device card: name, connect/disconnect action, a compact 240:280 display illustration with the known track or cat preview, actual connection type and firmware information only when available.
3. Display mode control: Cats / Music in V0.8. Phase 5 Android offers Image when the Pod has a verified photo. Show the pending/acknowledged selection and failure feedback.
4. Optional compact Now Playing summary (title/artist or no session). Tap to open Music. A Customize shortcut opens the Customize tab, not an upload without confirmation.

Do not claim this preview is a live screenshot. V0.7 does not report all manual button changes/current view. Label illustration/state as a preview or last acknowledged mode; after reconnect or an externally changed mode, treat unreported state as unknown. Never infer manual button state from a new song. Do not show fabricated battery percentage, brightness or signal strength.

**Interaction:** Connect, disconnect, choose display view, open Music/Customize. The view buttons send SET_VIEW only after an explicit user action; disable during unavailable link or incompatible firmware, and resolve pending state only after the corresponding ACK. Track progress continues independently in both views.

## Screen 2 — Music: Now Playing (read-only)

Mobile layout:

1. Header and source label (Windows media in V0.8, Android in V0.8.1). Identified provider or generic fallback. Show session/permission status.
2. Large square album art with a fallback if missing. Artist/title under the art; secondary album if available and useful. Wrap or truncate long lines accessibly. Use provider branding as a source label, not an imitation of another player.
3. Non-interactive elapsed/total progress and played/paused state. Animate only the elapsed portion gently while playing, keep remaining portion straight; pause freezes time and wave. Unknown duration remains unknown, never fabricated. Do not make a seek slider.
4. Synchronization section: metadata status and artwork availability/transfer/verification status, retry or reconnect when applicable. Add one Show on MeowPod action only if the link supports mode selection, and route it through the same acknowledged command as Home.

**Interaction:** Read-only. No play, pause, skip, seek, volume or audio transport controls; no streaming-service tokens. Source selection (when implemented) filters media observation, never starts/stops music.

Receive track metadata immediately; separately show cover state (source artwork unavailable/loading, transfer in progress if measurable, verified, failed). Never label an old cover as the new song's cover. When artwork is stale, show the current track with fallback until the right cover exists. A verified device cache does not imply the artwork is currently visible (e.g. Cat mode); only a matching display event, when available, supports that claim. Show meaningful transfer progress only if the gateway provides it. Pause retains current artwork; source disappearance uses the last paused state where appropriate and explicitly indicates whether it is a last-known track. Explicit end-of-queue data such as Not Playing is valid. When disconnected, mark media/device sync separately, and do not present cached data as live.

## Screen 3 — Customize: cats and still images

Mobile layout:

1. Header and preview area (display proportions 240:280).
2. Built-in animations: Scuba / Banana / Happy Dance. Each has an asset preview and its name. Use the original asset timing; do not resample merely to animate the app. A local preview can change without sending anything to the Pod.
3. In Phase 5, choose a photo, preview Fit or Fill, then upload explicitly. Show acknowledged progress and allow cancellation before verification. Confirm success after display readback.
4. Supported display settings (future). Include brightness only when hardware and protocol actually support it.

The beta separates local preview, saved favorite and applied cat. Switching screen is a separate action. A verified photo stays in RAM until replacement, clearing or reboot. GIF upload remains outside scope.

### Touch framing

Phase 6 opens a separate Android editor. Keep the preview at 6:7 and clip the image at its edges. Fit shows the whole image against black. Fill starts with a centered crop. These are starting positions.

- A two-finger pinch changes scale around the gesture midpoint. One finger pans in both directions. Keep the subject under the fingers as the scale changes.
- Allow zooming back out to Fit. Limit panning so the image cannot disappear. Keep smaller axes centered with black borders. Return to the scrolling Customize page via Use frame or Cancel.
- Reset restores the current preset. Changing the preset or source starts a new framing. Changing the preview alone sends nothing.
- Use the same source coordinates for preview and final sampling. Apply orientation first and render directly from the source to the 120 × 140 output. Avoid enlarging an already reduced preset or re-centering during upload.

### Pairing and build information

Phase 7 proposal. Offer Scan QR and manual entry together. Request the camera only after a scan action, stop it on exit and show the laptop address before confirming sharing. Provide recoverable errors for expired sessions and unreadable codes. See the [Android plan](../companion/ANDROID.md#planned-android-changes) for version labels and update behavior.

## Screen 4 — Settings: connection and preferences

Mobile layout:

- Connection: connection type, status, configure/connect/disconnect, automatic reconnect preference. V0.8 simulator input uses a local gateway URL, not an RFC2217 port directly. It distinguishes gateway connected from device handshake verified. For Android LAN testing, the user provides the laptop address and opts in to a restricted development connection. Keep production BLE discovery separate when introduced.
- Appearance: Dark / Light / System. Local-only preferences and reduced-motion accessibility.
- Media source: Windows source status, supported app filters where implemented. Android permission flow and source status appear only in the Android milestone. Explain system notification access before requesting it; never request access from a web preview.
- About: actual app/build/protocol versions where known, firmware version only when reported/configured with clear labeling.
- Advanced / Diagnostics: simulator endpoint, negotiated capabilities/window, link counters, transfer status and last errors if available. Copy/export diagnostics as supported, excluding secrets and sensitive music/library data by default. Keep these details off the everyday Home screen.

No account, database, analytics or internet requirement in the core experience. No pretend BLE scanning, simulated battery metrics or settings unsupported by the firmware.

## Connection and playback state contract

Connection has independent layers. The browser WebSocket can be open while the device is unavailable. A successful MeowLink handshake is required before reporting MeowPod connected. The gateway remains the sole serial owner; do not run the Windows bridge/serial tester simultaneously on the same port.

| State | UI and behavior |
| --- | --- |
| Disconnected | Connect action; no device commands; clearly marked last-known information if retained. |
| Connecting | Show connecting status and cancel action; no acknowledged mode yet. |
| Gateway online, device unavailable | Distinct status; retry/reconnect path; never show Pod connected. |
| Device ready | Enable only negotiated commands; show current live media availability independently. |
| Reconnecting | Keep preferences; show pending recovery, suppress obsolete commands; new handshake resynchronizes latest media. |
| Unsupported/failed command | Explain failure and keep last acknowledged selection separate from actual unknown view. |
| Playing / paused | Progress runs / freezes; same track and cover retained on pause. |
| No active session / unknown fields | Clear indication or last-known paused track as appropriate; unknown duration or artwork shown honestly. |
| Song changes during upload | Latest track wins; obsolete cover transfer canceled/replaced safely at protocol boundary. |

Use one shared state store for routes, connection, capability data, requested/acknowledged view, media snapshot and asset status. Separate media-source and transport adapters; use mocks offline with an explicit Demo label. Demo success never proves real serial or BLE operation.

## Version scope

| Feature | V0.8 web + Wokwi | V0.8.1 Android | V0.8.2 personalization | V0.9 real BLE |
| --- | --- | --- | --- | --- |
| Four screens, light/dark, responsive layout | Implement | Reuse | Reuse | Reuse |
| Local dev gateway/serial | Real | Opt-in LAN test | Test | Keep as fallback |
| Windows music | Real | Reuse gateway for test where useful | Retain | Windows BLE adapter |
| Android media | Not supported | Native | Retain | Real wireless transfer |
| Cat/Music mode | Acknowledged commands | Reuse | Extend | Real device |
| Built-in cat preview | Local | Local | Remote selection (when supported) | Real device |
| Custom still image | Deferred | Deferred | Android Fit/Fill tested, gestures awaiting validation | Real device |
| Bluetooth discovery and pairing | None | None | None | Implement |
| Battery percentage, brightness | Not fabricated | Not fabricated | As supported | Validate physical capability |

## Design acceptance checklist

- [ ] Review four routes in both themes at phone and wide browser sizes; verify accessibility/contrast, keyboard focus and screen-reader labels.
- [ ] Demonstrate first launch, gateway-only failure, connected, reconnecting and unsupported states.
- [ ] Validate Home/Music mode commands against Wokwi and distinguish last ACK from observed device state.
- [ ] Verify live Windows song, pause/resume, seeking by the original music app, rapid skips, unavailable duration/artwork and reconnect.
- [ ] Retain Cat mode after subsequent song changes and respect first-playback firmware rules; no implicit view switches from navigation.
- [ ] Verify no real controls exist for unsupported cat/photo/brightness or playback actions. Test actual Android and hardware separately in their milestones.
- [ ] Persist theme and safe preferences; keep secrets out of UI/logs and enforce single serial ownership.
- [ ] Verify unchanged V0.7 firmware and Python regression; document real new app/gateway commands after implementation.

**Implementation order:** shared theme/navigation and mock-driven screens; state/transport contracts and tests; gateway integration and real Wokwi acceptance; Android APK/LAN and native source; personalization; physical hardware and BLE. UI foundation and local gateway implementation are complete; live Windows/Wokwi acceptance is next. No native or hardware support is claimed until validated.
