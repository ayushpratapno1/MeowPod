import unittest
from meow_ble import BlePort, RX, TX
from meowpod_serial import Link, Cmd, frame
from unittest.mock import patch


class Peripheral:
    is_connected = False

    def __init__(self, mtu):
        self.mtu_size = mtu
        self.writes = []

    async def factory(self, address):
        return self

    async def connect(self):
        self.is_connected = True

    async def disconnect(self):
        self.is_connected = False

    async def start_notify(self, uuid, callback):
        assert uuid == TX
        self.reply = callback

    async def write_gatt_char(self, uuid, data, response):
        assert uuid == RX and response
        self.writes.append(data)


class BleTests(unittest.TestCase):
    def port(self, mtu=23):
        device = Peripheral(mtu)
        port = BlePort("", device.factory)
        self.addCleanup(port.close)
        return device, port

    def test_frame_boundaries(self):
        for mtu in (23, 64, 247, 517):
            device, port = self.port(mtu)
            packet = frame(Cmd.ART_CHUNK, 65535, bytes(520))
            port.write(packet)
            self.assertEqual(b"".join(device.writes), packet)
            self.assertLessEqual(max(map(len, device.writes)), min(512, mtu-3))

    def test_real_link_consumes_fragmented_reply(self):
        device, port = self.port()
        with patch("meow_ble.BlePort", return_value=port):
            link = Link("ble://")
        self.assertEqual(link.window_limit, 1)
        device.reply(None, b"MP ACK 1 O")
        device.reply(None, b"K V1_RICE_W4\r\nMP ACK 2 OK DONE\r\n")
        self.assertEqual(link.request(Cmd.HELLO), "V1_RICE_W4")
        self.assertEqual(link.request(Cmd.PING), "DONE")
        self.assertEqual(device.writes, [frame(Cmd.HELLO, 1), frame(Cmd.PING, 2)])

    def test_disconnect_and_overflow_stop_session(self):
        device, port = self.port()
        device.reply(None, b"x"*289)
        with self.assertRaises(ConnectionError):
            port.read_until(b"\n")
        device, port = self.port()
        device.is_connected = False
        with self.assertRaises(ConnectionError):
            port.write(b"a")
