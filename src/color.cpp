#include <Arduino.h>
#include <SPI.h>
#include <math.h>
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
GFXcanvas16 catCanvas(192,174);
GFXcanvas16 iconCanvas(43,43);
GFXcanvas16 timeCanvas(48,8);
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
 {"APPLE MUSIC","Blinding Lights","The Weeknd",rgb(48,29,54),rgb(255,120,158),rgb(121,93,178)}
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
void artwork(const Theme& t){
 // Original geometric demo artwork, not downloaded album art.
 tft.fillRoundRect(52,31,136,136,9,t.art);
 tft.fillCircle(120,93,43,t.bg);
 tft.drawCircle(120,93,34,t.accent);
 tft.fillCircle(120,93,9,t.accent);
 tft.fillTriangle(57,151,103,110,150,151,t.bg);
 tft.fillTriangle(105,151,155,99,183,151,t.accent);
}
void playbackIcon(){
 const Theme& t=themes[service];
 if(!iconCanvas.getBuffer()) return;
 iconCanvas.fillScreen(t.bg);
 iconCanvas.fillCircle(21,21,21,t.accent);
 if(mode==Playing){iconCanvas.fillRect(13,11,5,20,BLACK);iconCanvas.fillRect(24,11,5,20,BLACK);}
 else iconCanvas.fillTriangle(15,10,15,32,32,21,BLACK);
 tft.drawRGBBitmap(99,230,iconCanvas.getBuffer(),43,43);
 iconDirty=false;
}
void playbackControls(){
 playbackIcon();
 tft.fillTriangle(76,243,76,259,63,251,WHITE);tft.fillRect(60,243,3,16,WHITE);
 tft.fillTriangle(164,243,164,259,177,251,WHITE);tft.fillRect(177,243,3,16,WHITE);
}
void progress(){
 const Theme& t=themes[service];
 int n=uint64_t(pos)*212/200000;if(n>212)n=212;
 if(lastBar<0){tft.fillRect(14,206,212,4,MUTED);lastBar=0;}
 if(n>lastBar)tft.fillRect(14+lastBar,206,n-lastBar,4,t.accent);
 else if(n<lastBar)tft.fillRect(14+n,206,lastBar-n,4,MUTED);
 lastBar=n;
 uint32_t sec=pos/1000;
 if(sec!=lastSecond&&timeCanvas.getBuffer()){
  char time[12];snprintf(time,sizeof(time),"%u:%02u",(unsigned)(sec/60),(unsigned)(sec%60));
  timeCanvas.fillScreen(t.bg);timeCanvas.setTextSize(1);timeCanvas.setTextColor(MUTED);
  timeCanvas.setCursor(0,0);timeCanvas.print(time);
  tft.drawRGBBitmap(14,215,timeCanvas.getBuffer(),48,8);
  lastSecond=sec;
 }
}
void music(){
 const Theme& t=themes[service];background(t.bg);
 textAt(14,10,t.name,t.accent,1);textAt(178,10,"DEMO",MUTED);
 artwork(t);
 tft.setFont(&FreeSansBold12pt7b);tft.setTextSize(1);tft.setTextColor(WHITE);tft.setCursor(13,189);tft.print(t.title);
 textAt(14,194,t.artist,MUTED);
 lastBar=-1;lastSecond=UINT32_MAX;
 textAt(202,215,"3:20",MUTED);progress();playbackControls();
}
void catFrame(uint32_t frame){
 // Compose each complete animation frame in RAM before sending it to the TFT.
 if(!catCanvas.getBuffer())return;
 constexpr uint16_t bg=rgb(31,26,53), fur=rgb(255,177,92), pink=rgb(255,121,151);
 catCanvas.fillScreen(bg);
 float phase=frame*0.24f;
 int bob=cat==0?int(6+6*sinf(phase)):cat==2?int(8+8*sinf(phase*0.65f)):int(2+2*sinf(phase*0.35f));
 int x=96+(cat==0?int(8*sinf(phase*0.75f)):0),y=70-bob;
 catCanvas.fillRoundRect(x-35,y+1,70,78,32,fur);
 catCanvas.fillTriangle(x-47,y-13,x-45,y-55,x-12,y-27,fur);
 catCanvas.fillTriangle(x+47,y-13,x+45,y-55,x+12,y-27,fur);
 catCanvas.fillTriangle(x-39,y-20,x-37,y-43,x-20,y-24,pink);
 catCanvas.fillTriangle(x+39,y-20,x+37,y-43,x+20,y-24,pink);
 catCanvas.fillRoundRect(x-49,y-29,98,75,30,fur);
 if(cat==1||frame%29==0){catCanvas.drawFastHLine(x-29,y+3,16,BLACK);catCanvas.drawFastHLine(x+13,y+3,16,BLACK);}
 else{catCanvas.fillCircle(x-21,y+3,5,BLACK);catCanvas.fillCircle(x+21,y+3,5,BLACK);}
 catCanvas.fillTriangle(x-5,y+14,x+5,y+14,x,y+20,pink);
 catCanvas.drawLine(x,y+20,x-7,y+25,BLACK);catCanvas.drawLine(x,y+20,x+7,y+25,BLACK);
 if(cat==0){int swing=int(18*sinf(phase));catCanvas.fillCircle(x-42,y+36+swing,13,fur);catCanvas.fillCircle(x+42,y+36-swing,13,fur);}
 if(cat==1){catCanvas.setTextSize(2);catCanvas.setTextColor(WHITE);catCanvas.setCursor(158,15);catCanvas.print("Z");}
 if(cat==2)catCanvas.fillRoundRect(12,140,168,22,8,rgb(90,67,115));
 tft.drawRGBBitmap(24,50,catCanvas.getBuffer(),192,174);
}
void idle(){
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
 tft.begin(20000000);next.begin();play.begin();toggle.begin();
#else
 tft.init(240,280);tft.setSPISpeed(20000000);
#endif
 tft.setRotation(0);tft.setTextWrap(false);tft.fillScreen(BLACK);
 if(!catCanvas.getBuffer()||!iconCanvas.getBuffer()||!timeCanvas.getBuffer()) Serial.println("WARN: rendering buffer allocation failed");
 entered=lastClock=millis();render();
 Serial.printf("MeowPod V0.3.1 | free heap %u bytes\n",(unsigned)ESP.getFreeHeap());
}
void loop(){
 uint32_t now=millis(),elapsed=now-lastClock;lastClock=now;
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
 }
 else if(mode==Idle&&now-lastDraw>=50){catFrame((now-entered)/50);lastDraw=now;}
 delay(2);
}
