#pragma once
#include <stdint.h>
namespace meow {
bool musicBuffersReady();
void music();
void tickMusic(uint32_t now);
}
