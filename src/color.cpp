#include <Arduino.h>
#include "meow/state.h"
#include "meow/hardware.h"
#include "meow/display.h"
#include "meow/ui_music.h"
#include "meow/ui_idle.h"
#include "meow/serial_transport.h"
#include "meow/perf_stats.h"

namespace meow {
namespace {
void render(){
 if(app.mode==Boot){background(rgb(22,21,35));center(108,"MeowPod",WHITE,4);center(160,"Tiny cat energy",MUTED,1);}
 else if(app.mode==Idle)idle();else music();
 ui.full=false;ui.icon=false;ui.cover=false;
}
void demo(uint32_t now){
 if(!app.automatic)return;
 const uint32_t duration[]={1800,6500,6500,6500,10000,4000,10000,4000,10000,4000};
 if(now-app.entered<duration[app.step])return;
 app.step=app.step==9?1:app.step+1;
 if(app.step<=3){app.cat=app.step-1;change(Idle);}
 else{uint8_t nextService=(app.step-4)/2;if(nextService!=app.service||app.step%2==0){app.service=nextService;app.pos=84000;ui.full=true;}change(app.step%2==0?Playing:Paused);}
}
void handleButtons(uint32_t now){
 const auto buttons=pollButtons(now);
 bool n=buttons.next,p=buttons.play,m=buttons.mode;
 if(n||p||m){app.automatic=false;
 if(host.active){
  if(n){if(isMusic(app.mode))sendEvent("NEXT");else{app.cat=(app.cat+1)%3;change(Idle);}}
  else if(p&&host.hasTrack)sendEvent("TOGGLE");
  else if(m&&host.hasTrack)change(app.mode==Idle?(host.playing?Playing:Paused):Idle);
 }else{
  if(n){if(isMusic(app.mode)){app.service=(app.service+1)%3;app.pos=0;ui.full=true;}else{app.cat=(app.cat+1)%3;change(Idle);}}
  else if(p)change(app.mode==Playing?Paused:Playing);
  else change(app.mode==Idle?Playing:Idle);
 }
 }
}

}
}
using namespace meow;

void setup(){
 beginSerial();
 beginDisplay();
 cancelArt(); // Restore original CRC seed without embedding the 50 KiB cache in flash.
 if(!musicBuffersReady())Serial.println("WARN: rendering buffer allocation failed");
 app.entered=app.lastClock=millis();render();
 Serial.printf("MeowPod V0.6 | SPI=%u MHz | free heap=%u bytes\r\n",(unsigned)(SPI_HZ/1000000),(unsigned)ESP.getFreeHeap());
 perf.lastStats=app.lastClock=millis();
}
void loop(){
 uint32_t now=millis(),elapsed=now-app.lastClock;app.lastClock=now;
 if(app.mode==Idle){perf.idleMs+=elapsed;perf.cats[app.cat].ms+=elapsed;}
 advancePlayback(app,host,elapsed);
 pollLink();now=millis();
 handleButtons(now);
 demo(now);
 if(ui.full){render();app.lastDraw=now;}
 else if(isMusic(app.mode))tickMusic(now);
 else if(app.mode==Idle)spriteTick(millis());
 printPerf(millis());
 delay(2);
}
