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
inline int waveCenterQ8(int xQ8,int marker,int phaseQ8,bool running){
 if(!running||marker<0||xQ8>=marker*256||xQ8<=Left*256)return CenterQ8;
 // Signed Q8 samples of a gentle 2.25px sine, linearly interpolated.
 static const int16_t sine[32]={0,112,220,320,407,479,532,565,576,565,532,479,407,320,220,112,0,-112,-220,-320,-407,-479,-532,-565,-576,-565,-532,-479,-407,-320,-220,-112};
 unsigned p=unsigned(xQ8+8192-phaseQ8)&8191;
 unsigned i=p>>8,f=p&255;
 int wave=(int(sine[i])*(256-int(f))+int(sine[(i+1)&31])*int(f))/256;
 // Taper to the flat rail at both ends, especially at the playhead.
 int taper=xQ8-Left*256;if(marker*256-xQ8<taper)taper=marker*256-xQ8;if(taper>8*256)taper=8*256;
 return CenterQ8+wave*taper/(8*256);
}
inline int waveCenter(int x,int marker,int phaseQ8,bool running){
 return waveCenterQ8(x*256,marker,phaseQ8,running);
}
inline int coverage(int row,int centerQ8,int halfWidthQ8=256){
 // Pixel coverage of a two-pixel-wide stroke, with fractional edge blending.
 int top=row*256-128,bottom=top+256;
 int lo=top>centerQ8-halfWidthQ8?top:centerQ8-halfWidthQ8;
 int hi=bottom<centerQ8+halfWidthQ8?bottom:centerQ8+halfWidthQ8;
 return hi>lo?hi-lo:0;
}
// Four horizontal subpixel samples integrate the actual sloped stroke.
// A gently tapered 2.5px core keeps crests and troughs legible in RGB565.
// Straight rail/paused rendering retains its original exact 2px width.
struct WaveColumn {
 int centers[4];
 int halfWidth;
};
inline WaveColumn sampleWave(int x,int marker,int phaseQ8){
 WaveColumn c;
 for(int i=0;i<4;i++)c.centers[i]=waveCenterQ8(x*256-96+64*i,marker,phaseQ8,true);
 int taper=x-Left;
 if(marker-x<taper){taper=marker-x;}
 if(taper<0){taper=0;}
 if(taper>8){taper=8;}
 c.halfWidth=256+8*taper;
 return c;
}
inline int waveCoverage(int row,const WaveColumn& c){
 int sum=0;
 for(int i=0;i<4;i++)sum+=coverage(row,c.centers[i],c.halfWidth);
 return (sum+2)/4;
}
inline uint16_t blend565Rounded(uint16_t bg,uint16_t fg,int alpha){
 if(alpha<=0)return bg;
 if(alpha>=256)return fg;
 const int inv=256-alpha;
 const int r=(((bg>>11)&31)*inv+((fg>>11)&31)*alpha+128)>>8;
 const int g=(((bg>>5)&63)*inv+((fg>>5)&63)*alpha+128)>>8;
 const int b=((bg&31)*inv+(fg&31)*alpha+128)>>8;
 return uint16_t((r<<11)|(g<<5)|b);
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
