#pragma once
#include <Arduino.h>
namespace MeowSprites {
constexpr int BLOCK_ROWS=32;
struct Sprite {uint16_t w,h,count;uint8_t bits;const uint16_t* palette;const uint16_t* ms;const uint32_t* offsets;const uint8_t* bounds;const uint8_t* data;};
}
#include "Scuba.h"
#include "Banana.h"
#include "Happy.h"
namespace MeowSprites {
inline const Sprite& get(uint8_t i){return i==0?Scuba:i==1?Banana:Happy;}
}
