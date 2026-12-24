#pragma once
#include "photo_probe.h"

namespace meow {
// Only the verified slot is selectable. Both slots live in zero-initialized RAM.
struct PhotoStore {
    using Frame = uint16_t[photo_probe::Pixels];
    photo_probe::Buffers frames;
    uint32_t active=0, pending=0, offset=0, crc=0, expected=0, lastChunk=0;
    bool reversed=false, drawn=false;
    Frame& front() {return reversed ? frames.incoming : frames.current;}
    Frame& back() {return reversed ? frames.current : frames.incoming;}

    void abort() {
        if(pending) memset(back(),0,sizeof(Frame));
        pending=offset=crc=expected=0;
    }
    void clear() {
        abort();
        memset(front(),0,sizeof(Frame));
        active=0;drawn=false;
    }
    bool begin(uint32_t id,uint32_t size,uint32_t checksum,uint32_t now) {
        if(!id || id==active || pending || size!=sizeof(Frame))return false;
        pending=id;offset=0;expected=checksum;crc=0xffffffffu;lastChunk=now;
        return true;
    }
    bool append(uint32_t id,uint32_t pos,const uint8_t* data,size_t count,uint32_t now) {
        if(!pending || id!=pending || pos!=offset || !count || (count&1) ||
           count>photo_probe::Chunk || count>sizeof(Frame)-offset)return false;
        memcpy(reinterpret_cast<uint8_t*>(back())+offset,data,count);
        crc=MeowLink::crcUpdate(crc,data,count);
        offset+=count;lastChunk=now;
        return true;
    }
    bool finish(uint32_t id) {
        if(!pending || id!=pending)return false;
        if(offset!=sizeof(Frame) || (crc^0xffffffffu)!=expected){abort();return false;}
        reversed=!reversed;
        active=id;drawn=false;
        abort(); // wipe the retired slot
        return true;
    }
};
extern PhotoStore photo;
}
