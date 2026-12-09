#include "MeowLink.h"
#include "MeowCodec.h"
#include "MeowArtRice.h"
#include <cassert>
#include <cstdio>
#include <vector>

static uint32_t state=0xa27f91c3u;
static uint32_t random32(){state^=state<<13;state^=state>>17;state^=state<<5;return state;}
static std::vector<uint8_t> packet(uint16_t seq,const std::vector<uint8_t>& payload){
 std::vector<uint8_t> b={'M','P',1,MeowLink::Track,uint8_t(seq),uint8_t(seq>>8),uint8_t(payload.size()),uint8_t(payload.size()>>8)};
 b.insert(b.end(),payload.begin(),payload.end());
 uint32_t crc=MeowLink::crc32(b.data()+2,b.size()-2);
 for(unsigned i=0;i<4;i++)b.push_back(uint8_t(crc>>(8*i)));
 return b;
}
int main(){
 MeowLink::Parser parser;uint32_t now=UINT32_MAX-3000;unsigned accepted=0,rejected=0;
 auto error=[&](uint16_t,const char*){++rejected;};
 auto discard=[&](const MeowLink::Packet& p){assert(p.len<=MeowLink::MAX_PAYLOAD);};
 for(unsigned i=0;i<2000;i++){
  // Random stream, including accidental magic and headers. Advance a timeout
  // before known frames so corrupted lengths cannot absorb the next test.
  for(unsigned n=random32()%800;n;n--)parser.feed(uint8_t(random32()),now++,discard,error);
  now+=1600;parser.tick(now);
  std::vector<uint8_t> payload(random32()%521);
  for(auto& b:payload)b=uint8_t(random32());
  auto wire=packet(uint16_t(i),payload);
  auto valid=[&](const MeowLink::Packet& p){
   assert(p.seq==uint16_t(i)&&p.type==MeowLink::Track&&p.len==payload.size());
   for(size_t j=0;j<payload.size();j++)assert(p.data[j]==payload[j]);
   ++accepted;
  };
  auto corrupted=wire;corrupted.back()^=1;
  unsigned before=accepted,errBefore=rejected;
  for(auto b:corrupted)parser.feed(b,now++,valid,error);
  assert(accepted==before&&rejected==errBefore+1);
  for(auto b:wire)parser.feed(b,now++,valid,error);
  assert(accepted==before+1);
  // Truncated frame, arbitrary split and timeout recovery.
  size_t partial=1+random32()%(wire.size()-1);
  for(size_t j=0;j<partial;j++)parser.feed(wire[j],now++,valid,error);
  now+=1600;parser.tick(now);
  for(auto b:wire)parser.feed(b,now++,valid,error);
  assert(accepted==before+2);
  // Malformed codec inputs must remain bounded even when rejected.
  std::vector<uint8_t> noise(1+random32()%520),out(2560);
  for(auto& b:noise)b=uint8_t(random32());
  noise[0]=uint8_t(random32()%4);
  MeowCodec::decode(noise.data(),noise.size(),out.data(),1+random32()%out.size());
  MeowArtRice::decode(noise.data(),noise.size(),out.data(),out.size(),0,2*(1+random32()%1280));
 }
 assert(accepted==4000);
 std::printf("Fuzz regression: %u known valid frames, %u rejected frames, 2000 malformed codec cases\n",accepted,rejected);
}
