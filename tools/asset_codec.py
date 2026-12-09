"""MeowPod lossless block encoder. Matches include/MeowCodec.h."""
from pathlib import Path

def rle(data):
    out=bytearray(); i=0
    while i<len(data):
        n=1
        while i+n<len(data) and data[i+n]==data[i] and n<128: n+=1
        if n>=3:
            out.extend((128|(n-1),data[i])); i+=n; continue
        start=i; i+=n
        while i<len(data) and i-start<128:
            if i+2<len(data) and data[i]==data[i+1]==data[i+2]: break
            i+=1
        out.append(i-start-1); out.extend(data[start:i])
    return bytes(out)

def lz(data):
    out=bytearray(); table=[-1]*4096; pos=anchor=0
    def key(i):
        return ((int.from_bytes(data[i:i+4],"little")*2654435761)&0xffffffff)>>20
    def ext(n):
        while n>=255: out.append(255); n-=255
        out.append(n)
    while pos+4<=len(data):
        h=key(pos); ref=table[h]; table[h]=pos
        if ref<0 or data[ref:ref+4]!=data[pos:pos+4]:
            pos+=1; continue
        n=4
        while pos+n<len(data) and data[ref+n]==data[pos+n]: n+=1
        lit=pos-anchor; dist=pos-ref
        out.append((min(15,lit)<<4)|min(15,n-4))
        if lit>=15: ext(lit-15)
        out.extend(data[anchor:pos]); out.extend(dist.to_bytes(2,"little"))
        if n>=19: ext(n-19)
        end=pos+n
        for j in range(pos+1,min(end,len(data)-3)): table[key(j)]=j
        pos=anchor=end
    lit=len(data)-anchor; out.append(min(15,lit)<<4)
    if lit>=15: ext(lit-15)
    out.extend(data[anchor:])
    return bytes(out)

def unpack(block):
    kind=block[0]; p=1; out=bytearray()
    if kind==0:return block[1:]
    def extension(n):
        nonlocal p
        if n==15:
            while True:
                b=block[p];p+=1;n+=b
                if b!=255:break
        return n
    while p<len(block):
        t=block[p];p+=1
        if kind==1:
            n=(t&127)+1
            if t&128:out.extend(bytes([block[p]])*n);p+=1
            else:out.extend(block[p:p+n]);p+=n
        elif kind==2:
            n=extension(t>>4);out.extend(block[p:p+n]);p+=n
            if p==len(block):break
            dist=int.from_bytes(block[p:p+2],"little");p+=2
            n=extension(t&15)+4
            if not 0<dist<=len(out):raise ValueError("invalid backreference")
            for _ in range(n):out.append(out[-dist])
        else:raise ValueError("invalid codec")
    return bytes(out)

def pack(raw):
    raw=bytes(raw)
    block=min((b"\x00"+raw,b"\x01"+rle(raw),b"\x02"+lz(raw)),key=len)
    if unpack(block)!=raw:raise ValueError("roundtrip failed")
    return block

def arr(typ,name,values):
    return f"static const {typ} {name}[] PROGMEM = {{\n"+"".join("  "+",".join(map(str,values[i:i+32]))+",\n" for i in range(0,len(values),32))+"};\n"

def blocks(frames,pitch,height,rows):
    data=bytearray(); offsets=[0]
    for f in frames:
        if len(f)!=pitch*height:raise ValueError("frame length")
        for y in range(0,height,rows):
            data.extend(pack(f[y*pitch:min(height,y+rows)*pitch])); offsets.append(len(data))
    return offsets,data

def sprite_header(name,w,h,bits,palette,ms,frames):
    if not 1<=len(frames)<=95 or len(ms)!=len(frames) or any(not 1<=t<=65535 for t in ms):
        raise ValueError("unsupported frame count or duration")
    if not 1<=w<=168 or not 1<=h<=164 or bits not in (4,8) or (bits==4 and w%2) or w*bits//8*32>2560:
        raise ValueError("sprite does not fit renderer; 4-bit widths must be even")
    if len(palette)!=(16 if bits==4 else 32):raise ValueError("palette length")
    pitch=w*bits//8; offsets,data=blocks(frames,pitch,h,32); bounds=[]
    def color(f,i):
        return palette[(f[i//2]>>(0 if i%2 else 4))&15] if bits==4 else palette[f[i]]
    for k,f in enumerate(frames):
        p=frames[k-1]; x0,y0,x1,y1=w,h,0,0
        for i in range(w*h):
            if color(f,i)!=color(p,i):
                x=i%w;y=i//w;x0=min(x0,x);x1=max(x1,x+1);y0=min(y0,y);y1=max(y1,y+1)
        if x1==0:x0=y0=x1=y1=0
        elif bits==4:x0&=~1;x1=(x1+1)&~1
        bounds.extend((x0,y0,x1,y1))
    a=lambda t,k,v:arr(t,name+"_"+k,v)
    return "#pragma once\n#include <Arduino.h>\nnamespace MeowSprites {\n"+a("uint16_t","palette",palette)+a("uint16_t","ms",ms)+a("uint32_t","offsets",offsets)+a("uint8_t","bounds",bounds)+a("uint8_t","data",data)+f"static const Sprite {name}={{{w},{h},{len(frames)},{bits},{name}_palette,{name}_ms,{name}_offsets,{name}_bounds,{name}_data}};\n}}\n"

def art_header(name,pixels):
    if len(pixels)!=160*160:raise ValueError("artwork size")
    raw=bytearray()
    for p in pixels:raw.extend(int(p).to_bytes(2,"little"))
    offsets,data=blocks([raw],320,160,8)
    return "#pragma once\n#include <Arduino.h>\nnamespace MeowArtwork {\n"+arr("uint32_t",name+"_offsets",offsets)+arr("uint8_t",name+"_data",data)+f"static const Art {name}={{{name}_offsets,{name}_data}};\n}}\n"
