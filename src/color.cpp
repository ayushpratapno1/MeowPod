#include <Arduino.h>
#include "meow/state.h"
#include "meow/photo_store.h"
#include "meow/protocol_handler.h"
#include "meow/hardware.h"
#include "meow/display.h"
#include "meow/ui_music.h"
#include "meow/ui_idle.h"
#include "meow/serial_transport.h"
#include "meow/perf_stats.h"

namespace meow {
namespace {
size_t photoRow=0;
void drawPhotoStripe(){
 using namespace photo_probe;
 static_assert(W==RowPixels && H==RowCount && H%StripeRows==0,"Photo stripe geometry");
 if(photo.drawn||!photo.active)return;
 expand(photo.front(),photoRow,stripe);
 tft.startWrite();
 tft.setAddrWindow(0,photoRow,W,StripeRows);
 tft.writePixels(stripe,W*StripeRows,true,false);
 tft.endWrite();
 photoRow+=StripeRows;
 if(photoRow==H){
  photo.drawn=true;
  linkPrint("MP EVENT IMAGE_DISPLAYED %lu\r\n",(unsigned long)photo.active);
 }
}
void render(){
 if(app.mode==Boot){background(rgb(22,21,35));center(108,"MeowPod",WHITE,4);center(160,"Tiny cat energy",MUTED,1);}
 else if(app.mode==Photo){photoRow=0;photo.drawn=false;}
 else if(app.mode==Idle)idle();else music();
 ui.full=false;ui.cover=false;
}
void demo(uint32_t now){
 if(!app.automatic){
  if(app.mode==Boot&&now-app.entered>=1800)change(Idle);
  return;
 }
 const uint32_t duration[]={1800,6500,6500,6500,10000,4000,10000,4000,10000,4000};
 if(now-app.entered<duration[app.step])return;
 app.step=app.step==9?1:app.step+1;
 app.entered=now;
 if(app.step<=3){app.cat=app.step-1;change(Idle);ui.full=true;}
 else{
  uint8_t nextService=(app.step-4)/2;
  if(nextService!=app.service||app.step%2==0){app.service=nextService;app.pos=84000;ui.full=true;}
  app.demoPlaying=app.step%2==0;change(Music);ui.progress=true;
 }
}
void handleButtons(uint32_t now){
 const auto buttons=pollButtons(now);
 if(buttons.next||buttons.mode){
  app.automatic=false;
  if(buttons.mode){
   photo.abort();
   change(app.mode==Photo?Idle:(isMusic(app.mode)?(photo.active?Photo:Idle):Music));
  }
  else if(app.mode==Idle){selectCat(app,ui,(app.cat+1)%3);}
 }
}

}
}
using namespace meow;

#ifdef MEOW_PHOTO_PROBE
namespace meow { void printPhotoProbe(); }
#endif

void setup(){
 beginSerial();
 beginLink();
 beginDisplay();
#ifdef MEOW_PHOTO_PROBE
 printPhotoProbe();
#endif
 cancelArt(); // Restore original CRC seed without embedding the 50 KiB cache in flash.
 if(!musicBuffersReady())Serial.println("WARN: rendering buffer allocation failed");
 app.entered=app.lastClock=millis();render();
 Serial.printf("MeowPod V0.7 | SPI=%u MHz | free heap=%u bytes\r\n",(unsigned)(SPI_HZ/1000000),(unsigned)ESP.getFreeHeap());
 perf.lastStats=app.lastClock=millis();
}
void loop(){
 uint32_t now=millis(),elapsed=now-app.lastClock;app.lastClock=now;
 if(app.mode==Idle){perf.idleMs+=elapsed;perf.cats[app.cat].ms+=elapsed;}
 advancePlayback(app,host,elapsed);
 pollLink();now=millis();
 handleButtons(now);
 notifyDisplayChange();
 demo(now);
 if(ui.full){render();app.lastDraw=now;}
 else if(isMusic(app.mode))tickMusic(now);
 else if(app.mode==Idle)spriteTick(millis());
 if(app.mode==Photo)drawPhotoStripe();
 printPerf(millis());
 delay(2);
}
