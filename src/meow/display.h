#pragma once
#include <Adafruit_GFX.h>
#include "state.h"
namespace meow {
struct Rect {int x0,y0,x1,y1;};
extern uint16_t stripe[W*8];
extern uint8_t blockScratch[2560];
void pushIndexedRect(GFXcanvas8& c,int x,int y,const uint16_t* palette,Rect r);
void pushIndexed(GFXcanvas8& c,int x,int y,const uint16_t* palette);
void pushMono(GFXcanvas1& c,int x,int y,uint16_t fg,uint16_t bg);
void textAt(int x,int y,const char* s,uint16_t color=WHITE,uint8_t size=1);
void center(int y,const char* s,uint16_t color,uint8_t size);
void background(uint16_t color);
}
