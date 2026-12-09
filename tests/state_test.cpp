#include "../src/meow/state.h"
#include <cassert>
#include <cstdio>
using namespace meow;
int main(){
 AppState a;HostState h;UiFlags flags;
 assert(a.mode==Boot&&a.automatic&&a.pos==84000&&flags.full);
 transition(a,flags,Idle,5);
 assert(a.mode==Idle&&a.entered==5&&flags.full);
 flags.full=false;transition(a,flags,Playing,10);
 assert(flags.full&&!flags.icon);
 flags.full=false;transition(a,flags,Paused,15);
 assert(!flags.full&&flags.icon&&a.mode==Paused&&a.entered==15);
 flags=UiFlags{};flags.full=false;transition(a,flags,Idle,20);
 assert(flags.full);
 h.active=h.hasTrack=h.playing=true;h.duration=1000;a.pos=900;
 advancePlayback(a,h,200);assert(a.pos==1000);
 h.playing=false;advancePlayback(a,h,200);assert(a.pos==1000);
 h.playing=true;h.duration=0;a.pos=MAX_DURATION-1;
 advancePlayback(a,h,100);assert(a.pos==MAX_DURATION);
 h.active=false;a.mode=Playing;a.pos=DEMO_DURATION-1;
 advancePlayback(a,h,2);assert(a.pos==1);
 a.mode=Paused;advancePlayback(a,h,100);assert(a.pos==1);
 flags.full=true;flags.icon=false;transition(a,flags,Playing,UINT32_MAX);
 assert(flags.full&&!flags.icon&&a.entered==UINT32_MAX);
 static_assert(ART_SIZE==51200,"art size");
 static_assert(sizeof(ArtCache)<=ART_SIZE+16,"single artwork cache");
 puts("State transition and playback clock tests passed");
}
