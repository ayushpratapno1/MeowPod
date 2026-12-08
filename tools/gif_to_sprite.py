from PIL import Image, ImageOps
from pathlib import Path
import argparse

def encode(data):
    out=bytearray(); i=0
    while i<len(data):
        n=1
        while i+n<len(data) and data[i+n]==data[i] and n<128:n+=1
        if n>=3:
            out.extend((0x80|(n-1),data[i]));i+=n;continue
        start=i;i+=n
        while i<len(data) and i-start<128:
            if i+2<len(data) and data[i]==data[i+1]==data[i+2]:break
            i+=1
        out.append(i-start-1);out.extend(data[start:i])
    return bytes(out)

def decode(data):
    out=bytearray();i=0
    while i<len(data):
        h=data[i];i+=1;n=(h&127)+1
        if h&128:out.extend([data[i]]*n);i+=1
        else:out.extend(data[i:i+n]);i+=n
    return bytes(out)

def convert(path,name,size,out,colors_count=32):
    im=Image.open(path); frames=[]; durations=[]
    for i in range(im.n_frames):
        im.seek(i); f=im.convert('RGBA');f.thumbnail(size,Image.Resampling.LANCZOS)
        bg=Image.new('RGBA',f.size,(31,26,53,255));bg.alpha_composite(f);frames.append(bg.convert('RGB'));durations.append(max(10,im.info.get('duration',100)))
    w,h=frames[0].size
    atlas=Image.new('RGB',(w,h*len(frames)))
    for i,f in enumerate(frames):atlas.paste(f,(0,i*h))
    palette=atlas.quantize(colors=colors_count,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    p=palette.getpalette()[:colors_count*3];colors=[((r&248)<<8)|((g&252)<<3)|(b>>3) for r,g,b in zip(p[::3],p[1::3],p[2::3])]
    payload=bytearray();offsets=[0]
    for f in frames:
        raw=f.quantize(palette=palette,dither=Image.Dither.NONE).tobytes(); assert max(raw)<colors_count
        if colors_count==16:
            if len(raw)%2:raw+=b"\0"
            raw=bytes((raw[i]<<4)|raw[i+1] for i in range(0,len(raw),2))
        packed=encode(raw);assert decode(packed)==raw
        payload.extend(packed);offsets.append(len(payload))
    def arr(typ,n,values):
        return f'static const {typ} {name}_{n}[] PROGMEM = {{\n'+''.join('  '+','.join(str(v) for v in values[i:i+32])+',\n' for i in range(0,len(values),32))+'};\n'
    out.write_text('#pragma once\n#include <Arduino.h>\nnamespace MeowSprites {\n'+arr('uint16_t','palette',colors)+arr('uint16_t','ms',durations)+arr('uint32_t','offsets',offsets)+arr('uint8_t','data',payload)+f'static const Sprite {name}={{{w},{h},{len(frames)},{4 if colors_count==16 else 8},{name}_palette,{name}_ms,{name}_offsets,{name}_data}};\n}}\n')
    print(name,w,h,len(frames),sum(durations),len(payload),len(payload)+64+2*len(frames)+4*len(offsets))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('name');p.add_argument('output',type=Path);p.add_argument('--width',type=int,default=112);p.add_argument('--height',type=int,default=164);p.add_argument('--colors',type=int,choices=[16,32],default=32);a=p.parse_args();convert(a.source,a.name,(a.width,a.height),a.output,a.colors)
