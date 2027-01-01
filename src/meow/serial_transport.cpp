#include <Arduino.h>
#include "serial_transport.h"
#include "protocol_handler.h"
#ifdef MEOW_BLE
#include "ble_transport.h"
#endif

namespace meow {
namespace { MeowLink::Parser linkParser; uint32_t rxPeak=0; }
void beginLink(){
#ifdef MEOW_BLE
 ble::begin();
#endif
}
void linkPrint(const char* format,...){
 char line[288];
 va_list args;
 va_start(args,format);
 int n=vsnprintf(line,sizeof(line),format,args);
 va_end(args);
 if(n<=0||size_t(n)>=sizeof(line))return;
#ifdef MEOW_BLE
 ble::send(reinterpret_cast<const uint8_t*>(line),n);
#else
 Serial.write(reinterpret_cast<const uint8_t*>(line),n);
#endif
}
void sendAck(uint16_t seq,bool ok,const char* reason){
 linkPrint("MP ACK %u %s %s\r\n",unsigned(seq),ok?"OK":"ERR",reason);
}

void sendEvent(const char* name){linkPrint("MP EVENT %s\r\n",name);}
void formatLinkStats(char* out,size_t capacity,uint32_t rejected,uint32_t offsetErrors,uint32_t hostTimeouts){
 const auto& s=linkParser.stats;
 snprintf(out,capacity,"STATS rx=%lu valid=%lu header=%lu crc=%lu parser_timeout=%lu noise=%lu rx_peak=%lu rejected=%lu offset=%lu host_timeout=%lu",(unsigned long)s.bytes,(unsigned long)s.valid,(unsigned long)s.headerErrors,(unsigned long)s.crcErrors,(unsigned long)s.timeouts,(unsigned long)s.noise,(unsigned long)rxPeak,(unsigned long)rejected,(unsigned long)offsetErrors,(unsigned long)hostTimeouts);
}
void sendArtDisplayed(uint32_t artId,uint32_t trackId){linkPrint("MP EVENT ART_DISPLAYED %lu %lu\r\n",(unsigned long)artId,(unsigned long)trackId);}
void pollLink(){
#ifdef MEOW_BLE
 if(ble::ended()){linkParser.reset();releaseHost();ble::restart();}
 size_t waiting=ble::available();
#else
 int waiting=Serial.available();
#endif
 if(waiting>0&&uint32_t(waiting)>rxPeak)rxPeak=uint32_t(waiting);
 linkParser.tick(millis());
 auto feed=[](uint8_t b){
  linkParser.feed(b,millis(),handlePacket,[](uint16_t seq,const char* why){sendAck(seq,false,why);});
 };
#ifdef MEOW_BLE
 // Drain only the current backlog. Leave new writes for the next display tick.
 uint8_t chunk[64];
 while(waiting&&!ble::ended()){
  size_t count=ble::receive(chunk,waiting<sizeof(chunk)?waiting:sizeof(chunk));
  if(!count)break;
  for(size_t i=0;i<count&&!ble::ended();++i)feed(chunk[i]);
  waiting-=count;
 }
 // A silent but still connected central otherwise occupies the only slot.
 if(checkHostTimeout())ble::disconnectPeer();
#else
 for(unsigned i=0;i<1024&&Serial.available();i++){
  int b=Serial.read();if(b>=0)feed(uint8_t(b));
 }
 checkHostTimeout();
#endif
}

} // namespace meow
