#include "ui_music.h"
#include "display.h"
#include "hardware.h"
#include "serial_transport.h"
#include "MeowCodec.h"
#include <Fonts/FreeSansBold12pt7b.h>

#if MEOW_DEMO_ART
#include "artwork/DemoArtwork.h"
#endif

namespace meow {
// Original canvas sizes and allocation order.
GFXcanvas8 iconCanvas(37,37);
GFXcanvas1 timeCanvas(48,8);
GFXcanvas1 titleCanvas(216,26);
int lastBar=-1;
uint32_t lastSecond=UINT32_MAX,lastTitle=0,titleEpoch=0;
int titleWidth=0,titleBearing=0,titleOffset=-1;
bool musicBuffersReady(){return iconCanvas.getBuffer()&&timeCanvas.getBuffer()&&titleCanvas.getBuffer();}
void formatTime(char* out,size_t size,uint32_t ms,bool known=true){
 if(!known){snprintf(out,size,"--:--");return;}
 unsigned sec=ms/1000;
 if(sec>=3600)snprintf(out,size,"%u:%02u:%02u",sec/3600,(sec/60)%60,sec%60);
 else snprintf(out,size,"%u:%02u",sec/60,sec%60);
}
uint16_t musicBg(int y){
 const Theme& t=activeTheme();
 if(y>=186)return t.bg;
 return mix565(mix565(t.bg,t.art,1,3),t.bg,y,186);
}
#if MEOW_DEMO_ART
bool decodeArt(const MeowArtwork::Art& art,int block){
 uint32_t begin=art.offsets[block],end=art.offsets[block+1];
 return MeowCodec::decode(art.data+begin,end-begin,blockScratch,2560);
}
#endif
void musicBackground(){
 // Compose cover and gradient together, avoiding the intermediate blank cover.
#if MEOW_DEMO_ART
 const auto& art=MeowArtwork::get(app.service);bool good=true;
#endif
 const bool live=host.active&&host.hasTrack;
 const bool haveCover=live&&host.wantedArt!=0&&artCache.cachedId==host.wantedArt&&!artCache.receivingId;
 const uint16_t placeholder=mix565(activeTheme().bg,activeTheme().art,1,3);
 tft.startWrite();tft.setAddrWindow(0,0,W,H);
 for(int y=0;y<H;y+=8){
  int rows=min(8,H-y);
  for(int j=0;j<rows;j++){
   int yy=y+j;uint16_t bg=musicBg(yy);
   uint16_t* dst=stripe+j*W;
   for(int x=0;x<W;x++)dst[x]=bg;
   if(yy>=25&&yy<185){
    int ay=yy-25;
    const uint8_t* src=haveCover?artCache.bytes+ay*320:nullptr;
#if MEOW_DEMO_ART
    if(!live){if(ay%8==0)good=decodeArt(art,ay/8);if(good)src=blockScratch+(ay%8)*320;}
#endif
    for(int x=0;x<160;x++){
     int dx=x<10?9-x:x>=150?x-150:0,dy=ay<10?9-ay:ay>=150?ay-150:0;
     if(!(dx&&dy&&dx*dx+dy*dy>=100))dst[40+x]=src?(uint16_t(src[x*2])|(uint16_t(src[x*2+1])<<8)):placeholder;
    }
   }
  }
  tft.writePixels(stripe,rows*W,true,false);
 }
 tft.endWrite();
 if(haveCover)sendArtDisplayed(artCache.cachedId,host.trackId);
 bool missing=live?!haveCover:!MEOW_DEMO_ART;
 if(missing){
  tft.fillCircle(104,126,10,MUTED);tft.fillCircle(137,118,10,MUTED);
  tft.fillRect(112,84,3,42,MUTED);tft.fillRect(145,76,3,42,MUTED);
  tft.fillTriangle(112,84,148,75,148,83,MUTED);tft.fillTriangle(112,84,148,83,112,92,MUTED);
 }
}
// Cover completion changes only this region; keep marquee and progress state intact.
void refreshLiveCover(){
 if(!host.active||!host.hasTrack||!host.wantedArt||artCache.cachedId!=host.wantedArt||artCache.receivingId)return;
 tft.startWrite();tft.setAddrWindow(40,25,160,160);
 for(int ay=0;ay<160;ay+=8){
  for(int j=0;j<8;j++){
   int yy=ay+j;uint16_t bg=musicBg(25+yy);
   const uint8_t* src=artCache.bytes+yy*320;
   for(int x=0;x<160;x++){
    int dx=x<10?9-x:x>=150?x-150:0,dy=yy<10?9-yy:yy>=150?yy-150:0;
    stripe[j*160+x]=(dx&&dy&&dx*dx+dy*dy>=100)?bg:(uint16_t(src[2*x])|(uint16_t(src[2*x+1])<<8));
   }
  }
  tft.writePixels(stripe,8*160,true,false);
 }
 tft.endWrite();
 sendArtDisplayed(artCache.cachedId,host.trackId);
}
void serviceMark(){
 const Theme& t=activeTheme();
 const uint8_t svc=activeService();
 if(svc==0){
  tft.fillCircle(21,12,8,t.accent);
  for(int k=0;k<3;k++){int y=8+k*3;tft.drawLine(16,y,21,y-1,BLACK);tft.drawLine(21,y-1,26-k,y+1,BLACK);}
 }else if(svc==1){
  tft.fillCircle(21,12,8,t.accent);tft.drawCircle(21,12,5,WHITE);
  tft.fillTriangle(19,9,19,15,24,12,WHITE);
 }else{
  tft.fillRoundRect(13,4,16,16,4,t.accent);tft.fillCircle(18,15,2,WHITE);
  tft.fillCircle(24,13,2,WHITE);tft.drawFastVLine(20,8,7,WHITE);
  tft.drawFastVLine(26,6,7,WHITE);tft.drawLine(20,8,26,6,WHITE);
 }
 textAt(34,8,t.name,WHITE);
 if(host.active){textAt(181,8,"SERIAL",MUTED);return;}
 // Outline Bluetooth glyph; DEMO explicitly means not connected.
 tft.drawLine(181,5,181,18,MUTED);tft.drawLine(181,5,186,9,MUTED);
 tft.drawLine(186,9,177,16,MUTED);tft.drawLine(181,18,186,14,MUTED);
 tft.drawLine(186,14,177,7,MUTED);textAt(193,8,"DEMO",MUTED);
}
void titleFrame(uint32_t now){
 if(!titleCanvas.getBuffer())return;
 int offset=0;
 if(titleWidth>216){uint32_t elapsed=now-titleEpoch;if(elapsed>1000)offset=((elapsed-1000)/45)%(titleWidth+24);}
 if(offset==titleOffset)return;
 titleOffset=offset;titleCanvas.fillScreen(0);titleCanvas.setFont(&FreeSansBold12pt7b);
 titleCanvas.setTextSize(1);titleCanvas.setTextColor(1);titleCanvas.setTextWrap(false);
 titleCanvas.setCursor(-offset-titleBearing,20);titleCanvas.print(activeTheme().title);
 if(titleWidth>216){titleCanvas.setCursor(titleWidth+24-offset-titleBearing,20);titleCanvas.print(activeTheme().title);}
 pushMono(titleCanvas,12,187,WHITE,activeTheme().bg);
}
void initTitle(){
 titleEpoch=millis();titleOffset=-1;
 titleCanvas.setFont(&FreeSansBold12pt7b);titleCanvas.setTextSize(1);titleCanvas.setTextWrap(false);
 int16_t x,y;uint16_t w,h;titleCanvas.getTextBounds(activeTheme().title,0,20,&x,&y,&w,&h);
 titleWidth=w;titleBearing=x;titleFrame(titleEpoch);
}
void playbackIcon(){
 const Theme& t=activeTheme();
 if(!iconCanvas.getBuffer())return;
 const uint16_t pal[]={t.bg,t.accent,BLACK};
 iconCanvas.fillScreen(0);iconCanvas.fillCircle(18,18,18,1);
 if(app.mode==Playing){iconCanvas.fillRect(11,9,5,18,2);iconCanvas.fillRect(21,9,5,18,2);}
 else iconCanvas.fillTriangle(13,8,13,28,28,18,2);
 pushIndexed(iconCanvas,102,243,pal);ui.icon=false;
}
void playbackControls(){
 playbackIcon();
 tft.fillTriangle(76,253,76,269,63,261,WHITE);tft.fillRect(60,253,3,16,WHITE);
 tft.fillTriangle(164,253,164,269,177,261,WHITE);tft.fillRect(177,253,3,16,WHITE);
}
void progress(){
 const Theme& t=activeTheme();constexpr int X=14,Y=230,BW=212;
 uint32_t duration=activeDuration();
 int n=duration?int(uint64_t(app.pos)*BW/duration):0;if(n>BW)n=BW;
 if(lastBar<0){tft.fillRect(X,Y,BW,4,MUTED);lastBar=0;}
 if(n>lastBar)tft.fillRect(X+lastBar,Y,n-lastBar,4,t.accent);
 else if(n<lastBar)tft.fillRect(X+n,Y,lastBar-n,4,MUTED);
 lastBar=n;
 uint32_t sec=app.pos/1000;
 if(sec!=lastSecond&&timeCanvas.getBuffer()){
  char time[12];formatTime(time,sizeof(time),app.pos);
  timeCanvas.fillScreen(0);timeCanvas.setTextSize(1);timeCanvas.setTextColor(1);
  timeCanvas.setCursor(0,0);timeCanvas.print(time);
  pushMono(timeCanvas,14,238,MUTED,t.bg);lastSecond=sec;
 }
}
void music(){
 const Theme& t=activeTheme();musicBackground();serviceMark();initTitle();
 char artist[36];size_t len=strlen(t.artist);
 if(len>35){memcpy(artist,t.artist,32);memcpy(artist+32,"...",4);}else snprintf(artist,sizeof(artist),"%s",t.artist);
 textAt(14,216,artist,MUTED);
 lastBar=-1;lastSecond=UINT32_MAX;
 char total[12];formatTime(total,sizeof(total),activeDuration(),activeDuration()!=0);
 textAt(226-int(strlen(total))*6,238,total,MUTED);progress();playbackControls();ui.progress=false;
}
void tickMusic(uint32_t now){
  if(ui.cover){refreshLiveCover();ui.cover=false;}
  if(ui.icon)playbackIcon();
  if(ui.progress||(app.mode==Playing&&now-app.lastDraw>=40)){progress();app.lastDraw=now;ui.progress=false;}
  if(titleWidth>216&&now-lastTitle>=45){titleFrame(now);lastTitle=now;}
}

} // namespace meow
