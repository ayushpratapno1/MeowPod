import struct
import unittest
import zlib
from meowpod_serial import Cmd, frame, track_payload, prepare_art, text_bytes

class ProtocolTests(unittest.TestCase):
    def test_frame(self):
        packet=frame(Cmd.HELLO,42)
        self.assertEqual(packet[:8],b"MP"+struct.pack("<BBHH",1,1,42,0))
        self.assertEqual(struct.unpack("<I",packet[-4:])[0],zlib.crc32(packet[2:-4]))
        with self.assertRaises(ValueError):frame(Cmd.TRACK,1,b"x"*521)
    def test_track(self):
        p=track_payload(1,0,243000,4000,0x1234,2,True,"Song","Artist")
        self.assertEqual(struct.unpack("<IIIIHBBBB",p[:22]),(1,0,243000,4000,0x1234,2,1,4,6))
        self.assertEqual(p[22:],b"SongArtist")
        self.assertEqual(text_bytes("Café\nTitle",120),b"Cafe Title")
    def test_art(self):
        ident,color,data=prepare_art()
        self.assertEqual(len(data),51200)
        self.assertEqual(ident,zlib.crc32(data))
        self.assertLessEqual(color,65535)
if __name__=="__main__":unittest.main()
