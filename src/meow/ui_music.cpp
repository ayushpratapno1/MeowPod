#include "ui_music.h"
#include "progress_bar.h"
#include "display.h"
#include "hardware.h"
#include "serial_transport.h"
#include "MeowCodec.h"
#include <Fonts/FreeSansBold12pt7b.h>

#if MEOW_DEMO_ART
#include "artwork/DemoArtwork.h"
#endif

namespace meow {
// Read-only music layout; artwork is scaled from the existing 160x160 cache.
constexpr int COVER=190,CX=(W-COVER)/2,CY=24;
constexpr int TITLE_Y=217,ARTIST_Y=245,BAR_Y=255,TIME_Y=270;
constexpr int BAR_X=14,BAR_W=ProgressBar::Width,BAR_H=ProgressBar::Height;
constexpr int PROGRESS_Y=BAR_Y+2;
static_assert(BAR_W*BAR_H<=W*8,"Progress region fits shared stripe");
ProgressBar::Clock waveClock;
bool lastRunning=false;
GFXcanvas1 timeCanvas(48,8);
GFXcanvas1 titleCanvas(216,26);
int lastBar=-1;
uint32_t lastSecond=UINT32_MAX,lastTitle=0,titleEpoch=0;
int titleWidth=0,titleBearing=0,titleOffset=-1;
bool musicBuffersReady(){return timeCanvas.getBuffer()&&titleCanvas.getBuffer();}
void formatTime(char* out,size_t size,uint32_t ms,bool known=true){
 if(!known){snprintf(out,size,"--:--");return;}
 unsigned sec=ms/1000;
 if(sec>=3600)snprintf(out,size,"%u:%02u:%02u",sec/3600,(sec/60)%60,sec%60);
 else snprintf(out,size,"%u:%02u",sec/60,sec%60);
}
uint16_t musicBg(int y){
 const Theme& t=activeTheme();
 if(y>=215)return t.bg;
 return mix565(mix565(t.bg,t.art,1,3),t.bg,y,215);
}
#if MEOW_DEMO_ART
bool decodeArt(const MeowArtwork::Art& art,int block){
 uint32_t begin=art.offsets[block],end=art.offsets[block+1];
 return MeowCodec::decode(art.data+begin,end-begin,blockScratch,2560);
}
#endif
// Map each displayed pixel to its original 160x160 RGB565 source.
// Decode at most one demo block at a time; scaling does not enlarge the cache.
bool haveLiveCover(){
 return host.active&&host.hasTrack&&host.wantedArt&&artCache.cachedId==host.wantedArt&&!artCache.receivingId;
}
uint16_t coverPixel(const uint8_t* src,int x,int y,uint16_t bg,uint16_t placeholder){
 int dx=x<10?9-x:x>=COVER-10?x-(COVER-10):0;
 int dy=y<10?9-y:y>=COVER-10?y-(COVER-10):0;
 if(dx&&dy&&dx*dx+dy*dy>=100)return bg;
 int sx=x*160/COVER;
 return src?(uint16_t(src[2*sx])|(uint16_t(src[2*sx+1])<<8)):placeholder;
}
void musicBackground(){
 const bool haveCover=haveLiveCover();
 const bool live=host.active&&host.hasTrack;
 bool missing=!haveCover;
#if MEOW_DEMO_ART
 const auto& art=MeowArtwork::get(app.service);
 int lastBlock=-1;bool good=false;
 if(!live)missing=false;
#endif
 const uint16_t placeholder=mix565(activeTheme().bg,activeTheme().art,1,3);
 tft.startWrite();tft.setAddrWindow(0,0,W,H);
 for(int y=0;y<H;y+=8){
  int rows=min(8,H-y);
  for(int j=0;j<rows;j++){
   int yy=y+j;uint16_t bg=musicBg(yy);
   uint16_t* dst=stripe+j*W;
   for(int x=0;x<W;x++)dst[x]=bg;
   if(yy>=CY&&yy<CY+COVER){
    int ay=yy-CY,sy=ay*160/COVER;
    const uint8_t* src=haveCover?artCache.bytes+sy*320:nullptr;
#if MEOW_DEMO_ART
    if(!live){int block=sy/8;if(block!=lastBlock){good=decodeArt(art,block);lastBlock=block;}if(good)src=blockScratch+(sy%8)*320;else missing=true;}
#endif
    for(int x=0;x<COVER;x++)dst[CX+x]=coverPixel(src,x,ay,bg,placeholder);
   }
  }
  tft.writePixels(stripe,rows*W,true,false);
 }
 tft.endWrite();
 if(haveCover)sendArtDisplayed(artCache.cachedId,host.trackId);
 if(missing){
  tft.fillCircle(104,140,10,MUTED);tft.fillCircle(137,132,10,MUTED);
  tft.fillRect(112,98,3,42,MUTED);tft.fillRect(145,90,3,42,MUTED);
  tft.fillTriangle(112,98,148,89,148,97,MUTED);tft.fillTriangle(112,98,148,97,112,106,MUTED);
 }
}
// Cover completion updates only the enlarged cover rectangle.
void refreshLiveCover(){
 if(!haveLiveCover())return;
 tft.startWrite();tft.setAddrWindow(CX,CY,COVER,COVER);
 for(int ay=0;ay<COVER;ay+=8){
  int rows=min(8,COVER-ay);
  for(int j=0;j<rows;j++){
   int yy=ay+j;uint16_t bg=musicBg(CY+yy);
   const uint8_t* src=artCache.bytes+(yy*160/COVER)*320;
   for(int x=0;x<COVER;x++)stripe[j*COVER+x]=coverPixel(src,x,yy,bg,0);
  }
  tft.writePixels(stripe,rows*COVER,true,false);
 }
 tft.endWrite();sendArtDisplayed(artCache.cachedId,host.trackId);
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
 pushMono(titleCanvas,12,TITLE_Y,WHITE,activeTheme().bg);
}
void initTitle(){
 titleEpoch=millis();titleOffset=-1;
 titleCanvas.setFont(&FreeSansBold12pt7b);titleCanvas.setTextSize(1);titleCanvas.setTextWrap(false);
 int16_t x,y;uint16_t w,h;titleCanvas.getTextBounds(activeTheme().title,0,20,&x,&y,&w,&h);
 titleWidth=w;titleBearing=x;titleFrame(titleEpoch);
}
bool musicAvailable(){return host.active?host.hasTrack:app.demoMode;}
// Subpixel coverage plus rounded RGB565 blending gives the played wave
// a clearer continuous stroke without allocating another canvas.
void progress(uint32_t now,bool force=false){
 const Theme& t=activeTheme();
 const uint32_t duration=activeDuration();
 const int marker=ProgressBar::head(app.pos,duration);
 const bool running=playbackRunning(app,host)&&marker>=0;
 if(force)waveClock.reset(now,running);
 bool due=force||waveClock.update(now,running);
 if(force||running!=lastRunning||due||((!running||ui.progress)&&marker!=lastBar)){
  // While playing, update only the played area and playhead. On a seek,
  // restore the old marker/played portion too; untouched rail stays flat.
  auto span=ProgressBar::redrawSpan(lastBar,marker,running,lastRunning,force);
  int width=span.x1-span.x0;
  if(width>0){
   // Generate one column at a time so wave math is evaluated once per x.
   for(int x=span.x0;x<span.x1;x++){
    const bool rail=x>=ProgressBar::Left&&x<=ProgressBar::Right;
    const bool wavy=running&&x>ProgressBar::Left&&x<marker;
    ProgressBar::WaveColumn column{};
    if(wavy)column=ProgressBar::sampleWave(x,marker,waveClock.phaseQ8());
    const uint16_t fg=marker>=0&&x<=marker?t.accent:MUTED;
    for(int y=0;y<BAR_H;y++){
     const int alpha=wavy?ProgressBar::waveCoverage(y,column):ProgressBar::coverage(y,ProgressBar::CenterQ8);
     uint16_t pixel=rail?ProgressBar::blend565Rounded(t.bg,fg,alpha):t.bg;
     if(ProgressBar::markerPixel(x,y,marker))pixel=WHITE;
     stripe[y*width+x-span.x0]=pixel;
    }
   }
   tft.startWrite();tft.setAddrWindow(BAR_X+span.x0,PROGRESS_Y,width,BAR_H);
   tft.writePixels(stripe,width*BAR_H,true,false);tft.endWrite();
  }
  lastBar=marker;lastRunning=running;
 }
 // Clock text remains independent from the animation frame cadence.
 uint32_t sec=app.pos/1000;
 if(sec!=lastSecond&&timeCanvas.getBuffer()){
  char time[12];formatTime(time,sizeof(time),app.pos);
  timeCanvas.fillScreen(0);timeCanvas.setTextSize(1);timeCanvas.setTextColor(1);
  timeCanvas.setCursor(0,0);timeCanvas.print(time);
  pushMono(timeCanvas,BAR_X,TIME_Y,MUTED,t.bg);lastSecond=sec;
 }
}
void music(){
 if(!musicAvailable()){
  background(rgb(31,26,53));textAt(14,12,"MEOWPOD",rgb(195,178,245),2);
  center(118,host.active?"NO MUSIC":"DISCONNECTED",WHITE,2);
  center(153,host.active?"Waiting for a track":"Waiting for host",MUTED,1);
  ui.progress=false;return;
 }
 const Theme& t=activeTheme();musicBackground();serviceMark();initTitle();
 char artist[36];size_t len=strlen(t.artist);
 if(len>35){memcpy(artist,t.artist,32);memcpy(artist+32,"...",4);}else snprintf(artist,sizeof(artist),"%s",t.artist);
 textAt(14,ARTIST_Y,artist,MUTED);
 lastBar=-1;lastSecond=UINT32_MAX;
 char total[12];formatTime(total,sizeof(total),activeDuration(),activeDuration()!=0);
 textAt(226-int(strlen(total))*6,TIME_Y,total,MUTED);progress(millis(),true);ui.progress=false;
}
void tickMusic(uint32_t now){
 if(!musicAvailable())return;
 if(ui.cover){refreshLiveCover();ui.cover=false;}
 // Sample AFTER any blocking cover transfer, not the stale loop timestamp.
 now=millis();progress(now);ui.progress=false;
 if(titleWidth>216&&now-lastTitle>=45){titleFrame(now);lastTitle=now;}
}

} // namespace meow
