"""Build a 160x160 RGB565 demo cover header for MeowPod V0.7."""
import argparse
import re
from pathlib import Path
from PIL import Image, ImageOps
from asset_codec import art_header

def convert(source,output,name):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",name):raise ValueError("Invalid identifier")
    with Image.open(source) as im:
        im=ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"),(160,160),Image.Resampling.LANCZOS)
        data=im.get_flattened_data() if hasattr(im,"get_flattened_data") else im.getdata()
        pixels=[((r&248)<<8)|((g&252)<<3)|(b>>3) for r,g,b in data]
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(art_header(name,pixels),encoding="utf-8")
    print(output,"160x160 RGB565 compressed")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);p.add_argument("output",type=Path);p.add_argument("--name",required=True);a=p.parse_args();convert(a.source,a.output,a.name)
