#include "MeowCodec.h"
#include "MeowArtRice.h"
#include <algorithm>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <vector>

// Fixture records: op, offset, decoded bytes, encoded bytes (all u32 LE),
// followed by encoded bytes and the exact expected decoded bytes.
static bool read32(std::istream& f,uint32_t& value){
 unsigned char b[4];if(!f.read(reinterpret_cast<char*>(b),4))return false;
 value=uint32_t(b[0])|(uint32_t(b[1])<<8)|(uint32_t(b[2])<<16)|(uint32_t(b[3])<<24);return true;
}
int main(int argc,char** argv){
 if(argc!=2)return 2;
 std::ifstream f(argv[1],std::ios::binary);if(!f)return 2;
 std::vector<uint8_t> image(51200);size_t accepted=0,records=0;
 while(f.peek()!=EOF){
  uint32_t op,offset,count,size;
  if(!read32(f,op)||!read32(f,offset)||!read32(f,count)||!read32(f,size)||count>51200||size>65536)return 2;
  if(op==4){if(offset||count||size)return 2;std::fill(image.begin(),image.end(),0);accepted=0;continue;}
  if(!count||!size||op>3)return 2;
  std::vector<uint8_t> encoded(size),expected(count),out(count);
  if(!f.read(reinterpret_cast<char*>(encoded.data()),size)||!f.read(reinterpret_cast<char*>(expected.data()),count))return 2;
  bool good=false;const uint8_t* decoded=out.data();
  if(op==0)good=MeowCodec::decode(encoded.data(),size,out.data(),count);
  else{
   if(offset!=accepted||offset>image.size()||count>image.size()-offset)return 2;
   if(op==1&&size==count){std::copy(encoded.begin(),encoded.end(),image.begin()+offset);good=true;}
   else if(op==2)good=MeowCodec::decode(encoded.data(),size,image.data()+offset,count);
   else if(op==3)good=MeowArtRice::decode(encoded.data(),size,image.data(),image.size(),offset,count);
   decoded=image.data()+offset;accepted+=count;
  }
  if(!good||!std::equal(expected.begin(),expected.end(),decoded)){
   std::cerr<<"Mismatch at fixture "<<records<<" op="<<op<<" offset="<<offset<<"\n";return 1;
  }
  ++records;
 }
 if(!records)return 2;
 std::cout<<"C++ decoder verified "<<records<<" byte-exact records\n";
}
