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
}
