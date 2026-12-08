#include <Arduino.h>
#include <SPI.h>
#include "animations/MemeSprites.h"
#include <esp_heap_caps.h>
#include "artwork/DemoArtwork.h"
#include <Adafruit_GFX.h>
#include <Fonts/FreeSansBold12pt7b.h>
#ifndef MEOW_COLOR_SIM
#define MEOW_COLOR_SIM 0
#endif
#if MEOW_COLOR_SIM
#include <Adafruit_ILI9341.h>
Adafruit_ILI9341 tft(&SPI, 3, 1, -1);
#else
#include <Adafruit_ST7789.h>
Adafruit_ST7789 tft(&SPI, 1, 3, 0);
#endif
constexpr int W=240,H=280, SCK_PIN=4,MOSI_PIN=5;
#ifndef MEOW_SPI_HZ
#define MEOW_SPI_HZ 20000000
#endif
constexpr uint32_t SPI_HZ=MEOW_SPI_HZ;
constexpr uint16_t rgb(uint8_t r,uint8_t g,uint8_t b){return ((r&248)<<8)|((g&252)<<3)|(b>>3);}
constexpr uint16_t WHITE=0xffff, BLACK=0, MUTED=rgb(170,180,190);
enum Mode {Boot,Idle,Playing,Paused};
Mode mode=Boot;
uint8_t cat=0,service=0,step=0;
bool automatic=true;
uint32_t entered=0,lastDraw=0,lastClock=0,pos=84000;
bool dirty=true, iconDirty=false;
int lastBar=-1;
uint32_t lastSecond=UINT32_MAX;
// Buffers allocated once, reused for atomic region transfers.
GFXcanvas8 iconCanvas(37,37);
GFXcanvas1 timeCanvas(48,8);
GFXcanvas1 titleCanvas(216,26);
// Four RGB565 rows shared by all renderers. Blocking SPI writes permit reuse.
uint16_t stripe[W*4];
uint32_t lastTitle=0,titleEpoch=0,lastStats=0,frames=0,maxCatUs=0;
uint32_t idleMs=0,catDrawUs=0,catTransferUs=0,catBytes=0;
struct Rect { int x0,y0,x1,y1; }; // Exclusive right/bottom edges
uint32_t spriteEpoch=0,spriteLoopMs=0;
int lastSpriteFrame=-1;
int titleWidth=0,titleBearing=0,titleOffset=-1;
bool buffersOK=false;
// Transfer just the requested rectangle from an indexed canvas. No additional frame buffer.
void pushIndexedRect(GFXcanvas8& c,int x,int y,const uint16_t* palette,Rect r){
 const uint8_t* pixels=c.getBuffer();if(!pixels)return;
 r.x0=max(0,r.x0);r.y0=max(0,r.y0);r.x1=min(int(c.width()),r.x1);r.y1=min(int(c.height()),r.y1);
 int w=r.x1-r.x0,h=r.y1-r.y0;if(w<=0||h<=0)return;
 tft.startWrite();tft.setAddrWindow(x+r.x0,y+r.y0,w,h);
 for(int row=0;row<h;row+=4){
  int rows=min(4,h-row);
  for(int j=0;j<rows;j++){
   const uint8_t* src=pixels+(r.y0+row+j)*c.width()+r.x0;
   for(int i=0;i<w;i++)stripe[j*w+i]=palette[src[i]];
  }
  tft.writePixels(stripe,rows*w,true,false);
 }
 tft.endWrite();
}
void pushIndexed(GFXcanvas8& c,int x,int y,const uint16_t* palette){
 pushIndexedRect(c,x,y,palette,{0,0,int(c.width()),int(c.height())});
}
void pushMono(GFXcanvas1& c,int x,int y,uint16_t fg,uint16_t bg){
 const uint8_t* pixels=c.getBuffer();if(!pixels)return;
 int w=c.width(),h=c.height(),pitch=(w+7)/8;
 tft.startWrite();tft.setAddrWindow(x,y,w,h);
 for(int r=0;r<h;r+=4){
  int rows=min(4,h-r);
  for(int j=0;j<rows;j++)for(int i=0;i<w;i++)
   stripe[j*w+i]=(pixels[(r+j)*pitch+i/8]&(0x80>>(i&7)))?fg:bg;
  tft.writePixels(stripe,rows*w,true,false);
 }
 tft.endWrite();
}
struct Button{
 int pin; bool raw=true,stable=true; uint32_t changed=0;
 explicit Button(int p):pin(p){}
 void begin(){pinMode(pin,INPUT_PULLUP);}
 bool poll(uint32_t now){bool r=digitalRead(pin);if(r!=raw){raw=r;changed=now;}if(raw!=stable&&now-changed>=30){stable=raw;return !stable;}return false;}
};
Button next(6),play(7),toggle(10);
struct Theme{const char* name;const char* title;const char* artist;uint16_t bg,accent,art;};
const Theme themes[]={
 {"SPOTIFY","Iraaday","Abdul Hannan, Rovalio",rgb(16,45,34),rgb(30,215,96),rgb(213,145,86)},
 {"YOUTUBE MUSIC","Husn","Anuv Jain",rgb(57,25,29),rgb(255,65,65),rgb(185,105,95)},
 {"APPLE MUSIC","Blinding Lights - scrolling title demo","The Weeknd",rgb(48,29,54),rgb(255,120,158),rgb(121,93,178)}
};
void textAt(int x,int y,const char* s,uint16_t color=WHITE,uint8_t size=1){
 tft.setFont(nullptr);tft.setTextSize(size);tft.setTextColor(color);tft.setCursor(x,y);tft.print(s);
}
void center(int y,const char* s,uint16_t c,uint8_t size){textAt((W-int(strlen(s))*6*size)/2,y,s,c,size);}
bool isMusic(Mode m){return m==Playing||m==Paused;}
void change(Mode m){
 const bool sameMusic=isMusic(mode)&&isMusic(m);
 mode=m;entered=millis();
 if(sameMusic&&!dirty) iconDirty=true; else dirty=true;
}
void background(uint16_t color){tft.fillRect(0,0,W,H,color);}
uint16_t mix565(uint16_t a,uint16_t b,int n,int d){
 int ar=(a>>11)&31,ag=(a>>5)&63,ab=a&31;
 int br=(b>>11)&31,bg=(b>>5)&63,bb=b&31;
 return (((ar*(d-n)+br*n)/d)<<11)|(((ag*(d-n)+bg*n)/d)<<5)|((ab*(d-n)+bb*n)/d);
}
uint16_t musicBg(int y){
 const Theme& t=themes[service];
 if(y>=186)return t.bg;
 return mix565(mix565(t.bg,t.art,1,3),t.bg,y,186);
}
void musicBackground(){
 tft.startWrite();tft.setAddrWindow(0,0,W,H);
 for(int y=0;y<H;y+=4){
  int rows=min(4,H-y);
  for(int j=0;j<rows;j++){
   const uint16_t color=musicBg(y+j);
   for(int x=0;x<W;x++)stripe[j*W+x]=color;
  }
  tft.writePixels(stripe,rows*W,true,false);
 }
 tft.endWrite();
}
void artwork(){
 // Native 160x160 RGB565 cover in flash. Rounded corners are composed per row.
 const uint16_t* art=MeowArtwork::get(service);
 constexpr int A=160,X=40,Y=25,R=10;
 tft.startWrite();tft.setAddrWindow(X,Y,A,A);
 for(int y=0;y<A;y+=4){
  int rows=min(4,A-y);
  for(int j=0;j<rows;j++)for(int x=0;x<A;x++){
   int yy=y+j,dx=x<R?R-1-x:x>=A-R?x-(A-R):0;
   int dy=yy<R?R-1-yy:yy>=A-R?yy-(A-R):0;
   stripe[j*A+x]=dx&&dy&&dx*dx+dy*dy>=R*R?musicBg(Y+yy):pgm_read_word(art+yy*A+x);
  }
  tft.writePixels(stripe,rows*A,true,false);
 }
 tft.endWrite();
}
void serviceMark(){
 const Theme& t=themes[service];
 if(service==0){
  tft.fillCircle(21,12,8,t.accent);
  for(int k=0;k<3;k++){int y=8+k*3;tft.drawLine(16,y,21,y-1,BLACK);tft.drawLine(21,y-1,26-k,y+1,BLACK);}
 }else if(service==1){
  tft.fillCircle(21,12,8,t.accent);tft.drawCircle(21,12,5,WHITE);
  tft.fillTriangle(19,9,19,15,24,12,WHITE);
 }else{
  tft.fillRoundRect(13,4,16,16,4,t.accent);tft.fillCircle(18,15,2,WHITE);
  tft.fillCircle(24,13,2,WHITE);tft.drawFastVLine(20,8,7,WHITE);
  tft.drawFastVLine(26,6,7,WHITE);tft.drawLine(20,8,26,6,WHITE);
 }
 textAt(34,8,t.name,WHITE);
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
 titleCanvas.setCursor(-offset-titleBearing,20);titleCanvas.print(themes[service].title);
 if(titleWidth>216){titleCanvas.setCursor(titleWidth+24-offset-titleBearing,20);titleCanvas.print(themes[service].title);}
 pushMono(titleCanvas,12,187,WHITE,themes[service].bg);
}
void initTitle(){
 titleEpoch=millis();titleOffset=-1;
 titleCanvas.setFont(&FreeSansBold12pt7b);titleCanvas.setTextSize(1);titleCanvas.setTextWrap(false);
 int16_t x,y;uint16_t w,h;titleCanvas.getTextBounds(themes[service].title,0,20,&x,&y,&w,&h);
 titleWidth=w;titleBearing=x;titleFrame(titleEpoch);
}
void playbackIcon(){
 const Theme& t=themes[service];
 if(!iconCanvas.getBuffer())return;
 const uint16_t pal[]={t.bg,t.accent,BLACK};
 iconCanvas.fillScreen(0);iconCanvas.fillCircle(18,18,18,1);
 if(mode==Playing){iconCanvas.fillRect(11,9,5,18,2);iconCanvas.fillRect(21,9,5,18,2);}
 else iconCanvas.fillTriangle(13,8,13,28,28,18,2);
 pushIndexed(iconCanvas,102,243,pal);iconDirty=false;
}
void playbackControls(){
 playbackIcon();
 tft.fillTriangle(76,253,76,269,63,261,WHITE);tft.fillRect(60,253,3,16,WHITE);
 tft.fillTriangle(164,253,164,269,177,261,WHITE);tft.fillRect(177,253,3,16,WHITE);
}
void progress(){
 const Theme& t=themes[service];constexpr int X=14,Y=230,BW=212;
 int n=uint64_t(pos)*BW/200000;if(n>BW)n=BW;
 if(lastBar<0){tft.fillRect(X,Y,BW,4,MUTED);lastBar=0;}
 if(n>lastBar)tft.fillRect(X+lastBar,Y,n-lastBar,4,t.accent);
 else if(n<lastBar)tft.fillRect(X+n,Y,lastBar-n,4,MUTED);
 lastBar=n;
 uint32_t sec=pos/1000;
 if(sec!=lastSecond&&timeCanvas.getBuffer()){
  char time[12];snprintf(time,sizeof(time),"%u:%02u",(unsigned)(sec/60),(unsigned)(sec%60));
  timeCanvas.fillScreen(0);timeCanvas.setTextSize(1);timeCanvas.setTextColor(1);
  timeCanvas.setCursor(0,0);timeCanvas.print(time);
  pushMono(timeCanvas,14,238,MUTED,t.bg);lastSecond=sec;
 }
}
void music(){
 const Theme& t=themes[service];musicBackground();serviceMark();artwork();initTitle();
 textAt(14,216,t.artist,MUTED);
 lastBar=-1;lastSecond=UINT32_MAX;
 textAt(202,238,"3:20",MUTED);progress();playbackControls();
}
#if MEOW_SPRITES_READY
// Decode independent PackBits-style frames directly into the existing RGB565 stripe.
// For 4-bit assets, each decoded byte contains two palette indices (high nibble first).
void drawSprite(const MeowSprites::Sprite& sp,uint16_t frame){
 uint32_t started=micros(),begin=pgm_read_dword(sp.offsets+frame),end=pgm_read_dword(sp.offsets+frame+1);
 uint32_t pixelCount=uint32_t(sp.w)*sp.h,produced=0;
 uint16_t palette[32];
 for(int i=0;i<(sp.bits==4?16:32);i++)palette[i]=pgm_read_word(sp.palette+i);
 size_t used=0;
 uint32_t decodeUs=0,transferUs=0,mark=micros();
 tft.startWrite();tft.setAddrWindow((W-sp.w)/2,50+(164-sp.h)/2,sp.w,sp.h);
 auto flush=[&](){
  uint32_t t=micros();decodeUs+=t-mark;
  tft.writePixels(stripe,used,true,false);used=0;
  mark=micros();transferUs+=mark-t;
 };
 auto emit=[&](uint8_t value){
  if(produced>=pixelCount)return;
  stripe[used++]=palette[value&(sp.bits==4?15:31)];produced++;
  if(used==sizeof(stripe)/sizeof(stripe[0]))flush();
 };
 auto unpack=[&](uint8_t value){
  if(sp.bits==4){emit(value>>4);emit(value&15);}else emit(value);
 };
 for(uint32_t p=begin;p<end&&produced<pixelCount;){
  uint8_t command=pgm_read_byte(sp.data+p++);unsigned n=(command&127)+1;
  if(command&128){if(p>=end)break;uint8_t v=pgm_read_byte(sp.data+p++);while(n--)unpack(v);}
  else{while(n--&&p<end)unpack(pgm_read_byte(sp.data+p++));}
 }
 if(used)flush();
 tft.endWrite();
 if(produced!=pixelCount){Serial.println("WARN: sprite decode length mismatch");return;}
 uint32_t elapsed=micros()-started;
 frames++;catDrawUs+=decodeUs;catTransferUs+=transferUs;
 catBytes+=pixelCount*2;if(elapsed>maxCatUs)maxCatUs=elapsed;
}
void spriteTick(uint32_t now){
 const auto& sp=MeowSprites::get(cat);
 if(!spriteLoopMs)return;
 uint32_t phase=(now-spriteEpoch)%spriteLoopMs;
 uint16_t frame=0;
 for(;frame+1<sp.count;frame++){
  uint16_t ms=pgm_read_word(sp.ms+frame);if(phase<ms)break;phase-=ms;
 }
 if(lastSpriteFrame==int(frame))return;
 drawSprite(sp,frame);lastSpriteFrame=frame;
}
#else
void spriteTick(uint32_t){}
#endif
void idle(){
 background(rgb(31,26,53));textAt(14,12,"MEOWPOD",rgb(195,178,245),2);
 center(239,cat==0?"SCUBA CAT":cat==1?"BANANA CAT":"HAPPY DANCE",WHITE,2);
 center(262,"IDLE MODE",MUTED,1);
#if MEOW_SPRITES_READY
 const auto& sp=MeowSprites::get(cat);
 spriteLoopMs=0;for(uint16_t i=0;i<sp.count;i++)spriteLoopMs+=pgm_read_word(sp.ms+i);
 spriteEpoch=millis();lastSpriteFrame=-1;spriteTick(spriteEpoch);
#else
 center(110,"INSTALL SPRITE PACK",WHITE,1);
 center(126,"See V0.5 docs",MUTED,1);
#endif
}
void render(){
 if(mode==Boot){background(rgb(22,21,35));center(108,"MeowPod",WHITE,4);center(160,"Tiny cat energy",MUTED,1);}
 else if(mode==Idle)idle();else music();
 dirty=false;iconDirty=false;
}
void demo(uint32_t now){
 if(!automatic)return;
 const uint32_t duration[]={1800,6500,6500,6500,10000,4000,10000,4000,10000,4000};
 if(now-entered<duration[step])return;
 step=step==9?1:step+1;
 if(step<=3){cat=step-1;change(Idle);}
 else{uint8_t nextService=(step-4)/2;if(nextService!=service||step%2==0){service=nextService;pos=84000;dirty=true;}change(step%2==0?Playing:Paused);}
}
void setup(){
 Serial.begin(115200);
 SPI.begin(SCK_PIN,-1,MOSI_PIN,1);
#if MEOW_COLOR_SIM
 tft.begin(SPI_HZ);next.begin();play.begin();toggle.begin();
#else
 tft.init(240,280);tft.setSPISpeed(SPI_HZ);
#endif
 tft.setRotation(0);tft.setTextWrap(false);tft.fillScreen(BLACK);
 buffersOK=iconCanvas.getBuffer()&&timeCanvas.getBuffer()&&titleCanvas.getBuffer();
 if(!buffersOK) Serial.println("WARN: rendering buffer allocation failed");
 entered=lastClock=millis();render();
 Serial.printf("MeowPod V0.5 | SPI=%u MHz | free heap=%u bytes\r\n",(unsigned)(SPI_HZ/1000000),(unsigned)ESP.getFreeHeap());
 lastStats=lastClock=millis();
#if !MEOW_SPRITES_READY
 Serial.println("WARN: install V0.5 sprite pack; music demo remains available");
#endif
}
void loop(){
 uint32_t now=millis(),elapsed=now-lastClock;lastClock=now;
 if(mode==Idle)idleMs+=elapsed;
 if(mode==Playing){pos+=elapsed;if(pos>=200000)pos=0;}
#if MEOW_COLOR_SIM
 bool n=next.poll(now),p=play.poll(now),m=toggle.poll(now);
 if(n||p||m){automatic=false;
 if(n){if(mode==Playing||mode==Paused){service=(service+1)%3;pos=0;dirty=true;}else{cat=(cat+1)%3;change(Idle);}}
 else if(p)change(mode==Playing?Paused:Playing);
 else change(mode==Idle?Playing:Idle);}
#endif
 demo(now);
 if(dirty){render();lastDraw=now;}
 else if(isMusic(mode)){
  if(iconDirty){playbackIcon();progress();}
  if(mode==Playing&&now-lastDraw>=40){progress();lastDraw=now;}
  if(now-lastTitle>=45){titleFrame(now);lastTitle=now;}
 }
 else if(mode==Idle){spriteTick(millis());}
 if(now-lastStats>=5000){
  const char* label=mode==Idle?"idle":mode==Playing?"playing":mode==Paused?"paused":"boot";
  Serial.printf("[perf] mode=%s heap=%u min=%u largest=%u idle_ms=%u cat_frames=%u idle_fps_x10=%u max_cat_us=%u avg_draw_us=%u avg_spi_us=%u avg_cat_bytes=%u\r\n",
   label,(unsigned)ESP.getFreeHeap(),(unsigned)ESP.getMinFreeHeap(),
   (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_8BIT),
   (unsigned)idleMs,(unsigned)frames,(unsigned)(idleMs?frames*10000ULL/idleMs:0),
   (unsigned)maxCatUs,(unsigned)(frames?catDrawUs/frames:0),
   (unsigned)(frames?catTransferUs/frames:0),(unsigned)(frames?catBytes/frames:0));
  lastStats=now;frames=0;idleMs=0;maxCatUs=0;catDrawUs=0;catTransferUs=0;catBytes=0;
 }
 delay(2);
}
