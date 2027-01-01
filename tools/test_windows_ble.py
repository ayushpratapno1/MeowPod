"""Run the Windows playback path against a local GATT peripheral, without a radio."""
import argparse
import asyncio
from dataclasses import replace
import struct
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
import zlib

import meow_ble
from meowpod_serial import Cmd, Link, Session, frame
from meowpod_windows import (Latest, Media, Mirror, add_transport_args, configure_transport,
                             open_transport, serial_worker, thumbnail_bytes)


class Pod:
    address = "A0:11:22:33:44:55"
    mtu_size = 247
    is_connected = False

    def __init__(self):
        self.partial = bytearray()
        self.cover = bytearray()
        self.commands = []

    async def connect(self):
        self.is_connected = True

    async def disconnect(self):
        self.is_connected = False

    async def start_notify(self, uuid, callback):
        assert uuid == meow_ble.TX
        self.reply = callback

    async def write_gatt_char(self, uuid, data, response):
        assert response and uuid == meow_ble.RX and len(data) <= self.mtu_size - 3
        self.partial.extend(data)
        if len(self.partial) < 8:
            return
        cmd, seq, size = struct.unpack_from("<BHH", self.partial, 3)
        if len(self.partial) < size + 12:
            return
        payload = bytes(self.partial[8:-4])
        assert self.partial == frame(cmd, seq, payload)
        self.partial.clear()
        self.commands.append((cmd, payload))
        self.respond(cmd, seq, payload)

    def respond(self, cmd, seq, payload):
        result = {Cmd.HELLO: "V1_PACK_W4", Cmd.CAPABILITIES: "CAPS 1 520 4 32 160 160",
                  Cmd.TRACK: "TRACK", Cmd.ART_END: "ART_READY"}.get(cmd, "DONE")
        if cmd == Cmd.ART_CHUNK:
            _, offset = struct.unpack_from("<II", payload)
            assert offset == len(self.cover)
            self.cover.extend(payload[8:])
        self.ack(seq, result)

    def ack(self, seq, result, status="OK"):
        ack = f"MP ACK {seq} {status} {result}\r\n".encode()
        self.reply(None, ack[:5])
        self.reply(None, ack[5:])


def args(*flags):
    parser = argparse.ArgumentParser()
    add_transport_args(parser)
    parser.set_defaults(verbose=False, window=4)
    return parser, parser.parse_args(flags)


class WindowsBleTests(unittest.TestCase):
    def test_windows_playback_artwork_pause_and_pinned_reconnect(self):
        pod = Pod()
        driver = SimpleNamespace(BleakClient=Mock(return_value=pod), BleakScanner=Mock())
        parser, options = args("--ble")
        stop = threading.Event()
        with patch.dict("sys.modules", bleak=driver), patch("meow_ble.scan_pods", return_value=[pod]):
            self.assertTrue(configure_transport(parser, options))
            link, target = open_transport(Link, options.port, options, None, stop)
            self.addCleanup(link.close)
            self.assertEqual(target, "ble://" + pod.address)
            Session(link).hello()
            self.assertEqual(link.window, 1)
            latest = Latest()
            raw = bytes(range(256)) * 200
            track = Media("Spotify.exe", "Song", "Artist", "Album", 1, 0, 90000,
                          1000, True, 0, art=(zlib.crc32(raw), 0, raw))
            latest.publish(track)
            mirror = Mirror(link, latest, stop, clock=lambda: 0)
            mirror.pump()
            self.assertEqual(pod.cover, raw)
            latest.publish(replace(track, playing=False, position=4000))
            mirror.pump()
            self.assertEqual(pod.commands[-1], (Cmd.STATE, struct.pack("<IIB", track.track_id, 4000, 0)))
            link.close()
            self.assertFalse(link.port.thread.is_alive())
            other = SimpleNamespace(address="A1:11:22:33:44:55")
            with patch("meow_ble.scan_pods", return_value=[other]):
                with self.assertRaises(ConnectionError):
                    open_transport(Link, target, options, None, stop)
            driver.BleakClient.assert_called_once_with(pod, pair=True, timeout=60)

    def test_list_and_ambiguous_discovery_do_not_pair(self):
        driver = SimpleNamespace(BleakClient=Mock(), BleakScanner=Mock())
        pods = [Pod(), SimpleNamespace(address="A1:11:22:33:44:55")]
        with patch.dict("sys.modules", bleak=driver), patch("meow_ble.scan_pods", return_value=pods):
            self.assertFalse(configure_transport(*args("--list-ble")))
            with self.assertRaises(ConnectionError):
                meow_ble.BlePort("")
        driver.BleakClient.assert_not_called()

    def test_recovery_preserves_peer_and_discards_previous_session(self):
        _, options = args("--ble")
        options.port = "ble://"
        stop = threading.Event()
        links = [Mock(features=32), Mock(features=32)]
        for link in links:
            link.port.address = Pod.address
        with patch("meowpod_windows.Link", side_effect=links) as factory, \
             patch("meowpod_windows.Session") as session, \
             patch("meowpod_windows.Mirror") as mirror, \
             patch.object(stop, "wait", side_effect=lambda _: stop.is_set()):
            def pump():
                if factory.call_count == 1:
                    raise ConnectionError("lost")
                stop.set()
            mirror.return_value.pump.side_effect = pump
            serial_worker(options, Latest(), stop)
        self.assertEqual([call.args[0] for call in factory.call_args_list], ["ble://", "ble://" + Pod.address])
        self.assertEqual(session.return_value.hello.call_count, 2)
        for link in links:
            self.assertEqual(link.window_limit, 1)
            link.close.assert_called_once()

    def test_ble_receive_queue_overflow_fails_closed(self):
        pod = Pod()
        port = meow_ble.BlePort("", AsyncMock(return_value=pod))
        self.addCleanup(port.close)
        pod.reply(None, b"MP EVENT TEST\r\n" * 65)
        with self.assertRaises(ConnectionError):
            port.read_until(b"\n")

    def test_shutdown_interrupts_pending_pairing(self):
        stop = threading.Event()
        finished = threading.Event()
        async def stalled(_):
            stop.set()
            try:
                await asyncio.sleep(10)
            finally:
                finished.set()
        with self.assertRaises(ConnectionAbortedError):
            meow_ble.BlePort("", stalled, stop=stop)
        self.assertTrue(finished.is_set())

    def test_backend_error_can_be_retried_by_worker(self):
        async def unavailable(_):
            raise RuntimeError("Bluetooth backend unavailable")
        with self.assertRaises(ConnectionError):
            meow_ble.BlePort("", unavailable)

    def test_gateway_limits_ble_window_and_retains_serial_default(self):
        parser, options = args()
        self.assertTrue(configure_transport(parser, options))
        self.assertEqual(options.port, "rfc2217://localhost:4000")
        factory = Mock()
        state = object()
        link, _ = open_transport(factory, options.port, options, None, threading.Event(), state)
        self.assertEqual(link.window_limit, 4)
        factory.return_value.port.address = Pod.address
        link, _ = open_transport(factory, "ble://", options, None, threading.Event(), state)
        self.assertEqual(link.window_limit, 1)
        self.assertIs(factory.call_args.args[0], state)


class ThumbnailTests(unittest.IsolatedAsyncioTestCase):
    async def test_partial_reads_and_empty_read_cleanup(self):
        reference = Mock()
        stream = Mock(size=5)
        reference.open_read_async = AsyncMock(return_value=stream)
        stream.read_async = AsyncMock(side_effect=[b"ab", b"cde", b""])
        fake = SimpleNamespace(InputStreamOptions=SimpleNamespace(NONE=0))
        with patch.dict("sys.modules", {"winrt.windows.storage.streams": fake}):
            self.assertEqual(await thumbnail_bytes(reference), b"abcde")
            with self.assertRaises(ValueError):
                await thumbnail_bytes(reference)
        self.assertEqual(stream.close.call_count, 2)
