# V0.2.1 simulator controls
Build esp32c3 and open diagram.json, then press Play. No serial input needed.
Automatic sequence: boot 1.8s, Dance 10s, Sleep 10s, Curious 10s, Now Playing 15s, Paused 5s, repeat from Dance.
Click NEXT CAT (GPIO6), PLAY/PAUSE (GPIO7), or MODE (GPIO10). Buttons use active-low internal pullups and 30ms debounce. Any button stops the automatic demo. Restart the simulation to restore it, or send d via serial if available. Music is mock data.
MEOW_SIM_CONTROLS=1 is for simulation only; remove the flag or set it to 0 before physical hardware testing without buttons. The final hardware does not require these buttons.
Build and Wokwi execution remain to be verified locally.
