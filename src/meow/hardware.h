#pragma once
#include <Arduino.h>
#include <SPI.h>
#ifndef MEOW_COLOR_SIM
#define MEOW_COLOR_SIM 0
#endif
#ifndef MEOW_SPI_HZ
#define MEOW_SPI_HZ 20000000
#endif
#ifndef MEOW_DEMO_ART
#define MEOW_DEMO_ART 1
#endif
#if MEOW_COLOR_SIM
#include <Adafruit_ILI9341.h>
#else
#include <Adafruit_ST7789.h>
#endif
namespace meow {
#if MEOW_COLOR_SIM
extern Adafruit_ILI9341 tft;
#else
extern Adafruit_ST7789 tft;
#endif
constexpr uint32_t SPI_HZ=MEOW_SPI_HZ;
struct ButtonPresses {bool next,play,mode;};
void beginDisplay();
void beginSerial();
ButtonPresses pollButtons(uint32_t now);
const char* helloCapability();
uint8_t maxArtworkWindow();
}
