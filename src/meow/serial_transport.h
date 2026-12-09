#pragma once
#include <stdint.h>
namespace meow {
void sendAck(uint16_t seq,bool ok,const char* reason);
void sendEvent(const char* name);
void pollLink();
}
