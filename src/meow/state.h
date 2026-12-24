#pragma once
#include <stdint.h>
#include <stddef.h>

namespace meow {
constexpr int W=240,H=280;
constexpr uint16_t rgb(uint8_t r,uint8_t g,uint8_t b){return ((r&248)<<8)|((g&252)<<3)|(b>>3);}
constexpr uint16_t WHITE=0xffff,BLACK=0,MUTED=rgb(170,180,190);
constexpr uint32_t DEMO_DURATION=200000,MAX_DURATION=24u*60*60*1000,HOST_TIMEOUT=15000;
constexpr size_t ART_SIZE=160*160*2;
enum Mode {Boot,Idle,Music,Photo};
struct AppState {
 Mode mode=Boot;
 bool hasPhoto=false;
 uint8_t cat=0,service=0,step=0;
 bool automatic=false,demoMode=false,demoPlaying=false;
 uint32_t entered=0,lastDraw=0,lastClock=0,pos=84000;
};
struct HostState {
 uint32_t trackId=0,wantedArt=0,duration=0,lastSeen=0;
 bool active=false,hasTrack=false,playing=false;
 // Serial has no pairing identity: initialize once per boot, not on HELLO retries.
 bool viewSessionSeen=false,firstPlaybackPending=false;
 uint8_t service=3;
 char title[121]={},artist[81]={};
};
struct ArtCache {
 alignas(4) uint8_t bytes[ART_SIZE];
 uint32_t cachedId=0,receivingId=0,received=0,crc=0; // Keep the entire large cache zero-initialized in BSS.
};
struct UiFlags {bool full=true,progress=false,cover=false;};
// Revisions are scoped to a HELLO session. View 2 is the temporary photo.
struct DisplayRevision {
 uint32_t revision=0;
 uint8_t view=255,cat=255;
 bool available=false;
 bool observe(const AppState& a){
  const uint8_t next=a.mode==Photo?2:(a.mode==Music?1:0);
  if(view==next&&cat==a.cat&&available==a.hasPhoto)return false;
  available=a.hasPhoto;
  view=next;cat=a.cat;++revision;return true;
 }
};
inline bool selectCat(AppState& a,UiFlags& flags,uint8_t id){
 if(id>=3)return false;
 if(a.cat!=id&&a.mode==Idle)flags.full=true;
 a.cat=id;return true;
}
struct Theme {const char* name;const char* title;const char* artist;uint16_t bg,accent,art;};
extern AppState app;
extern HostState host;
extern ArtCache artCache;
extern UiFlags ui;
extern Theme liveTheme;
extern const char* serviceNames[];
extern const uint16_t serviceColors[4];
inline bool isMusic(Mode m){return m==Music;}
inline void transition(AppState& a,UiFlags& flags,Mode m,uint32_t now){
 if(a.mode!=m){a.mode=m;a.entered=now;flags.full=true;}
}
inline bool playbackRunning(const AppState& a,const HostState& h){
 return h.active?(h.hasTrack&&h.playing&&a.pos<(h.duration?h.duration:MAX_DURATION)):(a.demoMode&&a.demoPlaying);
}
// Call on successful NEW pairing in the future BLE transport, not on
// ordinary reconnects. Serial uses its first accepted HELLO as a proxy.
inline void armFirstPlayback(HostState& h){h.firstPlaybackPending=true;}
inline void beginSerialViewSession(HostState& h){
 if(!h.viewSessionSeen){h.viewSessionSeen=true;armFirstPlayback(h);}
}
inline void firstPlaybackView(AppState& a,HostState& h,UiFlags& flags,uint32_t now){
 if(!h.firstPlaybackPending||!h.active||!h.hasTrack||!playbackRunning(a,h))return;
 h.firstPlaybackPending=false;
 if(a.mode==Idle)transition(a,flags,Music,now);
}
inline void advancePlayback(AppState& a,const HostState& h,uint32_t elapsed){
 if(h.active&&h.hasTrack&&h.playing){
  uint64_t p=uint64_t(a.pos)+elapsed;
  uint32_t limit=h.duration?h.duration:MAX_DURATION;
  a.pos=p>limit?limit:uint32_t(p);
 }else if(!h.active&&a.demoMode&&a.demoPlaying){a.pos=(a.pos+uint64_t(elapsed))%DEMO_DURATION;}
}
inline void mediaChanged(const AppState& a,UiFlags& flags,bool changed){
 if(isMusic(a.mode)){flags.progress=true;if(changed)flags.full=true;}
}
const Theme& activeTheme();
uint8_t activeService();
uint32_t activeDuration();
uint16_t mix565(uint16_t a,uint16_t b,int n,int d);
void change(Mode m);
void cancelArt();
void clearTrack();
void toIdle();
}
