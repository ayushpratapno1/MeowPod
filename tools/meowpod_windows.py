"""MeowPod V0.7: read-only Windows now-playing companion (GSMTC)."""
import argparse
import asyncio
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import io
import json
import math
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
HEARTBEAT_SECONDS = 2
DRIFT_MS = 1200
ART_REFRESH_SECONDS = 10
MAX_THUMBNAIL = 8 * 1024 * 1024
FALLBACK_ART = (0, rgb565(65, 70, 90), b"")


def service_for(source):
    """Use identifiable application IDs only; browser IDs are ambiguous."""
    name = source.casefold()
    if "spotify" in name:
        return SERVICES["spotify"]
    if "youtube" in name or "ytmusic" in name:
        return SERVICES["youtube"]
    if "applemusic" in name or "apple.music" in name or "itunes" in name:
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
        data = bytearray()
        while len(data) < size:
            count = min(65536, size - len(data))
            result = await stream.read_async(bytearray(count), count, InputStreamOptions.NONE)
            block = bytes(result)
            if not block:
                raise ValueError("truncated thumbnail")
            data.extend(block)
        return bytes(data)
    finally:
        stream.close()


class WindowsSource:
    """All WinRT objects stay on the async polling thread."""
    def __init__(self, override="auto", source_filter=None):
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus,
        )
        self.manager_type = GlobalSystemMediaTransportControlsSessionManager
        self.playing_status = GlobalSystemMediaTransportControlsSessionPlaybackStatus.PLAYING
        self.manager = None
        self.override = override
        self.source_filter = source_filter.casefold() if source_filter else None
        self.art_identity = None
        self.art = FALLBACK_ART
        self.art_due = 0

    def select(self):
        current = self.manager.get_current_session()
        if not self.source_filter:
            return current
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
        service = service_for(source) if self.override == "auto" else SERVICES[self.override]
        return Media(source, props.title or "Unknown track", props.artist or "",
                     props.album_title or "", props.track_number, service,
                     duration, position, playing, time.monotonic(), rate)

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
        if self.art_identity != media.identity:
            self.art_identity = media.identity
            self.art = FALLBACK_ART
            self.art_due = 0
        # Deliver metadata immediately; artwork reading never blocks the serial worker.
        publish(replace(media, art=self.art))
        now = time.monotonic()
        if now >= self.art_due:
            self.art_due = now + (ART_REFRESH_SECONDS if self.art[0] else 2)
            if props.thumbnail is not None:
                try:
                    raw = await asyncio.wait_for(thumbnail_bytes(props.thumbnail), 3)
                    art = await asyncio.to_thread(prepare_art, io.BytesIO(raw))
                except (OSError, ValueError, RuntimeError, TimeoutError, Image.DecompressionBombError) as exc:
                    print(f"Artwork unavailable: {exc}", flush=True)
                else:
                    # A song or playback state may have changed during thumbnail
                    # decoding. Re-read the current session before publishing art.
                    current = self.select()
                    if current is not None:
                        fresh_props = await asyncio.wait_for(current.try_get_media_properties_async(), 3)
                        if fresh_props is not None:
                            fresh = self.snapshot(current, fresh_props)
                            if fresh.identity == media.identity:
                                self.art = art
                                self.art_due = time.monotonic() + ART_REFRESH_SECONDS
                                publish(replace(fresh, art=art))
        return True


class Superseded(Exception):
    """Cancel at an acknowledged artwork boundary, not mid-packet."""


class Mirror:
    """Single owner of the existing MeowLink serial protocol."""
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
                or now - self.sent_at >= STATE_SECONDS):
            self.link.request(Cmd.STATE, struct.pack("<IIB", media.track_id, position, int(media.playing)))
            self.record(position, media.playing, now)

    def checkpoint(self, key):
        if self.stop.is_set():
            raise Superseded()
        media = self.latest.get()
        if media is None or media.key != key:
            raise Superseded()
        self.state(media, self.clock())
        self.link.events.clear()

    def pump(self):
        now = self.clock()
        media = self.latest.get()
        if media is not None:
            if media.key != self.sent_key:
                art_id, color, raw = media.art
                position = media.current(now)
                reply = self.link.request(Cmd.TRACK, track_payload(
                    media.track_id, art_id, media.duration, position, color,
                    media.service, media.playing, media.title, media.artist))
                self.sent_key = media.key
                self.record(position, media.playing, now)
                if art_id and reply != "CACHED":
                    started = self.clock()
                    try:
                        self.link.upload(art_id, raw, checkpoint=lambda: self.checkpoint(media.key))
                    except Superseded:
                        # Link.upload aborts an in-progress transfer before raising.
                        self.sent_key = None
                        print("Artwork superseded; syncing latest track.", flush=True)
                        return
                    self.last_io = self.clock()
                    print(f"Artwork ready ({self.clock() - started:.1f}s).", flush=True)
                elif art_id:
                    print("Artwork cache hit.", flush=True)
                # Refresh state after a possibly long upload.
                current = self.latest.get()
                if current is not None and current.key == self.sent_key:
                    self.state(current, self.clock())
            else:
                self.state(media, now)
        if self.clock() - self.last_io >= HEARTBEAT_SECONDS:
            self.link.request(Cmd.PING)
            self.last_io = self.clock()
        self.link.events.clear()


def serial_worker(args, latest, stop):
    delay = 1
    with (args.log_file.open("a", encoding="utf-8") if args.verbose else io.StringIO()) as log:
        while not stop.is_set():
            link = None
            try:
                link = Link(args.port, args.verbose, log)
                # Avoid reusing sequence numbers from a prior interrupted connection.
                link.seq = secrets.randbelow(65536)
                link.window_limit = args.window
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
        report = (media.identity, media.duration, media.playing, bool(media.art[0]))
        if report != last_report or (monitor and last_seen - last_log >= 2):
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
            print("No active Windows media session; retaining last track paused.", flush=True)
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
    parser.add_argument("--port", default="rfc2217://localhost:4000")
    parser.add_argument("--window", type=int, choices=(1, 2, 4), default=4)
    parser.add_argument("--service", choices=("auto", *SERVICES), default="auto",
                        help="override theme for ambiguous browser media sessions")
    parser.add_argument("--source", help="optional source application ID substring")
    parser.add_argument("--monitor", action="store_true", help="read Windows media only; no serial connection")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--log-file", type=Path, default=Path("meowpod-windows.log"))
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("This companion requires Windows 10 (1809+) or Windows 11.")
    try:
        source = WindowsSource(args.service, args.source)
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
    print("MeowPod V0.7 Windows bridge — read-only. Ctrl+C to exit.", flush=True)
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
