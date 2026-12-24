"""V1 photo conversion and single-flight upload. No files written."""
import struct
from pathlib import Path

from PIL import Image, ImageOps

SIZE = (120, 140)
BYTES = 33600


def prepare_photo(path, style="fit"):
    if style not in ("fit", "fill"):
        raise ValueError("Choose fit or fill")
    if Path(path).stat().st_size > 32 * 1024 * 1024:
        raise ValueError("Photo exceeds 32 MiB")
    try:
        with Image.open(path, formats=["PNG", "JPEG"]) as source:
            if source.width * source.height > 24_000_000 or getattr(source, "is_animated", False):
                raise ValueError("Select one still JPEG or PNG up to 24 megapixels")
            image = ImageOps.exif_transpose(source).convert("RGBA")
    except Image.DecompressionBombError as exc:
        raise ValueError("Photo too large") from exc
    resize = ImageOps.pad if style == "fit" else ImageOps.fit
    image = resize(image, SIZE, method=Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", SIZE)
    canvas.paste(image, mask=image.getchannel("A"))
    data = bytearray()
    for r, g, b in struct.iter_unpack("BBB", canvas.tobytes()):
        data.extend(struct.pack("<H", (r >> 3) << 11 | (g >> 2) << 5 | b >> 3))
    return bytes(data)
