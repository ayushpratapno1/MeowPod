"""Gateway regression: real WebSocket transport, fake Windows source/device ACKs."""
import asyncio
from dataclasses import replace
import json
import struct
import threading
import time
import unittest
from unittest.mock import AsyncMock, Mock, patch
import zlib

from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed, InvalidStatus
from meowpod_gateway import Gateway, GatewayLink, GatewayMirror, GatewayState, ObservedSource, SnapshotEncoder, ORIGINS
from meowpod_serial import Cmd, Link, ProtocolError
from meowpod_windows import Latest, Media


def media(**changes):
    raw = struct.pack("<25600H", *([0xf800] * 25600))
    return replace(Media("Spotify", "Song", "Artist", "Album", 1, 0, 200000, 10000,
                         False, time.monotonic(), art=(zlib.crc32(raw), 0xf800, raw)), **changes)


class StateTests(unittest.TestCase):
    def setUp(self):
        self.state = GatewayState()
        self.state.link_status(True, window=4)

    @patch("serial.serial_for_url")
    def test_button_events_and_resync(self, serial):
        from meowpod_serial import Session, FEATURE_STATE, FEATURE_CAT
        link = GatewayLink(self.state, "COM1")
        session = Session(link)
        session.claimed = True
        with self.assertRaises(ProtocolError):
            session.display()
        with self.assertRaises(ProtocolError):
            session.cat("banana")
        link.features = FEATURE_STATE | FEATURE_CAT
        serial.return_value.read_until.side_effect = [
            b"MP ACK 1 OK STATE 4294967295 1 0 0\n",
            b"MP EVENT STATE_CHANGED 0 0 1 0\n",
            b"MP EVENT STATE_CHANGED 4294967295 1 0 0\n",
            b"MP EVENT STATE_CHANGED 1 0 9 0\n",
            b"MP ACK 2 OK DONE\n",
            b"MP ACK 3 OK STATE 2 1 2 0\n",
        ]
        self.state.observe_display(session.display())
        self.assertEqual(self.state.mode, "music")
        session.cat("banana")
        self.assertEqual((self.state.mode, self.state.cat), ("cats", "banana"))
        self.state.observe_display(session.display())
        self.assertEqual(self.state.snapshot(None)["cat"], "happy")
        self.state.link_status(False)
        self.assertIsNone(self.state.cat)
        link.close()

    @patch("serial.serial_for_url")
    def test_photo_availability_show_and_clear(self, serial):
        from meowpod_serial import Session, FEATURE_STATE, FEATURE_PHOTO, FEATURE_VIEW
        from meowpod_gateway import PhotoCommand
        self.state.link_status(True, can_photo=True)
        link = GatewayLink(self.state, "COM1")
        session = Session(link)
        session.claimed = True
        link.features = FEATURE_STATE | FEATURE_PHOTO | FEATURE_VIEW
        serial.return_value.read_until.side_effect = [
            b"MP ACK 1 OK STATE 8 1 1 1\n",
            b"MP ACK 2 OK DONE\n",
            b"MP ACK 3 OK STATE 9 2 1 1\n",
            b"MP ACK 4 OK DONE\n",
            b"MP ACK 5 OK STATE 10 0 1 0\n",
        ]
        session.display()
        self.assertTrue(self.state.has_photo)
        for action in ("show", "clear"):
            result = self.state.submit(PhotoCommand(action))
            self.state.apply(session)
            self.assertTrue(result.result()[0])
            self.assertEqual(self.state.snapshot(None)["imageVisible"], action == "show")
        self.assertFalse(self.state.submit(PhotoCommand("show")).result()[0])
        link.close()

    def test_cat_needs_capability_and_readback(self):
        self.assertFalse(self.state.submit("happy").result()[0])
        self.state.link_status(True, can_set_cat=True)
        self.state.observe_display((1, "music", "banana"))
        session = Mock()
        session.display.return_value = (2, "music", "scuba")
        future = self.state.submit("happy")
        self.assertEqual(self.state.cat, "banana")
        self.state.apply(session)
        self.assertFalse(future.result()[0])
        self.assertEqual(self.state.cat, "scuba")
        session.display.return_value = (1, "music", "happy")  # Delayed readback.
        future = self.state.submit("happy")
        self.state.apply(session)
        self.assertFalse(future.result()[0])
        self.assertEqual(self.state.cat, "scuba")
        session.view.assert_not_called()
        self.state.link_status(False)
        self.assertFalse(self.state.snapshot(None)["canSetCat"])

    def test_mode_not_optimistic_and_ack_only(self):
        future = self.state.submit("music")
        self.assertIsNone(self.state.mode)
        session = Mock()
        self.state.apply(session)
        session.view.assert_called_once_with(True)
        self.assertTrue(future.result()[0])
        self.assertEqual(self.state.mode, "music")
        self.state.link_status(False, "Disconnected")
        self.assertIsNone(self.state.mode)

    def test_failed_mode_invalidates_previous_ack(self):
        self.state.mode = "cats"
        future = self.state.submit("music")
        session = Mock()
        session.view.side_effect = TimeoutError("Missing ACK")
        with self.assertRaises(TimeoutError):
            self.state.apply(session)
        self.assertFalse(future.result()[0])
        self.assertIsNone(self.state.mode)

    def test_cancelled_command_never_replayed(self):
        future = self.state.submit("cats")
        future.cancel()
        session = Mock()
        self.state.apply(session)
        session.view.assert_not_called()

    def test_disconnect_rejects_queued_command(self):
        future = self.state.submit("cats")
        self.state.link_status(False)
        self.assertFalse(future.result()[0])
        self.assertFalse(self.state.submit("music").result()[0])

    def test_one_pending_command(self):
        first = self.state.submit("cats")
        self.assertFalse(self.state.submit("music").result()[0])
        self.state.apply(Mock())
        self.assertTrue(first.result()[0])

    def test_cover_is_sent_once_and_reset_for_missing_cover(self):
        latest = Latest()
        m = media()
        latest.publish(m)
        encoder = SnapshotEncoder()
        first = encoder.snapshot(latest, self.state)
        self.assertTrue(first["media"]["cover"].startswith("data:image/jpeg;base64,"))
        self.assertNotIn("cover", encoder.snapshot(latest, self.state)["media"])
        latest.publish(replace(m, title="Next", art=(0, 0, b"")))
        self.assertEqual(encoder.snapshot(latest, self.state)["media"]["artId"], 0)
        latest.publish(m)
        self.assertIn("cover", encoder.snapshot(latest, self.state)["media"])

    def test_ack_status_cannot_leak_to_new_track(self):
        m = media()
        self.state.track, self.state.art = m.track_id, m.art[0]
        self.state.acked_duration = m.duration
        self.state.art_state = "verified"
        self.state.displayed = (m.track_id, m.art[0])
        self.assertTrue(self.state.snapshot(m)["displayed"])
        snapshot = self.state.snapshot(replace(m, title="Next"))
        self.assertFalse(snapshot["metadataAck"])
        self.assertFalse(snapshot["displayed"])
        self.assertEqual(snapshot["artwork"], "pending")

    @patch("serial.serial_for_url")
    def test_link_observes_only_successful_acks_and_events(self, serial):
        link = GatewayLink(self.state, "COM1")
        m = media()
        payload = struct.pack("<III", m.track_id, m.art[0], m.duration)
        serial.return_value.read_until.side_effect = [
            b"MP ACK 1 OK TRACK\n",
            f"MP EVENT ART_DISPLAYED {m.art[0]} {m.track_id}\n".encode(),
            b"MP ACK 2 OK DONE\n",
            f"MP EVENT ART_DISPLAYED {m.art[0]} {m.track_id + 1}\n".encode(),
            b"MP ACK 3 OK DONE\n",
        ]
        link.request(Cmd.TRACK, payload)
        self.assertTrue(self.state.snapshot(m)["metadataAck"])
        self.assertFalse(self.state.snapshot(m)["displayed"])
        link.request(Cmd.PING)
        self.assertTrue(self.state.snapshot(m)["displayed"])
        link.request(Cmd.PING)  # A delayed event from a different track cannot undo this.
        self.assertTrue(self.state.snapshot(m)["displayed"])
        link.close()

    @patch("serial.serial_for_url")
    def test_duration_correction_needs_its_own_track_ack(self, serial):
        link = GatewayLink(self.state, "COM1")
        self.addCleanup(link.close)
        mirror = GatewayMirror(link, Latest(), threading.Event(), self.state, Mock())
        original = media(duration=0)
        corrected = replace(original, duration=200000)
        serial.return_value.read_until.side_effect = [
            b"MP ACK 1 OK CACHED\n",
            f"MP EVENT ART_DISPLAYED {original.art[0]} {original.track_id}\n".encode(),
            b"MP ACK 2 OK DONE\n",
            b"MP ACK 3 ERR TRACK\n",
            b"MP ACK 4 OK CACHED\n",
        ]
        mirror.send_track(original)
        self.assertTrue(self.state.snapshot(original)["metadataAck"])
        link.request(Cmd.PING)
        pending = self.state.snapshot(corrected)
        self.assertFalse(pending["metadataAck"])
        self.assertEqual(pending["artwork"], "cached")
        self.assertTrue(pending["displayed"])
        with self.assertRaises(ProtocolError):
            mirror.send_track(corrected)
        self.assertFalse(self.state.snapshot(corrected)["metadataAck"])
        mirror.send_track(corrected)
        self.assertTrue(self.state.snapshot(replace(corrected, position=12000, playing=True))["metadataAck"])
        self.assertFalse(self.state.snapshot(original)["metadataAck"])
        self.state.link_status(False)
        self.state.link_status(True)
        self.assertFalse(self.state.snapshot(corrected)["metadataAck"])

    def test_mode_during_artwork_checkpoint(self):
        latest = Latest()
        m = media()
        latest.publish(m)
        link, session = Mock(), Mock()
        link.events = []
        link.window = 4
        mirror = GatewayMirror(link, latest, threading.Event(), self.state, session)
        mirror.sent_key = m.key
        mirror.sent_position = m.position
        mirror.sent_playing = m.playing
        future = self.state.submit("cats")
        mirror.checkpoint(m.art[0])
        session.view.assert_called_once_with(False)
        self.assertTrue(future.result()[0])

    @patch("serial.serial_for_url")
    def test_verified_upload_and_failure(self, serial):
        link = GatewayLink(self.state, "COM1")
        m = media()
        with patch.object(Link, "upload", return_value=True):
            link.upload(m.art[0], m.art[2])
        self.assertEqual(self.state.art_state, "verified")
        with patch.object(Link, "upload", side_effect=ProtocolError("lost")):
            with self.assertRaises(ProtocolError):
                link.upload(m.art[0], m.art[2])
        self.assertEqual(self.state.art_state, "pending")


class SocketTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.latest, self.state = Latest(), GatewayState()
        self.gateway = Gateway(self.latest, self.state, "token")
        self.server = await serve(self.gateway.handle, "127.0.0.1", 0, origins=ORIGINS, max_size=1024)
        self.url = f"ws://127.0.0.1:{self.server.sockets[0].getsockname()[1]}"

    async def asyncTearDown(self):
        self.server.close()
        await self.server.wait_closed()

    async def pair(self, ws):
        await ws.send(json.dumps({"type":"auth","token":"token"}))
        self.assertEqual(json.loads(await ws.recv())["type"], "ready")

    async def test_source_availability_is_independent_of_serial(self):
        source = Mock()
        source.poll = AsyncMock(side_effect=[True, False, TimeoutError()])
        observed = ObservedSource(source, self.state)
        self.state.link_status(True, window=4)
        await observed.poll(self.latest.publish)
        self.assertEqual(self.state.source_status, "active")
        await observed.poll(self.latest.publish)
        self.assertEqual(self.state.source_status, "waiting")
        with self.assertRaises(TimeoutError):
            await observed.poll(self.latest.publish)
        self.assertEqual(self.state.source_status, "unavailable")
        self.assertTrue(self.state.connected)

    async def test_origin_rejected(self):
        for origin in ("https://evil.example", None):
            with self.assertRaises(InvalidStatus):
                async with connect(self.url, origin=origin):
                    pass

    async def test_auth_required_and_wrong_token(self):
        async with connect(self.url, origin=ORIGINS[0]) as ws:
            await ws.send(json.dumps({"type":"set_view","id":1,"mode":"music"}))
            with self.assertRaises(ConnectionClosed):
                await ws.recv()
        async with connect(self.url, origin=ORIGINS[0]) as ws:
            await ws.send(json.dumps({"type":"auth","token":"wrong"}))
            with self.assertRaises(ConnectionClosed):
                await ws.recv()

    async def test_browser_cat_confirmation(self):
        self.state.link_status(True, can_set_cat=True)
        self.state.observe_display((1, "cats", "scuba"))
        async with connect(self.url, origin=ORIGINS[0]) as ws:
            await self.pair(ws)
            self.assertTrue(json.loads(await ws.recv())["device"]["canSetCat"])
            await ws.send(json.dumps(dict(type="set_cat", id=5, cat="banana")))
            for _ in range(100):
                if self.state.command:
                    break
                await asyncio.sleep(.01)
            session = Mock()
            session.display.return_value = (2, "cats", "banana")
            self.state.apply(session)
            session.cat.assert_called_once_with("banana")
            while True:
                result = json.loads(await asyncio.wait_for(ws.recv(), 2))
                if result["type"] == "result":
                    break
            self.assertTrue(result["ok"])
            self.assertEqual(self.state.cat, "banana")

    async def test_snapshot_mode_ack_and_reconnect(self):
        self.state.link_status(True, window=4)
        self.latest.publish(media())
        async with connect(self.url, origin=ORIGINS[0]) as ws:
            await self.pair(ws)
            snap = json.loads(await ws.recv())
            self.assertTrue(snap["device"]["connected"])
            self.assertEqual(snap["media"]["title"], "Song")
            await ws.send(json.dumps({"type":"set_view","id":1,"mode":"cats"}))
            for _ in range(20):
                if self.state.command:
                    break
                await asyncio.sleep(.01)
            self.assertIsNone(self.state.mode)
            self.state.apply(Mock())
            while True:
                result = json.loads(await asyncio.wait_for(ws.recv(),2))
                if result["type"] == "result":
                    break
            self.assertTrue(result["ok"])
            self.assertEqual(result["id"],1)
        # New browser gets the cover again and only the real last mode ACK.
        await asyncio.sleep(.05)
        async with connect(self.url, origin=ORIGINS[0]) as ws:
            await self.pair(ws)
            snap = json.loads(await ws.recv())
            self.assertEqual(snap["device"]["mode"], "cats")
            self.assertIn("cover", snap["media"])

    async def test_only_one_authenticated_browser_and_no_raw_commands(self):
        async with connect(self.url, origin=ORIGINS[0]) as ws:
            await self.pair(ws)
            await ws.recv()
            async with connect(self.url, origin=ORIGINS[0]) as other:
                await other.send(json.dumps({"type":"auth","token":"token"}))
                with self.assertRaises(ConnectionClosed):
                    await other.recv()
            await ws.send(json.dumps({"type":"play","id":1}))
            with self.assertRaises(ConnectionClosed):
                await ws.recv()

    async def test_disconnected_device_rejects_view(self):
        async with connect(self.url, origin=ORIGINS[0]) as ws:
            await self.pair(ws)
            await ws.recv()
            await ws.send(json.dumps({"type":"set_view","id":1,"mode":"music"}))
            result = json.loads(await ws.recv())
            self.assertEqual(result["type"],"result")
            self.assertFalse(result["ok"])


if __name__ == "__main__":
    unittest.main()
