"""V0.6.4: capability negotiation, safe offset resume and failure injection."""
import io
import struct
import unittest
import zlib
from unittest.mock import patch

from meowpod_serial import (
    Cmd, Link, ProtocolError, FEATURE_RESUME, parse_capabilities,
    resume_index, frame, artwork_plan
)


class ResumeTests(unittest.TestCase):
    def setUp(self):
        artwork_plan.cache_clear()
        self.addCleanup(artwork_plan.cache_clear)
        self.raw=bytes(51200)
        self.ident=zlib.crc32(self.raw)
        self.commands=[
            (Cmd.ART_CHUNK,struct.pack("<II",self.ident,i)+self.raw[i:i+512])
            for i in range(0,len(self.raw),512)
        ]

    def offset(self,n):
        return f"OFFSET {n} {zlib.crc32(self.raw[:n]):08x}"

    def test_capabilities(self):
        self.assertEqual(parse_capabilities("CAPS 1 520 4 31 160 160"),(4,31))
        for reply in ("CAPS 2 520 4 31 160 160","CAPS 1 520 9 31 160 160","CAPS 1 512 4 31 160 160","CAPS 1 520 4 31 80 80","CAPS bad"):
            with self.subTest(reply=reply),self.assertRaises(ProtocolError):
                parse_capabilities(reply)

    @patch("serial.serial_for_url")
    def test_legacy_negotiation(self,connect):
        link=Link("COM3")
        link.packed=link.rice=True;link.window=4;link.window_limit=2
        with patch.object(link,"request",side_effect=ProtocolError("CAPABILITIES: COMMAND")):
            link.negotiate()
        self.assertEqual((link.window,link.features,link.packed,link.rice),(2,0,True,True))
        link.close()

    @patch("serial.serial_for_url")
    def test_structured_negotiation(self,connect):
        link=Link("COM3");link.window_limit=2
        with patch.object(link,"request",return_value="CAPS 1 520 4 31 160 160"):
            link.negotiate()
        self.assertEqual((link.window,link.features),(2,31))
        self.assertTrue(link.packed and link.rice)
        link.close()

    def test_prefix_and_boundary(self):
        for n in (0,512,2048,51200):
            self.assertEqual(resume_index(self.offset(n),self.raw,self.commands),n//512)
        self.assertEqual(resume_index("CACHED",self.raw,self.commands),100)
        for reply in ("NONE","OFFSET 512 ffffffff",self.offset(513),"OFFSET -1 00000000","OFFSET 51201 00000000","OFFSET 0 nope"):
            with self.subTest(reply=reply),self.assertRaises(ProtocolError):
                resume_index(reply,self.raw,self.commands)

    @patch("serial.serial_for_url")
    def test_resume_from_device_boundary(self,connect):
        link=Link("COM3");link.features=FEATURE_RESUME;link.window=4
        batches=[]
        def exchange(commands,timeout=20):
            batches.append(list(commands))
            if len(batches)==1:
                raise TimeoutError("one ACK missing")
            return ["DONE"]*len(commands)
        with patch("meowpod_serial.artwork_packets",return_value=iter(self.commands)),patch.object(link,"request",side_effect=["DONE",self.offset(1024),"ART_READY"]) as request,patch.object(link,"exchange",side_effect=exchange):
            self.assertTrue(link.upload(self.ident,self.raw))
        self.assertEqual([c.args[0] for c in request.call_args_list],[Cmd.ART_BEGIN,Cmd.ART_STATUS,Cmd.ART_END])
        self.assertEqual(batches[0],self.commands[:4])
        self.assertEqual([p for b in batches[1:] for p in b],self.commands[2:])
        self.assertEqual(link.window,1)
        self.assertTrue(link.last_upload_recovered)
        link.close()

    @patch("serial.serial_for_url")
    def test_lost_final_ack_recovered_from_cache(self,connect):
        link=Link("COM3");link.features=FEATURE_RESUME;link.window=4
        with patch("meowpod_serial.artwork_packets",return_value=iter(self.commands)),patch.object(link,"request",side_effect=["DONE",TimeoutError("end ack"),"CACHED"]) as request,patch.object(link,"exchange",return_value=["DONE"]*4) as exchange:
            self.assertTrue(link.upload(self.ident,self.raw))
        self.assertEqual([c.args[0] for c in request.call_args_list],[Cmd.ART_BEGIN,Cmd.ART_END,Cmd.ART_STATUS])
        self.assertEqual(exchange.call_count,25)
        self.assertTrue(link.last_upload_recovered)
        link.close()

    @patch("serial.serial_for_url")
    def test_bad_prefix_aborts(self,connect):
        link=Link("COM3");link.features=FEATURE_RESUME;link.window=4
        with patch("meowpod_serial.artwork_packets",return_value=iter(self.commands)),patch.object(link,"request",side_effect=["DONE","OFFSET 512 ffffffff","DONE"]) as request,patch.object(link,"exchange",side_effect=TimeoutError("lost")) as exchange:
            with self.assertRaisesRegex(ProtocolError,"prefix"):
                link.upload(self.ident,self.raw)
        self.assertEqual(exchange.call_count,1)
        self.assertEqual([c.args[0] for c in request.call_args_list],[Cmd.ART_BEGIN,Cmd.ART_STATUS,Cmd.ART_ABORT])
        link.close()

    @patch("serial.serial_for_url")
    def test_complete_late_windows_keep_throughput(self, connect):
        # Reproduce three absent ACKs and an entire late window. Both
        # transactions have advanced to exactly the next batch boundary.
        log = io.StringIO()
        link = Link("COM3", True, log)
        link.features = FEATURE_RESUME
        link.window = 4
        batches = []
        def exchange(commands, timeout):
            batches.append(list(commands))
            if len(batches) in (1, 3):
                raise TimeoutError("ACK deadline")
            return ["DONE"] * len(commands)
        with patch.object(link, "request", side_effect=[
            "DONE", self.offset(2048), self.offset(6144), "ART_READY"
        ]), patch.object(link, "exchange", side_effect=exchange):
            self.assertTrue(link.upload(self.ident, self.raw))
        self.assertEqual(link.window, 4)
        self.assertEqual(len(batches), 25)
        self.assertEqual([c for batch in batches for c in batch], self.commands)
        self.assertIn("confirmed_windows=2", log.getvalue())
        self.assertIn("submitted_bytes=53200", log.getvalue())
        link.close()

    @patch("serial.serial_for_url")
    def test_late_acks_do_not_satisfy_status_or_next_window(self, connect):
        link = Link("COM3")
        link.features = FEATURE_RESUME
        link.window = 4
        link.seq = 11970
        replies = [f"MP ACK {seq} OK DONE\r\n".encode() for seq in range(11971, 11975)]
        replies += [f"MP ACK 11975 OK {self.offset(2048)}\r\n".encode()]
        connect.return_value.read_until.side_effect = replies
        with self.assertRaises(TimeoutError):
            link.exchange(self.commands[:4], timeout=0)
        self.assertEqual(link.request(Cmd.ART_STATUS, struct.pack("<I",self.ident)), self.offset(2048))
        self.assertEqual(link.seq, 11975)
        link.close()

    @patch("serial.serial_for_url")
    def test_impossible_prefix_rejected_even_with_valid_crc(self, connect):
        link = Link("COM3")
        link.features = FEATURE_RESUME
        link.window = 4
        for offset in (0, 4608):
            # First four chunks were accepted. A status outside chunks
            # 5 through 8 must never trigger a replay or skip unsent bytes.
            with patch.object(link, "request", side_effect=["DONE", self.offset(offset), "DONE"]) as request, \
                 patch.object(link, "exchange", side_effect=[["DONE"]*4, TimeoutError()]):
                with self.assertRaisesRegex(ProtocolError, "outside submitted"):
                    link.upload(self.ident, self.raw)
                self.assertEqual(request.call_args.args[0], Cmd.ART_ABORT)
        link.close()

    @patch("serial.serial_for_url")
    def test_failed_state_is_not_an_artwork_timeout(self, connect):
        link = Link("COM3")
        link.features = FEATURE_RESUME
        checkpoints = iter([None, None])
        def checkpoint():
            if next(checkpoints, False) is False:
                raise TimeoutError("STATE")
        with patch.object(link, "request", return_value="DONE") as request, \
             patch.object(link, "exchange", return_value=["DONE"]):
            with self.assertRaisesRegex(TimeoutError, "STATE"):
                link.upload(self.ident, self.raw, checkpoint=checkpoint)
            self.assertEqual([c.args[0] for c in request.call_args_list], [Cmd.ART_BEGIN, Cmd.ART_ABORT])
        link.close()

    @patch("serial.serial_for_url")
    def test_missing_final_command_retries_only_end(self, connect):
        link = Link("COM3")
        link.features = FEATURE_RESUME
        link.window = 4
        with patch.object(link, "request", side_effect=[
            "DONE", TimeoutError(), self.offset(51200), "ART_READY"
        ]) as request, patch.object(link, "exchange", return_value=["DONE"]*4) as exchange:
            self.assertTrue(link.upload(self.ident, self.raw))
        self.assertEqual(exchange.call_count, 25)
        self.assertEqual(link.window, 4)
        self.assertEqual([c.args[0] for c in request.call_args_list],
                         [Cmd.ART_BEGIN, Cmd.ART_END, Cmd.ART_STATUS, Cmd.ART_END])
        link.close()

    @patch("serial.serial_for_url")
    def test_repeat_partial_failure_is_bounded(self, connect):
        link = Link("COM3")
        link.features = FEATURE_RESUME
        link.window = 4
        with patch.object(link, "request", side_effect=["DONE", self.offset(512), self.offset(512), "DONE"]) as request, \
             patch.object(link, "exchange", side_effect=TimeoutError("missing")) as exchange:
            with self.assertRaisesRegex(TimeoutError, "missing"):
                link.upload(self.ident, self.raw)
        self.assertEqual(exchange.call_count, 2)
        self.assertEqual(request.call_args.args[0], Cmd.ART_ABORT)
        link.close()

    def test_plan_cache_requires_same_bytes_and_codecs(self):
        with patch("meowpod_serial.artwork_packets", return_value=self.commands) as encode:
            plan = artwork_plan(self.ident, self.raw, True, True)
            self.assertIs(artwork_plan(self.ident, self.raw, True, True), plan)
            artwork_plan(self.ident, self.raw, True, False)
            artwork_plan(self.ident, self.raw, False, False)
            artwork_plan(self.ident, b"x"*51200, True, True)
        self.assertEqual(encode.call_count, 4)
        self.assertIsInstance(plan, tuple)
        self.assertEqual(artwork_plan.cache_info().maxsize, 8)

    @patch("serial.serial_for_url")
    def test_one_shot_fault_injection(self,connect):
        link=Link("COM3");link.window=4;link.drop_art_packet=1
        with self.assertRaises(TimeoutError):
            link.exchange(self.commands[:2],timeout=0)
        connect.return_value.write.assert_called_once_with(frame(*[self.commands[1][0],2,self.commands[1][1]]))
        self.assertEqual(link.drop_art_packet,0)
        self.assertEqual(link.art_packet_number,2)
        link.close()

if __name__=="__main__":
    unittest.main()

