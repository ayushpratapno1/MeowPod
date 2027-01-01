"""Deterministic loss, recovery and session isolation through the real BLE host."""
from dataclasses import replace
import struct
import threading
import unittest
from unittest.mock import AsyncMock, Mock, patch
import zlib

from meow_ble import BlePort
from meowpod_serial import (ART_SIZE, Cmd, Link, MAX_PENDING_EVENTS, ProtocolError,
                            Session, resume_index)
from meowpod_windows import Latest, Media, Mirror, observe
from test_windows_ble import Pod


RAW = bytes(range(256)) * (ART_SIZE // 256)
TRACK = Media("Comet", "First", "Artist", "Album", 1, 3, 127000, 34000, False,
              0, art=(zlib.crc32(RAW), 0, RAW))


class FaultPod(Pod):
    mtu_size = 23

    def __init__(self):
        super().__init__()
        self.reject = []
        self.drop_ack = set()
        self.cached = False
        self.lose_begin = False
        self.bad_end = False
        self.on_chunk = None

    def respond(self, cmd, seq, payload):
        if cmd == Cmd.CAPABILITIES:
            return self.ack(seq, "CAPS 1 520 4 36 160 160")
        if cmd == Cmd.ART_STATUS:
            if self.lose_begin:
                self.lose_begin = False
                return self.ack(seq, "NONE")
            status = f"OFFSET {len(self.cover)} {zlib.crc32(self.cover):08x}"
            return self.ack(seq, "CACHED" if self.cached else status)
        if cmd == Cmd.ART_BEGIN:
            if self.lose_begin:
                return
            self.cover.clear()
            self.cached = False
        elif cmd == Cmd.ART_CHUNK:
            _, offset = struct.unpack_from("<II", payload)
            if offset in self.reject:
                self.reject.remove(offset)
                return self.ack(seq, "CRC", "ERR")
            if self.on_chunk:
                self.on_chunk()
            if (cmd, offset) in self.drop_ack:
                assert len(self.cover) == offset
                self.cover.extend(payload[8:])
                return
        elif cmd == Cmd.ART_END:
            if self.bad_end:
                return self.ack(seq, "DONE")
            assert len(self.cover) == ART_SIZE
            assert struct.unpack("<I", payload)[0] == zlib.crc32(self.cover)
            self.cached = True
        elif cmd == Cmd.ART_ABORT:
            self.cover.clear()
        if cmd not in self.drop_ack:
            super().respond(cmd, seq, payload)


class FaultTests(unittest.TestCase):
    def setUp(self):
        self.latest = Latest()
        self.latest.publish(TRACK)
        self.stop = threading.Event()
        self.open_link()

    def open_link(self):
        self.pod = FaultPod()
        port = BlePort("", AsyncMock(return_value=self.pod))
        self.addCleanup(port.close)
        with patch("meow_ble.BlePort", return_value=port):
            self.link = Link("ble://")
        self.link.seq = 65530  # Wrap while the artwork transaction is live.
        Session(self.link).hello()
        self.mirror = Mirror(self.link, self.latest, self.stop, clock=lambda: 0)

    def count(self, cmd):
        return sum(c == cmd for c, _ in self.pod.commands)

    @patch("meowpod_serial.ART_ACK_TIMEOUT", 0.1)
    def test_separate_rejections_and_lost_acks_never_duplicate_pixels(self):
        self.pod.reject = [512, 4096]
        self.pod.drop_ack = {Cmd.ART_BEGIN, (Cmd.ART_CHUNK, 1024), Cmd.ART_END}
        self.mirror.pump()
        self.assertEqual(self.pod.cover, RAW)
        self.assertTrue(self.pod.cached)
        self.assertEqual(self.count(Cmd.ART_CHUNK), 102)
        self.assertEqual(self.count(Cmd.ART_STATUS), 5)
        self.assertEqual(self.count(Cmd.ART_END), 1)
        self.assertEqual(self.count(Cmd.ART_ABORT), 0)
        self.assertTrue(self.link.last_upload_recovered)

    @patch("meowpod_serial.ART_ACK_TIMEOUT", 0.1)
    def test_lost_begin_restarts_only_after_confirmed_absence(self):
        self.pod.lose_begin = True
        self.mirror.pump()
        self.assertEqual(self.count(Cmd.ART_BEGIN), 2)
        self.assertEqual(self.count(Cmd.ART_STATUS), 1)
        self.assertEqual(self.pod.cover, RAW)
        self.assertTrue(self.pod.cached)

    def test_repeated_reconnects_clean_up_and_ignore_old_callbacks(self):
        for _ in range(16):
            old, callback = self.link.port, self.pod.reply
            self.link.close()
            self.open_link()
            callback(None, b"MP EVENT NEXT\n")
            self.assertFalse(old.thread.is_alive())
            self.assertTrue(old.lines.empty())
            self.assertEqual(self.link.request(Cmd.PING), "DONE")
            self.assertFalse(self.link.events)

    def test_no_progress_or_wrong_final_reply_aborts(self):
        self.pod.reject = [0, 0]
        with self.assertRaisesRegex(ProtocolError, "CRC"):
            self.mirror.pump()
        self.assertEqual(self.count(Cmd.ART_CHUNK), 2)
        self.assertEqual(self.count(Cmd.ART_ABORT), 1)
        self.pod.bad_end = True
        with self.assertRaisesRegex(ProtocolError, "verification unconfirmed"):
            self.link.upload(TRACK.art[0], RAW)
        self.assertEqual(self.count(Cmd.ART_END), 2)
        self.assertEqual(self.count(Cmd.ART_ABORT), 2)
        self.assertFalse(self.pod.cached)

    def test_disconnect_mid_cover_and_reconnect_only_latest_track(self):
        def drop():
            self.pod.reply(None, b"MP EVENT unfinished")
            self.pod.is_connected = False
        self.pod.on_chunk = drop
        with self.assertRaises(ConnectionError):
            self.mirror.pump()
        self.assertEqual(self.count(Cmd.ART_END), 0)
        old = self.link.port
        self.link.close()
        self.assertFalse(old.thread.is_alive())
        self.assertFalse(old.partial)
        self.assertTrue(old.lines.empty())
        self.assertIsNone(old.client)
        self.latest.publish(replace(TRACK, title="Skipped"))
        current = replace(TRACK, title="Latest")
        self.latest.publish(current)
        self.open_link()
        self.mirror.pump()
        self.assertEqual([cmd for cmd, _ in self.pod.commands[:3]],
                         [Cmd.HELLO, Cmd.CAPABILITIES, Cmd.TRACK])
        self.assertEqual(struct.unpack_from("<I", self.pod.commands[2][1])[0], current.track_id)
        self.assertEqual(self.count(Cmd.TRACK), 1)
        self.assertEqual(self.pod.cover, RAW)

    def test_rapid_skips_abort_stale_cover_and_coalesce_updates(self):
        def skip():
            for i in range(10000):
                self.latest.publish(replace(TRACK, title=str(i), art=(0, 0, b"")))
        self.pod.on_chunk = skip
        self.mirror.pump()
        self.mirror.pump()
        self.assertEqual(self.count(Cmd.ART_CHUNK), 1)
        self.assertEqual(self.count(Cmd.ART_ABORT), 1)
        self.assertEqual(self.count(Cmd.ART_END), 0)
        self.assertEqual(self.count(Cmd.TRACK), 2)
        self.assertTrue(self.pod.commands[-1][1].endswith(b"9999Artist"))

    def test_disconnect_during_blocked_read_discards_reply(self):
        def stale(timeout):
            self.pod.is_connected = False
            return b"MP ACK 1 OK DONE\n"
        with patch.object(self.link.port.lines, "get", side_effect=stale):
            with self.assertRaises(ConnectionError):
                self.link.port.read_until(b"\n")

    def test_pending_events_bounded_across_requests(self):
        for _ in range(MAX_PENDING_EVENTS):
            self.pod.reply(None, b"MP EVENT NEXT\n")
            self.link.request(Cmd.PING)
        self.pod.reply(None, b"MP EVENT NEXT\n")
        with self.assertRaisesRegex(ConnectionError, "overflow"):
            self.link.request(Cmd.PING)
        self.assertEqual(len(self.link.events), MAX_PENDING_EVENTS)

    def test_malformed_replies_do_not_confirm_success(self):
        self.pod.reply(None, f"MP ACK +{self.link.seq+1} OK CACHED\n".encode())
        self.assertEqual(self.link.request(Cmd.PING), "DONE")
        for status in ("OFFSET +51200 %08x" % TRACK.art[0], "OFFSET 0 0_0000000"):
            with self.assertRaises(ProtocolError):
                resume_index(status, RAW, [])

    def test_paused_seek_across_one_second_boundary(self):
        paused = replace(TRACK, position=34980, art=(0, 0, b""))
        self.latest.publish(paused)
        self.mirror.pump()
        self.latest.publish(replace(paused, position=35020))
        self.mirror.pump()
        self.mirror.pump()
        self.assertEqual(self.count(Cmd.STATE), 1)
        self.assertEqual(self.pod.commands[-1][1], struct.pack("<IIB", paused.track_id, 35020, 0))


class MonitorTests(unittest.IsolatedAsyncioTestCase):
    async def test_paused_logs_only_on_change_and_resume(self):
        class Finished(Exception):
            pass

        samples = iter([(False, 34000)] * 8 + [(False, 35000), (True, 35000), (True, 37000)])

        async def poll(publish):
            item = next(samples, None)
            if item is None:
                raise Finished()
            playing, pos = item
            publish(replace(TRACK, playing=playing, position=pos, anchor=100))
            return True

        with patch("meowpod_windows.time") as timer, patch("meowpod_windows.POLL_SECONDS", 0), \
                patch("meowpod_windows.print") as log:
            timer.monotonic.side_effect = range(0, 100, 2)
            with self.assertRaises(Finished):
                await observe(Mock(poll=poll), Latest(), monitor=True)
        self.assertEqual([call.args[0].split(" | ")[1] for call in log.call_args_list],
                         ["34s / 127s", "35s / 127s", "35s / 127s", "37s / 127s"])
