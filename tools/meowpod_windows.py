"""MeowPod read-only Windows now-playing companion (GSMTC) over serial or BLE."""
import argparse
import asyncio
from collections import OrderedDict
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import re
from pathlib import Path
import secrets
import struct
import sys
import threading
import time
import zlib

from PIL import Image

from meowpod_serial import (
    Cmd, FEATURE_VIEW, Link, MAX_DURATION, ProtocolError, SERVICES, Session,
    prepare_art, rgb565, track_payload,
)

POLL_SECONDS = 0.5
STATE_SECONDS = 5
HEARTBEAT_SECONDS = 4
STATE_SYNC_SECONDS = HEARTBEAT_SECONDS
DRIFT_MS = 1200
ART_REFRESH_SECONDS = 10
TRANSITION_CONFIRM_SECONDS = 0.4
TRANSITION_MAX_SECONDS = 1.5
ART_SETTLE_SECONDS = 1.0
ART_CACHE_ENTRIES = 8
PING_TIMEOUT = 4
MAX_THUMBNAIL = 8 * 1024 * 1024
FALLBACK_ART = (0, rgb565(65, 70, 90), b"")


def service_for(source):
    """Use identifiable application IDs only; browser IDs are ambiguous."""
    name = source.casefold()
    if "spotify" in name:
        return SERVICES["spotify"]
    if "youtube" in name or "ytmusic" in name:
        return SERVICES["youtube"]
    if name == "com.apple.android.music" or "applemusic" in name or "apple.music" in name or "itunes" in name:
        return SERVICES["apple"]
    return SERVICES["other"]


def clamp_ms(position, duration=0):
    return max(0, min(int(position), duration or MAX_DURATION))


def timeline_values(timeline, playing, rate=1.0, now=None):
    """WinRT positions are relative to the reported start and last update."""
    start = timeline.start_time
    duration = clamp_ms((timeline.end_time - start).total_seconds() * 1000)
    position = max(0, (timeline.position - start).total_seconds() * 1000)
    if playing:
        updated = timeline.last_updated_time
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        age = ((now or datetime.now(timezone.utc)) - updated).total_seconds()
        # Some publishers return a default/uninitialized timestamp.
        if 0 <= age <= MAX_DURATION / 1000:
            position += age * 1000 * rate
    return duration, clamp_ms(position, duration)


@dataclass(frozen=True)
class Media:
    source: str
    title: str
    artist: str
    album: str
    number: int
    service: int
    duration: int
    position: int
    playing: bool
    anchor: float
    rate: float = 1.0
    art: tuple = FALLBACK_ART

    @property
    def identity(self):
        return (self.source, self.title, self.artist, self.album, self.number, self.service)

    @property
    def track_id(self):
        return zlib.crc32(json.dumps(self.identity, ensure_ascii=False).encode("utf-8")) or 1

    @property
    def key(self):
        return (self.identity, self.duration, self.art[0], self.art[1])

    def current(self, now):
        elapsed = max(0, now - self.anchor) if self.playing else 0
        return clamp_ms(self.position + elapsed * 1000 * self.rate, self.duration)

    def paused(self, now):
        return replace(self, playing=False, position=self.current(now), anchor=now)


class MediaGate:
    """Coalesce independently updated Windows metadata/timeline fields."""
    def __init__(self):
        self.accepted = None
        self.pending = None
        self.pending_since = 0
        self.started = None

    def accept(self, media, now):
        key = (media.identity, media.duration)
        if self.accepted is None or key == self.accepted:
            self.accepted = key
            self.pending = self.started = None
            return True
        if self.started is None:
            self.started = now
        if self.pending != key:
            self.pending = key
            self.pending_since = now
        if (now - self.pending_since >= TRANSITION_CONFIRM_SECONDS
                or now - self.started >= TRANSITION_MAX_SECONDS):
            self.accepted = key
            self.pending = self.started = None
            return True
        return False


class ThumbnailCache:
    """Bound host memory; identical thumbnail bytes need no RGB565 re-encode."""
    def __init__(self, limit=ART_CACHE_ENTRIES):
        self.limit = limit
        self.entries = OrderedDict()

    def convert(self, raw):
        digest = hashlib.sha256(raw).digest()
        if digest in self.entries:
            self.entries.move_to_end(digest)
            return self.entries[digest]
        art = prepare_art(io.BytesIO(raw))
        self.entries[digest] = art
        while len(self.entries) > self.limit:
            self.entries.popitem(last=False)
        return art


class Latest:
    """One immutable snapshot, not a queue of stale track updates."""
    def __init__(self):
        self.lock = threading.Lock()
        self.media = None

    def publish(self, media):
        with self.lock:
            self.media = media

    def get(self):
        with self.lock:
            return self.media


async def thumbnail_bytes(reference):
    from winrt.windows.storage.streams import InputStreamOptions
    stream = await reference.open_read_async()
    try:
        size = stream.size
        if not 0 < size <= MAX_THUMBNAIL:
            raise ValueError("thumbnail is empty or larger than 8 MiB")
        # Read through the projected IBuffer; the returned length is authoritative.
        # BytesIO.getvalue can share the completed buffer on CPython. Avoid a
        # second full-size copy when returning a thumbnail of up to 8 MiB.
        data = io.BytesIO()
        while data.tell() < size:
            count = min(65536, size - data.tell())
            result = await stream.read_async(bytearray(count), count, InputStreamOptions.NONE)
            block = bytes(result)
            if not 0 < len(block) <= count:
                raise ValueError("truncated thumbnail")
            data.write(block)
        return data.getvalue()
    finally:
        stream.close()


class WindowsSource:
    """All WinRT objects stay on the async polling thread."""
    def __init__(self, override="auto", source_filter=None, clock=time.monotonic, *, metadata_only=False):
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus,
        )
        self.manager_type = GlobalSystemMediaTransportControlsSessionManager
        self.playing_status = GlobalSystemMediaTransportControlsSessionPlaybackStatus.PLAYING
        self.manager = None
        self.clock = clock
        self.override = override
        self.source_filter = source_filter.casefold() if source_filter else None
        self.art_identity = None
        self.art = FALLBACK_ART
        self.art_due = 0
        self.gate = MediaGate()
        self.thumbnails = None if metadata_only else ThumbnailCache()
        self.previous_art = None
        self.art_candidate = None

    def select(self):
        current = self.manager.get_current_session()
        if not self.source_filter:
            # Windows can surface a dormant player between two browser songs.
            # Let an initial paused session through, but a different application
            # must be playing before it can displace the displayed track.
            if (current is None or self.art_identity is None
                    or current.source_app_user_model_id == self.art_identity[0]
                    or current.get_playback_info().playback_status == self.playing_status):
                return current
            return next((s for s in self.manager.get_sessions()
                         if s.source_app_user_model_id == self.art_identity[0]
                         and s.get_playback_info().playback_status == self.playing_status), None)
        if current and self.source_filter in current.source_app_user_model_id.casefold():
            return current
        matches = [s for s in self.manager.get_sessions()
                   if self.source_filter in s.source_app_user_model_id.casefold()]
        return next((s for s in matches
                     if s.get_playback_info().playback_status == self.playing_status),
                    matches[0] if matches else None)

    def reset(self):
        self.manager = None

    def snapshot(self, session, props):
        info = session.get_playback_info()
        playing = info.playback_status == self.playing_status
        rate = float(info.playback_rate or 1)
        if not math.isfinite(rate) or not 0 < rate <= 4:
            rate = 1.0
        duration, position = timeline_values(session.get_timeline_properties(), playing, rate)
        source = session.source_app_user_model_id
        service = service_for(source)
        if service == SERVICES["other"] and self.override != "auto":
            service = SERVICES[self.override]
        return Media(source, props.title or "Unknown track", props.artist or "",
                     props.album_title or "", props.track_number, service,
                     duration, position, playing, self.clock(), rate)

    async def poll(self, publish):
        if self.manager is None:
            self.manager = await asyncio.wait_for(self.manager_type.request_async(), 5)
        session = self.select()
        if session is None:
            return False
        props = await asyncio.wait_for(session.try_get_media_properties_async(), 3)
        if props is None or not (props.title or props.artist):
            return False
        media = self.snapshot(session, props)
        # The session can pause while its asynchronous properties are loading.
        if (not self.source_filter and self.art_identity and not media.playing
                and media.source != self.art_identity[0]):
            return False
        now = self.clock()
        if not self.gate.accept(media, now):
            return True  # A transient duration/title combination is not a new track.
        if self.art_identity != media.identity:
            self.previous_art = (self.art_identity, self.art[0])
            previous_identity = self.art_identity
            self.art_identity = media.identity
            self.art = FALLBACK_ART
            self.art_candidate = None
            # A provider may briefly return the previous song's thumbnail.
            # Let same-app song changes settle; a new source is independent.
            self.art_due = now + (ART_SETTLE_SECONDS if previous_identity
                                  and previous_identity[0] == media.source else 0)
        publish(replace(media, art=self.art))
        if self.thumbnails is not None and now >= self.art_due:
            self.art_due = now + (ART_REFRESH_SECONDS if self.art[0] else 2)
            if props.thumbnail is not None:
                try:
                    raw = await asyncio.wait_for(thumbnail_bytes(props.thumbnail), 3)
                    art = await asyncio.to_thread(self.thumbnails.convert, raw)
                    del raw  # Release the source thumbnail before waiting for fresh metadata.
                except (OSError, ValueError, RuntimeError, TimeoutError, Image.DecompressionBombError) as exc:
                    print(f"Artwork unavailable: {exc}", flush=True)
                else:
                    current = self.select()
                    if current is not None:
                        fresh_props = await asyncio.wait_for(current.try_get_media_properties_async(), 3)
                        if fresh_props is not None:
                            fresh = self.snapshot(current, fresh_props)
                            if fresh.identity != media.identity or not self.gate.accept(fresh, self.clock()):
                                self.art_due = 0
                                return True
                            # If a different song in the same app briefly exposes
                            # its predecessor's cover, confirm it on a later poll.
                            # Sharing an explicit album is legitimate and needs no delay.
                            previous, previous_id = self.previous_art or (None, 0)
                            different_album = previous and (not fresh.album or previous[3] != fresh.album)
                            suspect = (not self.art[0] and previous and previous[0] == fresh.source
                                       and different_album and art[0] == previous_id)
                            if suspect and self.art_candidate != art[0]:
                                self.art_candidate = art[0]
                                self.art_due = self.clock() + ART_SETTLE_SECONDS
                                return True
                            self.art_candidate = None
                            self.art = art
                            self.art_due = self.clock() + ART_REFRESH_SECONDS
                            publish(replace(fresh, art=art))
        return True


class Superseded(Exception):
    """Cancel at an acknowledged artwork boundary, not mid-packet."""


class Mirror:
    """Single owner of the MeowLink connection."""
    def __init__(self, link, latest, stop, clock=time.monotonic):
        self.link = link
        self.latest = latest
        self.stop = stop
        self.clock = clock
        self.sent_key = None
        self.sent_position = 0
        self.sent_playing = False
        self.sent_at = 0
        self.last_io = clock()
        self.window_ceiling = link.window

    def record(self, position, playing, now):
        self.sent_position = position
        self.sent_playing = playing
        self.sent_at = now
        self.last_io = self.clock()

    def state(self, media, now):
        position = media.current(now)
        predicted = clamp_ms(self.sent_position + (
            max(0, now - self.sent_at) * 1000 if self.sent_playing else 0
        ), media.duration)
        if (media.playing != self.sent_playing or abs(position - predicted) >= DRIFT_MS
                or (not media.playing and position // 1000 != self.sent_position // 1000)
                or (media.playing and now - self.sent_at >= STATE_SYNC_SECONDS)):
            self.link.request(Cmd.STATE, struct.pack("<IIB", media.track_id, position, int(media.playing)))
            self.record(position, media.playing, now)

    def send_track(self, media):
        art_id, color, _ = media.art
        now = self.clock()
        position = media.current(now)
        reply = self.link.request(Cmd.TRACK, track_payload(
            media.track_id, art_id, media.duration, position, color,
            media.service, media.playing, media.title, media.artist))
        self.sent_key = media.key
        self.record(position, media.playing, now)
        return reply

    def checkpoint(self, art_id):
        if self.stop.is_set():
            raise Superseded()
        media = self.latest.get()
        if media is None or media.art[0] != art_id:
            raise Superseded()
        # TRACK with the same requested art ID preserves the firmware's
        # receiving transaction. Duration corrections and same-album
        # song changes should not throw away already verified pixels.
        if media.key != self.sent_key:
            self.send_track(media)
        else:
            self.state(media, self.clock())
        self.link.events.clear()

    def ping(self):
        try:
            self.link.request(Cmd.PING, timeout=PING_TIMEOUT)
        except TimeoutError:
            # PING is idempotent. Retry before HELLO clears a valid track,
            # staying comfortably inside the 15-second firmware lease.
            print("Heartbeat ACK missing; retrying once.", flush=True)
            self.link.request(Cmd.PING, timeout=PING_TIMEOUT)
        self.last_io = self.clock()

    def pump(self):
        now = self.clock()
        media = self.latest.get()
        if media is not None:
            if media.key != self.sent_key:
                art_id, _, raw = media.art
                reply = self.send_track(media)
                if art_id and reply != "CACHED":
                    started = self.clock()
                    try:
                        self.link.upload(art_id, raw, checkpoint=lambda: self.checkpoint(art_id))
                    except Superseded:
                        self.sent_key = None
                        print("Artwork superseded; syncing latest track.", flush=True)
                        return
                    self.last_io = self.clock()
                    # Only a partial transfer needs single-packet recovery.
                    # After a later clean transfer, probe back toward the negotiated limit.
                    if not self.link.last_upload_recovered and self.link.window < self.window_ceiling:
                        self.link.window = min(self.window_ceiling, 2 * self.link.window)
                    print(f"Artwork ready ({self.clock() - started:.1f}s).", flush=True)
                elif art_id:
                    print("Artwork cache hit.", flush=True)
                current = self.latest.get()
                if current is not None and current.key == self.sent_key:
                    self.state(current, self.clock())
            else:
                self.state(media, now)
        if self.clock() - self.last_io >= HEARTBEAT_SECONDS:
            self.ping()
        self.link.events.clear()


def add_transport_args(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--port", default="rfc2217://localhost:4000",
                       help="Wokwi RFC2217 URL, COM port or ble://ADDRESS (default: %(default)s)")
    group.add_argument("--ble", nargs="?", const="", metavar="ADDRESS",
                       help="connect to one advertising Pod or specify its Bluetooth address")
    group.add_argument("--list-ble", action="store_true", help="list nearby Pods without pairing or reading media")
    parser.add_argument("--metadata-only", action="store_true",
                        help="skip thumbnail retrieval, decoding and cover transfers")


def configure_transport(parser, args):
    """Return False for discovery only. Keep Bleak optional for all serial users."""
    if args.ble is not None:
        args.port = "ble://" + args.ble
    if not args.list_ble and not args.port.startswith("ble://"):
        return True
    if getattr(args, "monitor", False):
        parser.error("--monitor cannot be combined with Bluetooth discovery or sharing")
    address = args.port[6:] if not args.list_ble else ""
    if address and not re.fullmatch(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", address):
        parser.error("Specify a Windows Bluetooth address from --list-ble, e.g. AA:BB:CC:DD:EE:FF")
    try:
        import bleak  # noqa: F401 - fail before opening the Windows media source
    except ImportError:
        parser.error("Install tools/requirements-v0.9-windows-ble.txt to use Bluetooth.")
    if args.list_ble:
        from meow_ble import scan_pods
        try:
            devices = asyncio.run(scan_pods())
        except KeyboardInterrupt:
            return False
        except Exception as exc:
            parser.error(f"Bluetooth scan failed ({type(exc).__name__}). Check Bluetooth and permissions.")
        for device in devices:
            print(f"MeowPod service at {device.address}")
        if not devices:
            print("No advertising Pod found. Check color_ble firmware and disconnect other hosts.")
        return False
    args.window = 1
    print("BLE: pair using the PIN on your Pod's USB monitor. Ctrl+C stops sharing.", flush=True)
    return True


def open_transport(factory, port, args, log, stop, *prefix):
    """Keep one peer for this process. Never auto-switch to another advertising Pod."""
    if port.startswith("ble://"):
        link = factory(*prefix, port, args.verbose, log, stop=stop)
        link.window_limit = 1
        port = "ble://" + link.port.address
    else:
        link = factory(*prefix, port, args.verbose, log)
        link.window_limit = args.window
    return link, port


def serial_worker(args, latest, stop):
    port = args.port
    delay = 1
    with (args.log_file.open("a", encoding="utf-8") if args.verbose else io.StringIO()) as log:
        while not stop.is_set():
            link = None
            try:
                link, port = open_transport(Link, port, args, log, stop)
                # Avoid reusing sequence numbers from a prior interrupted connection.
                link.seq = secrets.randbelow(65536)
                Session(link).hello()
                if not link.features & FEATURE_VIEW:
                    raise ProtocolError("Windows bridge requires V0.6.5 firmware or newer")
                print("MeowPod connected.", flush=True)
                mirror = Mirror(link, latest, stop)
                while not stop.is_set():
                    mirror.pump()
                    delay = 1
                    stop.wait(0.1)
            except (OSError, TimeoutError, ProtocolError) as exc:
                if stop.is_set():
                    break
                print(f"Link unavailable: {exc}; retrying in {delay}s.", flush=True)
            finally:
                if link is not None:
                    try:
                        link.close()
                    except OSError:
                        pass
            if stop.wait(delay):
                break
            delay = min(8, delay * 2)


async def observe(source, latest, monitor=False):
    last_report = None
    last_seen = time.monotonic()
    last_log = 0
    def publish(media):
        nonlocal last_report, last_seen, last_log
        latest.publish(media)
        last_seen = time.monotonic()
        paused_second = media.position // 1000 if monitor and not media.playing else None
        report = (media.identity, media.duration, media.playing, bool(media.art[0]), paused_second)
        if report != last_report or (monitor and media.playing and last_seen - last_log >= 2):
            total = f"{media.duration // 1000}s" if media.duration else "unknown"
            print(f"{'Playing' if media.playing else 'Paused'}: {media.title} — "
                  f"{media.artist} | {media.current(last_seen) // 1000}s / {total} "
                  f"| {media.source} | artwork={bool(media.art[0])}", flush=True)
            last_report = report
            last_log = last_seen

    def freeze():
        nonlocal last_report
        previous = latest.get()
        if previous and previous.playing:
            latest.publish(previous.paused(time.monotonic()))
        if last_report != "none":
            print("Waiting for playback. Any previous track stays paused.", flush=True)
            last_report = "none"

    while True:
        try:
            if not await source.poll(publish):
                freeze()
        except (OSError, RuntimeError, TimeoutError) as exc:
            print(f"Windows media query failed: {exc}", flush=True)
            source.reset()
            if time.monotonic() - last_seen >= STATE_SECONDS:
                freeze()
        await asyncio.sleep(POLL_SECONDS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_transport_args(parser)
    parser.add_argument("--window", type=int, choices=(1, 2, 4), default=4,
                        help="maximum artwork packets in flight (default: %(default)s)")
    parser.add_argument("--service", choices=("auto", *SERVICES), default="auto",
                        help="override theme for ambiguous browser media sessions")
    parser.add_argument("--source", help="optional source application ID substring")
    parser.add_argument("--monitor", action="store_true", help="read Windows media only; no device connection")
    parser.add_argument("--verbose", action="store_true", help="log link diagnostics outside monitor mode")
    parser.add_argument("--log-file", type=Path, default=Path("meowpod-windows.log"),
                        help="append --verbose diagnostics (default: %(default)s)")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("This companion requires Windows 10 (1809+) or Windows 11.")
    if not configure_transport(parser, args):
        return
    try:
        source = WindowsSource(args.service, args.source, metadata_only=args.metadata_only)
    except ImportError as exc:
        parser.error(f"Install tools/requirements-v0.7-windows.txt first ({exc}).")
    if args.verbose and not args.monitor:
        try:
            with args.log_file.open("a", encoding="utf-8"):
                pass
        except OSError as exc:
            parser.error(f"Cannot open diagnostic log: {exc}")
    latest = Latest()
    stop = threading.Event()
    worker = None
    if not args.monitor:
        worker = threading.Thread(target=serial_worker, args=(args, latest, stop), daemon=True)
        worker.start()
    print("MeowPod Windows bridge — read-only. Ctrl+C to exit.", flush=True)
    try:
        asyncio.run(observe(source, latest, monitor=args.monitor))
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        if worker:
            worker.join(timeout=3)


if __name__ == "__main__":
    main()
