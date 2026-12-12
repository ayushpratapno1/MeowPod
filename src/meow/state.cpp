#include <Arduino.h>
#include "state.h"

namespace meow {
AppState app;
HostState host;
ArtCache artCache;
UiFlags ui;
const Theme themes[]={
 {"SPOTIFY","Iraaday","Abdul Hannan, Rovalio",rgb(16,45,34),rgb(30,215,96),rgb(213,145,86)},
 {"YOUTUBE MUSIC","Husn","Anuv Jain",rgb(57,25,29),rgb(255,65,65),rgb(185,105,95)},
 {"APPLE MUSIC","Blinding Lights - scrolling title demo","The Weeknd",rgb(48,29,54),rgb(255,120,158),rgb(121,93,178)}
};
const char* serviceNames[]={"SPOTIFY","YOUTUBE MUSIC","APPLE MUSIC","MUSIC"};
const uint16_t serviceColors[4]={rgb(30,215,96),rgb(255,65,65),rgb(255,120,158),rgb(160,190,255)};
Theme liveTheme={"MUSIC",host.title,host.artist,rgb(20,24,32),serviceColors[3],rgb(65,70,90)};
const Theme& activeTheme(){return host.active&&host.hasTrack?liveTheme:themes[app.service];}
uint8_t activeService(){return host.active&&host.hasTrack?host.service:app.service;}
uint32_t activeDuration(){return host.active&&host.hasTrack?host.duration:DEMO_DURATION;}
uint16_t mix565(uint16_t a,uint16_t b,int n,int d){
 int ar=(a>>11)&31,ag=(a>>5)&63,ab=a&31;
 int br=(b>>11)&31,bg=(b>>5)&63,bb=b&31;
 return (((ar*(d-n)+br*n)/d)<<11)|(((ag*(d-n)+bg*n)/d)<<5)|((ab*(d-n)+bb*n)/d);
}
void change(Mode m){transition(app,ui,m,millis());}
void cancelArt(){artCache.receivingId=artCache.received=0;artCache.crc=0xffffffffu;}
void clearTrack(){host.hasTrack=false;host.playing=false;host.wantedArt=host.trackId=host.duration=0;app.pos=0;cancelArt();if(isMusic(app.mode))ui.full=true;}
void toIdle(){clearTrack();change(Idle);}

} // namespace meow
