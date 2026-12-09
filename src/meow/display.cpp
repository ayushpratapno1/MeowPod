#include "display.h"
#include "hardware.h"

namespace meow {
// Shared buffers have a single cooperative-loop owner.
alignas(4) uint16_t stripe[W*8];
uint8_t blockScratch[2560];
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

void textAt(int x,int y,const char* s,uint16_t color,uint8_t size){
 tft.setFont(nullptr);tft.setTextSize(size);tft.setTextColor(color);tft.setCursor(x,y);tft.print(s);
}
void center(int y,const char* s,uint16_t c,uint8_t size){textAt((W-int(strlen(s))*6*size)/2,y,s,c,size);}

void background(uint16_t color){tft.fillRect(0,0,W,H,color);}

} // namespace meow
