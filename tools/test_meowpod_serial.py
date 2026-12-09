import struct
import unittest
import zlib
import io
import random
from art_rice import RiceImage, decode_rice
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
    def test_rice_roundtrip(self):
        data=struct.pack("<25600H",*((((i//160)%32)<<11)|(((i%160)//3%64)<<5)|(i%32) for i in range(25600)))
        rice=RiceImage(data)
        for start,size in ((0,512),(510,640),(1920,1280),(49920,1280)):
            block=rice.encode(start,size,limit=4096)
            self.assertEqual(decode_rice(block,data[:start],size),data[start:start+size])
            with self.assertRaises(ValueError):decode_rice(block[:-1],data[:start],size)
    def test_rice_plan(self):
        rng=random.Random(7)
        data=struct.pack("<25600H",*((((i//160)%32)<<11)|(((i%160)//3%64)<<5)|rng.randrange(4) for i in range(25600)))
        ident=zlib.crc32(data)
        baseline=list(artwork_packets(ident,data))
        commands=list(artwork_packets(ident,data,True,True))
        restored=bytearray()
        self.assertTrue(any(cmd==Cmd.ART_RICE for cmd,_ in commands))
        self.assertLess(sum(len(p)+12 for _,p in commands),sum(len(p)+12 for _,p in baseline))
        for cmd,payload in commands:
            aid,offset=struct.unpack("<II",payload[:8])
            self.assertEqual((aid,offset),(ident,len(restored)))
            self.assertLessEqual(len(payload),520)
            if cmd==Cmd.ART_CHUNK:raw=payload[8:]
            else:
                size=struct.unpack("<H",payload[8:10])[0]
                raw=decode_rice(payload[10:],bytes(restored),size) if cmd==Cmd.ART_RICE else unpack(payload[10:])
                self.assertEqual(len(raw),size)
            restored.extend(raw)
        self.assertEqual(restored,data)
    @patch("serial.serial_for_url")
    def test_diagnostics_to_file(self,connect):
        stream=io.StringIO();link=Link("rfc2217://localhost:4000",True,stream)
        connect.return_value.read_until.side_effect=[b"[perf] sample\r\n",b"MP EVENT NEXT\r\n",b"MP ACK 1 OK DONE\r\n"]
        self.assertEqual(link.request(Cmd.PING),"DONE")
        self.assertIn("[perf] sample",stream.getvalue())
        self.assertIn("MP EVENT NEXT",stream.getvalue())
        self.assertEqual(link.events,["NEXT"])
        link.close()
if __name__=="__main__":unittest.main()
