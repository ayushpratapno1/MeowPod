#pragma once
#include <stdint.h>
#include <stddef.h>
namespace meow {
void sendAck(uint16_t seq,bool ok,const char* reason);
void sendEvent(const char* name);
void beginLink();
void linkPrint(const char* format, ...);
void pollLink();
void formatLinkStats(char* out,size_t capacity,uint32_t rejected,uint32_t offsetErrors,uint32_t hostTimeouts);
void sendArtDisplayed(uint32_t artId,uint32_t trackId);
}
