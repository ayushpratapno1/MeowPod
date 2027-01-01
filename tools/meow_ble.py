"""Synchronous MeowLink port over one dedicated Bleak event loop per connection."""
import asyncio
from concurrent.futures import wait
import queue
import threading

SERVICE = "3d31ca00-14ba-4c65-93ef-a8b045eda109"
RX = "3d31ca01-14ba-4c65-93ef-a8b045eda109"
TX = "3d31ca02-14ba-4c65-93ef-a8b045eda109"
MAX_REPLY = 288


async def scan_pods():
    from bleak import BleakScanner
    return await BleakScanner.discover(timeout=6, service_uuids=[SERVICE])


async def discover(address):
    from bleak import BleakClient
    devices = await scan_pods()
    matches = [d for d in devices if not address or d.address.lower() == address.lower()]
    if len(matches) != 1:
        if address:
            raise ConnectionError("Selected Pod unavailable. Check power and disconnect other hosts.")
        if not devices:
            raise ConnectionError("No advertising MeowPod found.")
        raise ConnectionError("Multiple Pods found. Select one with --port ble://ADDRESS.")
    return BleakClient(matches[0], pair=True, timeout=60)


class BlePort:
    def __init__(self, address, factory=discover, *, stop=None):
        self.lines = queue.Queue(maxsize=64)
        self.partial = bytearray()
        self.failed = threading.Event()
        self.stop = stop
        self.client = None
        self.address = address
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self._serve, name="MeowPod BLE", daemon=True)
        self.thread.start()
        try:
            self._run(self._connect(factory, address), 90)
        except BaseException:
            self.close()
            raise

    def _serve(self):
        self.loop.run_forever()
        # Give a cancelled scan or GATT operation a chance to finish cleanup.
        pending = asyncio.all_tasks(self.loop)
        for task in pending:
            task.cancel()
        if pending:
            self.loop.run_until_complete(asyncio.wait(pending, timeout=0.5))

    def _run(self, operation, timeout, closing=False):
        task = asyncio.run_coroutine_threadsafe(operation, self.loop)
        try:
            if not closing and self.stop is not None:
                # Ctrl+C should interrupt even the OS pairing wait.
                deadline = self.loop.time() + timeout
                while not wait((task,), timeout=0.15).done:
                    if self.stop.is_set():
                        raise ConnectionAbortedError("BLE stopped")
                    if self.loop.time() >= deadline:
                        raise TimeoutError("Bluetooth operation timed out")
            return task.result(timeout)
        except BaseException as exc:
            task.cancel()
            self.failed.set()
            # WinRT and Bleak errors are not necessarily OSError subclasses.
            if isinstance(exc, Exception) and not isinstance(exc, (OSError, ImportError)):
                raise ConnectionError(f"Bluetooth operation failed ({type(exc).__name__})") from exc
            raise

    async def _connect(self, factory, address):
        self.client = await factory(address)
        self.address = getattr(self.client, "address", address)
        await self.client.connect()
        await self.client.start_notify(TX, self._receive)

    def _receive(self, _sender, data):
        if self.failed.is_set():
            return
        # One queue operation per complete line, including split and batched indications.
        start = 0
        while start < len(data):
            end = data.find(b"\n", start)
            stop = len(data) if end < 0 else end + 1
            if len(self.partial) + stop - start > MAX_REPLY:
                self.failed.set()
                return
            self.partial.extend(data[start:stop])
            if end < 0:
                return
            try:
                self.lines.put_nowait(bytes(self.partial))
            except queue.Full:
                self.failed.set()
                return
            self.partial.clear()
            start = stop

    def _check(self):
        if self.stop is not None and self.stop.is_set():
            raise ConnectionAbortedError("BLE stopped")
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
            line = self.lines.get(timeout=0.2)
        except queue.Empty:
            line = b""
        # A disconnect or queue overflow can race a blocked read.
        self._check()
        return line

    def close(self):
        if self.loop.is_closed():
            return
        self.failed.set()
        try:
            if self.client:
                self._run(self.client.disconnect(), 2 if self.stop and self.stop.is_set() else 10, closing=True)
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.thread.join()
            self.loop.close()
            self.client = None
            self.partial.clear()
            while True:
                try:
                    self.lines.get_nowait()
                except queue.Empty:
                    break
