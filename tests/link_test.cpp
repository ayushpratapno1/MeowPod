#include "MeowLink.h"
#include <assert.h>
#include <stdio.h>
#include <vector>
using namespace MeowLink;
static std::vector<uint8_t> make(uint8_t type,uint16_t seq,const std::vector<uint8_t>& payload){
 std::vector<uint8_t> b={'M','P',1,type,uint8_t(seq),uint8_t(seq>>8),uint8_t(payload.size()),uint8_t(payload.size()>>8)};
 b.insert(b.end(),payload.begin(),payload.end());uint32_t crc=crc32(b.data()+2,b.size()-2);
 for(int i=0;i<4;i++){
  b.push_back(uint8_t(crc>>(8*i)));
 }
 return b;
}
int main(){
 const uint8_t check[]="123456789";assert(crc32(check,9)==0xcbf43926u);
 Parser parser;int good=0,bad=0;uint32_t now=0;
 auto handler=[&](const Packet& p){assert(p.seq==42&&p.type==Track&&p.len==520);for(int i=0;i<520;i++)assert(p.data[i]==uint8_t(i));good++;};
 auto error=[&](uint16_t seq,const char*){assert(seq==42);bad++;};
 std::vector<uint8_t> data(520);for(int i=0;i<520;i++)data[i]=uint8_t(i);auto b=make(Track,42,data);
 auto send=[&](const std::vector<uint8_t>& v){for(auto x:v)parser.feed(x,now++,handler,error);};
 send(b);assert(good==1&&bad==0);
 auto corrupt=b;corrupt.back()^=1;send(corrupt);assert(good==1&&bad==1);send(b);assert(good==2);
 send({77,80,1,2,42,0,255,255});assert(bad==2);send(b);assert(good==3);
 send({77,80,1,2,42});now+=1600;send(b);assert(good==4);
 assert(parser.stats.valid==4&&parser.stats.crcErrors==1&&parser.stats.headerErrors==1&&parser.stats.timeouts==1);
 send({0,1,77,77,0});assert(parser.stats.noise>=5);
 // A disconnect at any byte must not affect the next peer, even if the
 // sequence number is reused immediately and no parser timeout has elapsed.
 for(size_t cut=1;cut<b.size();++cut){
  parser.reset();
  for(size_t i=0;i<cut;++i)parser.feed(b[i],now++,handler,error);
  parser.reset();
  send(b);
  assert(good==4+int(cut)&&bad==2);
 }
 puts("MeowLink parser tests passed");
}
