#include "../src/meow/state.h"
#include "../src/meow/sprite_scale.h"
#include <cassert>
#include <cstdio>
using namespace meow;
int main(){
 AppState a;HostState h;UiFlags flags;
 assert(a.mode==Boot&&!a.automatic&&!a.demoMode&&flags.full);
 transition(a,flags,Idle,5);
 assert(a.mode==Idle&&a.entered==5&&flags.full);
 flags.full=false;mediaChanged(a,flags,true);
 assert(a.mode==Idle&&!flags.full&&!flags.progress);
 h.active=h.hasTrack=h.playing=true;h.duration=1000;a.pos=100;
 advancePlayback(a,h,200);assert(a.pos==300&&playbackRunning(a,h)&&a.mode==Idle);
 transition(a,flags,Music,10);assert(flags.full&&a.mode==Music);
 flags.full=false;h.playing=false;mediaChanged(a,flags,false);
 assert(!flags.full&&flags.progress&&a.mode==Music);
 advancePlayback(a,h,200);assert(a.pos==300&&!playbackRunning(a,h));
 h.playing=true;mediaChanged(a,flags,true);
 assert(flags.full&&a.mode==Music);
 advancePlayback(a,h,1000);assert(a.pos==1000&&!playbackRunning(a,h));
 h.duration=0;a.pos=MAX_DURATION-1;
 advancePlayback(a,h,100);assert(a.pos==MAX_DURATION);
 h.active=false;a.demoMode=a.demoPlaying=true;a.pos=DEMO_DURATION-1;
 advancePlayback(a,h,2);assert(a.pos==1);
 a.demoPlaying=false;advancePlayback(a,h,100);assert(a.pos==1);
 transition(a,flags,Idle,20);assert(a.mode==Idle);
 static_assert(ART_SIZE==51200,"art size");
 static_assert(sizeof(ArtCache)<=ART_SIZE+16,"single artwork cache");
 const auto scuba=catSize(0,120,120),banana=catSize(1,75,164),happy=catSize(2,96,96);
 assert(scuba.w==168&&scuba.h==168);
 assert(banana.w==75&&banana.h==164);
 assert(happy.w==180&&happy.h==180);
 for(int slot=0;slot<3;slot++)for(int w=1;w<=160;w++)for(int h=1;h<=164;h++){
  auto size=catSize(slot,w,h);
  assert(size.w>0&&size.h>0&&size.w<=180&&size.h<=180);
  assert(scaledEdge(w,w,size.w)==size.w&&scaledEdge(h,h,size.h)==size.h);
 }
 for(int src=1;src<=164;src++)for(int dst=1;dst<=180;dst++){
  for(int x=0;x<dst;x++){
   int s=sourcePixel(x,src,dst);
   assert(s>=0&&s<src);
   assert(scaledEdge(s,src,dst)<=x&&x<scaledEdge(s+1,src,dst));
  }
 }
 puts("Display mode, playback clock and sprite scaling tests passed");
}
