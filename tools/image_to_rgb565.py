"""Convert an image you have permission to use into a MeowPod RGB565 header."""
import argparse
import re
from pathlib import Path
from PIL import Image, ImageOps

def convert(source, output, name):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        raise ValueError("Invalid C++ identifier")
    with Image.open(source) as im:
        im = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (160, 160), Image.Resampling.LANCZOS)
        pixels = [((r & 248) << 8) | ((g & 252) << 3) | (b >> 3) for r,g,b in im.getdata()]
    lines = ["  " + ",".join(f"0x{p:04x}" for p in pixels[i:i+16]) + "," for i in range(0,len(pixels),16)]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("#pragma once\n#include <Arduino.h>\nnamespace MeowArtwork {\nstatic const uint16_t " + name + "[160*160] PROGMEM = {\n" + "\n".join(lines) + "\n};\n}\n", encoding="utf-8")
    print(f"{output}: {len(pixels)*2} bytes RGB565 in flash")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--name", required=True)
    a = p.parse_args()
    convert(a.source, a.output, a.name)
