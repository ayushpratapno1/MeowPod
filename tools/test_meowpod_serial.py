import struct
import unittest
import zlib
import io
import random
from art_rice import RiceImage, decode_rice
from unittest.mock import patch, Mock
import threading
from meowpod_serial import Cmd, frame, track_payload, prepare_art, text_bytes, Link, Session, ProtocolError, artwork_packets, unpack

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
    def test_rice_fit_is_maximal_and_byte_exact(self):
        rng = random.Random(43)
        data = bytes(2560) + rng.randbytes(48640)
        rice = RiceImage(data)
        for start in (0, 1920, 2560, 2750, 40960, 51168):
            with self.subTest(start=start):
                count = rice.fit_count(start)
                self.assertGreater(count, 0)
                self.assertEqual(count % 32, 0)
                self.assertLessEqual(count, 2560)
                encoded = rice.encode(start, count)
                self.assertLessEqual(len(encoded), 510)
                self.assertEqual(decode_rice(encoded, data[:start], count), data[start:start+count])
                if count < 2560 and start + count + 32 <= len(data):
                    self.assertIsNone(rice.encode(start, count + 32))
        self.assertEqual(rice.fit_count(len(data)), 0)
        self.assertEqual(rice.fit_count(0, limit=2), 0)

    def test_noisy_cover_keeps_raw_plan(self):
        data = random.Random(404).randbytes(51200)
        ident = zlib.crc32(data)
        self.assertEqual(list(artwork_packets(ident, data, True, True)),
                         list(artwork_packets(ident, data, False, False)))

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
    def test_upload_recovery(self):
        link=Mock();link.lock=threading.RLock();link.window=4
        link.request.side_effect=["TRACK","V1_RICE_W4","TRACK"]
        link.upload.side_effect=[TimeoutError("Missing ACK(s): ART_RICE/19"),True]
        session=Session(link);session.claimed=True
        raw=bytes(51200)
        with patch("meowpod_serial.prepare_art",return_value=(zlib.crc32(raw),0,raw)):
            session.load("Song","Artist",200000,0)
        self.assertEqual([c.args[0] for c in link.request.call_args_list],[Cmd.TRACK,Cmd.HELLO,Cmd.TRACK])
        self.assertEqual(link.upload.call_count,2)
        self.assertEqual(link.window,1)
        self.assertTrue(session.claimed)
        self.assertTrue(session.playing)
    def test_upload_recovery_is_bounded(self):
        link=Mock();link.lock=threading.RLock();link.window=4
        link.request.side_effect=["TRACK","V1_RICE_W4","TRACK"]
        link.upload.side_effect=[TimeoutError("lost"),ProtocolError("ART_OFFSET")]
        session=Session(link);session.claimed=True
        raw=bytes(51200)
        with patch("meowpod_serial.prepare_art",return_value=(zlib.crc32(raw),0,raw)):
            with self.assertRaises(ProtocolError):session.load("Song","Artist",200000,0)
        self.assertEqual(link.upload.call_count,2)
        self.assertFalse(session.claimed)
        self.assertEqual(session.ident,0)
        self.assertFalse(session.playing)
    def test_upload_recovery_cache_hit(self):
        link=Mock();link.lock=threading.RLock();link.window=4
        link.request.side_effect=["TRACK","V1_RICE_W4","CACHED"]
        link.upload.side_effect=TimeoutError("ART_END ACK lost")
        session=Session(link);session.claimed=True
        raw=bytes(51200)
        with patch("meowpod_serial.prepare_art",return_value=(zlib.crc32(raw),0,raw)):
            session.load("Song","Artist",200000,0)
        self.assertEqual(link.upload.call_count,1)
        self.assertTrue(session.claimed)
if __name__=="__main__":unittest.main()

