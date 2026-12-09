#include "MeowCodec.h"
#include <assert.h>
#include <stdio.h>
int main(){
 uint8_t out[300]={};
 const uint8_t raw[]={0,1,2,3};assert(MeowCodec::decode(raw,sizeof(raw),out,3)&&out[2]==3);
 const uint8_t rle[]={1,0,7,0x82,9};assert(MeowCodec::decode(rle,sizeof(rle),out,4)&&out[0]==7&&out[3]==9);
 const uint8_t repeat[]={2,0x15,42,1,0,0};assert(MeowCodec::decode(repeat,sizeof(repeat),out,10));for(int i=0;i<10;i++)assert(out[i]==42);
 const uint8_t overlap[]={2,0x24,4,5,2,0,0};assert(MeowCodec::decode(overlap,sizeof(overlap),out,10));for(int i=0;i<10;i++)assert(out[i]==4+i%2);
 const uint8_t ext[]={2,0x1f,3,1,0,255,0,0};assert(MeowCodec::decode(ext,sizeof(ext),out,275));for(int i=0;i<275;i++)assert(out[i]==3);
 assert(!MeowCodec::decode(raw,sizeof(raw),out,2));assert(!MeowCodec::decode(overlap,sizeof(overlap)-2,out,10));
 const uint8_t bad[]={2,0,0,0};assert(!MeowCodec::decode(bad,sizeof(bad),out,4));
 puts("codec tests passed");
}
