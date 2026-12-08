#include <Arduino.h>
#include <SPI.h>
#include <math.h>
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
GFXcanvas8 catCanvas(168,164);
GFXcanvas8 iconCanvas(37,37);
GFXcanvas1 timeCanvas(48,8);
GFXcanvas1 titleCanvas(216,26);
// Four RGB565 rows shared by all renderers. Blocking SPI writes permit reuse.
uint16_t stripe[W*4];
uint32_t lastTitle=0,titleEpoch=0,lastStats=0,frames=0,maxCatUs=0;
uint32_t idleMs=0,catDrawUs=0,catTransferUs=0,catBytes=0;
struct Rect { int x0,y0,x1,y1; }; // Exclusive right/bottom edges
Rect previousCat{};
bool previousCatValid=false;
constexpr int CAT_X=36,CAT_Y=50,CAT_W=168,CAT_H=164;
int titleWidth=0,titleBearing=0,titleOffset=-1;
bool buffersOK=false;
constexpr uint32_t CAT_INTERVAL=50;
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
void catFrame(uint32_t frame){
 // Compose each complete animation frame in RAM before sending it to the TFT.
 if(!catCanvas.getBuffer())return;
 constexpr uint16_t pal[]={rgb(31,26,53),rgb(255,177,92),rgb(255,121,151),BLACK,WHITE,rgb(90,67,115)};
 constexpr uint8_t bg=0,fur=1,pink=2,ink=3,white=4,ledge=5;
 uint32_t started=micros();
 catCanvas.fillScreen(bg);
 float phase=(frame%10000)*0.24f;
 int bob=cat==0?int(6+6*sinf(phase)):cat==2?int(8+8*sinf(phase*0.65f)):int(2+2*sinf(phase*0.35f));
 int x=84+(cat==0?int(8*sinf(phase*0.75f)):0),y=73-bob;
 catCanvas.fillRoundRect(x-35,y+1,70,78,32,fur);
 catCanvas.fillTriangle(x-47,y-13,x-45,y-55,x-12,y-27,fur);
 catCanvas.fillTriangle(x+47,y-13,x+45,y-55,x+12,y-27,fur);
 catCanvas.fillTriangle(x-39,y-20,x-37,y-43,x-20,y-24,pink);
 catCanvas.fillTriangle(x+39,y-20,x+37,y-43,x+20,y-24,pink);
 catCanvas.fillRoundRect(x-49,y-29,98,75,30,fur);
 if(cat==1||frame%29==0){catCanvas.drawFastHLine(x-29,y+3,16,ink);catCanvas.drawFastHLine(x+13,y+3,16,ink);}
 else{catCanvas.fillCircle(x-21,y+3,5,ink);catCanvas.fillCircle(x+21,y+3,5,ink);}
 catCanvas.fillTriangle(x-5,y+14,x+5,y+14,x,y+20,pink);
 catCanvas.drawLine(x,y+20,x-7,y+25,ink);catCanvas.drawLine(x,y+20,x+7,y+25,ink);
 if(cat==0){int swing=int(18*sinf(phase));catCanvas.fillCircle(x-42,y+36+swing,13,fur);catCanvas.fillCircle(x+42,y+36-swing,13,fur);}
 if(cat==1){catCanvas.setTextSize(2);catCanvas.setTextColor(white);catCanvas.setCursor(143,15);catCanvas.print("Z");}
 if(cat==2)catCanvas.fillRoundRect(0,140,168,22,8,ledge);
 // Union of both poses removes stale pixels as the cat moves. Z and ledge
 // are static and are included in the first full region draw after a mode/cat change.
 Rect current={x-55,y-55,x+56,y+79};
 Rect region=previousCatValid?Rect{min(current.x0,previousCat.x0),min(current.y0,previousCat.y0),
                                  max(current.x1,previousCat.x1),max(current.y1,previousCat.y1)}
                             :Rect{0,0,CAT_W,CAT_H};
 region.x0=max(0,region.x0);region.y0=max(0,region.y0);
 region.x1=min(CAT_W,region.x1);region.y1=min(CAT_H,region.y1);
 uint32_t composed=micros();
 pushIndexedRect(catCanvas,CAT_X,CAT_Y,pal,region);
 uint32_t finished=micros();
 previousCat=current;previousCatValid=true;
 frames++;catDrawUs+=composed-started;catTransferUs+=finished-composed;
 catBytes+=uint32_t(region.x1-region.x0)*(region.y1-region.y0)*2;
 uint32_t us=finished-started;if(us>maxCatUs)maxCatUs=us;
}
void idle(){
 previousCatValid=false;
 background(rgb(31,26,53));textAt(14,12,"MEOWPOD",rgb(195,178,245),2);
 center(239,cat==0?"JUST VIBING":cat==1?"SLEEPY CAT":"PEEK-A-BOO",WHITE,2);
 center(262,"IDLE MODE",MUTED,1);catFrame(0);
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
 buffersOK=catCanvas.getBuffer()&&iconCanvas.getBuffer()&&timeCanvas.getBuffer()&&titleCanvas.getBuffer();
 if(!buffersOK) Serial.println("WARN: rendering buffer allocation failed");
 entered=lastClock=millis();render();
 Serial.printf("MeowPod V0.4.1 | SPI=%u MHz | free heap=%u bytes\r\n",(unsigned)(SPI_HZ/1000000),(unsigned)ESP.getFreeHeap());
 lastStats=lastClock=millis();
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
 else if(mode==Idle&&now-lastDraw>=CAT_INTERVAL){catFrame((now-entered)/CAT_INTERVAL);lastDraw=now;}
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
