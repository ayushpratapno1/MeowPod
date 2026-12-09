import struct
import unittest
import zlib
from unittest.mock import patch
from meowpod_serial import Cmd, frame, track_payload, prepare_art, text_bytes, Link, artwork_packets, unpack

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
    def test_packed_artwork(self):
        ident,_,data=prepare_art()
        commands=list(artwork_packets(ident,data))
        restored=bytearray()
        for cmd,payload in commands:
            self.assertLessEqual(len(payload),520)
            aid,offset=struct.unpack("<II",payload[:8])
            self.assertEqual((aid,offset),(ident,len(restored)))
            if cmd==Cmd.ART_PACKED:
                size=struct.unpack("<H",payload[8:10])[0]
                raw=unpack(payload[10:])
                self.assertEqual(size,len(raw))
                self.assertLessEqual(size,2560)
            else:raw=payload[8:]
            restored.extend(raw)
        self.assertEqual(restored,data)
        self.assertLess(len(commands),100)
    def test_raw_fallback(self):
        data=bytes(range(256))*200
        commands=list(artwork_packets(zlib.crc32(data),data,False))
        self.assertEqual(len(commands),100)
        self.assertTrue(all(cmd==Cmd.ART_CHUNK for cmd,_ in commands))
        self.assertEqual(b"".join(p[8:] for _,p in commands),data)
    @patch("serial.serial_for_url")
    def test_ack_window(self, connect):
        link=Link("rfc2217://localhost:4000")
        link.window=4
        connect.return_value.read_until.side_effect=[b"MP ACK 1 OK DONE\r\n",b"MP ACK 2 OK DONE\r\n"]
        self.assertEqual(link.exchange([(Cmd.PING,b""),(Cmd.PING,b"")]),["DONE","DONE"])
        connect.return_value.write.assert_called_once_with(frame(Cmd.PING,1)+frame(Cmd.PING,2))
        link.close()
if __name__=="__main__":unittest.main()
