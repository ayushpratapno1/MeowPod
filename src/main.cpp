#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

constexpr int OLED_SDA = 4;
constexpr int OLED_SCL = 5;
constexpr int SCREEN_WIDTH = 128;
constexpr int SCREEN_HEIGHT = 64;
constexpr int FOOTER_Y = SCREEN_HEIGHT - 8;
constexpr int OLED_RESET = -1;
constexpr uint8_t OLED_ADDRESS = 0x3C;
constexpr uint32_t FRAME_INTERVAL_MS = 80; // ~12.5 FPS

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);

enum class ScreenMode { Boot, IdleCat, NowPlaying, Paused };
ScreenMode mode = ScreenMode::Boot;
uint32_t modeStartedAt = 0;
uint32_t lastFrameAt = 0;
uint32_t animationFrame = 0;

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
  animationFrame = 0;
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

void drawCat(int8_t bob, bool pawUp) {
  // Original, simple dancing-cat placeholder sprite. Not the Scuba Cat meme frames.
  int x = 44 + ((animationFrame / 5) % 3 == 0 ? -2 : 0);
  int y = 13 + bob;
  display.fillTriangle(x, y + 10, x + 5, y, x + 13, y + 10, SSD1306_WHITE);
  display.fillTriangle(x + 25, y + 10, x + 33, y, x + 38, y + 10, SSD1306_WHITE);
  display.fillRoundRect(x, y + 7, 39, 27, 8, SSD1306_WHITE);
  display.fillCircle(x + 12, y + 20, 2, SSD1306_BLACK);
  display.fillCircle(x + 28, y + 20, 2, SSD1306_BLACK);
  display.drawPixel(x + 20, y + 25, SSD1306_BLACK);
  display.drawLine(x + 18, y + 27, x + 20, y + 29, SSD1306_BLACK);
  display.drawLine(x + 20, y + 29, x + 22, y + 27, SSD1306_BLACK);
  display.drawLine(x + 7, y + 26, x - 4, y + (pawUp ? 13 : 34), SSD1306_WHITE);
  display.drawLine(x + 32, y + 26, x + 45, y + (pawUp ? 34 : 13), SSD1306_WHITE);
  display.drawLine(x + 14, y + 34, x + (pawUp ? 11 : 17), y + 40, SSD1306_WHITE);
  display.drawLine(x + 27, y + 34, x + (pawUp ? 30 : 24), y + 40, SSD1306_WHITE);
}

void drawIdle() {
  drawHeader("MEOWPOD  /  IDLE");
  int8_t bob = ((animationFrame / 4) % 2 == 0) ? 0 : 2;
  drawCat(bob, (animationFrame / 6) % 2 == 0);
  display.setCursor(30, FOOTER_Y);
  display.print("Dance Mode");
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
  const int fillWidth = (int)((uint64_t)124 * demoTrack.positionMs / demoTrack.durationMs);
  display.fillRect(2, 52, fillWidth, 1, SSD1306_WHITE);
  display.setCursor(0, FOOTER_Y);
  display.print("DEMO");
}

void renderFrame() {
  display.clearDisplay();
  switch (mode) {
    case ScreenMode::Boot: drawBoot(); break;
    case ScreenMode::IdleCat: drawIdle(); break;
    case ScreenMode::NowPlaying: drawTrack(false); break;
    case ScreenMode::Paused: drawTrack(true); break;
  }
  display.display();
}

// Serial commands let us test UI transitions before BLE is available.
// Type: b (boot), i (idle), p (playing), s (paused), h (help).
void handleSerial() {
  while (Serial.available() > 0) {
    char command = static_cast<char>(Serial.read());
    switch (command) {
      case 'b': changeMode(ScreenMode::Boot); Serial.println("BOOT"); break;
      case 'i': changeMode(ScreenMode::IdleCat); Serial.println("IDLE"); break;
      case 'p': changeMode(ScreenMode::NowPlaying); Serial.println("PLAYING (mock)"); break;
      case 's': changeMode(ScreenMode::Paused); Serial.println("PAUSED (mock)"); break;
      case 'h': Serial.println("b=boot i=idle p=playing s=paused"); break;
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
  display.setTextColor(SSD1306_WHITE);
  display.setTextWrap(false);
  modeStartedAt = millis();
  Serial.println("MeowPod V0.1 | h=help");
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
    ++animationFrame;
    renderFrame();
  }
}
