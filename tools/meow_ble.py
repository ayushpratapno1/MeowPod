"""Experimental synchronous MeowLink port over a dedicated Bleak event loop."""
import asyncio
import queue
import threading

SERVICE = "3d31ca00-14ba-4c65-93ef-a8b045eda109"
RX = "3d31ca01-14ba-4c65-93ef-a8b045eda109"
TX = "3d31ca02-14ba-4c65-93ef-a8b045eda109"


async def discover(address):
    from bleak import BleakClient, BleakScanner
    devices = await BleakScanner.discover(timeout=6, service_uuids=[SERVICE])
    matches = [d for d in devices if not address or d.address.lower() == address.lower()]
    if len(matches) != 1:
        raise ConnectionError("Expected one MeowPod. Use ble://ADDRESS. Found: " +
                              ", ".join(d.address for d in devices))
    return BleakClient(matches[0], pair=True, timeout=60)


class BlePort:
    def __init__(self, address, factory=discover):
        self.lines = queue.Queue(maxsize=64)
        self.partial = bytearray()
        self.failed = threading.Event()
        self.client = None
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()
        try:
            self._run(self._connect(factory, address), 90)
        except BaseException:
            self.close()
            raise

    def _run(self, operation, timeout):
        task = asyncio.run_coroutine_threadsafe(operation, self.loop)
        try:
            return task.result(timeout)
        except BaseException:
            task.cancel()
            self.failed.set()
            raise

    async def _connect(self, factory, address):
        self.client = await factory(address)
        await self.client.connect()
        await self.client.start_notify(TX, self._receive)

    def _receive(self, _sender, data):
        if self.failed.is_set():
            return
        for byte in data:
            self.partial.append(byte)
            if len(self.partial) > 288 or self.lines.full():
                self.failed.set()
                return
            if byte == 10:
                self.lines.put_nowait(bytes(self.partial))
                self.partial.clear()

    def _check(self):
        if self.failed.is_set() or not self.client.is_connected:
            raise ConnectionError("BLE session lost. Reconnect and repeat HELLO.")

    async def _write(self, data):
        limit = min(512, max(20, self.client.mtu_size - 3))
        for start in range(0, len(data), limit):
            self._check()
            await self.client.write_gatt_char(RX, data[start:start+limit], response=True)

    def write(self, data):
        self._check()
        self._run(self._write(bytes(data)), 15)
        return len(data)

    def read_until(self, delimiter):
        if delimiter != b"\n":
            raise ValueError("MeowLink replies use LF")
        self._check()
        try:
            return self.lines.get(timeout=0.2)
        except queue.Empty:
            return b""

    def close(self):
        if self.loop.is_closed():
            return
        self.failed.set()
        try:
            if self.client:
                self._run(self.client.disconnect(), 10)
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.thread.join()
            self.loop.close()
