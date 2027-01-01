"""V0.8 local companion gateway: Windows media -> MeowLink + authenticated web preview."""
import argparse
import asyncio
import base64
from concurrent.futures import Future
import io
import json
from pathlib import Path
import secrets
import re
import struct
import sys
import threading
import time

from PIL import Image
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from meowpod_serial import FEATURE_FIRMWARE_INFO, FEATURE_PHOTO, upload_photo, Cmd, FEATURE_VIEW, FEATURE_STATE, FEATURE_CAT, CATS, parse_display, Link, ProtocolError, SERVICES, Session
from meowpod_windows import (Latest, Mirror, WindowsSource, add_transport_args,
                             configure_transport, observe, open_transport)

PORT = 8765
ORIGINS = ("http://localhost:8081", "http://127.0.0.1:8081")
PROVIDERS = {value: key for key, value in SERVICES.items()}


class PhotoCommand:
    def __init__(self, action, pixels=None):
        self.action = action
        self.pixels = pixels
        self.cancel = threading.Event()
        self.percent = 0

    def progress(self, done, total):
        self.percent = done * 100 // total

    def execute(self, session):
        if self.cancel.is_set():
            raise InterruptedError()
        if self.action == "upload":
            upload_photo(session.link, self.pixels, self.progress, self.cancel.is_set)
        elif self.action == "clear":
            session.link.request(Cmd.PHOTO_CLEAR)
        else:
            session.view(2)


class GatewayState:
    """Thread-safe latest acknowledgments; no queued media or speculative device view."""
    def __init__(self):
        self.lock = threading.RLock()
        self.firmware = None
        self.connected = False
        self.error = "Waiting for MeowLink"
        self.revision = self.cat = None
        self.can_set_cat = self.can_photo = self.has_photo = False
        self.mode = None
        self.track = self.art = self.displayed = None
        self.acked_duration = None
        self.art_state = "pending"
        self.window = None
        self.command = None
        self.generation = 0
        self.source_status = "waiting"

    def link_status(self, connected, error="", window=None, can_set_cat=False, can_photo=False, firmware=None):
        with self.lock:
            self.generation += 1
            self.firmware = firmware if connected else None
            self.can_photo = connected and can_photo
            self.has_photo = False
            self.can_set_cat = connected and can_set_cat
            self.revision = self.cat = None
            self.connected, self.error, self.window = connected, error, window
            self.mode = self.track = self.art = self.displayed = None
            self.acked_duration = None
            self.art_state = "pending"
            if self.command is not None:
                _, future = self.command
                self.command = None
                if future.set_running_or_notify_cancel():
                    future.set_result((False, "Device connection changed"))

    def observe_display(self, report, available=None):
        revision, mode, cat = report
        with self.lock:
            if not self.connected:
                return
            # Unsigned serial arithmetic accepts wrap, never a delayed older event.
            if self.revision is not None and (revision - self.revision) % (1 << 32) >= (1 << 31):
                return
            self.revision, self.mode, self.cat = revision, mode, cat
            if available is not None:
                self.has_photo = available

    def submit(self, mode):
        future = Future()
        with self.lock:
            if isinstance(mode, PhotoCommand):
                if not self.can_photo or (mode.action != "upload" and not self.has_photo):
                    future.set_result((False, "Photo unavailable"))
                    return future
            elif mode not in ("cats", "music") and (mode not in CATS or not self.can_set_cat):
                future.set_result((False, "Cat selection unavailable"))
                return future
            if not self.connected or self.command is not None:
                future.set_result((False, "Device unavailable or command already queued"))
            else:
                self.command = (mode, future)
        return future

    def apply(self, session, artwork=False):
        """Only the serial worker calls this, including between artwork batches."""
        with self.lock:
            command = self.command
            if artwork and command and isinstance(command[0], PhotoCommand):
                return
            self.command = None
        if command is None:
            return
        mode, future = command
        if not future.set_running_or_notify_cancel():
            return
        try:
            if isinstance(mode, PhotoCommand):
                try:
                    mode.execute(session)
                except InterruptedError:
                    if not mode.cancel.is_set():
                        raise
                    future.set_result((False, "Cancelled"))
                    return
                self.observe_display(session.display())
                confirmed = not self.has_photo if mode.action == "clear" else self.mode == "image"
                future.set_result((confirmed, "Photo readback"))
                return
            if mode in CATS:
                session.cat(mode)
                # Require an authoritative readback even if the change event was lost.
                report = session.display()
                self.observe_display(report)
                confirmed = report[2] == mode
                future.set_result((confirmed, "Cat confirmed" if confirmed else "Cat selection changed"))
                return
            session.view(mode == "music")
        except (OSError, TimeoutError, ProtocolError):
            with self.lock:
                self.mode = None
            future.set_result((False, "Device command unconfirmed"))
            raise
        with self.lock:
            self.mode = mode
        future.set_result((True, "Mode acknowledged"))

    def snapshot(self, media):
        with self.lock:
            # A duration correction needs another TRACK ACK but keeps the same cover.
            art_matches = bool(self.connected and media and self.track == media.track_id
                               and self.art == media.art[0])
            return {
                "firmware": self.firmware, "protocol": "V1" if self.connected else None,
                "connected": self.connected, "error": self.error,
                "canSetCat": self.can_set_cat, "cat": self.cat, "displayRevision": self.revision,
                # Phase 3 clients only accept cats/music/null. Do not mislabel a photo.
                "imageVisible": self.mode == "image",
                "canPhoto": self.can_photo, "hasPhoto": self.has_photo,
                "mode": None if self.mode == "image" else self.mode, "generation": self.generation, "window": self.window,
                "metadataAck": art_matches and self.acked_duration == media.duration,
                "artwork": self.art_state if art_matches else "pending",
                "displayed": art_matches and self.displayed == (self.track, self.art),
            }


class GatewayLink(Link):
    """Observe successful existing protocol operations, not a second serial client."""
    def __init__(self, state, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.gateway = state

    def exchange(self, commands, timeout=12):
        try:
            replies = super().exchange(commands, timeout)
            with self.gateway.lock:
                self.gateway.window = self.window
                for (cmd, payload), reply in zip(commands, replies):
                    if cmd == Cmd.GET_STATE and self.features & FEATURE_PHOTO:
                        self.gateway.observe_display(parse_display(reply), reply.split()[-1] == "1")
                    if cmd == Cmd.TRACK:
                        track, art, duration = struct.unpack_from("<III", payload)
                        same_art = self.gateway.art == art
                        if (track, art) != (self.gateway.track, self.gateway.art):
                            self.gateway.displayed = None
                        self.gateway.track, self.gateway.art = track, art
                        self.gateway.acked_duration = duration
                        if not art:
                            self.gateway.art_state = "missing"
                        elif reply == "CACHED":
                            self.gateway.art_state = "cached"
                        elif not same_art or self.gateway.art_state != "transferring":
                            self.gateway.art_state = "pending"
            return replies
        finally:
            # Events may arrive during other ACKs. Never equate ART_READY with display.
            with self.gateway.lock:
                for event in self.events:
                    fields = event.split()
                    if fields[:1] == ["STATE_CHANGED"] and self.features & FEATURE_STATE:
                        try:
                            self.gateway.observe_display(parse_display(event, "STATE_CHANGED"), fields[-1] == "1")
                        except ProtocolError:
                            self.diagnostic("Ignoring malformed display event")
                    if len(fields) == 3 and fields[0] == "ART_DISPLAYED":
                        try:
                            self.gateway.displayed = (int(fields[2]), int(fields[1]))  # wire: artId trackId
                        except ValueError:
                            pass
                self.events.clear()

    def upload(self, art_id, raw, **kwargs):
        with self.gateway.lock:
            self.gateway.art_state = "transferring"
        try:
            uploaded = super().upload(art_id, raw, **kwargs)
        except Exception:
            with self.gateway.lock:
                self.gateway.art_state = "pending"
            raise
        with self.gateway.lock:
            self.gateway.art_state = "verified" if uploaded else "cached"
            self.gateway.window = self.window
        return uploaded


class GatewayMirror(Mirror):
    def __init__(self, link, latest, stop, state, session):
        super().__init__(link, latest, stop)
        self.gateway, self.session = state, session
        self.next_display = time.monotonic() + 10

    def checkpoint(self, art_id):
        super().checkpoint(art_id)
        self.gateway.apply(self.session, artwork=True)

    def pump(self):
        self.gateway.apply(self.session)
        super().pump()
        if self.link.features & FEATURE_STATE and time.monotonic() >= self.next_display:
            self.gateway.observe_display(self.session.display())
            self.next_display = time.monotonic() + 10
        with self.gateway.lock:
            self.gateway.window = self.link.window


def firmware_version(link):
    if not link.features & FEATURE_FIRMWARE_INFO:
        return None
    reply = link.request(Cmd.FIRMWARE_INFO)
    if not re.fullmatch(r"FW [0-9][0-9A-Za-z.+-]{0,31}", reply):
        raise ProtocolError("Invalid firmware version")
    return reply[3:]


def serial_worker(args, latest, stop, state, make_link=GatewayLink):
    port = args.port
    delay = 1
    with (args.log_file.open("a", encoding="utf-8") if args.verbose else io.StringIO()) as log:
        while not stop.is_set():
            link = None
            try:
                link, port = open_transport(make_link, port, args, log, stop, state)
                link.seq = secrets.randbelow(65536)
                session = Session(link)
                session.hello()
                if not link.features & FEATURE_VIEW:
                    raise ProtocolError("Gateway requires V0.6.5 or newer")
                reports = bool(link.features & FEATURE_STATE)
                state.link_status(True, window=link.window,
                                  can_set_cat=bool(reports and link.features & FEATURE_CAT),
                                  can_photo=bool(reports and link.features & FEATURE_PHOTO),
                                  firmware=firmware_version(link))
                if reports:
                    state.observe_display(session.display())
                print("MeowPod connected.", flush=True)
                mirror = GatewayMirror(link, latest, stop, state, session)
                while not stop.is_set():
                    mirror.pump()
                    delay = 1
                    stop.wait(.1)
            except (OSError, TimeoutError, ProtocolError) as exc:
                if stop.is_set():
                    break
                state.link_status(False, str(exc)[:240])
                print(f"Link unavailable: {exc}; retrying in {delay}s.", flush=True)
            finally:
                state.link_status(False, state.error or "Link disconnected")
                if link is not None:
                    try:
                        link.close()
                    except OSError:
                        pass
            if stop.wait(delay):
                break
            delay = min(8, delay * 2)


def encode_cover(raw):
    """Use the same 160x160 RGB565 image as firmware; no new device transfer."""
    rgb = bytearray()
    for (pixel,) in struct.iter_unpack("<H", raw):
        rgb.extend(((pixel >> 11) * 255 // 31, (pixel >> 5 & 63) * 255 // 63,
                    (pixel & 31) * 255 // 31))
    buffer = io.BytesIO()
    Image.frombytes("RGB", (160, 160), bytes(rgb)).save(buffer, format="JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


class SnapshotEncoder:
    def __init__(self):
        self.cover_id = None
        self.cover = None

    def snapshot(self, latest, state):
        media = latest.get()
        info = None
        if media:
            art_id, _, raw = media.art
            info = {
                "trackId": media.track_id, "title": media.title[:256], "artist": media.artist[:256],
                "provider": PROVIDERS.get(media.service, "other"), "source": media.source[:256],
                "duration": media.duration / 1000 if media.duration else None,
                "position": media.current(time.monotonic()) / 1000, "playing": media.playing,
                "artId": art_id,
            }
            if art_id and art_id != self.cover_id:
                self.cover = encode_cover(raw)
                self.cover_id = art_id
                info["cover"] = self.cover
        if not media or not media.art[0]:
            self.cover_id = self.cover = None
        return {"type": "snapshot", "media": info, "sourceStatus": state.source_status,
                "device": state.snapshot(media)}


def message(raw):
    if not isinstance(raw, str):
        raise ValueError("Text JSON required")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Object required")
    return data


def display_command(data):
    if type(data.get("id")) is not int or not 1 <= data["id"] <= 2**31-1:
        raise ValueError("Invalid request ID")
    if set(data) == {"type", "id", "mode"} and data["type"] == "set_view" and data["mode"] in ("cats", "music"):
        return data["mode"]
    if set(data) == {"type", "id", "cat"} and data["type"] == "set_cat" and data["cat"] in CATS:
        return data["cat"]
    raise ValueError("Unsupported display command")


class Gateway:
    def __init__(self, latest, state, token):
        self.latest, self.state, self.token = latest, state, token
        self.active = False

    async def handle(self, ws):
        if ws.request.path != "/":
            await ws.close(1008, "Invalid endpoint")
            return
        # One authenticated browser; auth required before any media or commands.
        try:
            auth = message(await asyncio.wait_for(ws.recv(), 5))
            if (set(auth) != {"type", "token"} or auth["type"] != "auth"
                    or not isinstance(auth["token"], str)
                    or not secrets.compare_digest(auth["token"].encode(), self.token.encode())):
                raise ValueError("Invalid pairing code")
        except (ValueError, TimeoutError):
            await ws.close(1008, "Invalid pairing code")
            return
        except ConnectionClosed:
            return
        if self.active:
            await ws.close(1008, "One browser at a time")
            return
        self.active = True
        tasks = []
        try:
            await ws.send(json.dumps({"type": "ready", "version": 1}))
            tasks = [asyncio.create_task(self.publish(ws)), asyncio.create_task(self.receive(ws))]
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        except ConnectionClosed:
            pass
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            self.active = False

    async def publish(self, ws):
        encoder = SnapshotEncoder()
        while True:
            await ws.send(json.dumps(encoder.snapshot(self.latest, self.state), ensure_ascii=False))
            await asyncio.sleep(.5)

    async def receive(self, ws):
        while True:
            try:
                data = message(await ws.recv())
                selection = display_command(data)
            except ValueError:
                await ws.close(1008, "Unsupported command")
                return
            future = self.state.submit(selection)
            try:
                ok, detail = await asyncio.wait_for(asyncio.wrap_future(future), 30)
            except TimeoutError:
                ok, detail = False, "Device command timed out"
            await ws.send(json.dumps({"type": "result", "id": data["id"], "ok": ok, "detail": detail}))


class ObservedSource:
    """Report source availability separately without changing V0.7 observe/freeze behavior."""
    def __init__(self, source, state):
        self.source, self.state = source, state

    async def poll(self, publish):
        try:
            present = await self.source.poll(publish)
        except (OSError, RuntimeError, TimeoutError):
            self.state.source_status = "unavailable"
            raise
        self.state.source_status = "active" if present else "waiting"
        return present

    def reset(self):
        self.source.reset()


async def run(args, source, token):
    latest, state, stop = Latest(), GatewayState(), threading.Event()
    gateway = Gateway(latest, state, token)
    # Start listening before touching the serial port, so a port collision fails safely.
    async with serve(gateway.handle, "127.0.0.1", PORT, origins=ORIGINS,
                     max_size=1024, max_queue=2, compression=None, open_timeout=5):
        print(f"Gateway: ws://127.0.0.1:{PORT} | Pairing code: {token}", flush=True)
        worker = threading.Thread(target=serial_worker, args=(args, latest, stop, state), daemon=True)
        worker.start()
        try:
            await observe(ObservedSource(source, state), latest)
        finally:
            stop.set()
            await asyncio.to_thread(worker.join, 3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_transport_args(parser)
    parser.add_argument("--window", type=int, choices=(1, 2, 4), default=4)
    parser.add_argument("--service", choices=("auto", *SERVICES), default="auto")
    parser.add_argument("--source", help="Optional Windows source application ID substring")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--log-file", type=Path, default=Path("meowpod-gateway.log"))
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("Live media gateway requires Windows 10/11.")
    if not configure_transport(parser, args):
        return
    try:
        source = WindowsSource(args.service, args.source, metadata_only=args.metadata_only)
        if args.verbose:
            with args.log_file.open("a", encoding="utf-8"):
                pass
    except (ImportError, OSError) as exc:
        parser.error(str(exc))
    try:
        asyncio.run(run(args, source, secrets.token_urlsafe(24)))
    except KeyboardInterrupt:
        pass
    except OSError as exc:
        parser.error(f"Cannot start loopback gateway: {exc}")


if __name__ == "__main__":
    main()
