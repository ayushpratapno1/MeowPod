"""MeowPod V0.7 serial test client for MeowLink V1. No streaming-service credentials required."""
import argparse
from array import array
import io
import re
import secrets
import shlex
import struct
import sys
import threading
import time
import unicodedata
import zlib
from enum import IntEnum
from functools import lru_cache
from pathlib import Path
from asset_codec import pack, unpack
from art_rice import RiceImage

MAX_DURATION = 86_400_000
ART_SIZE = 51_200
# Probe a slow artwork window early. Keep the combined wait within the
# original 13s budget, below the device's 15s host lease.
ART_ACK_TIMEOUT = 4
ART_STATUS_TIMEOUT = 9
MAX_PENDING_EVENTS = 64
SERVICES = {"spotify": 0, "youtube": 1, "apple": 2, "other": 3}

class Cmd(IntEnum):
    HELLO=1; TRACK=2; STATE=3; ART_BEGIN=4; ART_CHUNK=5; ART_END=6
    IDLE=7; DEMO=8; PING=9; ART_ABORT=10; ART_PACKED=11; ART_RICE=12
    CAPABILITIES=13; ART_STATUS=14; LINK_STATS=15; SET_VIEW=16; GET_STATE=17; SET_CAT=18
    PHOTO_BEGIN=19; PHOTO_DATA=20; PHOTO_END=21; PHOTO_STATUS=22; PHOTO_ABORT=23; PHOTO_CLEAR=24; FIRMWARE_INFO=25

def frame(cmd, seq, payload=b""):
    if len(payload)>520:
        raise ValueError("payload exceeds 520 bytes")
    header=struct.pack("<BBHH",1,cmd,seq,len(payload))
    body=header+payload
    return b"MP"+body+struct.pack("<I",zlib.crc32(body))

def text_bytes(text, limit):
    text=unicodedata.normalize("NFKD",text).encode("ascii","ignore").decode()
    return "".join(c if 32<=ord(c)<=126 else " " for c in text).strip().encode()[:limit]

def rgb565(r,g,b):
    return ((r&248)<<8)|((g&252)<<3)|(b>>3)

def prepare_art(path=None):
    from PIL import Image, ImageOps, ImageDraw
    if path:
        with Image.open(path) as source:
            image=ImageOps.fit(ImageOps.exif_transpose(source).convert("RGB"),(160,160),Image.Resampling.LANCZOS)
    else:
        # Original synthetic test artwork, not official cover art.
        image=Image.new("RGB",(160,160))
        draw=ImageDraw.Draw(image)
        for y in range(160):
            draw.line((0,y,159,y),fill=(35+y,35+y//3,115-y//2))
        draw.ellipse((40,35,120,115),fill=(245,175,90))
        draw.ellipse((70,65,90,85),fill=(45,30,60))
    tiny=image.resize((32,32),Image.Resampling.BOX)
    colors=tiny.quantize(colors=8).convert("RGB").getcolors(1024)
    _,rgb=max(colors,key=lambda x:x[0])
    # Pack directly into 16-bit storage without retaining 25,600 Python tuples
    # and integers. MeowLink pixels are always little endian.
    pixels=array("H",(rgb565(r,g,b) for r,g,b in struct.iter_unpack("BBB",image.tobytes())))
    if sys.byteorder=="big":
        pixels.byteswap()
    raw=pixels.tobytes()
    ident=zlib.crc32(raw)
    if not ident:
        raise ValueError("Artwork CRC 0 is reserved for no cover")
    return ident,rgb565(*rgb),raw

def track_payload(ident,art_id,duration,position,color,service,playing,title,artist):
    title=text_bytes(title,120) or b"Unknown track"
    artist=text_bytes(artist,80)
    if not 1<=ident<=0xffffffff or not 0<=duration<=MAX_DURATION or not 0<=position<=MAX_DURATION or service not in range(4):
        raise ValueError("invalid track fields")
    return struct.pack("<IIIIHBBBB",ident,art_id,duration,position,color,service,int(playing),len(title),len(artist))+title+artist

def artwork_packets(art_id,raw,packed=True,rice=False):
    """Choose a lossless plan; never exceed the original framed byte count."""
    def plan(predictor=None):
        offset=0;result=[]
        while offset<len(raw):
            selected=None
            if packed:
                counts=(2560,1920,1280,960,640,512) if predictor else (2560,1280,640,512)
                for count in counts:
                    block=raw[offset:offset+count]
                    encoded=pack(block)
                    cmd=Cmd.ART_PACKED
                    if predictor:
                        candidate=predictor.encode(offset,len(block))
                        if candidate is not None and len(candidate)<len(encoded):
                            encoded=candidate;cmd=Cmd.ART_RICE
                    raw_wire=len(block)+20*((len(block)+511)//512)
                    if len(encoded)<=510 and len(encoded)+22<raw_wire:
                        selected=(cmd,struct.pack("<IIH",art_id,offset,len(block))+encoded)
                        offset+=len(block)
                        break
            if selected is None:
                block=raw[offset:offset+512]
                selected=(Cmd.ART_CHUNK,struct.pack("<II",art_id,offset)+block)
                offset+=len(block)
            result.append(selected)
        return result
    base=plan()
    # A complete 20-packet plan already uses the maximum decoded block size.
    if rice and packed and len(base)>20:
        predictor = RiceImage(raw)
        alternative = plan(predictor)
        def score(packets):
            return sum(len(payload) + 12 for _, payload in packets), len(packets)
        if score(alternative) < score(base):
            base = alternative
        # On photographic covers the fixed block sizes leave many packets
        # underfilled. Compare a denser plan without sacrificing the original.
        dense = []
        offset = 0
        while offset < len(raw) and len(dense) < len(base):
            count = predictor.fit_count(offset)
            if count < min(512, len(raw)-offset):
                block = raw[offset:offset+512]
                dense.append((Cmd.ART_CHUNK, struct.pack("<II", art_id, offset) + block))
                offset += len(block)
            else:
                encoded = predictor.encode(offset, count)
                dense.append((Cmd.ART_RICE, struct.pack("<IIH", art_id, offset, count) + encoded))
                offset += count
        if offset == len(raw) and score(dense) < score(base):
            base = dense
    yield from base

@lru_cache(maxsize=8)
def artwork_plan(art_id, raw, packed, rice):
    """Reuse immutable lossless packet plans, keyed by exact pixels and link codecs."""
    return tuple(artwork_packets(art_id, raw, packed, rice))


class ProtocolError(RuntimeError): pass

FEATURE_PACKED=1
FEATURE_RICE=2
FEATURE_RESUME=4
FEATURE_STATS=8
FEATURE_DISPLAYED=16
FEATURE_VIEW=32
FEATURE_STATE=64
FEATURE_CAT=128
FEATURE_PHOTO=256
FEATURE_FIRMWARE_INFO=512
CATS=("scuba","banana","happy")

def parse_display(report, prefix="STATE"):
    fields=report.split()
    if (len(fields)!=5 or fields[0]!=prefix or not fields[1].isascii()
            or not fields[1].isdigit() or len(fields[1])>10 or int(fields[1])>0xffffffff
            or fields[2] not in ("0","1","2") or fields[3] not in ("0","1","2")
            or fields[4] not in ("0","1") or (fields[2]=="2" and fields[4]!="1")):
        raise ProtocolError("Invalid device display report")
    return int(fields[1]), ("cats","music","image")[int(fields[2])], CATS[int(fields[3])]


def parse_capabilities(reply):
    fields=reply.split()
    if len(fields)!=7 or fields[0]!="CAPS":
        raise ProtocolError("Invalid capability response")
    try:version,max_payload,window,features,width,height=map(int,fields[1:])
    except ValueError as exc:raise ProtocolError("Invalid capability fields") from exc
    if version!=1 or max_payload!=520 or not 1<=window<=4 or features<0 or (width,height)!=(160,160):
        raise ProtocolError("Unsupported device capabilities")
    return window,features

def resume_index(reply,raw,commands):
    """Only resume at a boundary in this exact plan with a matching prefix CRC."""
    if reply=="CACHED":return len(commands)
    fields=reply.split()
    if len(fields)!=3 or fields[0]!="OFFSET":
        raise ProtocolError("No resumable artwork transaction")
    if not re.fullmatch(r"[0-9]{1,5}",fields[1]) or not re.fullmatch(r"[0-9A-Fa-f]{8}",fields[2]):
        raise ProtocolError("Invalid artwork status")
    offset=int(fields[1]);prefix_crc=int(fields[2],16)
    if offset>len(raw) or zlib.crc32(memoryview(raw)[:offset])!=prefix_crc:
        raise ProtocolError("Artwork prefix verification failed")
    if offset==len(raw):return len(commands)
    for i,(_,payload) in enumerate(commands):
        if struct.unpack_from("<I",payload,4)[0]==offset:return i
    raise ProtocolError("Artwork offset is not a packet boundary")

class Link:
    def __init__(self,port,verbose=False,log_file=None,*,stop=None):
        if port.startswith("ble://"):
            from meow_ble import BlePort
            self.port=BlePort(port[6:],stop=stop)
        else:
            import serial
            # PySerial RFC2217 does not implement write_timeout. Local COM ports do.
            options=dict(baudrate=115200,timeout=0.2)
            if "://" not in port:
                options["write_timeout"]=10
            self.port=serial.serial_for_url(port,**options)
        self.lock=threading.RLock();self.seq=0;self.verbose=verbose;self.partial=bytearray()
        self.events=[];self.closed=False
        self.packed=False;self.rice=False;self.window=1
        self.log_file=log_file
        self.features=0;self.window_limit=1 if port.startswith("ble://") else 4
        self.drop_art_packet=0;self.art_packet_number=0
        self.last_upload_recovered=False
    def diagnostic(self,line):
        if self.verbose and self.log_file is not None:
            print(line,file=self.log_file,flush=True)
    def negotiate(self):
        self.features=0
        try:reply=self.request(Cmd.CAPABILITIES)
        except ProtocolError as exc:
            if str(exc)!="CAPABILITIES: COMMAND":raise
            # Older V1 firmware continues to use the legacy HELLO string.
            self.window=min(self.window,self.window_limit)
            return
        max_window,self.features=parse_capabilities(reply)
        self.packed=bool(self.features&FEATURE_PACKED)
        self.rice=bool(self.features&FEATURE_RICE)
        self.window=min(max_window,self.window_limit)
        self.diagnostic(reply)
    def stats(self):
        if not self.features&FEATURE_STATS:raise ProtocolError("Device does not support link stats")
        return self.request(Cmd.LINK_STATS)
    def close(self):
        self.closed=True
        self.port.close()
    def exchange(self,commands,timeout=12):
        """At most four outstanding requests; consume every ACK even after an error."""
        with self.lock:
            if not 1<=len(commands)<=self.window:raise ValueError("invalid request window")
            pending={};wire=bytearray();replies={}
            for cmd,payload in commands:
                self.seq=(self.seq+1)&0xffff
                pending[self.seq]=cmd
                if cmd in (Cmd.ART_CHUNK,Cmd.ART_PACKED,Cmd.ART_RICE):
                    self.art_packet_number+=1
                    if self.drop_art_packet==self.art_packet_number:
                        self.drop_art_packet=0
                        message=f"TEST: omitting artwork packet {self.art_packet_number}, seq={self.seq}"
                        print(message,flush=True);self.diagnostic(message)
                        continue
                wire.extend(frame(cmd,self.seq,payload))
            order=list(pending)
            if wire:self.port.write(wire)
            deadline=time.monotonic()+timeout
            failures=[]
            while pending and time.monotonic()<deadline:
                part=self.port.read_until(b"\n")
                if not part:continue
                self.partial.extend(part)
                if len(self.partial)>8192:self.partial.clear();continue
                if not self.partial.endswith(b"\n"):continue
                line=self.partial.decode("utf-8","replace").strip();self.partial.clear()
                if line.startswith("MP EVENT "):
                    if len(line)>288 or len(self.events)>=MAX_PENDING_EVENTS:
                        raise ConnectionError("MeowLink event buffer overflow")
                    event=line[9:];self.events.append(event);self.diagnostic(line)
                elif line.startswith("MP ACK "):
                    self.diagnostic(line)
                    fields=line.split(maxsplit=4)
                    if len(fields)!=5:continue
                    if not re.fullmatch(r"[0-9]{1,5}",fields[2]) or fields[3] not in ("OK","ERR"):continue
                    seq=int(fields[2])
                    if seq not in pending or fields[2]!=str(seq):continue
                    cmd=pending.pop(seq)
                    if fields[3]!="OK":
                        failures.append(f"{cmd.name}: {fields[4]}")
                        # A rejected batch cannot complete normally. Drain late ACKs,
                        # but do not wait the entire original deadline for a lost packet.
                        deadline=min(deadline,time.monotonic()+3)
                    replies[seq]=fields[4]
                else:self.diagnostic(line)
            if pending:
                detail="Missing ACK(s): "+", ".join(f"{cmd.name}/{seq}" for seq,cmd in pending.items())
                if failures:detail+="; "+"; ".join(failures)
                raise TimeoutError(detail)
            if failures:raise ProtocolError("; ".join(failures))
            return [replies[seq] for seq in order]
    def request(self,cmd,payload=b"",timeout=12):
        return self.exchange([(cmd,payload)],timeout)[0]
    def upload(self, art_id, raw, allow_resume=True, checkpoint=None):
        raw = bytes(raw)
        if len(raw) != ART_SIZE or zlib.crc32(raw) != art_id:
            raise ValueError("art size/CRC mismatch")
        with self.lock:
            self.last_upload_recovered = False
            started = time.monotonic()
            commands = artwork_plan(art_id, raw, self.packed, self.rice)
            planned = time.monotonic()
            if checkpoint:
                checkpoint()
            payload = struct.pack("<I", art_id)
            wire_bytes = sum(len(data) + 12 for _, data in commands)
            index = probes = confirmed = sent = 0
            resumable = allow_resume and self.features & FEATURE_RESUME
            ack_timeout = ART_ACK_TIMEOUT if resumable else 8
            retried_at = None
            end_retry = False
            completed = False
            cached = False
            # Each confirmed window advances index. Only one partial retry
            # and one retry of the final command can run without progress.
            try:
                try:
                    begin = self.request(Cmd.ART_BEGIN, payload, timeout=ack_timeout)
                except TimeoutError:
                    if not resumable:
                        raise
                    probes += 1
                    self.last_upload_recovered = True
                    begin = self.request(Cmd.ART_STATUS, payload, timeout=ART_STATUS_TIMEOUT)
                    if begin == "NONE":
                        # No transaction exists. Reissue the start only once.
                        begin = self.request(Cmd.ART_BEGIN, payload, timeout=ack_timeout)
                    elif begin != "CACHED":
                        if resume_index(begin, raw, commands) != 0:
                            raise ProtocolError("Unexpected artwork offset after ART_BEGIN")
                        begin = "DONE"
                if begin == "CACHED":
                    cached = True
                    return False
                if begin != "DONE":
                    raise ProtocolError("Invalid ART_BEGIN response")
                print(f"Artwork transfer: {len(commands)} packets, {wire_bytes:,} framed bytes, "
                      f"window={self.window}.", flush=True)
                while True:
                    # Keep state updates outside the artwork recovery handler.
                    # A failed STATE must not be interpreted as a lost chunk.
                    if checkpoint:
                        checkpoint()
                    final = index == len(commands)
                    end = min(index + self.window, len(commands))
                    try:
                        if final:
                            if self.request(Cmd.ART_END, payload, timeout=ack_timeout) != "ART_READY":
                                raise ProtocolError("Artwork verification unconfirmed")
                            break
                        batch = commands[index:end]
                        sent += sum(len(data) + 12 for _, data in batch)
                        self.exchange(batch, timeout=ack_timeout)
                        index = end
                        continue
                    except (TimeoutError, ProtocolError) as exc:
                        if not resumable:
                            raise
                        probes += 1
                        self.last_upload_recovered = True
                        status = self.request(Cmd.ART_STATUS, payload, timeout=ART_STATUS_TIMEOUT)
                        if status == "CACHED":
                            if not final:
                                raise ProtocolError("Unexpected cached artwork during chunk transfer") from exc
                            print("Artwork already verified; final ACK recovered.", flush=True)
                            break
                        # An offset is meaningful only after checking the prefix CRC,
                        # exact packet boundary and the range just submitted.
                        accepted = resume_index(status, raw, commands)
                        if not index <= accepted <= end:
                            raise ProtocolError("Artwork offset outside submitted window") from exc
                        if final:
                            if end_retry:
                                raise
                            end_retry = True
                            message = "All artwork bytes verified. Retrying ART_END only."
                        elif accepted == end and isinstance(exc, TimeoutError):
                            confirmed += 1
                            message = (f"Artwork ACK delayed: device verified packets through "
                                       f"{accepted}/{len(commands)}. Keeping window={self.window}.")
                        else:
                            if retried_at == accepted:
                                raise
                            retried_at = accepted
                            self.window = 1
                            message = (f"Artwork interrupted: {exc}. Resuming at "
                                       f"{int(status.split()[1]):,}/{len(raw):,} decoded bytes "
                                       f"(packet {accepted + 1}/{len(commands) + 1}, window=1).")
                        print(message, flush=True)
                        self.diagnostic(message)
                        index = accepted
                completed = True
            except (Exception, KeyboardInterrupt):
                try:
                    self.request(Cmd.ART_ABORT, timeout=3)
                except (OSError, ProtocolError):
                    pass
                raise
            finally:
                if not cached and self.verbose:
                    self.diagnostic(f"ART_METRICS id={art_id} completed={int(completed)} plan_ms={1000*(planned-started):.1f} "
                                    f"transfer_ms={1000*(time.monotonic()-planned):.1f} "
                                    f"planned_bytes={wire_bytes} submitted_bytes={sent} probes={probes} "
                                    f"confirmed_windows={confirmed} end_window={self.window}")
            return True

MAX_PHOTO_CHUNK = 512

def upload_photo(link, raw, progress=None, cancelled=None):
    from meowpod_photo import BYTES
    chunk_size = MAX_PHOTO_CHUNK
    if len(raw) != BYTES:
        raise ValueError("Expected 120x140 RGB565")
    if not link.features & FEATURE_PHOTO:
        raise ProtocolError("Photo transfer requires Phase 4 firmware")
    ident = secrets.randbelow(0xffffffff) + 1
    key = struct.pack("<I", ident)

    def status():
        fields = link.request(Cmd.PHOTO_STATUS, timeout=6).split()
        if len(fields) != 5 or fields[0] != "PHOTO" or fields[4] not in ("0", "1"):
            raise ProtocolError("Invalid photo status")
        if any(not re.fullmatch(r"[0-9]{1,10}", field) for field in fields[1:4]):
            raise ProtocolError("Invalid photo status")
        active, pending, offset, drawn = map(int, fields[1:])
        if (max(active, pending) > 0xffffffff or offset > BYTES or offset % 2
                or (offset and not pending) or (pending and pending == active) or (drawn and not active)):
            raise ProtocolError("Inconsistent photo status")
        return active, pending, offset, drawn

    with link.lock:
        try:
            link.request(Cmd.PHOTO_BEGIN, struct.pack("<III", ident, BYTES, zlib.crc32(raw)))
            for offset in range(0, BYTES, chunk_size):
                if cancelled and cancelled():
                    raise InterruptedError("Photo cancelled")
                chunk = raw[offset:offset + chunk_size]
                payload = struct.pack("<II", ident, offset) + chunk
                try:
                    link.request(Cmd.PHOTO_DATA, payload, timeout=5)
                except TimeoutError:
                    _, pending, received, _ = status()
                    if pending != ident or received not in (offset, offset + len(chunk)):
                        raise ProtocolError("Photo offset lost")
                    if received == offset:
                        link.request(Cmd.PHOTO_DATA, payload, timeout=5)
                if progress:
                    progress(offset + len(chunk), BYTES)
            if cancelled and cancelled():
                raise InterruptedError("Photo cancelled")
            try:
                if link.request(Cmd.PHOTO_END, key, timeout=5) != "PHOTO_READY":
                    raise ProtocolError("Photo verification failed")
            except TimeoutError:
                if status()[0] != ident:
                    raise
        except (Exception, KeyboardInterrupt):
            try:
                link.request(Cmd.PHOTO_ABORT, key, timeout=3)
            except (OSError, ProtocolError):
                pass
            raise
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            time.sleep(.2)
            active, _, _, drawn = status()
            if active != ident:
                raise ProtocolError("Photo replaced or cleared")
            if drawn:
                return ident
        raise TimeoutError("Photo verified but display unconfirmed. Check photo-status.")

class Session:
    def __init__(self,link):
        self.link=link;self.ident=0;self.duration=0;self.position=0;self.playing=False
        self.anchor=time.monotonic();self.claimed=False;self.stop=threading.Event()
    def hello(self):
        with self.link.lock:
            reply=self.link.request(Cmd.HELLO)
            self.link.packed=reply in ("V1_PACK_W4","V1_PACK_W1","V1_RICE_W4","V1_RICE_W1")
            self.link.rice=reply in ("V1_RICE_W4","V1_RICE_W1")
            self.link.window=4 if reply in ("V1_PACK_W4","V1_RICE_W4") else 1
            self.link.negotiate()
            print(f"MeowLink: {reply}; artwork window={self.link.window}.")
            self.claimed=True;self.ident=0;self.playing=False
    def current(self):
        p=self.position+(int((time.monotonic()-self.anchor)*1000) if self.playing else 0)
        return min(p,self.duration or MAX_DURATION)
    def load(self,title,artist,duration,service,path=None,playing=True,no_art=False):
        if not 0<=duration<=MAX_DURATION:raise ValueError("duration must be 0–86400 seconds")
        art,color,raw=(0,rgb565(65,70,90),b"") if no_art else prepare_art(path)
        key=zlib.crc32(f"{service}|{title}|{artist}|{duration}".encode()) or 1
        with self.link.lock:
            if not self.claimed:self.hello()
            def send_track(position):
                reply=self.link.request(Cmd.TRACK,track_payload(key,art,duration,position,color,service,playing,title,artist))
                self.ident=key;self.duration=duration;self.position=position;self.playing=playing;self.anchor=time.monotonic()
                return reply
            reply=send_track(0)
            if art:
                if reply=="CACHED":print("Artwork cache hit.")
                else:
                    t=time.monotonic()
                    try:
                        uploaded=self.link.upload(art,raw)
                    except (TimeoutError,ProtocolError) as exc:
                        # Never replay individual predictive chunks blindly: the
                        # device may already have advanced its accepted offset.
                        # Reclaim the session and restart the complete transaction.
                        position=self.current()
                        print(f"Artwork interrupted: {exc}. Recovering once in single-packet mode.",flush=True)
                        self.link.diagnostic(f"Artwork recovery: {exc}")
                        self.claimed=False
                        try:
                            self.hello()
                            self.link.window=1
                            reply=send_track(position)
                            uploaded=False if reply=="CACHED" else self.link.upload(art,raw,allow_resume=False)
                        except (TimeoutError,ProtocolError,OSError):
                            self.claimed=False;self.ident=0;self.playing=False
                            raise
                    if uploaded:print(f"Verified 160x160 artwork uploaded in {time.monotonic()-t:.1f}s (including any recovery).")
                    else:print("Artwork cache hit.")
            print("Track accepted:",title)
    def state(self,playing=None,position=None,announce=True):
        with self.link.lock:
            if not self.ident:raise ValueError("Load a track first")
            p=self.current() if position is None else max(0,min(position,self.duration or MAX_DURATION))
            play=self.playing if playing is None else playing
            self.link.request(Cmd.STATE,struct.pack("<IIB",self.ident,p,int(play)))
            self.position=p;self.playing=play;self.anchor=time.monotonic()
            message=f"{'Playing' if play else 'Paused'} at {p//60000}:{p//1000%60:02d} (device acknowledged)."
            if announce:print(message)
            else:self.link.diagnostic(message)
    def display(self):
        with self.link.lock:
            if not self.claimed:self.hello()
            if not self.link.features&FEATURE_STATE:raise ProtocolError("Display reporting unavailable")
            return parse_display(self.link.request(Cmd.GET_STATE))
    def cat(self,name):
        if name not in CATS:raise ValueError("Choose scuba, banana or happy")
        with self.link.lock:
            if not self.claimed:self.hello()
            if not self.link.features&FEATURE_CAT:raise ProtocolError("Cat selection unavailable")
            self.link.request(Cmd.SET_CAT,bytes([CATS.index(name)]))
    def view(self,music):
        """Select a screen without changing track metadata or playback."""
        with self.link.lock:
            if not self.claimed:self.hello()
            if not self.link.features&FEATURE_VIEW:
                raise ProtocolError("Display mode selection requires V0.6.5 or newer")
            self.link.request(Cmd.SET_VIEW,bytes([int(music)]))
    def idle(self,demo=False):
        with self.link.lock:
            self.link.request(Cmd.DEMO if demo else Cmd.IDLE)
            self.ident=0;self.playing=False;self.claimed=not demo
    def heartbeat(self):
        while not self.stop.wait(2):
            try:
                with self.link.lock:
                    if not self.claimed:continue
                    self.link.request(Cmd.PING)
                    events,self.link.events=self.link.events,[]
                    for event in events:
                        if event in ("TOGGLE","NEXT"):self.link.diagnostic("Legacy playback control ignored in read-only companion.")
            except Exception as exc:
                print("\nLink heartbeat failed:",exc,flush=True)
                self.claimed=False;self.ident=0

HELP="""Commands at the meowpod> prompt
  help               show this list
  load "Song title" "Artist name" duration_seconds spotify|youtube|apple|other ["C:/path/cover.jpg"]
  sample             load generated test cover and metadata
  noart              load a track with a fallback cover
  photo "C:/path/picture.jpg" [fit|fill]  upload one temporary image (Ctrl+C cancels)
  image              return to the verified image
  photo-status       active ID, pending ID, byte offset, display complete
  photo-clear        erase the temporary image
  display            query revision, screen and selected cat
  cat NAME           select scuba, banana or happy without switching screens
  music / cats       select display mode without changing playback
  play / pause       simulate host playback state (not device controls)
  status             show host playback state
  stats              query device link counters
  seek seconds       jump to an absolute position, e.g. seek 120
  idle               stop track and return to cats
  demo               restore original automatic demo
  hello              claim serial control again
  quit / q / exit    disconnect and keep the selected display mode
Use forward slashes in quoted Windows file paths. Omit the path for generated art.
Duration is 0-86400 seconds (0 means unknown). Use idle to clear a track."""

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",default="rfc2217://localhost:4000",help="Wokwi RFC2217 URL, local COM port or ble://ADDRESS (default: %(default)s)")
    p.add_argument("--verbose",action="store_true",help="write device diagnostics to log file")
    p.add_argument("--log-file",type=Path,default=Path("meowpod-serial.log"),help="append --verbose diagnostics (default: %(default)s)")
    p.add_argument("--window",type=int,choices=(1,2,4),default=4,help="maximum artwork packets in flight")
    p.add_argument("--drop-art-packet",type=int,default=0,help="TEST ONLY: omit the Nth outgoing artwork packet once")
    args=p.parse_args()
    if args.drop_art_packet<0:p.error("--drop-art-packet must be nonnegative")
    log_file=args.log_file.open("a",encoding="utf-8") if args.verbose else None
    if log_file:print(f"Device diagnostics: {args.log_file.resolve()}")
    try:link=Link(args.port,args.verbose,log_file)
    except Exception:
        if log_file:log_file.close()
        raise
    link.window_limit=min(link.window_limit,args.window);link.drop_art_packet=args.drop_art_packet
    session=Session(link)
    thread=None
    try:
        session.hello()
        thread=threading.Thread(target=session.heartbeat,daemon=True);thread.start()
        print(HELP)
        while True:
            try:
                parts=shlex.split(input("meowpod> "))
                if not parts:continue
                cmd=parts[0].lower()
                if cmd in ("q","quit","exit"):break
                if cmd=="help":print(HELP)
                elif cmd=="hello":session.hello()
                elif cmd=="sample":session.load("Midnight City - dynamic title scrolling test","MeowPod Demo Artist",243000,0)
                elif cmd=="noart":session.load("No artwork available","MeowPod",180000,3,no_art=True)
                elif cmd=="load" and len(parts) in (5,6):
                    session.load(parts[1],parts[2],int(float(parts[3])*1000),SERVICES[parts[4].lower()],Path(parts[5]) if len(parts)==6 else None)
                elif cmd=="stats":print(link.stats())
                elif cmd=="status":
                    with link.lock:
                        pos=session.current()
                        print(f"Host: {'playing' if session.playing else 'paused'} at {pos//60000}:{pos//1000%60:02d}; track={session.ident}; connected={session.claimed}")
                elif cmd in ("photo","image","photo-status","photo-clear"):
                    if not session.claimed:session.hello()
                    if not link.features & FEATURE_PHOTO:raise ProtocolError("Update color firmware for photos")
                    if cmd=="photo":
                        from meowpod_photo import prepare_photo
                        if len(parts) not in (2,3):raise ValueError('photo "C:/path/photo.jpg" [fit|fill]')
                        raw=prepare_photo(parts[1],parts[2] if len(parts)==3 else "fit")
                        started=time.monotonic()
                        try:
                            ident=upload_photo(link,raw,lambda n,total:print(f"\rPhoto transfer {100*n//total}%",end="",flush=True))
                            print(f"\nPhoto displayed: {ident} ({time.monotonic()-started:.1f}s)")
                        except KeyboardInterrupt:
                            print("\nInterrupted. Use photo-status to check the device.")
                        finally:
                            del raw
                    elif len(parts)!=1:raise ValueError("Unexpected arguments")
                    elif cmd=="image":link.request(Cmd.SET_VIEW,bytes([2]))
                    elif cmd=="photo-status":print(link.request(Cmd.PHOTO_STATUS))
                    else:link.request(Cmd.PHOTO_CLEAR)
                elif cmd=="display":print(session.display())
                elif cmd=="cat" and len(parts)==2:session.cat(parts[1].lower())
                elif cmd=="music":session.view(True)
                elif cmd=="cats":session.view(False)
                elif cmd=="play":session.state(playing=True)
                elif cmd=="pause":session.state(playing=False)
                elif cmd=="seek" and len(parts)==2:session.state(position=int(float(parts[1])*1000))
                elif cmd=="idle":session.idle()
                elif cmd=="demo":session.idle(demo=True)
                else:print(HELP)
            except (ValueError,KeyError,OSError,ProtocolError,TimeoutError) as exc:print("Error:",exc)
    except (KeyboardInterrupt,EOFError):pass
    finally:
        session.stop.set()
        if thread:thread.join(timeout=13)
        link.close()
        if log_file:log_file.close()
if __name__=="__main__":main()
