"""Generate deterministic fixtures and verify actual firmware C++ decoders."""
import argparse
import random
import struct
import subprocess
import tempfile
from pathlib import Path

from asset_codec import pack, rle, lz
from art_rice import RiceImage
from meowpod_serial import Cmd, artwork_packets, prepare_art


def record(f, op, offset, encoded, expected):
    f.write(struct.pack("<IIII", op, offset, len(expected), len(encoded)))
    f.write(encoded)
    f.write(expected)


def check(executable):
    rng = random.Random(20261210)
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        fixture = Path(tmp) / "fixtures.bin"
        with fixture.open("wb") as f:
            # Exercise each encoding explicitly, even when it is not the best.
            for n in (1, 2, 3, 127, 128, 129, 255, 256, 512, 1280, 2560):
                for raw in (rng.randbytes(n), bytes([42])*n, (b"abc123"*n)[:n]):
                    for encoded in (b"\x00"+raw, b"\x01"+rle(raw), b"\x02"+lz(raw), pack(raw)):
                        record(f, 0, 0, encoded, raw)
            for _ in range(64):
                raw = rng.randbytes(rng.randrange(1, 2561))
                record(f, 0, 0, pack(raw), raw)
            # Predictive encoding with high-entropy and correlated data,
            # including block starts in the middle of an image row.
            for raw in (rng.randbytes(51200), struct.pack("<25600H", *((i//160%32)<<11 | (i%160//3%64)<<5 | rng.randrange(4) for i in range(25600)))):
                rice = RiceImage(raw)
                record(f, 4, 0, b"", b"")
                for offset in range(0, len(raw), 640):
                    chunk = raw[offset:offset+640]
                    encoded = rice.encode(offset, len(chunk), limit=4096)
                    if encoded is None:
                        raise AssertionError("Unexpected Rice fixture size")
                    record(f, 3, offset, encoded, chunk)
            # Actual transport packet plans: generated cover and committed test cover.
            covers = [None]
            if (root / "cover.jpg").is_file():
                covers.append(root / "cover.jpg")
            for path in covers:
                ident, _, raw = prepare_art(path)
                record(f, 4, 0, b"", b"")
                offset = 0
                for cmd, payload in artwork_packets(ident, raw, True, True):
                    aid, pos = struct.unpack("<II", payload[:8])
                    if aid != ident or pos != offset:
                        raise AssertionError("Noncontiguous artwork plan")
                    if cmd == Cmd.ART_CHUNK:
                        op, encoded, count = 1, payload[8:], len(payload)-8
                    else:
                        op = 2 if cmd == Cmd.ART_PACKED else 3
                        count = struct.unpack("<H", payload[8:10])[0]
                        encoded = payload[10:]
                    record(f, op, offset, encoded, raw[offset:offset+count])
                    offset += count
                if offset != len(raw):
                    raise AssertionError("Incomplete artwork plan")
        subprocess.run([str(Path(executable).resolve()), str(fixture)], check=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("executable")
    check(p.parse_args().executable)
