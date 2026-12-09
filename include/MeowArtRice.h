#pragma once
#include <stdint.h>
#include <stddef.h>

namespace MeowArtRice {
// 160-wide RGB565 LE; independent packet parameters, previously decoded neighbors.
// Header: mode bits 0..1, kR bits 2..4, kG bits 5..7; next byte kB.
// LSB-first Rice stream: q zero bits, one bit, then k remainder bits.
inline uint16_t pixel(const uint8_t* image,size_t i){
 return uint16_t(image[i])|(uint16_t(image[i+1])<<8);
}
inline int predict(int l,int u,int ul,unsigned mode){
 if(mode==0)return l;
 if(mode==1)return u;
 int lo=l<u?l:u,hi=l>u?l:u,p=l+u-ul;
 return p<lo?lo:p>hi?hi:p;
}
class Bits {
 const uint8_t* data;size_t total,pos=0;
 public:
 Bits(const uint8_t* d,size_t n):data(d),total(n*8){}
 bool get(unsigned& v){if(pos>=total)return false;v=(data[pos/8]>>(pos%8))&1u;pos++;return true;}
 bool rice(unsigned k,unsigned mask,unsigned& z){
  unsigned q=0,b=0;
  do{if(!get(b))return false;if(!b&&++q>(mask>>k))return false;}while(!b);
  unsigned rem=0;
  for(unsigned j=0;j<k;j++){if(!get(b))return false;rem|=b<<j;}
  z=(q<<k)|rem;return z<=mask;
 }
 bool finish(){if(total-pos>7)return false;unsigned b=0;while(pos<total){get(b);if(b)return false;}return true;}
};
// On rejection, uncommitted output may have changed; caller must not advance
// the accepted offset or expose the image until final CRC verification.
inline bool decode(const uint8_t* in,size_t size,uint8_t* image,size_t capacity,size_t offset,size_t count){
 if(size<3||!count||(offset&1)||(count&1)||offset>capacity||count>capacity-offset)return false;
 unsigned mode=in[0]&3,k[]={unsigned((in[0]>>2)&7),unsigned(in[0]>>5),unsigned(in[1])};
 if(mode>2||k[0]>5||k[1]>5||k[2]>5)return false;
 constexpr unsigned shifts[]={11,5,0},masks[]={31,63,31};
 Bits bits(in+2,size-2);
 for(size_t i=offset;i<offset+count;i+=2){
  bool left=i%320!=0,up=i>=320;
  uint16_t l=left?pixel(image,i-2):0,u=up?pixel(image,i-320):0,ul=left&&up?pixel(image,i-322):0,v=0;
  for(unsigned c=0;c<3;c++){
   unsigned sh=shifts[c],mask=masks[c],z;
   if(!bits.rice(k[c],mask,z))return false;
   int p=predict((l>>sh)&mask,(u>>sh)&mask,(ul>>sh)&mask,mode);
   int delta=(z&1)?-int((z+1)/2):int(z/2);
   v|=uint16_t((unsigned(p+delta)&mask)<<sh);
  }
  image[i]=uint8_t(v);image[i+1]=uint8_t(v>>8);
 }
 return bits.finish();
}
}
