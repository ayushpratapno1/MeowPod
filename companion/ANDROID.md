# MeowPod Android companion

## V0.9 Phase 2 beta

**Music access & pairing → Find my Pod** starts an optional six-second Bluetooth scan. It requires a physical Pod with the experimental color_ble firmware. No hardware is needed to test permission denial, the no-device result, cancellation and switching back to Scan QR code. On Android 12+ allow Nearby devices for BLE. Older versions require location access for discovery. Wi-Fi QR pairing works independently of BLE permissions.

Verify the USB PIN before selecting **Share music**. Do not approve if you cannot verify pairing. The beta sends metadata and playback state and supports cat and mode selection. For artwork, photo upload or Wokwi, disconnect Bluetooth and use the existing QR relay. [Architecture and test plan](../docs/ble.md).

## Stable release

V0.8.2 stable uses signed Build 62 (808201). Install directly over signed Build 61. Rebuild the color firmware and restart the matching relay for version reporting.

Start with **phone only**. You can use the demo and view Android playback without Expo Go, Metro, Wokwi, a laptop or a streaming account connected to MeowPod. See [device testing](../docs/testing.md#android-companion). The existing [web companion](README.md) stays available.

## Install the signed APK

1. Sign in to GitHub and download [Build 62 from Actions](https://github.com/ayushpratapno1/MeowPod/actions/runs/52163632908/artifacts/17998550628). Extract the ZIP. Artifacts expire after 14 days.
2. Compare the APK checksum with the workflow log using `certutil -hashfile <filename> SHA256` (replace the entire placeholder). Confirm the signer fingerprint in the log matches your backup.
3. Transfer the APK to your phone if needed. Open it from Files and approve installation only if you trust this build. Revoke any temporary install permission afterwards. Leave Play Protect enabled.
4. Launch **MeowPod**. Try the demo before granting access. Check the cats, progress animation, themes and navigation. Exit demo.

Only migration from an old disposable signing key requires a one-time uninstall of any prior test APK signed by a disposable key. Record your settings first. Thereafter use the same signer and a newer build number. Leave Play Protect on.

## Read Android playback

Open **Music access & pairing → Open notification access** and choose **MeowPod** in Android settings. This is optional. Android grants broad visibility into notifications. The app uses the listener to obtain media sessions and does not inspect notification content or send playback commands. If Android restricts access to a sideloaded app, keep demo mode available and review the build source before deciding whether to grant access.

Return to MeowPod, start playback in a music player, then open **Music**. An active player takes priority over a paused one. Android supplies the metadata, so artwork, position or duration can be missing. MeowPod uses embedded bitmap art only. The app keeps the current media in memory. It does not save a listening history.

The system-bound listener receives changes in the background while Android allows the service to run. The app refreshes the visible UI on resume. Battery management, restricted profiles, force-stop or permission removal can interrupt updates. Revoke access in Android notification access settings to stop listening.

## Optional phone → laptop → Wokwi

This is a separate Android relay. It does not open the Windows/browser gateway to your network. Use only a trusted private Wi-Fi network. Stop all other serial clients, including the Windows gateway, before starting.

1. Start the color simulator on the laptop. Keep Wokwi visible. Run `ipconfig` to find the laptop's Wi-Fi IPv4 address.
2. In Windows Command Prompt at the matching repository root, replace the example IP with that address.

```bat
python -m pip install -r tools/requirements-v0.8.1-phone.txt
python tools/meowpod_phone.py --bind 192.168.1.23
```

3. A private QR window opens on the laptop. Keep TCP 8766 private. Close the window after pairing. Never post the code or put it in a recording.
4. Open **Music access & pairing → Scan QR code**. Check the laptop address, tap **Pair and share** and wait for **MeowLink verified**. Restarting the relay invalidates the previous code.
5. Check **Music** for artwork and device acknowledgements. On Home, switch between Cats and Music. With V0.8.2 state reporting, Home follows the device mode and selected cat, including button changes. Earlier firmware provides only mode acknowledgements. Use [Customize](#remote-cat-selection) to apply a cat.
6. Select **Disconnect laptop** to end sharing. Stop the relay with Ctrl+C. The previous track can remain visible on the simulator. Stop Wokwi as well to clear the display.

While paired, the app sends the current title, artist, player package, timeline, playback state and scaled cover to the specified laptop over TLS. The laptop converts the cover to MeowLink format and forwards it to Wokwi. If automatic reconnect is enabled, sharing can resume after a network interruption while the pairing remains in memory. The certificate lasts one day. Start a new relay session to pair again.

## Temporary photo

Use the V0.8.2 APK on Android 9 or later for photos. Use the matching relay and color firmware. Quit the serial tester before pairing.

1. Open **Customize → Custom image → Choose photo**. Select one still JPEG or PNG up to 24 MP and 32 MiB. Check portrait orientation and transparent edges. In the touch editor, pinch to zoom and drag to position. Tap **Use frame** to review the final pixels locally. Cancelling the picker keeps the earlier preview.
2. Tap **Upload to Pod**. Only the selected 120 × 140 RGB565 frame (33,600 bytes) goes to the laptop. Wait for **Photo displayed**. Wokwi may take tens of seconds. Album artwork and new playback changes can wait while the serial transfer runs.
3. Switch between Cats, Music and Image using Home and the simulator button. Home shows the last confirmed frame in Image mode. Customize labels it separately from new drafts. Check that accepting unchanged pixels leaves Already on Pod disabled. Change the crop to enable replacement.
4. Replace the photo, cancel midway and check the earlier image is still available. Cancellation after verification cannot undo a committed photo. Disconnect midway and reconnect. Confirm there is no automatic upload.
5. Replace successfully, clear the photo and confirm Show image disappears. Upload again and restart Wokwi. The Pod should start without a photo. Discard preview removes only the local selection.

The app keeps a confirmed thumbnail in memory for this connection. Clearing the photo or losing the connection forgets it. If the Pod already has an image from another session, Home reports Image on Pod without guessing the picture.

### Photo framing

Phase 6 lets you pinch to zoom in or out, then drag the image inside the fixed preview. Zoom in and drag a subject near the left edge into view. Reset restores the centered full image. Use **Adjust framing** to reopen the accepted crop. Cancel or Back leaves the previous preview intact. Only an explicit upload changes the Pod.

## Phase 7

Rebuild `color_sim` after updating to V0.8.2 to enable firmware version reporting. Older compatible builds can still pair.

### QR pairing

The relay displays a QR code locally via Tkinter. The Android Google Code Scanner uses Play services and may need an initial module download. MeowPod requests no camera permission. If the scanner or window is unavailable, restart the relay with `--manual` in an interactive terminal, paste the new private string and confirm the address. Both paths use the same pinned TLS connection. Never share pairing codes.

### Version details

Settings and Diagnostics read the installed Android version and build number. The relay reports its own version. MeowLink V1 queries firmware command 25 only when feature bit 512 is present. Missing values show **Not reported**. A closed connection clears the device version.

### Android update plan

On your trusted Windows laptop install Python 3.12 and the [GitHub CLI](https://cli.github.com/). Use a GitHub account with administrator access to this repository. Review the beta workflow before provisioning.

```bat
cd C:\MeowPod
git switch beta
git pull --ff-only origin beta
python -m pip install -r tools/requirements-v0.8.1-phone.txt
gh auth login
python tools/setup_signing.py --build
```

The script checks for an existing secret and refuses to replace it. On first setup enter a unique backup password of 16 or more characters at the hidden prompt. Back up `%USERPROFILE%\.meowpod\beta.p12` securely outside the repository and save the password separately. If you signed a previous permanent build, restore that exact backup first. Losing it can break future updates.

Compare the displayed certificate fingerprint with your records. After you type YES the script sends a separately encrypted copy with its own random password through GitHub CLI to the repository Actions secret `MEOWPOD_BETA_SIGNING`. Treat workflow write access as access to the signer. Keep the original password and keystore private. The script requests a beta build. If dispatch fails after setup, run MeowPod CI manually on beta without replacing the secret.

Each beta workflow builds the release unsigned, then signs and verifies it with Android build tools. The app ID stays `com.meowpod.companion`. The build number is 802000 + 100 × workflow run number + attempt. Always distribute a newer run. No secret means a compile-only push with no APK, and a manually requested signing run fails. No disposable key fallback.

For regression testing, install two consecutive signed builds on the same phone and verify that settings survive. Android references cover [app signing](https://developer.android.com/studio/publish/app-signing) and [versioning](https://developer.android.com/studio/publish/versioning).

## Remote cat selection

Use matching V0.8.2 versions of the relay and app with color firmware that supports cat selection. Restart the Python relay after pulling changes. Pair again with the fresh private code. The browser gateway also supports the same controls.

1. Open Customize and tap a cat. The preview changes locally. Save a favorite and reopen the app to check that the preference survives without sending a command.
2. While in Cats, apply a different selection. Check the Pod and the **Selected on Pod** indicator. The relay sends SET_CAT and reads GET_STATE before confirming.
3. While in Music, apply another cat. Music should stay visible until you tap **Show Cats**. Playback should continue.
4. Use the simulator's next button to check the selected indicator follows the Pod independently of your preview. Try disconnecting and reconnecting. Confirm no command is replayed.
5. With an older relay or unsupported firmware, preview and favorites remain local. Demo does not send commands.

## Real phone acceptance checklist

Use a fresh copy for each build. Record individual results separately.

- [ ] Record phone model, Android version, build run and player versions. Use synthetic track names or redact private data in reports.
- [ ] Verify cold start without Metro, demo, theme persistence, and denied-access behavior.
- [ ] Test Spotify, YouTube Music, Apple Music, Amazon Music and a local player where available. Check pause, resume, seeking, rapid skipping, switching players, missing covers and no session.
- [ ] Lock the phone and change tracks, then unlock and check the updated title and timeline. Switch apps and return. Revoke access and confirm media clears.
- [ ] Optionally pair with Wokwi. Observe a song change while locked, switch display modes, restart the simulator, disconnect Wi-Fi, reconnect and confirm recovery. Confirm manual disconnect stops sharing.
- [ ] Record artwork timings and any missed acknowledgements separately from phone UI updates. The relay defaults to two packets per window.

## Maintainer builds

In **Actions → MeowPod CI → Run workflow**, select **beta**. A push to beta whose last commit includes `[build-apk]` also requests a build. Ordinary pushes keep the APK job skipped. The job runs Expo prebuild in a fresh checkout, bundles JavaScript, assembles the ARM release variant, checks its signature and embedded bundle, then uploads the test artifact. Native directories are generated. Keep the module under `modules/meow-media`.

Run companion checks with `npm ci`, `npm run typecheck`, `npm run lint` and `npm test` in companion. Run `python -m unittest discover -s tools -p "test_*.py"` at the root after installing the phone requirements. These verify software behavior without granting access to personal media.
