#include <Arduino.h>
#include "serial_transport.h"
#include "protocol_handler.h"

namespace meow {
namespace { MeowLink::Parser linkParser; uint32_t rxPeak=0; }
void sendAck(uint16_t seq,bool ok,const char* reason){
 Serial.printf("MP ACK %u %s %s\r\n",unsigned(seq),ok?"OK":"ERR",reason);
}

void sendEvent(const char* name){Serial.printf("MP EVENT %s\r\n",name);}
void formatLinkStats(char* out,size_t capacity,uint32_t rejected,uint32_t offsetErrors,uint32_t hostTimeouts){
 const auto& s=linkParser.stats;
 snprintf(out,capacity,"STATS rx=%lu valid=%lu header=%lu crc=%lu parser_timeout=%lu noise=%lu rx_peak=%lu rejected=%lu offset=%lu host_timeout=%lu",(unsigned long)s.bytes,(unsigned long)s.valid,(unsigned long)s.headerErrors,(unsigned long)s.crcErrors,(unsigned long)s.timeouts,(unsigned long)s.noise,(unsigned long)rxPeak,(unsigned long)rejected,(unsigned long)offsetErrors,(unsigned long)hostTimeouts);
}
void sendArtDisplayed(uint32_t artId,uint32_t trackId){Serial.printf("MP EVENT ART_DISPLAYED %lu %lu\r\n",(unsigned long)artId,(unsigned long)trackId);}
void pollLink(){
 int waiting=Serial.available();if(waiting>0&&uint32_t(waiting)>rxPeak)rxPeak=uint32_t(waiting);
 uint32_t now=millis();linkParser.tick(now);
 for(unsigned i=0;i<1024&&Serial.available();i++){
  int b=Serial.read();if(b>=0)linkParser.feed(uint8_t(b),millis(),handlePacket,[](uint16_t seq,const char* why){sendAck(seq,false,why);});
 }
 checkHostTimeout();
}

} // namespace meow
