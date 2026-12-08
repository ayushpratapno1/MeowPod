#pragma once

#include <Arduino.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// These are original, procedural placeholder cats optimized for the 128x64 OLED.
// The recognizable Scuba Cat meme animation requires separately prepared sprites.
namespace MeowAnimations {

enum class Cat : uint8_t { Dance = 0, Sleep = 1, Curious = 2 };
constexpr uint8_t COUNT = 3;
constexpr uint32_t FRAME_INTERVAL_MS = 100;
constexpr uint32_t AUTO_SWITCH_MS = 15000;

inline const char* name(Cat cat) {
  switch (cat) {
    case Cat::Dance: return "DANCE";
    case Cat::Sleep: return "SLEEP";
    case Cat::Curious: return "CURIOUS";
  }
  return "CAT";
}

inline Cat next(Cat cat) {
  return static_cast<Cat>((static_cast<uint8_t>(cat) + 1) % COUNT);
}

inline void face(Adafruit_GFX &g, int x, int y, bool blink = false) {
  g.fillTriangle(x, y + 10, x + 6, y, x + 15, y + 12, SSD1306_WHITE);
  g.fillTriangle(x + 25, y + 12, x + 34, y, x + 40, y + 10, SSD1306_WHITE);
  g.fillRoundRect(x, y + 7, 41, 29, 8, SSD1306_WHITE);
  if (blink) {
    g.drawFastHLine(x + 10, y + 23, 6, SSD1306_BLACK);
    g.drawFastHLine(x + 27, y + 23, 6, SSD1306_BLACK);
  } else {
    g.fillCircle(x + 13, y + 22, 2, SSD1306_BLACK);
    g.fillCircle(x + 29, y + 22, 2, SSD1306_BLACK);
  }
  g.drawPixel(x + 21, y + 27, SSD1306_BLACK);
  g.drawLine(x + 17, y + 30, x + 21, y + 32, SSD1306_BLACK);
  g.drawLine(x + 21, y + 32, x + 25, y + 30, SSD1306_BLACK);
}

inline void dance(Adafruit_GFX &g, uint32_t frame) {
  const int swing = ((frame / 3) % 2) ? 2 : -2;
  const int bob = ((frame / 2) % 2) ? 1 : 0;
  const int x = 44 + swing, y = 10 + bob;
  face(g, x, y, frame % 37 == 0);
  const bool leftUp = (frame / 3) % 2 == 0;
  g.drawLine(x + 4, y + 29, x - 9, y + (leftUp ? 16 : 42), SSD1306_WHITE);
  g.drawLine(x + 37, y + 29, x + 50, y + (leftUp ? 42 : 16), SSD1306_WHITE);
  g.drawLine(x + 13, y + 36, x + (leftUp ? 8 : 18), y + 45, SSD1306_WHITE);
  g.drawLine(x + 29, y + 36, x + (leftUp ? 34 : 24), y + 45, SSD1306_WHITE);
  g.drawPixel(18 + frame % 8, 25, SSD1306_WHITE);
  g.drawPixel(108 - frame % 8, 26, SSD1306_WHITE);
}

inline void sleep(Adafruit_GFX &g, uint32_t frame) {
  const int breathe = ((frame / 9) % 2);
  const int x = 42, y = 23 + breathe;
  face(g, x, y, true);
  g.drawRoundRect(x - 3, y + 32, 48, 9, 4, SSD1306_WHITE);
  g.drawLine(x + 40, y + 37, x + 52, y + 31, SSD1306_WHITE);
  g.setTextSize(1);
  g.setCursor(89, 25 - (frame / 5) % 5);
  g.print("z");
  g.setCursor(100, 16 - (frame / 7) % 4);
  g.print("Z");
}

inline void curious(Adafruit_GFX &g, uint32_t frame) {
  const int rise = (frame / 6) % 4;
  const int y = 31 - rise;
  face(g, 43, y, frame % 29 == 0);
  g.fillRect(0, 57, 128, 7, SSD1306_WHITE); // Peeking above the bottom ledge
  g.drawCircle(107, 29, 2 + (frame / 6) % 3, SSD1306_WHITE);
}

inline void draw(Adafruit_GFX &g, Cat cat, uint32_t frame) {
  switch (cat) {
    case Cat::Dance: dance(g, frame); break;
    case Cat::Sleep: sleep(g, frame); break;
    case Cat::Curious: curious(g, frame); break;
  }
}

} // namespace MeowAnimations
