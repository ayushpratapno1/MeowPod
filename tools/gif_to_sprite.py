"""Convert a user-supplied GIF to the V0.5.1 sprite format; preserves source delays."""
import argparse
import re
from pathlib import Path
from PIL import Image
from asset_codec import sprite_header

def convert(path,name,size,out,colors_count=32):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",name):raise ValueError("Invalid identifier")
    frames=[];durations=[]
    with Image.open(path) as im:
        for i in range(im.n_frames):
            im.seek(i);f=im.convert("RGBA");f.thumbnail(size,Image.Resampling.LANCZOS)
            if colors_count==16 and f.width%2:
                canvas=Image.new("RGBA",(f.width+1,f.height));canvas.alpha_composite(f);f=canvas
            bg=Image.new("RGBA",f.size,(31,26,53,255));bg.alpha_composite(f)
            frames.append(bg.convert("RGB"));durations.append(max(10,im.info.get("duration",100)))
    w,h=frames[0].size
    atlas=Image.new("RGB",(w,h*len(frames)))
    for i,f in enumerate(frames):atlas.paste(f,(0,i*h))
    palette=atlas.quantize(colors=colors_count,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    p=palette.getpalette()[:colors_count*3];colors=[((r&248)<<8)|((g&252)<<3)|(b>>3) for r,g,b in zip(p[::3],p[1::3],p[2::3])]
    raw_frames=[]
    for f in frames:
        raw=f.quantize(palette=palette,dither=Image.Dither.NONE).tobytes()
        if max(raw)>=colors_count:raise ValueError("palette index")
        if colors_count==16:raw=bytes((raw[i]<<4)|raw[i+1] for i in range(0,len(raw),2))
        raw_frames.append(raw)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(sprite_header(name,w,h,4 if colors_count==16 else 8,colors,durations,raw_frames),encoding="utf-8")
    print(name,w,h,len(frames),sum(durations),"ms")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("name");p.add_argument("output",type=Path);p.add_argument("--width",type=int,default=112);p.add_argument("--height",type=int,default=164);p.add_argument("--colors",type=int,choices=[16,32],default=32);a=p.parse_args();convert(a.source,a.name,(a.width,a.height),a.output,a.colors)
