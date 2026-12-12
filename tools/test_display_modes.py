import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
import threading
from PIL import Image
from gif_to_sprite import slot_options, convert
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
