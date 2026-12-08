#pragma once
#include "Sunset.h"
#include "Rose.h"
#include "Midnight.h"
namespace MeowArtwork {
inline const uint16_t* get(uint8_t service){switch(service){case 1:return Rose;case 2:return Midnight;default:return Sunset;}}
}
