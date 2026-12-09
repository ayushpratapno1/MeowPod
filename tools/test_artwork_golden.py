"""Golden RGB565 conversion using an original deterministic image."""
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from PIL import Image
from meowpod_serial import prepare_art


class ArtworkGoldenTests(unittest.TestCase):
    def test_rgb565_color_bands(self):
        colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255)]
        image = Image.new("RGB", (160, 160))
        for i, color in enumerate(colors):
            image.paste(color, (i*40, 0, (i+1)*40, 160))
        expected = (b"\x00\xf8"*40 + b"\xe0\x07"*40 +
                    b"\x1f\x00"*40 + b"\xff\xff"*40)*160
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "golden.png"
            image.save(path)
            ident, _, raw = prepare_art(path)
        self.assertEqual(raw, expected)
        self.assertEqual(ident, zlib.crc32(expected))


if __name__ == "__main__":
    unittest.main()
