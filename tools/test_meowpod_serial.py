import struct
import unittest
import zlib
from unittest.mock import patch
from meowpod_serial import Cmd, frame, track_payload, prepare_art, text_bytes, Link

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
    @patch("serial.serial_for_url")
    def test_rfc2217_options(self, connect):
        link=Link("rfc2217://localhost:4000")
        connect.assert_called_once_with("rfc2217://localhost:4000",baudrate=115200,timeout=0.2)
        link.close()
    @patch("serial.serial_for_url")
    def test_local_port_options(self, connect):
        link=Link("COM3")
        connect.assert_called_once_with("COM3",baudrate=115200,timeout=0.2,write_timeout=10)
        link.close()
if __name__=="__main__":unittest.main()
