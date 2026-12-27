"""Opt-in paired Android -> Wokwi relay. No Windows media or browser access."""
import argparse
import asyncio
import base64
from datetime import datetime, timedelta, timezone
import io
import ipaddress
import json
from pathlib import Path
import secrets
import ssl
import tempfile
import threading
import time

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from PIL import Image
from websockets.asyncio.server import serve

from meowpod_gateway import Gateway, PhotoCommand, GatewayState, display_command, message, serial_worker
from meowpod_serial import MAX_DURATION
from meowpod_windows import FALLBACK_ART, Latest, Media, ThumbnailCache, service_for

RELAY_VERSION = "0.8.2-beta.7"
PORT = 8766
PRIVATE = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


def private_address(value):
    address = ipaddress.IPv4Address(value)
    if not any(address in network for network in PRIVATE):
        raise argparse.ArgumentTypeError("Use the laptop's private Wi-Fi IPv4 address")
    return address


def server_tls(address):
    """Generate a fresh certificate per run. Its fingerprint is paired out of band."""
    key = ec.generate_private_key(ec.SECP256R1())
    now = datetime.now(timezone.utc)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "MeowPod local")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5)).not_valid_after(now + timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(address)]), critical=False)
            .sign(key, hashes.SHA256()))
    pem = serialization.Encoding.PEM
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "host.pem"
        path.write_bytes(key.private_bytes(pem, serialization.PrivateFormat.PKCS8,
                                           serialization.NoEncryption()) + cert.public_bytes(pem))
        context.load_cert_chain(str(path))
    pin = base64.urlsafe_b64encode(cert.fingerprint(hashes.SHA256())).decode().rstrip("=")
    return context, pin, cert.public_bytes(pem).decode()


def decode_media(value, cache):
    fields = {"source", "title", "artist", "duration", "position", "playing", "speed", "cover"}
    if type(value) is not dict or set(value) != fields:
        raise ValueError("Unexpected track fields")
    for key in ("source", "title", "artist"):
        text = value[key]
        if not isinstance(text, str) or len(text) > 256 or (key != "artist" and not text.strip()):
            raise ValueError("Bad metadata")
        text.encode("utf-8")
    for key in ("duration", "position"):
        if type(value[key]) is not int or not 0 <= value[key] <= MAX_DURATION:
            raise ValueError("Bad timeline")
    speed = value["speed"]
    if type(value["playing"]) is not bool or type(speed) not in (float, int) or not 0 < speed <= 4:
        raise ValueError("Bad playback state")
    art = FALLBACK_ART
    if value["cover"] is not None:
        if not isinstance(value["cover"], str) or len(value["cover"]) > 96000:
            raise ValueError("Invalid thumbnail")
        raw = base64.b64decode(value["cover"], validate=True)
        with Image.open(io.BytesIO(raw), formats=["JPEG"]) as image:
            if image.size != (160, 160):
                raise ValueError("Wrong thumbnail dimensions")
        art = cache.convert(raw)
    source = value["source"]
    return Media(source, value["title"], value["artist"], "", 0, service_for(source),
                 value["duration"], min(value["position"], value["duration"] or MAX_DURATION),
                 value["playing"], time.monotonic(), speed, art)


def photo_command(data):
    ident = data.get("id")
    if type(ident) is not int or not 1 <= ident < 2**31:
        raise ValueError("Invalid request ID")
    if set(data) == {"type", "id", "action"} and data["action"] in ("show", "clear"):
        return PhotoCommand(data["action"])
    pixels = data.get("pixels")
    if set(data) != {"type", "id", "pixels"} or not isinstance(pixels, str) or len(pixels) != 44800:
        raise ValueError("Invalid photo frame")
    raw = base64.b64decode(pixels, validate=True)
    if len(raw) != 33600:
        raise ValueError("Invalid photo size")
    return PhotoCommand("upload", raw)


class PhoneGateway(Gateway):
    """Reuse the single authenticated peer and existing MeowLink ACK semantics."""
    revision = -1

    def freeze(self):
        current = self.latest.get()
        if current and current.playing:
            self.latest.publish(current.paused(time.monotonic()))
        self.revision = -1

    async def publish(self, ws):
        try:
            while True:
                state = self.state.snapshot(self.latest.get() if self.revision >= 0 else None)
                state["relayVersion"] = RELAY_VERSION
                # Avoid disclosing host exception details.
                state["error"] = "" if state["connected"] else "Waiting for MeowLink"
                await ws.send(json.dumps({"type": "status", "device": state, "revision": self.revision}))
                await asyncio.sleep(1)
        finally:
            self.freeze()

    async def receive(self, ws):
        cache = ThumbnailCache(limit=2)
        command = photo = None
        try:
            async for raw in ws:
                data = message(raw)
                if data.get("type") == "media":
                    if (set(data) != {"type", "revision", "media"} or type(data["revision"]) is not int
                            or not self.revision < data["revision"] < 2**53):
                        raise ValueError("Invalid revision")
                    if data["media"] is None:
                        self.freeze()
                    else:
                        media = await asyncio.to_thread(decode_media, data["media"], cache)
                        self.latest.publish(media)
                    self.revision = data["revision"]
                elif data.get("type") == "cancel_photo":
                    if set(data) != {"type", "id"} or type(data["id"]) is not int:
                        raise ValueError("Invalid cancel")
                    if photo and data["id"] == photo[0]:
                        photo[1].cancel.set()
                elif command is None or command.done():
                    selection = photo_command(data) if data.get("type") == "photo" else display_command(data)
                    photo = (data["id"], selection) if isinstance(selection, PhotoCommand) else None
                    command = asyncio.create_task(self.command_result(ws, data["id"], selection))
                else:
                    raise ValueError("Unknown command")
        except (ValueError, OSError, Image.DecompressionBombError, RecursionError):
            await ws.close(1008, "Invalid phone update")
        finally:
            if photo:
                photo[1].cancel.set()
            if command:
                command.cancel()
                await asyncio.gather(command, return_exceptions=True)
            self.freeze()

    async def command_result(self, ws, request_id, selection):
        try:
            future = asyncio.wrap_future(self.state.submit(selection))
            if isinstance(selection, PhotoCommand):
                try:
                    async with asyncio.timeout(180):
                        last = -1
                        while not future.done():
                            if selection.action == "upload" and selection.percent != last:
                                last = selection.percent
                                await ws.send(json.dumps({"type": "progress", "id": request_id, "percent": last}))
                            await asyncio.wait([future], timeout=.25)
                        ok, reason = future.result()
                finally:
                    selection.cancel.set()
                    future.cancel()
            else:
                ok, reason = await asyncio.wait_for(future, 30)
        except TimeoutError:
            ok, reason = False, "Timeout"
        await ws.send(json.dumps({"type": "result", "id": request_id, "ok": ok,
                                  **({"cancelled": True} if reason == "Cancelled" else {})}))


def pairing_image(code):
    import qrcode
    qr = qrcode.QRCode(box_size=7, border=4, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data("MEOWPOD:1:" + code)
    return qr.make_image(fill_color="black", back_color="white").get_image().convert("RGB")


async def show_pairing(code, manual=False):
    # Keep credentials in memory. No PNG, browser, clipboard or public URL.
    if not manual:
        root = None
        try:
            import tkinter as tk
            from PIL import ImageTk
            root = tk.Tk()
            root.title("MeowPod · Private pairing")
            root.resizable(False, False)
            tk.Label(root, text="Scan in MeowPod · " + code.split("/")[0], pady=10).pack()
            image = ImageTk.PhotoImage(pairing_image(code), master=root)
            tk.Label(root, image=image).pack()
            tk.Label(root, text="Keep this code private. Close after pairing.", pady=10).pack()
            closed = asyncio.Event()
            root.protocol("WM_DELETE_WINDOW", closed.set)
            while not closed.is_set():
                root.update()
                await asyncio.sleep(.05)
            return
        except (ImportError, RuntimeError, OSError):
            pass
        except Exception as exc:
            if type(exc).__name__ != "TclError":
                raise
        finally:
            if root is not None:
                root.destroy()
    import sys
    if sys.stdout.isatty():
        print("Private manual pairing string (do not share or log): " + code, flush=True)
    else:
        print("Use an interactive terminal for manual pairing.", flush=True)


async def run(args):
    context, pin, _ = server_tls(args.bind)
    token = secrets.token_urlsafe(24)
    latest, state, stop = Latest(), GatewayState(), threading.Event()
    gateway = PhoneGateway(latest, state, token)
    async with serve(gateway.handle, str(args.bind), PORT, ssl=context, origins=[None],
                     max_size=110000, max_queue=2, compression=None, open_timeout=5,
                     ping_interval=10, ping_timeout=10, close_timeout=3):
        print("MeowPod relay", RELAY_VERSION, "· Scan QR in the app. Use --manual for text pairing.", flush=True)
        worker = threading.Thread(target=serial_worker, args=(args, latest, stop, state), daemon=True)
        worker.start()
        try:
            await show_pairing(f"{args.bind}/{pin}/{token}", args.manual)
            await asyncio.Future()
        finally:
            stop.set()
            await asyncio.to_thread(worker.join, 3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manual", action="store_true", help="Show private pairing text instead of a QR window")
    parser.add_argument("--bind", required=True, type=private_address, help="Laptop private Wi-Fi IPv4")
    parser.add_argument("--window", type=int, choices=(1, 2, 4), default=2)
    parser.set_defaults(port="rfc2217://localhost:4000", verbose=False)
    try:
        asyncio.run(run(parser.parse_args()))
    except KeyboardInterrupt:
        pass
    except OSError as exc:
        parser.error(str(exc))
