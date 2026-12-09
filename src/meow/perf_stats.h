#pragma once
#include <stdint.h>
namespace meow {
struct CatStats {uint32_t ms=0,frames=0,skips=0,wire=0,draw=0,spi=0,maxUs=0,bytes=0;};
struct PerfStats {
 uint32_t lastStats=0,frames=0,maxCatUs=0;
 uint32_t idleMs=0,catDrawUs=0,catTransferUs=0,catBytes=0;
 CatStats cats[3];
};
extern PerfStats perf;
void printPerf(uint32_t now);
}
