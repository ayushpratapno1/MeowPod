#include "../src/meow/state.h"
#include "../src/meow/sprite_scale.h"
#include "../src/meow/progress_bar.h"
#include <cassert>
#include <cstdio>
using namespace meow;
int main(){
 {
  DisplayRevision r;
  AppState pod;UiFlags f;
  pod.mode=Idle;f.full=false;
  assert(r.observe(pod)&&r.revision==1&&!r.observe(pod));
  assert(!selectCat(pod,f,3)&&!f.full&&!r.observe(pod));
  assert(selectCat(pod,f,2)&&f.full&&r.observe(pod)&&r.cat==2);
  pod.mode=Music;f.full=false;
  assert(selectCat(pod,f,1)&&!f.full&&r.observe(pod)&&r.view==1);
  assert(pod.mode==Music&&r.revision==3);
 }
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
 // The first playing TRACK or STATE consumes the one-shot switch.
 AppState v;HostState session;UiFlags vf;
 transition(v,vf,Idle,1);vf.full=false;
 beginSerialViewSession(session);assert(session.firstPlaybackPending);
 session.active=true;session.hasTrack=true;session.duration=1000;v.pos=0;
 firstPlaybackView(v,session,vf,2);assert(v.mode==Idle&&session.firstPlaybackPending&&!vf.full);
 session.playing=true;firstPlaybackView(v,session,vf,3);
 assert(v.mode==Music&&!session.firstPlaybackPending&&vf.full);
 transition(v,vf,Idle,4);vf.full=false;
 firstPlaybackView(v,session,vf,5);assert(v.mode==Idle&&!vf.full);
 session.active=false;firstPlaybackView(v,session,vf,6);
 session.active=true;beginSerialViewSession(session);firstPlaybackView(v,session,vf,7);
 assert(v.mode==Idle&&!session.firstPlaybackPending&&!vf.full);
 // A new real pairing re-arms it. If already in Music, consume without redraw.
 armFirstPlayback(session);transition(v,vf,Music,8);vf.full=false;
 firstPlaybackView(v,session,vf,9);assert(!session.firstPlaybackPending&&!vf.full);
 transition(v,vf,Idle,10);vf.full=false;armFirstPlayback(session);v.pos=1000;
 firstPlaybackView(v,session,vf,11);assert(v.mode==Idle&&session.firstPlaybackPending);
 v.pos=0;firstPlaybackView(v,session,vf,12);assert(v.mode==Music&&!session.firstPlaybackPending);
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
 // Dirty bounds union: including empty frames and loop wrap.
 const uint8_t bounds[]={2,2,4,4, 6,1,8,3, 0,0,0,0, 4,6,10,8};
 auto dr=spriteDirtyBounds(12,12,bounds,4,UINT32_MAX,0);
 assert(dr.x0==0&&dr.y0==0&&dr.x1==12&&dr.y1==12);
 dr=spriteDirtyBounds(12,12,bounds,4,0,1);
 assert(dr.x0==6&&dr.y0==1&&dr.x1==8&&dr.y1==3);
 dr=spriteDirtyBounds(12,12,bounds,4,0,3);
 assert(dr.x0==4&&dr.y0==1&&dr.x1==10&&dr.y1==8);
 dr=spriteDirtyBounds(12,12,bounds,4,3,5);
 assert(dr.x0==2&&dr.y0==1&&dr.x1==8&&dr.y1==4);
 dr=spriteDirtyBounds(12,12,bounds,4,1,2);
 assert(dr.x0==dr.x1&&dr.y0==dr.y1);
 dr=spriteDirtyBounds(12,12,bounds,4,3,7);
 assert(dr.x0==0&&dr.y0==0&&dr.x1==12&&dr.y1==12);
 dr=spriteDirtyBounds(12,12,bounds,4,UINT32_MAX-1,0);
 assert(dr.x1==12&&dr.y1==12);
 // Exhaustively compare synthetic frame differences against the union.
 const uint8_t pixels[4][4]={{0,1,0,0},{0,1,1,0},{0,1,1,0},{1,0,1,0}};
 const uint8_t oneRowBounds[]={0,0,3,1, 2,0,3,1, 0,0,0,0, 0,0,2,1};
 for(uint32_t start=0;start<8;start++)for(uint32_t end=start+1;end<start+8;end++){
  auto region=spriteDirtyBounds(4,1,oneRowBounds,4,start,end);
  for(int x=0;x<4;x++)if(pixels[start%4][x]!=pixels[end%4][x])
   assert(x>=region.x0&&x<region.x1&&region.y0==0&&region.y1==1);
 }
 // Progress geometry and frame pacing, independent of Arduino/SPI.
 namespace pb=meow::ProgressBar;
 assert(pb::head(0,1000)==pb::Left);
 assert(pb::head(1000,1000)==pb::Right&&pb::head(2000,1000)==pb::Right);
 assert(pb::head(100,0)==-1);
 int previous=pb::Left;
 for(uint32_t t=0;t<=10000;t++){
  int x=pb::head(t,10000);assert(x>=previous&&x<=pb::Right);previous=x;
 }
 pb::Clock clock;clock.reset(100,true);
 assert(!clock.update(139,true));assert(clock.update(140,true));
 assert(clock.phaseQ8()==128);
 assert(clock.update(200,true));assert(clock.remainder==20);
 assert(clock.update(220,true));assert(clock.remainder==0);
 assert(clock.phaseQ8()==384);
 assert(clock.update(2660,true));assert(clock.phaseQ8()==0);
 assert(clock.update(2670,false));assert(!clock.update(3000,false));
 assert(clock.phaseQ8()==0);assert(clock.update(3010,true));
 assert(!clock.update(3049,true));assert(clock.update(3050,true));
 clock.reset(UINT32_MAX-19,true);
 assert(clock.update(20,true)&&clock.phaseQ8()==128);
 for(int phase=0;phase<8192;phase+=113)for(int marker=pb::Left;marker<=pb::Right;marker++){
  for(int x=0;x<pb::Width;x++){
   int center=pb::waveCenter(x,marker,phase,true);
   assert(center>=pb::CenterQ8-576&&center<=pb::CenterQ8+576);
   if(x>=marker||x<=pb::Left)assert(center==pb::CenterQ8);
   assert(pb::waveCenter(x,marker,phase,false)==pb::CenterQ8);
   int sum=0;for(int y=0;y<pb::Height;y++)sum+=pb::coverage(y,center);
   assert(sum==512);
  }
 }
 // Verify AA integrates the stroke without clipping or invalid alpha.
 for(int phase=0;phase<8192;phase+=137){
  for(int marker=pb::Left+1;marker<=pb::Right;marker+=7){
   for(int x=pb::Left+1;x<marker;x++){
    auto col=pb::sampleWave(x,marker,phase);
    int sum=0,maxAlpha=0;
    for(int y=0;y<pb::Height;y++){
     int alpha=pb::waveCoverage(y,col);assert(alpha>=0&&alpha<=256);
     sum+=alpha;if(alpha>maxAlpha)maxAlpha=alpha;
    }
    assert(sum>=2*col.halfWidth-4&&sum<=2*col.halfWidth+4);
    assert(maxAlpha>=240);
   }
  }
 }
 assert(pb::blend565Rounded(0,0xffff,0)==0);
 assert(pb::blend565Rounded(0,0xffff,256)==0xffff);
 assert(pb::blend565Rounded(0,0xffff,128)==0x8410);
 assert(pb::markerPixel(pb::Left,3,pb::Left));
 assert(!pb::markerPixel(pb::Left,0,pb::Left));
 assert(!pb::markerPixel(0,3,-1));
 auto full=pb::redrawSpan(-1,100,true,false,true);
 assert(full.x0==0&&full.x1==pb::Width);
 auto playing=pb::redrawSpan(100,101,true,true,false);
 assert(playing.x0==0&&playing.x1==105);
 auto seek=pb::redrawSpan(180,30,false,true,false);
 assert(seek.x0==0&&seek.x1==184);
 auto paused=pb::redrawSpan(100,100,false,false,false);
 assert(paused.x0==paused.x1);
 puts("Display mode, playback clock, sprite scaling and progress bar tests passed");
}
