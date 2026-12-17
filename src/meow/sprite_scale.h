#pragma once
#include <stdint.h>
namespace meow {
struct SpriteSize {int w,h;};
// Preserve aspect ratio, allowing upscaling; dimensions stay positive.
inline SpriteSize fitSprite(int w,int h,int maxW,int maxH){
 if(w<=0||h<=0||maxW<=0||maxH<=0)return {0,0};
 if(w*maxH>=h*maxW){int dh=h*maxW/w;return {maxW,dh?dh:1};}
 int dw=w*maxH/h;return {dw?dw:1,maxH};
}
// Nearest-neighbor sampling is floor(dst*src/dstSize); the inverse boundary
// is ceil(srcEdge*dstSize/srcSize), including the right/bottom exclusive edge.
inline int scaledEdge(int edge,int src,int dst){return (edge*dst+src-1)/src;}
inline int sourcePixel(int pixel,int src,int dst){return pixel*src/dst;}
inline SpriteSize catSize(uint8_t slot,int w,int h){
 return slot==0?fitSprite(w,h,168,168):slot==1?fitSprite(w,h,75,164):fitSprite(w,h,180,180);
}
// Bounds for each source frame describe differences from its predecessor,
// including the loop boundary. Union all traversed bounds after a skip;
// every pixel outside the union is provably unchanged from the last draw.
struct SpriteRect {int x0,y0,x1,y1;};
inline SpriteRect spriteDirtyBounds(int w,int h,const uint8_t* bounds,uint16_t count,
                                  uint32_t previous,uint32_t current){
 const SpriteRect full={0,0,w,h};
 if(!count||previous==UINT32_MAX||current<previous||current-previous>=count)return full;
 SpriteRect out={0,0,0,0};
 const uint32_t steps=current-previous;
 for(uint32_t i=1;i<=steps;i++){
  const uint8_t* b=bounds+((previous+i)%count)*4;
  if(b[0]==b[2]||b[1]==b[3])continue;
  if(b[0]>b[2]||b[1]>b[3]||b[2]>w||b[3]>h)return full;
  if(out.x0==out.x1){out={b[0],b[1],b[2],b[3]};continue;}
  if(b[0]<out.x0)out.x0=b[0];
  if(b[1]<out.y0)out.y0=b[1];
  if(b[2]>out.x1)out.x1=b[2];
  if(b[3]>out.y1)out.y1=b[3];
 }
 return out;
}
}

