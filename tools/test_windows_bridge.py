"""Platform-independent regression tests; no actual Windows playback required."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import io
import struct
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
import zlib

from PIL import Image
from meowpod_serial import Cmd, FEATURE_RESUME, Link, prepare_art
from meowpod_windows import (
    FALLBACK_ART, Latest, Media, MediaGate, Mirror, Superseded, ThumbnailCache, WindowsSource,
    serial_worker, service_for, timeline_values,
)


def media(**changes):
    return replace(Media("Spotify.exe", "Song", "Artist", "Album", 1, 0,
                         200000, 120000, True, 10), **changes)


def sample_art():
    raw = bytes(51200)
    return zlib.crc32(raw), 0, raw


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.now = 10.0
        self.latest = Latest()
        self.stop = threading.Event()
        self.link = Mock()
        self.link.events = []
        self.link.window = 4
        self.link.last_upload_recovered = False
        self.link.request.return_value = "TRACK"
        self.mirror = Mirror(self.link, self.latest, self.stop, clock=lambda: self.now)

    def commands(self):
        return [c.args[0] for c in self.link.request.call_args_list]

    def packet(self, index=-1):
        return self.link.request.call_args_list[index].args[1]

    def test_service_selection(self):
        self.assertEqual(service_for("SpotifyAB.SpotifyMusic_xyz"), 0)
        self.assertEqual(service_for("YouTubeMusic.exe"), 1)
        self.assertEqual(service_for("AppleInc.AppleMusicWin_xyz"), 2)
        self.assertEqual(service_for("Chrome.exe"), 3)

    def test_timeline_start_offset_and_pause(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        tl = SimpleNamespace(start_time=timedelta(seconds=10), end_time=timedelta(seconds=210),
                             position=timedelta(seconds=20), last_updated_time=now-timedelta(seconds=3))
        self.assertEqual(timeline_values(tl, True, now=now), (200000, 13000))
        self.assertEqual(timeline_values(tl, False, now=now), (200000, 10000))
        self.assertEqual(timeline_values(tl, True, rate=2, now=now), (200000, 16000))
        tl.last_updated_time = datetime(1601, 1, 1, tzinfo=timezone.utc)
        self.assertEqual(timeline_values(tl, True, now=now), (200000, 10000))
        tl.end_time = tl.start_time
        self.assertEqual(timeline_values(tl, False, now=now), (0, 10000))

    def test_transition_gate_drops_split_metadata_timeline(self):
        gate = MediaGate()
        self.assertTrue(gate.accept(media(), 10))
        self.assertFalse(gate.accept(media(duration=260000, position=0), 11))
        new = media(title="Next song", duration=260000, position=0)
        self.assertFalse(gate.accept(new, 11.5))
        self.assertTrue(gate.accept(new, 12))
        self.assertTrue(gate.accept(replace(new, playing=False), 12.1))
        self.assertTrue(gate.accept(replace(new, position=90000), 12.2))

    def test_transition_gate_bounds_wait_when_duration_keeps_changing(self):
        gate = MediaGate()
        self.assertTrue(gate.accept(media(), 10))
        self.assertFalse(gate.accept(media(duration=0), 11))
        self.assertFalse(gate.accept(media(duration=220000), 11.5))
        self.assertFalse(gate.accept(media(duration=221000), 12))
        self.assertTrue(gate.accept(media(duration=222000), 12.5))

    def test_thumbnail_cache_reuses_and_evicts(self):
        cache = ThumbnailCache(limit=2)
        with patch("meowpod_windows.prepare_art", return_value=sample_art()) as convert:
            cache.convert(b"one")
            cache.convert(b"two")
            cache.convert(b"one")
            self.assertEqual(convert.call_count, 2)
            cache.convert(b"three")
            cache.convert(b"two")
            self.assertEqual(convert.call_count, 4)
            self.assertEqual(len(cache.entries), 2)

    def test_duration_correction_does_not_restart_upload(self):
        original = media(art=sample_art(), duration=0)
        self.latest.publish(original)
        def upload(ident, raw, checkpoint):
            self.latest.publish(replace(original, duration=200000))
            checkpoint()
            return True
        self.link.upload.side_effect = upload
        self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.TRACK, Cmd.TRACK])
        self.assertEqual(struct.unpack_from("<III", self.packet()), (original.track_id, sample_art()[0], 200000))
        self.mirror.pump()
        self.link.upload.assert_called_once()

    def test_same_cover_new_track_does_not_restart_upload(self):
        original = media(art=sample_art())
        next_track = replace(original, title="Next song", position=0)
        self.latest.publish(original)
        def upload(ident, raw, checkpoint):
            self.latest.publish(next_track)
            checkpoint()
            return True
        self.link.upload.side_effect = upload
        self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.TRACK, Cmd.TRACK])
        self.assertEqual(struct.unpack_from("<II", self.packet()), (next_track.track_id, sample_art()[0]))
        self.link.upload.assert_called_once()

    def test_missing_heartbeat_ack_retried_without_reclaim(self):
        self.now = 14.1
        self.link.request.side_effect = [TimeoutError("lost"), "DONE"]
        self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.PING, Cmd.PING])
        self.assertEqual([c.kwargs["timeout"] for c in self.link.request.call_args_list], [4, 4])

    def test_two_missing_heartbeat_acks_escalate(self):
        self.now = 14.1
        self.link.request.side_effect = TimeoutError("lost")
        with self.assertRaises(TimeoutError):
            self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.PING, Cmd.PING])

    def test_window_recovers_gradually_after_clean_uploads(self):
        original = media(art=sample_art())
        self.latest.publish(original)
        def recovered(ident, raw, checkpoint):
            self.link.window = 1
            self.link.last_upload_recovered = True
            return True
        self.link.upload.side_effect = recovered
        self.mirror.pump()
        self.assertEqual(self.link.window, 1)
        self.latest.publish(replace(original, title="Still recovering"))
        self.mirror.pump()
        self.assertEqual(self.link.window, 1)
        self.link.upload.side_effect = None
        self.link.upload.return_value = True
        self.link.last_upload_recovered = False
        self.latest.publish(replace(original, title="Two"))
        self.mirror.pump()
        self.assertEqual(self.link.window, 2)
        self.latest.publish(replace(original, title="Three"))
        self.mirror.pump()
        self.assertEqual(self.link.window, 4)

    def test_track_starts_at_real_position(self):
        self.latest.publish(media())
        self.now = 11.25
        self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.TRACK])
        self.assertEqual(struct.unpack_from("<IIIIHBBBB", self.packet())[:4],
                         (media().track_id, 0, 200000, 121250))
        self.assertEqual(self.packet()[19], 1)

    def test_pause_resume_seek_and_heartbeat_without_track_reload(self):
        self.latest.publish(media())
        self.mirror.pump()
        self.now = 11
        self.latest.publish(media(playing=False, position=121000, anchor=11))
        self.mirror.pump()
        self.assertEqual(struct.unpack("<IIB", self.packet()), (media().track_id, 121000, 0))
        self.now = 12
        self.latest.publish(media(position=44000, anchor=12))
        self.mirror.pump()
        self.assertEqual(struct.unpack("<IIB", self.packet()), (media().track_id, 44000, 1))
        self.now = 14.1
        self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.TRACK, Cmd.STATE, Cmd.STATE])
        self.now = 17.1
        self.mirror.pump()
        self.assertEqual(self.commands()[-1], Cmd.STATE)
        self.assertEqual(struct.unpack("<IIB", self.packet()), (media().track_id, 49100, 1))

    def test_playing_seek_updates_even_when_play_state_unchanged(self):
        self.latest.publish(media())
        self.mirror.pump()
        self.now = 11
        self.latest.publish(media(position=5000, anchor=11))
        self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.TRACK, Cmd.STATE])
        self.assertEqual(struct.unpack("<IIB", self.packet())[1], 5000)

    def test_no_media_heartbeat_then_freeze(self):
        self.now = 14.1
        self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.PING])
        self.latest.publish(media())
        self.mirror.pump()
        self.now = 15
        self.latest.publish(media().paused(self.now))
        self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.PING, Cmd.TRACK, Cmd.STATE])
        self.assertEqual(struct.unpack("<IIB", self.packet())[1:], (125000, 0))

    def test_paused_uses_keepalive_not_redundant_state(self):
        self.latest.publish(media(playing=False))
        self.mirror.pump()
        self.now = 14.1
        self.mirror.pump()
        self.now = 18.2
        self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.TRACK, Cmd.PING, Cmd.PING])
        self.now = 19
        self.latest.publish(media(playing=False, position=2000, anchor=19))
        self.mirror.pump()
        self.assertEqual(self.commands()[-1], Cmd.STATE)

    def test_cached_art_and_track_change_no_mode_command(self):
        self.link.request.return_value = "CACHED"
        self.latest.publish(media(art=sample_art()))
        self.mirror.pump()
        self.latest.publish(media(title="New song", art=sample_art(), position=1000))
        self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.TRACK, Cmd.TRACK])
        self.link.upload.assert_not_called()
        self.assertEqual(struct.unpack_from("<I", self.packet())[0], media(title="New song").track_id)

    def test_pause_during_artwork_checkpoint(self):
        original = media(art=sample_art())
        self.latest.publish(original)
        def upload(ident, raw, checkpoint):
            self.now = 12
            self.latest.publish(original.paused(12))
            checkpoint()
            return True
        self.link.upload.side_effect = upload
        self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.TRACK, Cmd.STATE])
        self.assertEqual(struct.unpack("<IIB", self.packet())[1:], (122000, 0))

    def test_latest_track_supersedes_artwork(self):
        original = media(art=sample_art())
        self.latest.publish(original)
        def upload(ident, raw, checkpoint):
            self.latest.publish(media(title="Skipped to next", position=0))
            checkpoint()
        self.link.upload.side_effect = upload
        self.mirror.pump()
        self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.TRACK, Cmd.TRACK])
        self.assertEqual(struct.unpack_from("<I", self.packet())[0], media(title="Skipped to next").track_id)

    def test_artwork_arriving_after_metadata(self):
        self.latest.publish(media())
        self.mirror.pump()
        self.latest.publish(media(art=sample_art()))
        self.mirror.pump()
        self.assertEqual(self.commands(), [Cmd.TRACK, Cmd.TRACK])
        self.link.upload.assert_called_once()
        self.assertEqual(struct.unpack_from("<II", self.packet()), (media().track_id, sample_art()[0]))

    def test_reconnect_resends_latest_at_current_position(self):
        self.latest.publish(media())
        self.mirror.pump()
        self.now = 20
        self.latest.publish(media(title="Latest", position=3000, anchor=19))
        link = Mock()
        link.events = []
        link.window = 4
        replacement = Mirror(link, self.latest, self.stop, clock=lambda: self.now)
        replacement.pump()
        payload = link.request.call_args.args[1]
        self.assertEqual(struct.unpack_from("<IIII", payload),
                         (media(title="Latest").track_id, 0, 200000, 4000))

    def test_worker_reconnects_after_link_error(self):
        args = SimpleNamespace(port="COM3", window=4, verbose=False)
        latest = Latest()
        stop = threading.Event()
        first, second = Mock(), Mock()
        first.features = second.features = 32
        first_mirror, second_mirror = Mock(), Mock()
        first_mirror.pump.side_effect = TimeoutError("lost")
        second_mirror.pump.side_effect = lambda: stop.set()
        with patch("meowpod_windows.Link", side_effect=[first, second]) as factory, \
             patch("meowpod_windows.Session"), \
             patch("meowpod_windows.Mirror", side_effect=[first_mirror, second_mirror]), \
             patch.object(stop, "wait", side_effect=lambda _: stop.is_set()):
            serial_worker(args, latest, stop)
        self.assertEqual(factory.call_count, 2)
        first.close.assert_called_once()
        second.close.assert_called_once()
        second_mirror.pump.assert_called_once()

    def test_cover_bytes_use_existing_rgb565_conversion(self):
        image = Image.new("RGB", (12, 12), "red")
        buffer = io.BytesIO()
        image.save(buffer, "PNG")
        buffer.seek(0)
        ident, color, raw = prepare_art(buffer)
        self.assertEqual(raw, b"\x00\xf8"*25600)
        self.assertEqual((ident, color), (zlib.crc32(raw), 0xf800))

    def test_upload_checkpoint_aborts_after_first_window(self):
        link = Link.__new__(Link)
        link.verbose = False
        link.lock = threading.RLock()
        link.packed = link.rice = False
        link.window = 4
        link.features = FEATURE_RESUME
        link.request = Mock(return_value="DONE")
        link.exchange = Mock()
        art_id, _, raw = sample_art()
        checkpoint = Mock(side_effect=[None, None, Superseded()])
        with self.assertRaises(Superseded):
            link.upload(art_id, raw, checkpoint=checkpoint)
        self.assertEqual(link.exchange.call_count, 1)
        self.assertEqual([c.args[0] for c in link.request.call_args_list], [Cmd.ART_BEGIN, Cmd.ART_ABORT])


class SourceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.source = WindowsSource.__new__(WindowsSource)
        self.source.manager = Mock()
        self.source.clock = time.monotonic
        self.source.playing_status = 4
        self.source.override = "auto"
        self.source.source_filter = None
        self.source.art_identity = None
        self.source.art = FALLBACK_ART
        self.source.art_due = 0
        self.source.gate = MediaGate()
        self.source.thumbnails = ThumbnailCache()
        self.source.previous_art = None
        self.source.art_candidate = None
        self.session = Mock()
        self.session.source_app_user_model_id = "Spotify.exe"
        self.props = SimpleNamespace(title="Song", artist="Artist", album_title="Album",
                                     track_number=1, thumbnail=object())
        self.session.try_get_media_properties_async = AsyncMock(return_value=self.props)
        self.session.get_playback_info.return_value = SimpleNamespace(playback_status=4, playback_rate=1.0)
        self.session.get_timeline_properties.return_value = SimpleNamespace(
            start_time=timedelta(), end_time=timedelta(seconds=200), position=timedelta(seconds=120),
            last_updated_time=datetime.now(timezone.utc))
        self.source.manager.get_current_session.return_value = self.session

    async def test_metadata_only_skips_thumbnail_io(self):
        self.source.thumbnails = None
        results = []
        with patch("meowpod_windows.thumbnail_bytes", new_callable=AsyncMock) as read:
            self.assertTrue(await self.source.poll(results.append))
            read.assert_not_awaited()
        self.assertEqual(results[0].title, "Song")
        self.assertEqual(results[0].art, FALLBACK_ART)

    async def test_metadata_before_thumbnail_and_fresh_pause(self):
        results = []
        async def thumbnail(_):
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].art, FALLBACK_ART)
            self.session.get_playback_info.return_value.playback_status = 5
            return b"encoded"
        with patch("meowpod_windows.thumbnail_bytes", side_effect=thumbnail), patch("meowpod_windows.prepare_art", return_value=sample_art()):
            self.assertTrue(await self.source.poll(results.append))
        self.assertEqual(len(results), 2)
        self.assertTrue(results[0].playing)
        self.assertFalse(results[1].playing)
        self.assertEqual(results[1].art, sample_art())

    async def test_does_not_publish_old_cover_for_new_song_in_same_app(self):
        results = []
        async def thumbnail(_):
            self.session.try_get_media_properties_async.return_value = SimpleNamespace(
                **{**vars(self.props), "title": "Different song"})
            return b"encoded"
        with patch("meowpod_windows.thumbnail_bytes", side_effect=thumbnail), patch("meowpod_windows.prepare_art", return_value=sample_art()):
            await self.source.poll(results.append)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].art, FALLBACK_ART)

    async def test_known_provider_wins_over_browser_theme_override(self):
        self.source.override = "youtube"
        self.assertEqual(self.source.snapshot(self.session, self.props).service, 0)
        self.session.source_app_user_model_id = "AppleInc.AppleMusicWin_xyz"
        self.assertEqual(self.source.snapshot(self.session, self.props).service, 2)
        self.session.source_app_user_model_id = "Comet.xyz"
        self.assertEqual(self.source.snapshot(self.session, self.props).service, 1)

    async def test_same_source_transition_waits_before_uploading_cover(self):
        results = []
        self.source.art_identity = media().identity
        self.source.art = sample_art()
        self.source.gate.accept(media(), 10)
        self.props.title = "Next"
        self.props.album_title = "New album"
        with patch.object(self.source, "clock", return_value=11), \
             patch("meowpod_windows.thumbnail_bytes", new_callable=AsyncMock) as thumbnail:
            self.assertTrue(await self.source.poll(results.append))
            thumbnail.assert_not_called()
        self.assertEqual(results, [])
        with patch.object(self.source, "clock", return_value=12), \
             patch("meowpod_windows.thumbnail_bytes", new_callable=AsyncMock) as thumbnail:
            self.assertTrue(await self.source.poll(results.append))
            thumbnail.assert_not_called()
        self.assertEqual(results[-1].title, "Next")
        self.assertEqual(results[-1].art, FALLBACK_ART)
        with patch.object(self.source, "clock", return_value=13), \
             patch("meowpod_windows.thumbnail_bytes", return_value=b"old"), \
             patch("meowpod_windows.prepare_art", return_value=sample_art()):
            await self.source.poll(results.append)
        self.assertEqual(results[-1].art, FALLBACK_ART)
        raw = b"\x01" * 51200
        correct = (zlib.crc32(raw), 1, raw)
        with patch.object(self.source, "clock", return_value=14.1), \
             patch("meowpod_windows.thumbnail_bytes", return_value=b"correct"), \
             patch("meowpod_windows.prepare_art", return_value=correct):
            await self.source.poll(results.append)
        self.assertEqual(results[-1].art, correct)

    async def test_dormant_app_does_not_replace_browser_between_songs(self):
        self.source.art_identity = media(source="Comet.browser").identity
        self.session.get_playback_info.return_value.playback_status = 5
        self.source.manager.get_sessions.return_value = [self.session]
        publish = Mock()
        self.assertFalse(await self.source.poll(publish))
        self.session.try_get_media_properties_async.assert_not_called()
        publish.assert_not_called()
        self.session.get_playback_info.return_value.playback_status = 4
        self.props.thumbnail = None
        self.assertTrue(await self.source.poll(publish))
        self.assertEqual(publish.call_args.args[0].source, "Spotify.exe")

    async def test_still_playing_browser_is_retained_behind_paused_spotify(self):
        self.source.art_identity = media(source="Comet.browser").identity
        self.session.get_playback_info.return_value.playback_status = 5
        browser = Mock(source_app_user_model_id="Comet.browser")
        browser.get_playback_info.return_value.playback_status = 4
        self.source.manager.get_sessions.return_value = [self.session, browser]
        self.assertIs(self.source.select(), browser)
        self.source.source_filter = "spotify"
        self.assertIs(self.source.select(), self.session)

    async def test_initial_paused_and_same_app_pause_are_preserved(self):
        self.session.get_playback_info.return_value.playback_status = 5
        self.props.thumbnail = None
        results = []
        self.assertTrue(await self.source.poll(results.append))
        self.assertTrue(await self.source.poll(results.append))
        self.assertEqual([m.playing for m in results], [False, False])

    async def test_no_session(self):
        self.source.manager.get_current_session.return_value = None
        publish = Mock()
        self.assertFalse(await self.source.poll(publish))
        publish.assert_not_called()

    async def test_missing_cover_uses_fallback(self):
        self.props.thumbnail = None
        results = []
        await self.source.poll(results.append)
        self.assertEqual(results[0].art, FALLBACK_ART)


if __name__ == "__main__":
    unittest.main()
