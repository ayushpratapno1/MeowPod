#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
namespace MeowLink {
constexpr uint8_t VERSION=1;
constexpr size_t MAX_PAYLOAD=520;
enum Command:uint8_t {Hello=1,Track=2,State=3,ArtBegin=4,ArtChunk=5,ArtEnd=6,Idle=7,Demo=8,Ping=9,ArtAbort=10,ArtPacked=11,ArtRice=12,Capabilities=13,ArtStatus=14,LinkStats=15,SetView=16,GetState=17,SetCat=18,PhotoBegin=19,PhotoData=20,PhotoEnd=21,PhotoStatus=22,PhotoAbort=23,PhotoClear=24,FirmwareInfo=25};
enum Feature:uint32_t {FeaturePacked=1,FeatureRice=2,FeatureResume=4,FeatureStats=8,FeatureDisplayed=16,FeatureView=32,FeatureState=64,FeatureCat=128,FeaturePhoto=256,FeatureFirmwareInfo=512};
inline uint16_t u16(const uint8_t* p){return uint16_t(p[0])|(uint16_t(p[1])<<8);}
inline uint32_t u32(const uint8_t* p){return uint32_t(p[0])|(uint32_t(p[1])<<8)|(uint32_t(p[2])<<16)|(uint32_t(p[3])<<24);}
inline uint32_t crcUpdate(uint32_t crc,const uint8_t* p,size_t n){
 while(n--){crc^=*p++;for(int i=0;i<8;i++)crc=(crc>>1)^(0xedb88320u&uint32_t(0-int32_t(crc&1)));}
 return crc;
}
inline uint32_t crc32(const uint8_t* p,size_t n){return crcUpdate(0xffffffffu,p,n)^0xffffffffu;}
struct Packet{uint8_t type;uint16_t seq,len;const uint8_t* data;};
struct ParserStats {uint32_t bytes=0,valid=0,headerErrors=0,crcErrors=0,timeouts=0,noise=0;};
class Parser{
 uint8_t buf[6+MAX_PAYLOAD+4]{};
 uint16_t used=0,need=0;
 uint8_t stage=0;
 uint32_t last=0;
 public:
 ParserStats stats;
 void reset(){stage=0;used=need=0;}
 void tick(uint32_t now){if(stage&&now-last>1500){stats.timeouts++;reset();}}
 template<class Handler,class Error> void feed(uint8_t b,uint32_t now,Handler handle,Error error){
  tick(now);last=now;stats.bytes++;
  if(stage==0){if(b=='M')stage=1;else stats.noise++;return;}
  if(stage==1){if(b=='P'){stage=2;used=0;}else{stats.noise+=b=='M'?1:2;stage=(b=='M'?1:0);}return;}
  buf[used++]=b;
  if(used==6){
   uint16_t len=u16(buf+4);
   if(buf[0]!=VERSION||len>MAX_PAYLOAD){stats.headerErrors++;error(u16(buf+2),"HEADER");reset();return;}
   need=6+len+4;
  }
  if(need&&used==need){
   uint16_t len=u16(buf+4),seq=u16(buf+2);
   if(crc32(buf,6+len)==u32(buf+6+len)){stats.valid++;handle(Packet{buf[1],seq,len,buf+6});}
   else{stats.crcErrors++;error(seq,"CRC");}
   reset();
  }
 }
};
}
