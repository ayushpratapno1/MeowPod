#include "ui_idle.h"
#include "sprite_scale.h"
#include "display.h"
#include "hardware.h"
#include "perf_stats.h"
#include "MeowCodec.h"
#include "animations/MemeSprites.h"

namespace meow {
namespace {
uint32_t palettePairs[256];
uint32_t spriteEnds[95];
uint32_t spriteEpoch=0,spriteLoopMs=0,lastOrdinal=UINT32_MAX;
bool spriteFault=false;
}
// Precomputed dirty bounds are valid only for the immediately preceding source frame.
bool drawSprite(const MeowSprites::Sprite& sp,uint16_t frame,bool sequential){
 uint32_t started=micros(),transferUs=0;
 Rect r={0,0,sp.w,sp.h};
 if(sequential){const uint8_t* b=sp.bounds+frame*4;r={b[0],b[1],b[2],b[3]};}
 auto& st=perf.cats[app.cat];
 if(r.x0==r.x1||r.y0==r.y1){st.frames++;perf.frames++;return true;}
 const int pitch=sp.w*sp.bits/8;
 const int blockCount=(sp.h+31)/32;
 const auto size=catSize(app.cat,sp.w,sp.h);
 const int dx0=scaledEdge(r.x0,sp.w,size.w),dx1=scaledEdge(r.x1,sp.w,size.w);
 const int dy0=scaledEdge(r.y0,sp.h,size.h),dy1=scaledEdge(r.y1,sp.h,size.h);
 const int bw=dx1-dx0;
 if(!bw||dy0==dy1){st.frames++;perf.frames++;return true;}
 const bool scaled=size.w!=sp.w||size.h!=sp.h;
 // Precompute x sampling once per dirty rect. 180 bytes on the stack,
 // no extra framebuffer or persistent sprite storage.
 uint8_t xmap[180];
 if(scaled)for(int x=0;x<bw;x++)xmap[x]=sourcePixel(dx0+x,sp.w,size.w);
 const int top=app.cat==1?50+(164-size.h)/2:132-size.h/2;
 bool ok=true;tft.startWrite();tft.setAddrWindow((W-size.w)/2+dx0,top+dy0,bw,dy1-dy0);
 for(int by=r.y0/32;by<=(r.y1-1)/32;by++){
  int y0=by*32,blockRows=min(32,int(sp.h)-y0),index=frame*blockCount+by;
  int from=max(dy0,scaledEdge(y0,sp.h,size.h));
  int to=min(dy1,scaledEdge(y0+blockRows,sp.h,size.h));
  if(from>=to)continue;
  uint32_t begin=sp.offsets[index],end=sp.offsets[index+1];
  if(!MeowCodec::decode(sp.data+begin,end-begin,blockScratch,blockRows*pitch)){ok=false;break;}
  for(int row=from;row<to;){
   int rows=min(8,to-row);
   for(int j=0;j<rows;j++){
    int sy=scaled?sourcePixel(row+j,sp.h,size.h):row+j;
    const uint8_t* p=blockScratch+(sy-y0)*pitch;
    uint16_t* d=stripe+j*bw;
    if(scaled){
     if(j&&sy==sourcePixel(row+j-1,sp.h,size.h)){memcpy(d,d-bw,bw*2);continue;}
     if(sp.bits==4)for(int k=0;k<bw;k++){int sx=xmap[k];d[k]=sp.palette[(p[sx/2]>>(sx&1?0:4))&15];}
     else for(int k=0;k<bw;k++)d[k]=sp.palette[p[xmap[k]]];
    }else if(sp.bits==4){
     p+=r.x0/2;
     for(int k=0;k<bw/2;k++){uint32_t pair=palettePairs[p[k]];memcpy(d+2*k,&pair,4);}
    }else{p+=r.x0;for(int k=0;k<bw;k++)d[k]=sp.palette[p[k]];}
   }
   uint32_t t=micros();tft.writePixels(stripe,rows*bw,true,false);transferUs+=micros()-t;row+=rows;
  }
 }
 tft.endWrite();
 if(!ok){Serial.println("WARN: invalid sprite block");return false;}
 uint32_t elapsed=micros()-started,bytes=uint32_t(bw)*(dy1-dy0)*2;
 perf.frames++;perf.catDrawUs+=elapsed-transferUs;perf.catTransferUs+=transferUs;perf.catBytes+=bytes;if(elapsed>perf.maxCatUs)perf.maxCatUs=elapsed;
 st.frames++;st.wire++;st.draw+=elapsed-transferUs;st.spi+=transferUs;st.bytes+=bytes;if(elapsed>st.maxUs)st.maxUs=elapsed;
 return true;
}
void spriteTick(uint32_t now){
 if(!spriteLoopMs||spriteFault)return;
 const auto& sp=MeowSprites::get(app.cat);
 uint32_t elapsed=now-spriteEpoch,phase=elapsed%spriteLoopMs;
 uint16_t low=0,high=sp.count;
 while(low<high){uint16_t mid=(low+high)/2;if(phase<spriteEnds[mid])high=mid;else low=mid+1;}
 uint16_t frame=low;uint32_t ordinal=(elapsed/spriteLoopMs)*sp.count+frame;
 if(ordinal==lastOrdinal)return;
 bool sequential=lastOrdinal!=UINT32_MAX&&ordinal==lastOrdinal+1;
 if(lastOrdinal!=UINT32_MAX&&ordinal>lastOrdinal+1)perf.cats[app.cat].skips+=ordinal-lastOrdinal-1;
 if(drawSprite(sp,frame,sequential))lastOrdinal=ordinal;else spriteFault=true;
}
void idle(){
 background(rgb(31,26,53));textAt(14,12,"MEOWPOD",rgb(195,178,245),2);
 center(239,app.cat==0?"SCUBA CAT":app.cat==1?"BANANA CAT":"HAPPY DANCE",WHITE,2);
 center(262,"IDLE MODE",MUTED,1);
 const auto& sp=MeowSprites::get(app.cat);
 spriteLoopMs=0;spriteFault=false;
 if(sp.count>sizeof(spriteEnds)/sizeof(spriteEnds[0])){spriteFault=true;return;}
 for(uint16_t i=0;i<sp.count;i++){spriteLoopMs+=sp.ms[i];spriteEnds[i]=spriteLoopMs;}
 if(sp.bits==4)for(unsigned i=0;i<256;i++)palettePairs[i]=uint32_t(sp.palette[i>>4])|(uint32_t(sp.palette[i&15])<<16);
 spriteEpoch=millis();lastOrdinal=UINT32_MAX;spriteTick(spriteEpoch);
}

} // namespace meow
