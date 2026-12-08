#pragma once
#include <Arduino.h>
namespace MeowSprites {
struct Sprite {
 uint16_t w,h,count;
 uint8_t bits;
 const uint16_t* palette;
 const uint16_t* ms;
 const uint32_t* offsets;
 const uint8_t* data;
};
}
#if __has_include("Scuba.h") && __has_include("Banana.h") && __has_include("Happy.h")
#include "Scuba.h"
#include "Banana.h"
#include "Happy.h"
#define MEOW_SPRITES_READY 1
namespace MeowSprites {
inline const Sprite& get(uint8_t i){return i==0?Scuba:i==1?Banana:Happy;}
}
#else
#define MEOW_SPRITES_READY 0
#endif
