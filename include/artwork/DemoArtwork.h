#pragma once
#include <Arduino.h>
namespace MeowArtwork {struct Art {const uint32_t* offsets;const uint8_t* data;};}
#include "Sunset.h"
#include "Rose.h"
#include "Midnight.h"
namespace MeowArtwork {inline const Art& get(uint8_t s){return s==0?Sunset:s==1?Rose:Midnight;}}
