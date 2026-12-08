#include <Arduino.h>
#include <cstring>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include "animations/AnimationManager.h"

constexpr int OLED_SDA = 4;
constexpr int OLED_SCL = 5;
constexpr int SCREEN_WIDTH = 128;
constexpr int SCREEN_HEIGHT = 64;
constexpr int FOOTER_Y = SCREEN_HEIGHT - 8;
constexpr int OLED_RESET = -1;
constexpr uint8_t OLED_ADDRESS = 0x3C;
constexpr uint32_t FRAME_INTERVAL_MS = MeowAnimations::FRAME_INTERVAL_MS;

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);
AnimationManager animations;
#ifndef MEOW_SIM_CONTROLS
#define MEOW_SIM_CONTROLS 0
#endif
bool demoEnabled = MEOW_SIM_CONTROLS;
uint8_t demoStep = 0;
struct Button {
  uint8_t pin; bool raw = HIGH; bool stable = HIGH; uint32_t changed = 0;
  explicit Button(uint8_t p): pin(p) {}
  void begin() { pinMode(pin, INPUT_PULLUP); }
  bool pressed(uint32_t now) {
    bool value = digitalRead(pin);
    if (value != raw) { raw = value; changed = now; }
    if (raw != stable && now - changed >= 30) { stable = raw; return stable == LOW; }
    return false;
  }
};
Button nextButton(6), playButton(7), modeButton(10);

enum class ScreenMode { Boot, IdleCat, NowPlaying, Paused };
ScreenMode mode = ScreenMode::Boot;
uint32_t modeStartedAt = 0;
uint32_t lastFrameAt = 0;

// Mock data only; a real BLE companion will supply this later.
struct Track {
  const char *title;
  const char *artist;
  uint32_t durationMs;
  uint32_t positionMs;
};
Track demoTrack = {"Iraaday", "Abdul Hannan", 200000, 84000};

void changeMode(ScreenMode next) {
  mode = next;
  modeStartedAt = millis();
  if (mode == ScreenMode::IdleCat) animations.reset(modeStartedAt);
}

void drawHeader(const char *label) {
  display.setTextSize(1);
  display.setCursor(0, 0);
  display.print(label);
  display.drawLine(0, 11, 127, 11, SSD1306_WHITE);
}

void drawBoot() {
  display.setTextSize(2);
  display.setCursor(15, 16);
  display.print("MeowPod");
  display.setTextSize(1);
  display.setCursor(19, 45);
  display.print("Tiny cat energy");
}

void drawIdle() {
  drawHeader("MEOWPOD  /  IDLE");
  animations.draw(display);
  display.setCursor(0, FOOTER_Y);
  display.print(animations.selected() == MeowAnimations::Cat::Curious ? "   PEEK-A-BOO!" :
                animations.selected() == MeowAnimations::Cat::Sleep ? "   SLEEP MODE" : "   DANCE MODE");
}

void drawTrack(bool paused) {
  drawHeader(paused ? "II PAUSED" : "> NOW PLAYING");
  display.setTextSize(2);
  display.setCursor(0, 16);
  display.print(demoTrack.title);
  display.setTextSize(1);
  display.setCursor(0, 38);
  display.print(demoTrack.artist);
  display.drawRect(0, 50, 128, 5, SSD1306_WHITE);
  const int fillWidth = demoTrack.durationMs == 0 ? 0 :
      (int)((uint64_t)124 * demoTrack.positionMs / demoTrack.durationMs);
  display.fillRect(2, 52, fillWidth, 1, SSD1306_WHITE);
  display.setCursor(0, FOOTER_Y);
  display.print("DEMO");
}

void renderFrame() {
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
  switch (mode) {
    case ScreenMode::Boot: drawBoot(); break;
    case ScreenMode::IdleCat: drawIdle(); break;
    case ScreenMode::NowPlaying: drawTrack(false); break;
    case ScreenMode::Paused: drawTrack(true); break;
  }
  display.display();
}

void printHelp() {
  Serial.println("b=boot i=idle p=playing s=paused");
  Serial.println("1=dance 2=sleep 3=curious n=next a=toggle auto-rotate d=demo");
}

void selectCat(MeowAnimations::Cat cat) {
  animations.choose(cat, millis());
  animations.setAutoRotate(false, millis());
  changeMode(ScreenMode::IdleCat);
  Serial.print("CAT: ");
  Serial.println(MeowAnimations::name(cat));
}

void startDemo() {
  demoEnabled = true;
  demoStep = 0;
  animations.setAutoRotate(false, millis());
  changeMode(ScreenMode::Boot);
}
void updateDemo(uint32_t now) {
  const uint32_t durations[] = {1800, 10000, 10000, 10000, 15000, 5000};
  if (now - modeStartedAt < durations[demoStep]) return;
  demoStep = demoStep == 5 ? 1 : demoStep + 1;
  if (demoStep <= 3) {
    animations.choose(static_cast<MeowAnimations::Cat>(demoStep - 1), now);
    changeMode(ScreenMode::IdleCat);
  } else {
    changeMode(demoStep == 4 ? ScreenMode::NowPlaying : ScreenMode::Paused);
  }
}
void handleButtons(uint32_t now) {
  if (!MEOW_SIM_CONTROLS) return;
  bool next = nextButton.pressed(now), play = playButton.pressed(now), toggle = modeButton.pressed(now);
  if (!next && !play && !toggle) return;
  demoEnabled = false;
  if (next) selectCat(MeowAnimations::next(animations.selected()));
  else if (play) changeMode(mode == ScreenMode::NowPlaying ? ScreenMode::Paused : ScreenMode::NowPlaying);
  else changeMode(mode == ScreenMode::IdleCat ? ScreenMode::NowPlaying : ScreenMode::IdleCat);
}

// Serial demo commands only; Wokwi serial input support depends on environment.
void handleSerial() {
  while (Serial.available() > 0) {
    const char command = static_cast<char>(Serial.read());
    if (command && std::strchr("bips123na", command)) demoEnabled = false;
    switch (command) {
      case 'd': startDemo(); break;
      case 'b': changeMode(ScreenMode::Boot); Serial.println("BOOT"); break;
      case 'i': changeMode(ScreenMode::IdleCat); Serial.println("IDLE"); break;
      case 'p': changeMode(ScreenMode::NowPlaying); Serial.println("PLAYING (mock)"); break;
      case 's': changeMode(ScreenMode::Paused); Serial.println("PAUSED (mock)"); break;
      case '1': selectCat(MeowAnimations::Cat::Dance); break;
      case '2': selectCat(MeowAnimations::Cat::Sleep); break;
      case '3': selectCat(MeowAnimations::Cat::Curious); break;
      case 'n': selectCat(MeowAnimations::next(animations.selected())); break;
      case 'a':
        animations.setAutoRotate(!animations.autoRotate(), millis());
        changeMode(ScreenMode::IdleCat);
        Serial.println(animations.autoRotate() ? "AUTO ROTATE ON" : "AUTO ROTATE OFF");
        break;
      case 'h': printHelp(); break;
      default: break;
    }
  }
}

void setup() {
  Serial.begin(115200);
  if (MEOW_SIM_CONTROLS) { nextButton.begin(); playButton.begin(); modeButton.begin(); }
  if (!Wire.begin(OLED_SDA, OLED_SCL)) {
    Serial.println("ERROR: I2C initialization failed");
    while (true) delay(1000);
  }
  Wire.beginTransmission(OLED_ADDRESS);
  if (Wire.endTransmission() != 0) {
    Serial.println("ERROR: SSD1306 not found (check I2C address and wiring)");
    while (true) delay(1000);
  }
  if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS, true, false)) {
    Serial.println("ERROR: SSD1306 initialization failed");
    while (true) delay(1000);
  }
  display.setTextWrap(false);
  modeStartedAt = millis();
  animations.reset(modeStartedAt);
  if (demoEnabled) startDemo();
  Serial.println("MeowPod V0.2.1 | h=help, d=demo");
  renderFrame();
}

void loop() {
  handleSerial();
  const uint32_t now = millis();
  handleButtons(now);
  if (demoEnabled) updateDemo(now);
  else if (mode == ScreenMode::Boot && now - modeStartedAt >= 1800) {
    changeMode(ScreenMode::IdleCat);
  }
  if (now - lastFrameAt >= FRAME_INTERVAL_MS) {
    lastFrameAt = now;
    if (mode == ScreenMode::IdleCat) animations.tick(now);
    renderFrame();
  }
}
