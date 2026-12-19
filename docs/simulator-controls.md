# Simulator controls in V0.7

Start [the color simulator](../README.md#everyday-start) from the project root. The two active-low inputs use internal pull-ups and 30 ms debounce.

| Button | Pin | Action |
| --- | --- | --- |
| NEXT CAT | GPIO6 | Cycle Scuba, Banana and Happy Dance while in Cat mode |
| MODE | GPIO10 | Switch Cat and Music views without changing playback |

Either button ends the automatic demo. Boot starts with cats. The first playing track after the first serial handshake may select Music once. Reconnects and subsequent tracks preserve the selected view.

Use your music app for playback or [the manual tester](../README.md#serial-tester) to simulate `play`, `pause` and `seek`. At the `meowpod>` prompt, `demo` starts the showcase and `hello` reclaims the session.

## Archived OLED controls

The [legacy OLED setup](../legacy/README.md) uses three buttons including PLAY/PAUSE on GPIO7. Its mock playback and single-character serial commands belong only to the `esp32c3` target. The OLED demo cycles through boot, Dance, Sleep, Curious, Now Playing and Paused. Press a button to leave the demo or send `d` to restart it where serial input is supported.
