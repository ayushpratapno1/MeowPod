"""Phone relay regression using synthetic playback and a loopback TLS endpoint."""
from dataclasses import replace
import argparse
import asyncio
import base64
import hashlib
from importlib.util import find_spec
import io
import ipaddress
import json
import ssl
import unittest
from unittest.mock import Mock

from PIL import Image
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed, InvalidStatus

if not find_spec("cryptography"):
    raise unittest.SkipTest("Install requirements-v0.8.1-phone.txt for the phone relay tests")

from meowpod_phone import (GatewayState, Latest, PhoneGateway, ThumbnailCache,
                           decode_media, private_address, server_tls, photo_command)
from test_photo import Device


def track(**patch):
    data = dict(title="Sample 🎧", artist="Example", source="com.spotify.music", duration=200000,
                position=12000, speed=1.0, playing=True, cover=None)
    return {**data, **patch}


def cover(size=160):
    stream = io.BytesIO()
    Image.new("RGB", (size, size), "red").save(stream, format="JPEG")
    return base64.b64encode(stream.getvalue()).decode()


class PhoneTests(unittest.TestCase):
    def test_photo_constraints(self):
        for patch in (dict(id=True), dict(pixels="AA=="), dict(pixels="!"*44800),
                      dict(path="local.jpg"), dict(pixels="A"*44798+"==")):
            with self.assertRaises(ValueError):
                photo_command(dict(type="photo", id=1, pixels="A"*44800) | patch)
        state = GatewayState()
        state.link_status(True)
        job = photo_command(dict(type="photo", id=1, pixels="A"*44800))
        self.assertFalse(state.submit(job).result()[0])
        state.link_status(True, can_photo=True)
        state.observe_display((9, "music", "scuba"), True)
        state.observe_display((8, "cats", "happy"), False)
        self.assertTrue(state.snapshot(None)["hasPhoto"])
        state.link_status(False)
        self.assertFalse(state.snapshot(None)["hasPhoto"])

    def test_android_player_service_ids(self):
        for package, expected in (("com.apple.android.music", 2), ("com.spotify.music", 0),
                                  ("com.google.android.apps.youtube.music", 1), ("unknown", 3)):
            with self.subTest(package=package):
                self.assertEqual(decode_media(track(source=package), ThumbnailCache()).service, expected)

    def test_explicit_private_lan_only(self):
        for address in ("0.0.0.0", "127.0.0.1", "192.0.2.20", "172.32.0.2", "169.254.1.1"):
            with self.assertRaises(argparse.ArgumentTypeError):
                private_address(address)
        for address in ("10.0.0.1", "192.168.1.20", "172.31.1.1"):
            self.assertEqual(str(private_address(address)), address)

    def test_metadata_and_thumbnail(self):
        cache = ThumbnailCache()
        m = decode_media(track(cover=cover()), cache)
        self.assertEqual(len(m.art[2]), 51200)
        # Use an exact clock origin so floating-point truncation cannot lose 1 ms.
        timed = replace(m, anchor=100.0)
        self.assertEqual(timed.current(102.0), 14000)
        self.assertEqual(decode_media(track(playing=False), cache).art[0], 0)
        self.assertEqual(decode_media(track(duration=0, title="🎧"*256), cache).duration, 0)

    def test_reject_invalid_fields(self):
        for patch in (dict(cover="file:///a"), dict(cover=cover(200)), dict(source=12),
                      dict(title="a"*257), dict(speed=float("nan")), dict(position=-1),
                      dict(duration=True), dict(playing=1), dict(raw="payload")):
            with self.assertRaises(ValueError):
                decode_media(track(**patch), ThumbnailCache())


class PhoneSocketTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.state = GatewayState()
        self.state.link_status(True, window=2)
        self.latest = Latest()
        self.gateway = PhoneGateway(self.latest, self.state, "test")
        context, self.pin, pem = server_tls(ipaddress.ip_address("127.0.0.1"))
        self.client = ssl.create_default_context(cadata=pem)
        self.server = await serve(self.gateway.handle, "127.0.0.1", 0, ssl=context, origins=[None])
        self.url = f"wss://127.0.0.1:{self.server.sockets[0].getsockname()[1]}/"

    async def asyncTearDown(self):
        self.server.close()
        await self.server.wait_closed()

    async def pair(self, ws):
        cert = ws.transport.get_extra_info("ssl_object").getpeercert(binary_form=True)
        self.assertEqual(self.pin, base64.urlsafe_b64encode(hashlib.sha256(cert).digest()).decode().rstrip("="))
        await ws.send(json.dumps(dict(type="auth", token="test")))
        self.assertEqual(json.loads(await ws.recv())["type"], "ready")
        self.assertEqual(json.loads(await ws.recv())["revision"], -1)

    async def photo_message(self, ws, kind):
        async with asyncio.timeout(3):
            while True:
                data = json.loads(await ws.recv())
                if data["type"] == kind:
                    return data

    async def test_photo_upload_and_cancel(self):
        self.state.link_status(True, can_photo=True)
        session = Mock()
        session.link = Device()  # Simulates lost acknowledgements including PHOTO_END.
        session.display.return_value = (2, "image", "happy")
        pixels = bytes(range(240)) * 140
        async with connect(self.url, ssl=self.client) as ws:
            await self.pair(ws)
            for ident in (1, 2):
                await ws.send(json.dumps(dict(type="photo", id=ident,
                                              pixels=base64.b64encode(pixels).decode())))
                self.assertEqual((await self.photo_message(ws, "progress"))["percent"], 0)
                self.state.apply(session, artwork=True)
                job = self.state.command[0]
                if ident == 2:
                    await ws.send(json.dumps(dict(type="cancel_photo", id=ident)))
                    self.assertTrue(await asyncio.to_thread(job.cancel.wait, 1))
                await asyncio.to_thread(self.state.apply, session)
                result = await self.photo_message(ws, "result")
                self.assertEqual(result["ok"], ident == 1)
                self.assertEqual(result.get("cancelled", False), ident == 2)
                self.assertEqual(session.link.data, pixels)
                self.assertTrue(self.state.snapshot(None)["imageVisible"])
                if ident == 1:
                    self.assertEqual(job.percent, 100)

    async def test_photo_disconnect(self):
        self.state.link_status(True, can_photo=True)
        async with connect(self.url, ssl=self.client) as ws:
            await self.pair(ws)
            await ws.send(json.dumps(dict(type="photo", id=1, pixels="A"*44800)))
            await self.photo_message(ws, "progress")
            job = self.state.command[0]
        self.assertTrue(await asyncio.to_thread(job.cancel.wait, 2))
        session = Mock()
        self.state.apply(session)
        session.link.request.assert_not_called()

    async def test_cat_selection_during_music(self):
        self.state.link_status(True, can_set_cat=True)
        self.state.observe_display((1, "music", "scuba"))
        async with connect(self.url, ssl=self.client) as ws:
            await self.pair(ws)
            await ws.send(json.dumps(dict(type="set_cat", id=7, cat="happy")))
            for _ in range(100):
                if self.state.command:
                    break
                await asyncio.sleep(.01)
            session = Mock()
            session.display.return_value = (2, "music", "happy")
            self.state.apply(session)
            session.cat.assert_called_once_with("happy")
            session.view.assert_not_called()
            self.assertEqual(self.state.mode, "music")
            self.assertEqual(json.loads(await asyncio.wait_for(ws.recv(), 3)),
                             dict(type="result", id=7, ok=True))

    async def test_invalid_cat_rejected(self):
        async with connect(self.url, ssl=self.client) as ws:
            await self.pair(ws)
            await ws.send(json.dumps(dict(type="set_cat", id=7, cat="unknown")))
            with self.assertRaises(ConnectionClosed):
                await ws.recv()
            self.assertIsNone(self.state.command)

    async def test_auth_and_origin(self):
        with self.assertRaises(InvalidStatus):
            async with connect(self.url, ssl=self.client, origin="http://localhost:8081"):
                pass
        async with connect(self.url, ssl=self.client) as ws:
            await ws.send(json.dumps(dict(type="auth", token="bad")))
            with self.assertRaises(ConnectionClosed):
                await ws.recv()
        self.assertIsNone(self.latest.get())

    async def test_mirror_status_control_and_disconnect(self):
        async with connect(self.url, ssl=self.client) as ws:
            await self.pair(ws)
            await ws.send(json.dumps(dict(type="media", revision=1, media=track(cover=cover()))))
            status = json.loads(await asyncio.wait_for(ws.recv(), 3))
            self.assertEqual(status["revision"], 1)
            self.assertFalse(status["device"]["metadataAck"])
            self.assertNotIn("media", status)
            self.assertTrue(self.latest.get().playing)
            await ws.send(json.dumps(dict(type="set_view", id=4, mode="music")))
            for _ in range(100):
                if self.state.command:
                    break
                await asyncio.sleep(.01)
            session = Mock()
            self.state.apply(session)
            session.view.assert_called_once_with(True)
            self.assertEqual(json.loads(await asyncio.wait_for(ws.recv(), 3)),
                             dict(type="result", id=4, ok=True))
        for _ in range(100):
            if not self.gateway.active:
                break
            await asyncio.sleep(.01)
        self.assertFalse(self.latest.get().playing)

    async def test_no_raw_serial_or_stale_updates(self):
        for bad in [dict(type="serial", payload="hello"), dict(type="media", revision=1, media=track(title="Old"))]:
            async with connect(self.url, ssl=self.client) as ws:
                await self.pair(ws)
                await ws.send(json.dumps(dict(type="media", revision=2, media=track(title="New"))))
                await ws.send(json.dumps(bad))
                with self.assertRaises(ConnectionClosed):
                    await ws.recv()
                self.assertEqual(self.latest.get().title, "New")
            await asyncio.sleep(.05)


class PairingTests(unittest.TestCase):
    def test_private_qr(self):
        from meowpod_phone import pairing_image
        code = "192.168.1.20/" + "a"*43 + "/" + "b"*32
        image = pairing_image(code)
        self.assertEqual(image.width, image.height)
        self.assertEqual(image.getpixel((0, 0)), (255, 255, 255))

    def test_firmware_negotiation(self):
        from meowpod_gateway import firmware_version
        from meowpod_serial import FEATURE_FIRMWARE_INFO, Cmd, ProtocolError
        link = Mock(features=0)
        self.assertIsNone(firmware_version(link))
        link.request.assert_not_called()
        link.features = FEATURE_FIRMWARE_INFO
        link.request.return_value = "FW 0.8.2"
        self.assertEqual(firmware_version(link), "0.8.2")
        link.request.assert_called_once_with(Cmd.FIRMWARE_INFO)
        link.request.return_value = "FW invalid label"
        with self.assertRaises(ProtocolError):
            firmware_version(link)
