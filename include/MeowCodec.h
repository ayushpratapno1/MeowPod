#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string.h>
// Independent block: 0=raw, 1=PackBits, 2=LZ token stream. Input is memory-mapped flash on ESP32.
namespace MeowCodec {
inline bool length(const uint8_t*& p,const uint8_t* end,size_t& n){
 if(n!=15)return true;
 uint8_t b;do{if(p==end)return false;b=*p++;n+=b;}while(b==255);return true;
}
inline bool decode(const uint8_t* p,size_t size,uint8_t* out,size_t expected){
 if(!size)return false;
 const uint8_t* end=p+size;const uint8_t kind=*p++;
 uint8_t* q=out;uint8_t* limit=out+expected;
 if(kind==0){if(size-1!=expected)return false;memcpy(out,p,expected);return true;}
 if(kind==1){
  while(p<end){uint8_t c=*p++;size_t n=(c&127)+1;if(n>size_t(limit-q))return false;
   if(c&128){if(p==end)return false;memset(q,*p++,n);}else{if(n>size_t(end-p))return false;memcpy(q,p,n);p+=n;}q+=n;
  }return q==limit;
 }
 if(kind!=2)return false;
 while(p<end){
  uint8_t token=*p++;size_t n=token>>4;if(!length(p,end,n)||n>size_t(end-p)||n>size_t(limit-q))return false;
  memcpy(q,p,n);q+=n;p+=n;if(p==end)return q==limit;
  if(end-p<2){return false;}
  const size_t distance=p[0]|(size_t(p[1])<<8);
  p+=2;
  if(!distance||distance>size_t(q-out))return false;
  n=token&15;if(!length(p,end,n))return false;n+=4;if(n>size_t(limit-q))return false;
  if(distance==1){memset(q,q[-1],n);q+=n;}
  else if(distance>=n){memcpy(q,q-distance,n);q+=n;}
  else{while(n){size_t chunk=n<distance?n:distance;memcpy(q,q-distance,chunk);q+=chunk;n-=chunk;}}
 }return q==limit;
}
}
