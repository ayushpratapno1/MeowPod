import struct
import tempfile
import threading
import unittest
import zlib
from pathlib import Path
from PIL import Image
from meowpod_serial import Cmd, FEATURE_PHOTO, ProtocolError, upload_photo, parse_display
from meowpod_photo import BYTES, prepare_photo


class Device:
    features = FEATURE_PHOTO
    def __init__(self):
        self.lock = threading.RLock()
        self.active = self.pending = 0
        self.data = bytearray()
        self.dropped = set()
        self.drawn = False

    def request(self, cmd, payload=b"", timeout=12):
        if cmd == Cmd.PHOTO_BEGIN:
            self.pending, size, self.crc = struct.unpack("<III", payload)
            assert size == BYTES
        elif cmd == Cmd.PHOTO_DATA:
            token, offset = struct.unpack_from("<II", payload)
            assert token == self.pending and offset == len(self.data)
            assert 8 < len(payload) <= 520
            if offset == 0 and offset not in self.dropped:
                self.dropped.add(offset)
                raise TimeoutError
            self.data.extend(payload[8:])
            if offset == 512:
                raise TimeoutError
        elif cmd == Cmd.PHOTO_STATUS:
            return f"PHOTO {self.active} {self.pending} {len(self.data) if self.pending else 0} {int(self.drawn)}"
        elif cmd == Cmd.PHOTO_END:
            assert self.crc == zlib.crc32(self.data)
            self.active, self.pending = self.pending, 0
            self.drawn = True
            raise TimeoutError
        elif cmd == Cmd.PHOTO_ABORT:
            assert payload == struct.pack("<I", self.pending)
            self.pending = 0
        else:
            raise AssertionError(cmd)
        return "DONE"


class PhotoTests(unittest.TestCase):
    def test_conversion(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"a.png"
            Image.new("RGB",(240,120),"red").save(path)
            self.assertEqual(prepare_photo(path,"fill"), b"\x00\xf8" * (BYTES//2))
            raw = prepare_photo(path)
            self.assertEqual(raw[:2],b"\0\0")
            self.assertEqual(raw[BYTES//2:BYTES//2+2],b"\x00\xf8")
            Image.new("RGBA",(120,140),(255,0,0,0)).save(path)
            self.assertEqual(prepare_photo(path),bytes(BYTES))
            with self.assertRaises(ValueError):
                prepare_photo(path,"stretch")
            Image.new("RGB",(10,10)).save(path,"GIF")
            with self.assertRaises(OSError):
                prepare_photo(path)

    def test_lost_chunk_and_lost_ack(self):
        link = Device()
        progress = []
        raw = bytes(range(210))*160
        ident = upload_photo(link, raw, lambda n,total: progress.append(n))
        self.assertEqual(ident,link.active)
        self.assertEqual(link.data, raw)
        self.assertEqual(len(progress),66)
        self.assertEqual(progress[-1],BYTES)

    def test_invalid_recovery_status_aborts_cleanly(self):
        class BrokenStatus(Device):
            def request(self, cmd, payload=b"", timeout=12):
                if cmd == Cmd.PHOTO_STATUS:
                    return report
                return super().request(cmd, payload, timeout)

        for report in ("PHOTO ? 23 0 0", "PHOTO 0 23 1 0", "PHOTO 0 4294967296 0 0",
                       "PHOTO 0 23 33602 0", "PHOTO 23 23 0 0", "PHOTO 0 0 512 0"):
            link = BrokenStatus()
            with self.subTest(report=report), self.assertRaisesRegex(ProtocolError, "photo status"):
                upload_photo(link, bytes(BYTES))
            self.assertFalse(link.pending)

    def test_cancel_and_legacy(self):
        link = Device()
        with self.assertRaises(InterruptedError):
            upload_photo(link, bytes(BYTES), cancelled=lambda:len(link.data)>0)
        self.assertFalse(link.pending)
        self.assertFalse(link.active)
        link.features=0
        with self.assertRaises(ProtocolError):
            upload_photo(link, bytes(BYTES))
        with self.assertRaises(ValueError):
            upload_photo(link, bytes(BYTES+2))
        self.assertEqual(parse_display("STATE 2 2 0 1"),(2,"image","scuba"))
        with self.assertRaises(ProtocolError):
            parse_display("STATE 2 2 0 0")
