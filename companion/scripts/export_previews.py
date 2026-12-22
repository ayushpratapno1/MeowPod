"""Create app-only GIF/still previews from the existing MeowPod firmware sprites.
Run from companion: python scripts/export_previews.py (Pillow required).
This reads the firmware headers and codec, never writes firmware or assets there.
"""
import argparse
import re
import sys
from pathlib import Path

from PIL import Image

COMPANION = Path(__file__).resolve().parents[1]
ROOT = COMPANION.parent
sys.path.insert(0, str(ROOT / "tools"))
from asset_codec import unpack

def export(name, headers, out):
    text = (headers / f"{name}.h").read_text(encoding="utf-8")
    def array(key):
        match = re.search(rf"{name}_{key}\[\]\s+PROGMEM\s*=\s*\{{([^}}]+)\}}", text)
        if not match:
            raise ValueError(f"Missing {name}_{key}")
        return [int(n) for n in re.findall(r"\d+", match.group(1))]
    w,h,count,bits = map(int, re.search(rf"Sprite\s+{name}\s*=\s*\{{(\d+),(\d+),(\d+),(\d+),", text).groups())
    palette = array("palette")
    delay = array("ms")
    offsets = array("offsets")
    data = bytes(array("data"))
    rows = (h+31)//32
    if count != len(delay) or len(offsets) != count*rows+1:
        raise ValueError("inconsistent sprite metadata")
    rgb = []
    for color in palette:
        r,g,b = color>>11, (color>>5)&63, color&31
        rgb.extend((r*255//31,g*255//63,b*255//31))
    rgb += [0]*(768-len(rgb))
    frames=[]
    for frame in range(count):
        raw = b"".join(unpack(data[offsets[i]:offsets[i+1]]) for i in range(frame*rows,(frame+1)*rows))
        indices = bytes(v for b in raw for v in (b>>4,b&15)) if bits==4 else raw
        if len(indices) != w*h or max(indices)>=len(palette): raise ValueError("invalid decoded frame")
        img=Image.frombytes("P",(w,h),indices)
        img.putpalette(rgb)
        frames.append(img)
    stem=name.lower()
    frames[0].convert("RGB").save(out/f"{stem}_still.png", optimize=True)
    frames[0].save(out/f"{stem}.gif",save_all=True,append_images=frames[1:],duration=delay,loop=0,optimize=False,disposal=2)
    with Image.open(out/f"{stem}.gif") as im:
        actual=sum((im.seek(i),im.info.get("duration",0))[1] for i in range(im.n_frames))
    # GIF stores 10ms units; source GIF delays already use this granularity.
    if actual != sum(delay): raise ValueError(f"timing changed: {actual} vs {sum(delay)}")
    print(f"{name}: {w}x{h}, {count} source frames, {sum(delay)} ms")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--headers",type=Path,default=ROOT/"include"/"animations")
    args=p.parse_args()
    out=COMPANION/"assets"/"cats"
    out.mkdir(parents=True,exist_ok=True)
    for slot in ("Scuba","Banana","Happy"):
        export(slot,args.headers,out)
