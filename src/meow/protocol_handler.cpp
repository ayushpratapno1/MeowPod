#include "protocol_handler.h"
#include "serial_transport.h"
#include "state.h"
#include "photo_store.h"
#include "hardware.h"
#include "display.h"
#include "MeowCodec.h"
#include "MeowArtRice.h"

namespace meow {
PhotoStore photo;
namespace {uint32_t rejected=0,offsetErrors=0,hostTimeouts=0;}
namespace {
 DisplayRevision displayState;
 bool subscribed=false;
 void describe(char* out,size_t size,const char* name){
  snprintf(out,size,"%s %lu %u %u %u",name,static_cast<unsigned long>(displayState.revision),
           unsigned(displayState.view),unsigned(displayState.cat),unsigned(displayState.available));
 }
}
void notifyDisplayChange(){
 if(!subscribed||!host.active||!displayState.observe(app))return;
 char line[56];describe(line,sizeof(line),"STATE_CHANGED");sendEvent(line);
}
bool printable(const uint8_t* p,size_t n){for(size_t i=0;i<n;i++)if(p[i]<32||p[i]>126)return false;return true;}
void handlePacket(const MeowLink::Packet& p){
 using namespace MeowLink;
 const uint8_t* d=p.data;const uint16_t n=p.len;
 auto ok=[&](const char* why="DONE"){host.lastSeen=millis();notifyDisplayChange();sendAck(p.seq,true,why);};
 auto err=[&](const char* why){rejected++;if(strcmp(why,"ART_OFFSET")==0)offsetErrors++;sendAck(p.seq,false,why);};
 if(p.type==Hello){
  if(n){err("LENGTH");return;}
  photo.abort();subscribed=false;displayState=DisplayRevision{};
  app.automatic=false;app.demoMode=false;app.demoPlaying=false;host.active=true;beginSerialViewSession(host);clearTrack();if(app.mode==Boot)change(Idle);
  ok(helloCapability());
  return;
 }
 if(p.type==Demo){
  if(n){err("LENGTH");return;}
  photo.abort();host.active=false;clearTrack();app.automatic=true;app.demoMode=true;app.demoPlaying=false;app.step=0;app.service=0;app.pos=84000;change(Boot);app.entered=millis();ui.full=true;ok();return;
 }
 if(!host.active){err("HELLO_REQUIRED");return;}
 switch(p.type){
 case Capabilities:{
  if(n){err("LENGTH");return;}
  char caps[96];
  snprintf(caps,sizeof(caps),"CAPS 1 %u %u %lu 160 160",unsigned(MAX_PAYLOAD),unsigned(maxArtworkWindow()),static_cast<unsigned long>(FeaturePacked|FeatureRice|FeatureResume|FeatureStats|FeatureDisplayed|FeatureView|FeatureState|FeatureCat|FeaturePhoto|FeatureFirmwareInfo));
  ok(caps);return;
 }
 case FirmwareInfo:{
  if(n){err("LENGTH");return;}
#ifdef MEOW_BLE
  ok("FW 0.9.0-beta.2");
#else
  ok("FW 0.8.2");
#endif
  return;
 }
 case LinkStats:{
  if(n){err("LENGTH");return;}
  char report[240];formatLinkStats(report,sizeof(report),rejected,offsetErrors,hostTimeouts);
  ok(report);return;
 }
 case ArtStatus:{
  if(n!=4||!host.hasTrack||!host.wantedArt||u32(d)!=host.wantedArt){err("ART_ID");return;}
  if(artCache.cachedId==host.wantedArt&&!artCache.receivingId){ok("CACHED");return;}
  if(artCache.receivingId!=host.wantedArt){ok("NONE");return;}
  char report[64];
  snprintf(report,sizeof(report),"OFFSET %lu %08lx",static_cast<unsigned long>(artCache.received),static_cast<unsigned long>(artCache.crc^0xffffffffu));
  ok(report);return;
 }
 case GetState:{
  if(n){err("LENGTH");return;}
  subscribed=true;displayState.observe(app);
  char line[56];describe(line,sizeof(line),"STATE");ok(line);return;
 }
 case SetCat:{
  if(n!=1||!selectCat(app,ui,d[0])){err("CAT_FIELDS");return;}
  ok();return;
 }
 case PhotoBegin:{
  // Fixed 120x140 little-endian RGB565. No other geometry is accepted.
  if(n!=12||artCache.receivingId||!photo.begin(u32(d),u32(d+4),u32(d+8),millis())){
   err("PHOTO_BEGIN");return;
  }
  ok();return;
 }
 case PhotoData:{
  if(n<=8||!photo.append(u32(d),u32(d+4),d+8,n-8,millis())){err("PHOTO_OFFSET");return;}
  ok();return;
 }
 case PhotoEnd:{
  if(n!=4||!photo.finish(u32(d))){err("PHOTO_CRC_OR_SIZE");return;}
  app.hasPhoto=true;change(Photo);ui.full=true;
  ok("PHOTO_READY");return;
 }
 case PhotoStatus:{
  if(n){err("LENGTH");return;}
  char report[80];
  snprintf(report,sizeof(report),"PHOTO %lu %lu %lu %u",(unsigned long)photo.active,
           (unsigned long)photo.pending,(unsigned long)photo.offset,
           unsigned(app.mode==Photo&&!ui.full&&photo.drawn));
  ok(report);return;
 }
 case PhotoAbort:{
  if(n!=4||!photo.pending||u32(d)!=photo.pending){err("PHOTO_ID");return;}
  photo.abort();ok();return;
 }
 case PhotoClear:{
  if(n){err("LENGTH");return;}
  photo.clear();app.hasPhoto=false;
  if(app.mode==Photo)change(meow::Idle);
  ok();return;
 }
 case SetView:{
  if(n!=1||d[0]>2){err("VIEW_FIELDS");return;}
  if(d[0]==2&&!photo.active){err("IMAGE_UNAVAILABLE");return;}
  photo.abort();app.automatic=false;
  change(d[0]==2?Photo:(d[0]?Music:meow::Idle));ok();return;
 }
 case Ping:if(n){err("LENGTH");return;}ok();return;
 case MeowLink::Idle:if(n){err("LENGTH");return;}if(app.mode==Photo)clearTrack();else toIdle();ok();return;
 case Track:{
  if(n<22){err("LENGTH");return;}
  uint32_t id=u32(d),art=u32(d+4),dur=u32(d+8),position=u32(d+12);
  uint16_t color=u16(d+16);uint8_t svc=d[18],playing=d[19],tl=d[20],al=d[21];
  if(!id||dur>MAX_DURATION||position>MAX_DURATION||svc>3||playing>1||!tl||tl>120||al>80||n!=22+tl+al||!printable(d+22,tl+al)){err("TRACK_FIELDS");return;}
  bool changed=!host.hasTrack||host.trackId!=id||host.wantedArt!=art||host.duration!=dur||host.service!=svc||liveTheme.art!=color||strlen(host.title)!=tl||memcmp(host.title,d+22,tl)||strlen(host.artist)!=al||memcmp(host.artist,d+22+tl,al);
  if(artCache.receivingId&&artCache.receivingId!=art)cancelArt();
  host.trackId=id;host.wantedArt=art;host.duration=dur;host.service=svc;host.playing=playing;host.hasTrack=true;
  memcpy(host.title,d+22,tl);host.title[tl]=0;memcpy(host.artist,d+22+tl,al);host.artist[al]=0;
  liveTheme.name=serviceNames[svc];liveTheme.accent=serviceColors[svc];liveTheme.art=color;
  liveTheme.bg=mix565(rgb(16,19,28),color,1,5);
  app.pos=dur?min(position,dur):position;firstPlaybackView(app,host,ui,millis());mediaChanged(app,ui,changed);
  ok(art&&artCache.cachedId==art&&!artCache.receivingId?"CACHED":"TRACK");return;
 }
 case State:{
  if(n!=9||!host.hasTrack||u32(d)!=host.trackId||d[8]>1||u32(d+4)>MAX_DURATION){err("STATE_FIELDS");return;}
  uint32_t position=u32(d+4);app.pos=host.duration?min(position,host.duration):position;host.playing=d[8];firstPlaybackView(app,host,ui,millis());ui.progress=true;

  ok();return;
 }
 case ArtBegin:{
  if(photo.pending){err("PHOTO_BUSY");return;}
  if(n!=4||!host.hasTrack||!host.wantedArt||u32(d)!=host.wantedArt){err("ART_ID");return;}
  if(artCache.cachedId==host.wantedArt&&!artCache.receivingId){ok("CACHED");return;}
  artCache.cachedId=0;artCache.receivingId=host.wantedArt;artCache.received=0;artCache.crc=0xffffffffu;ok();return;
 }
 case ArtChunk:{
  if(n<=8||!artCache.receivingId||u32(d)!=artCache.receivingId||u32(d+4)!=artCache.received||size_t(n-8)>ART_SIZE-artCache.received){err("ART_OFFSET");return;}
  memcpy(artCache.bytes+artCache.received,d+8,n-8);artCache.crc=crcUpdate(artCache.crc,d+8,n-8);artCache.received+=n-8;ok();return;
 }
 case ArtPacked:{
  // Decode one independent lossless block using existing shared scratch.
  if(n<=10||!artCache.receivingId||u32(d)!=artCache.receivingId||u32(d+4)!=artCache.received){err("ART_OFFSET");return;}
  uint16_t count=u16(d+8);
  if(!count||count>sizeof(blockScratch)||size_t(count)>ART_SIZE-artCache.received){err("ART_SIZE");return;}
  if(!MeowCodec::decode(d+10,n-10,blockScratch,count)){err("ART_CODEC");return;}
  memcpy(artCache.bytes+artCache.received,blockScratch,count);
  artCache.crc=crcUpdate(artCache.crc,blockScratch,count);artCache.received+=count;ok();return;
 }
 case ArtRice:{
  if(n<=10||!artCache.receivingId||u32(d)!=artCache.receivingId||u32(d+4)!=artCache.received){err("ART_OFFSET");return;}
  uint16_t count=u16(d+8);
  if(!count||count>sizeof(blockScratch)||size_t(count)>ART_SIZE-artCache.received||(artCache.received&1)||(count&1)){err("ART_SIZE");return;}
  if(!MeowArtRice::decode(d+10,n-10,artCache.bytes,ART_SIZE,artCache.received,count)){err("ART_CODEC");return;}
  artCache.crc=crcUpdate(artCache.crc,artCache.bytes+artCache.received,count);artCache.received+=count;ok();return;
 }
 case ArtEnd:{
  if(n!=4||!artCache.receivingId||u32(d)!=artCache.receivingId){err("ART_ID");return;}
  if(artCache.received!=ART_SIZE||(artCache.crc^0xffffffffu)!=artCache.receivingId){cancelArt();if(isMusic(app.mode))ui.full=true;err("ART_CRC_OR_SIZE");return;}
  artCache.cachedId=artCache.receivingId;cancelArt();if(isMusic(app.mode))ui.cover=true;ok("ART_READY");return;
 }
 case ArtAbort:if(n){err("LENGTH");return;}cancelArt();if(isMusic(app.mode))ui.full=true;ok();return;
 default:err("COMMAND");return;
 }
}
void releaseHost(){
 subscribed=false;
 if(host.active){photo.abort();host.active=false;app.automatic=false;clearTrack();}
}
bool checkHostTimeout(){
 const uint32_t now=millis();
 if(photo.pending&&now-photo.lastChunk>HOST_TIMEOUT)photo.abort();
 if(!host.active||now-host.lastSeen<=HOST_TIMEOUT)return false;
 hostTimeouts++;
 releaseHost();
 sendEvent("TIMEOUT");
 return true;
}

} // namespace meow
