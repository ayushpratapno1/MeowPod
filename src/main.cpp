#include <Arduino.h>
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
  Serial.println("1=dance 2=sleep 3=curious n=next a=toggle auto-rotate");
}

void selectCat(MeowAnimations::Cat cat) {
  animations.choose(cat, millis());
  animations.setAutoRotate(false, millis());
  changeMode(ScreenMode::IdleCat);
  Serial.print("CAT: ");
  Serial.println(MeowAnimations::name(cat));
}

// Serial demo commands only; Wokwi serial input support depends on environment.
void handleSerial() {
  while (Serial.available() > 0) {
    const char command = static_cast<char>(Serial.read());
    switch (command) {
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
  Serial.println("MeowPod V0.2 | h=help");
  renderFrame();
}

void loop() {
  handleSerial();
  const uint32_t now = millis();
  if (mode == ScreenMode::Boot && now - modeStartedAt >= 1800) {
    changeMode(ScreenMode::IdleCat);
  }
  if (now - lastFrameAt >= FRAME_INTERVAL_MS) {
    lastFrameAt = now;
    if (mode == ScreenMode::IdleCat) animations.tick(now);
    renderFrame();
  }
}
