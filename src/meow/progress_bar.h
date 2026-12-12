#pragma once
#include <stdint.h>

namespace meow {
namespace ProgressBar {
constexpr int Width=212,Height=8,Left=3,Right=Width-4,Radius=3;
constexpr uint32_t FrameMs=40,CycleMs=2560; // 25 FPS; 12.5 pixels/sec over a 32px wavelength.
constexpr int CenterQ8=896; // 3.5 px
inline int head(uint32_t pos,uint32_t duration){
 if(!duration)return -1; // No fabricated progress for unknown duration.
 if(pos>=duration)return Right;
 return Left+int(uint64_t(pos)*(Right-Left)/duration);
}
struct Clock {
 uint32_t last=0,phaseMs=0,remainder=0;
 bool running=false;
 void reset(uint32_t now,bool play){last=now;phaseMs=remainder=0;running=play;}
 bool update(uint32_t now,bool play){
  uint32_t elapsed=now-last;last=now;
  if(play!=running){running=play;remainder=0;return true;}
  if(!play)return false;
  // Independent of render duration and host seeks. No accumulated deadline
  // drift, and no catch-up burst after a long SPI or serial operation.
  phaseMs=(phaseMs+elapsed%CycleMs)%CycleMs;
  uint64_t total=uint64_t(remainder)+elapsed;
  remainder=uint32_t(total%FrameMs);
  return total>=FrameMs;
 }
 int phaseQ8()const{return int(phaseMs*256/80);}
};
inline int waveCenter(int x,int marker,int phaseQ8,bool running){
 if(!running||marker<0||x>=marker||x<=Left)return CenterQ8;
 // Signed Q8 samples of a gentle 2.25px sine, linearly interpolated.
 static const int16_t sine[32]={0,112,220,320,407,479,532,565,576,565,532,479,407,320,220,112,0,-112,-220,-320,-407,-479,-532,-565,-576,-565,-532,-479,-407,-320,-220,-112};
 unsigned p=unsigned((x*256+8192-phaseQ8)&8191);
 unsigned i=p>>8,f=p&255;
 int wave=(int(sine[i])*(256-int(f))+int(sine[(i+1)&31])*int(f))/256;
 // Taper to the flat rail at both ends, especially at the playhead.
 int taper=x-Left;if(marker-x<taper)taper=marker-x;if(taper>8)taper=8;
 return CenterQ8+wave*taper/8;
}
inline int coverage(int row,int centerQ8){
 // Pixel coverage of a two-pixel-wide stroke, with fractional edge blending.
 int top=row*256-128,bottom=top+256;
 int lo=top>centerQ8-256?top:centerQ8-256;
 int hi=bottom<centerQ8+256?bottom:centerQ8+256;
 return hi>lo?hi-lo:0;
}
inline bool markerPixel(int x,int y,int marker){
 if(marker<0)return false;
 int dx=2*(x-marker),dy=2*y-7;
 return dx*dx+dy*dy<=4*Radius*Radius;
}
struct Span {int x0,x1;};
inline Span redrawSpan(int previous,int current,bool running,bool wasRunning,bool force){
 if(force)return {0,Width};
 if(previous==current&&!running&&!wasRunning)return {0,0};
 if(previous<0&&current<0)return {0,0};
 int lo=previous<current?previous:current,hi=previous>current?previous:current;
 if(running||wasRunning)lo=Left;
 lo-=Radius;if(lo<0)lo=0;
 hi+=Radius+1;if(hi>Width)hi=Width;
 return {lo,hi};
}
}
}
