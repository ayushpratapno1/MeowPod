# V0.3 color migration

> Historical record. For current instructions see [V0.7 commands](../README.md) and [current controls](simulator-controls.md).

Target: ESP32-C3 SuperMini + 1.69-inch ST7789 240x280 SPI RGB565; no lyrics, no touch, USB first.
Default build color_sim uses Wokwi ILI9341 240x320 as proxy; bottom 40 rows black. color_hw uses actual ST7789, no simulated buttons. Both share src/color.cpp. Existing esp32c3 monochrome firmware unchanged; archived diagram and wokwi config under legacy/ (copy them to root to run the old simulator, then restore root files).
Build: pio run -e color_sim, open root diagram.json and Play. Buttons: next cycles cats when idle or music app themes while playing/paused; play toggles; mode toggles idle/music. Any button stops auto demo. Restart to resume. Original geometric artwork and cats are mock assets; no BLE or real artwork yet. Progress updates only its region; cats redraw only animation region. No full frame buffer. Serial reports free heap before BLE.
Physical wiring proposal: SCK GPIO4, MOSI GPIO5, DC GPIO3, CS GPIO1, RST GPIO0, GND, 3.3V (verify module voltage/backlight and pin labels before wiring). No MISO. If module lacks CS or has different offsets, adapt driver. GPIO6/7/10 simulator buttons only.
Build and simulator validation pending. Physical color, offsets, power, heap and BLE performance not verified.
