"""Optional browser-to-real-WebSocket smoke with synthetic media and fake serial ACKs.
Requires web export, Playwright and gateway requirements; ports 8081/8765 must be free.
"""
import asyncio
from dataclasses import replace
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import sys
from threading import Event, Thread
import time

from playwright.sync_api import sync_playwright, expect
from websockets.asyncio.server import serve

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from meowpod_gateway import Gateway, GatewayState, ORIGINS, PORT
from meowpod_serial import prepare_art
from meowpod_windows import Latest, Media

dist = Path(__file__).resolve().parents[1] / "dist"
if not (dist / "index.html").is_file():
    raise SystemExit("Run npm run build:web first.")
token = "x" * 32
latest, state = Latest(), GatewayState()
original = Media("Spotify", "Gateway test track", "Test artist", "Album", 1, 0,
                 200000, 10000, False, time.monotonic(), art=prepare_art())
latest.publish(original)
state.link_status(True, window=4)
state.source_status = "active"
state.track, state.art = original.track_id, original.art[0]
state.acked_duration = original.duration
state.art_state = "verified"
stop, ready, drop = Event(), Event(), Event()


class FakeSession:
    def view(self, music):
        pass  # ACK simulated; no real serial device.


async def websocket_server():
    gateway = Gateway(latest, state, token)
    async with serve(gateway.handle, "127.0.0.1", PORT, origins=ORIGINS, max_size=1024) as server:
        ready.set()
        while not stop.is_set():
            if drop.is_set():
                drop.clear()
                for client in list(server.connections):
                    await client.close(1012, "Test reconnect")
            state.apply(FakeSession())
            await asyncio.sleep(.02)


class SPA(SimpleHTTPRequestHandler):
    def do_GET(self):
        if not Path(self.translate_path(self.path)).exists() and "." not in self.path.rsplit("/", 1)[-1]:
            self.path = "/index.html"
        return super().do_GET()

    def log_message(self, *args):
        pass


http = ThreadingHTTPServer(("127.0.0.1", 8081), partial(SPA, directory=str(dist)))
Thread(target=http.serve_forever, daemon=True).start()
worker = Thread(target=lambda: asyncio.run(websocket_server()), daemon=True)
worker.start()
try:
    assert ready.wait(5), "Gateway server did not start"
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("MEOWPOD_CHROMIUM"), headless=True,
                                    args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("http://127.0.0.1:8081/", wait_until="networkidle")
        page.get_by_role("button", name="Set up connection").click()
        page.get_by_label("Pairing code").fill("q" * 32)
        page.get_by_role("button", name="Connect gateway").click()
        expect(page.get_by_text("Invalid pairing code", exact=True)).to_be_visible(timeout=8000)
        page.get_by_label("Pairing code").fill(token)
        page.get_by_role("button", name="Connect gateway").click()
        expect(page.get_by_text("MeowLink handshake verified", exact=True)).to_be_visible(timeout=8000)
        page.get_by_role("button", name="Open MeowPod").click()
        page.get_by_role("radio", name="Music", exact=True).click()
        expect(page.get_by_role("radio", name="Music", exact=True)).to_have_attribute("aria-checked", "true")
        assert state.mode == "music"
        page.get_by_role("tab", name="Music", exact=True).click()
        expect(page.get_by_text("Synchronization", exact=True)).to_be_visible()
        expect(page.get_by_text("Gateway test track", exact=True)).to_be_visible()
        expect(page.get_by_text("Track ACK received", exact=True)).to_be_visible()
        expect(page.get_by_text("Verified on Pod", exact=True)).to_be_visible()
        expect(page.get_by_text("Paused", exact=True)).to_be_visible()
        expect(page.get_by_text("Source cover ready", exact=True)).to_be_visible()
        corrected = replace(original, duration=210000)
        latest.publish(corrected)
        expect(page.get_by_text("Source track received", exact=True)).to_be_visible()
        expect(page.get_by_text("Verified on Pod", exact=True)).to_be_visible()
        with state.lock:
            state.acked_duration = corrected.duration
        expect(page.get_by_text("Track ACK received", exact=True)).to_be_visible()
        new_title = "🎵" * 256
        latest.publish(replace(original, title=new_title, art=(0, 0, b""), playing=True, position=0, anchor=time.monotonic()))
        expect(page.get_by_text(new_title, exact=True)).to_be_visible()
        expect(page.get_by_text("Unavailable", exact=True)).to_be_visible()
        expect(page.get_by_text("Awaiting ACK", exact=True)).to_be_visible()
        state.link_status(False, "Simulator stopped")
        expect(page.get_by_text("Not connected", exact=True)).to_be_visible()
        expect(page.get_by_text("Gateway only", exact=True)).to_be_visible()
        state.link_status(True, window=4)
        page.get_by_role("tab", name="Home", exact=True).click()
        expect(page.get_by_text("MeowLink verified", exact=True)).to_be_visible()
        expect(page.get_by_role("radio", name="Music", exact=True)).to_have_attribute("aria-checked","false")
        drop.set()
        expect(page.get_by_text("Reconnecting…", exact=True)).to_be_visible(timeout=5000)
        expect(page.get_by_text("MeowLink verified", exact=True)).to_be_visible(timeout=8000)
        page.get_by_role("button", name="Connection details").click()
        page.get_by_role("button", name="Disconnect gateway").click()
        expect(page.get_by_text("Not connected", exact=True)).to_be_visible()
        assert not errors, errors
        print("Gateway browser smoke passed: auth, handshake, mode ACK, cover, rapid track change, device reconnect and disconnect.")
        browser.close()
finally:
    stop.set()
    worker.join(5)
    http.shutdown()
