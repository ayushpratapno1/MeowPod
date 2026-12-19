"""Build a MeowPod V0.7 sprite from a GIF with 1-95 frames and source delays."""
import argparse
import re
from pathlib import Path
from PIL import Image
from asset_codec import sprite_header

ROOT=Path(__file__).resolve().parents[1]
# Source resolution budgets; firmware independently fits each slot to its display area.
SLOTS={"Scuba":(120,120,16),"Banana":(75,164,32),"Happy":(96,96,16)}

def slot_options(name,output=None,width=None,height=None,colors=None):
    # Accept slot names case-insensitively without changing C++ identifiers.
    canonical=next((key for key in SLOTS if key.lower()==name.lower()),name)
    if output is None and canonical not in SLOTS:
        raise ValueError("Choose Scuba, Banana or Happy, or specify an output path")
    w,h,c=SLOTS.get(canonical,(112,164,32))
    w=w if width is None else width;h=h if height is None else height;c=c if colors is None else colors
    if not 1<=w<=160 or not 1<=h<=164 or c not in (16,32):
        raise ValueError("Invalid source sprite dimensions or palette")
    # Decoder processes 32 source rows in a 2560-byte scratch buffer.
    w=min(w,160 if c==16 else 80)
    return canonical,Path(output) if output is not None else ROOT/"include"/"animations"/f"{canonical}.h",(w,h),c

def convert(path,name,size,out,colors_count=32):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",name):raise ValueError("Invalid identifier")
    frames=[];durations=[]
    with Image.open(path) as im:
        if im.format!="GIF" or not 1<=im.n_frames<=95:
            raise ValueError("Choose a GIF with 1–95 frames; frames are not silently dropped")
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
    # Pillow can return fewer palette entries than requested, especially
    # for simple GIFs. The firmware requires a fixed 16/32-entry table.
    p=palette.getpalette()[:colors_count*3]
    if not p or len(p)%3:raise ValueError("invalid RGB palette")
    actual=len(p)//3
    # Keep the indices already computed for the shared atlas. Re-quantizing
    # against a padded palette could select an unintended unused index.
    indexed=palette.tobytes()
    if max(indexed)>=actual:raise ValueError("palette index")
    p.extend(p[:3]*(colors_count-actual))
    colors=[((r&248)<<8)|((g&252)<<3)|(b>>3) for r,g,b in zip(p[::3],p[1::3],p[2::3])]
    raw_frames=[]
    for i in range(len(frames)):
        raw=indexed[i*w*h:(i+1)*w*h]
        if colors_count==16:raw=bytes((raw[j]<<4)|raw[j+1] for j in range(0,len(raw),2))
        raw_frames.append(raw)
    out.parent.mkdir(parents=True,exist_ok=True)
    header=sprite_header(name,w,h,4 if colors_count==16 else 8,colors,durations,raw_frames)
    # Do not overwrite a working slot until conversion and validation complete.
    temp=out.with_suffix(out.suffix+".tmp")
    temp.write_text(header,encoding="utf-8");temp.replace(out)
    print(f"{name}: {w}x{h}, {len(frames)} frames, {sum(durations)} ms, {len(frames)*1000/sum(durations):.2f} average source FPS")
    print(f"Saved {out}; rebuild firmware and benchmark frame timing/flash.")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("name",help="Scuba, Banana or Happy")
    p.add_argument("output",type=Path,nargs="?",help="header path (default: replace the selected slot in include/animations)")
    p.add_argument("--width",type=int);p.add_argument("--height",type=int)
    p.add_argument("--colors",type=int,choices=[16,32])
    a=p.parse_args()
    try:
        name,out,size,colors=slot_options(a.name,a.output,a.width,a.height,a.colors)
        convert(a.source,name,size,out,colors)
    except (ValueError,OSError) as exc:p.error(str(exc))
