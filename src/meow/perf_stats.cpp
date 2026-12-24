#include <Arduino.h>
#include <esp_heap_caps.h>
#include "state.h"
#include "perf_stats.h"

namespace meow {
PerfStats perf;
void printPerf(uint32_t now){
 if(now-perf.lastStats>=5000){
  const char* label=app.mode==Photo?"image":app.mode==Idle?"idle":app.mode==Music?(playbackRunning(app,host)?"playing":"paused"):"boot";
  Serial.printf("[perf] mode=%s heap=%u min=%u largest=%u idle_ms=%u cat_frames=%u idle_fps_x10=%u max_cat_us=%u avg_draw_us=%u avg_spi_us=%u avg_cat_bytes=%u\r\n",
   label,(unsigned)ESP.getFreeHeap(),(unsigned)ESP.getMinFreeHeap(),
   (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_8BIT),
   (unsigned)perf.idleMs,(unsigned)perf.frames,(unsigned)(perf.idleMs?perf.frames*10000ULL/perf.idleMs:0),
   (unsigned)perf.maxCatUs,(unsigned)(perf.frames?perf.catDrawUs/perf.frames:0),
   (unsigned)(perf.frames?perf.catTransferUs/perf.frames:0),(unsigned)(perf.frames?perf.catBytes/perf.frames:0));
  for(uint8_t i=0;i<3;i++){
   const auto& st=perf.cats[i];if(!st.ms&&!st.frames)continue;
   Serial.printf("[cat] name=%s ms=%u presented=%u skipped=%u wire=%u fps_x10=%u avg_decode_us=%u avg_spi_us=%u max_us=%u avg_bytes=%u\r\n",i==0?"scuba":i==1?"banana":"happy",(unsigned)st.ms,(unsigned)st.frames,(unsigned)st.skips,(unsigned)st.wire,(unsigned)(st.ms?st.frames*10000ULL/st.ms:0),(unsigned)(st.wire?st.draw/st.wire:0),(unsigned)(st.wire?st.spi/st.wire:0),(unsigned)st.maxUs,(unsigned)(st.wire?st.bytes/st.wire:0));
   perf.cats[i]=CatStats{};
  }
  perf.lastStats=now;perf.frames=0;perf.idleMs=0;perf.maxCatUs=0;perf.catDrawUs=0;perf.catTransferUs=0;perf.catBytes=0;
 }
}

} // namespace meow
