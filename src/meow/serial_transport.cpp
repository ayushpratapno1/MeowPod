#include <Arduino.h>
#include "serial_transport.h"
#include "protocol_handler.h"

namespace meow {
namespace { MeowLink::Parser linkParser; }
void sendAck(uint16_t seq,bool ok,const char* reason){
 Serial.printf("MP ACK %u %s %s\r\n",unsigned(seq),ok?"OK":"ERR",reason);
}

void sendEvent(const char* name){Serial.printf("MP EVENT %s\r\n",name);}
void pollLink(){
 uint32_t now=millis();linkParser.tick(now);
 for(unsigned i=0;i<1024&&Serial.available();i++){
  int b=Serial.read();if(b>=0)linkParser.feed(uint8_t(b),millis(),handlePacket,[](uint16_t seq,const char* why){sendAck(seq,false,why);});
 }
 checkHostTimeout();
}

} // namespace meow
