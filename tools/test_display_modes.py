import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
import threading
from PIL import Image
from gif_to_sprite import slot_options, convert
from asset_codec import unpack
from meowpod_serial import Session, Cmd, FEATURE_VIEW, ProtocolError

class DisplayTests(unittest.TestCase):
    def test_slot_defaults(self):
        for slot,expected in (("scuba",(120,120,16)),("banana",(75,164,32)),("happy",(96,96,16))):
            name,out,size,colors=slot_options(slot)
            self.assertEqual((*size,colors),expected)
            self.assertEqual(out.name,name+".h")
        with self.assertRaises(ValueError):slot_options("unknown")
    def test_converter_preserves_delays(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"test.gif";out=Path(d)/"Scuba.h"
            a=Image.new("RGB",(21,12),"red");b=Image.new("RGB",(21,12),"blue")
            a.save(src,save_all=True,append_images=[b],duration=[40,70],loop=0)
            name,out,size,colors=slot_options("Scuba",out)
            convert(src,name,size,out,colors)
            text=out.read_text()
            self.assertIn("40,70,",text)
            self.assertIn("Sprite Scuba={22,12,2,4,",text)
    def check_palette_roundtrip(self,slot,colors_count,source_colors):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"simple.gif";out=Path(d)/(slot+".h")
            frames=[Image.new("RGB",(8,8),c) for c in source_colors]
            frames[0].save(src,save_all=True,append_images=frames[1:],duration=[40]*len(frames),loop=0)
            name,out,size,colors=slot_options(slot,out,colors=colors_count)
            convert(src,name,size,out,colors)
            header=out.read_text()
            def array(suffix):
                match=re.search(r"\b"+slot+"_"+suffix+r"\[\] PROGMEM = \{([^}]+)\}",header)
                self.assertIsNotNone(match)
                return [int(v) for v in match.group(1).replace("\n","").split(",") if v.strip()]
            palette=array("palette");offsets=array("offsets");data=bytes(array("data"))
            self.assertEqual(len(palette),colors_count)
            self.assertEqual(len(offsets),len(source_colors)+1)
            for i,c in enumerate(source_colors):
                raw=unpack(data[offsets[i]:offsets[i+1]])
                indices=[v for byte in raw for v in (byte>>4,byte&15)] if colors_count==16 else list(raw)
                expected=((c[0]&248)<<8)|((c[1]&252)<<3)|(c[2]>>3)
                self.assertEqual(len(indices),64)
                self.assertTrue(all(v<colors_count for v in indices))
                self.assertEqual([palette[v] for v in indices],[expected]*64)
    def test_single_color_16_palette(self):
        self.check_palette_roundtrip("Scuba",16,[(255,0,0)])
    def test_two_color_32_palette(self):
        self.check_palette_roundtrip("Banana",32,[(255,0,0),(0,0,255)])
    def test_view_does_not_change_playback(self):
        link=Mock();link.lock=threading.RLock();link.features=FEATURE_VIEW
        session=Session(link);session.claimed=True;session.ident=42;session.playing=True
        session.view(True);session.view(False)
        self.assertEqual([call.args for call in link.request.call_args_list],[(Cmd.SET_VIEW,b"\x01"),(Cmd.SET_VIEW,b"\x00")])
        self.assertEqual(session.ident,42);self.assertTrue(session.playing)
    def test_legacy_view_rejected(self):
        link=Mock();link.lock=threading.RLock();link.features=0
        session=Session(link);session.claimed=True
        with self.assertRaises(ProtocolError):session.view(True)
        link.request.assert_not_called()
