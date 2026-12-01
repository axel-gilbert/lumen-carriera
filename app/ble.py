"""BLE layer: auto-connect, reconnect, throttled sending (MELK / ELK-BLEDOM protocol)."""
import asyncio, threading, time, logging
from bleak import BleakScanner, BleakClient

log = logging.getLogger("ble")
WRITE_UUID = "0000fff3-0000-1000-8000-00805f9b34fb"
NAME_PREFIXES = ("MELK", "ELK-", "ELK_", "BLEDOM", "DUOCO", "LEDBLE")


def frame(h):
    return bytes.fromhex(h)


class Proto:
    @staticmethod
    def power(on):
        return frame("7e0004f00001ff00ef") if on else frame("7e0004000000ff00ef")

    @staticmethod
    def color(r, g, b):
        return bytes([0x7E, 0x00, 0x05, 0x03, r & 255, g & 255, b & 255, 0x00, 0xEF])

    @staticmethod
    def brightness(pct):
        pct = max(0, min(100, int(pct)))
        return bytes([0x7E, 0x04, 0x01, pct, 0xFF, 0x00, 0xFF, 0x00, 0xEF])

    @staticmethod
    def effect(code):
        """Pixel controller animation (duoCo StripX protocol).
        code < 1000: RGBIC mode (0-212); code >= 1000: scene (1000 + 1..28)."""
        code = int(code)
        if code >= 1000:
            return bytes([0x7E, 0x05, 0x31, (code - 1000) & 255, 0x07, 0xFF, 0xFF, 0x01, 0xEF])
        return bytes([0x7E, 0x05, 0x03, code & 255, 0x06, 0xFF, 0xFF, 0x00, 0xEF])

    @staticmethod
    def speed(pct):
        pct = max(0, min(100, int(pct)))
        return bytes([0x7E, 0x04, 0x02, pct, 0xFF, 0xFF, 0xFF, 0x00, 0xEF])

    @staticmethod
    def points(n):
        """Number of LEDs on the strip ("symphony points" in duoCo StripX)."""
        return bytes([0x7E, 0x07, 0x21, n & 255, (n >> 8) & 255, 0x00, 0xFF, 0x00, 0xEF])

    @staticmethod
    def pins(order="RGB"):
        """Strip colour order (RGB, GRB, BRG…) — fixes swapped colours."""
        idx = {"R": 1, "G": 2, "B": 3}
        a, b, c = (idx[x] for x in order.upper())
        return bytes([0x7E, 0x06, 0x81, a, b, c, 0xFF, 0x00, 0xEF])

    @staticmethod
    def sync_time():
        t = time.localtime()
        return bytes([0x7E, 0x00, 0x83, t.tm_hour, t.tm_min, t.tm_sec, t.tm_wday + 1, 0x00, 0xEF])


class LedController:
    """Runs its own asyncio loop in a thread. Thread-safe for callers."""

    MIN_INTERVAL = 0.035  # ~28 trames/s max

    def __init__(self, saved_address=None, on_status=None, on_device=None):
        self.address = saved_address
        self.name = None
        self.status = "idle"  # idle | searching | connecting | connected | error
        self.on_status = on_status or (lambda *a: None)
        self.on_device = on_device or (lambda *a: None)
        self._client = None
        self._pending = {}  # key -> bytes (last one wins)
        self._order = []
        self._wake = None
        self._loop = asyncio.new_event_loop()
        self._stop = False
        self.paused = False
        threading.Thread(target=self._run, daemon=True, name="ble").start()

    # ---------- public API ----------
    def send(self, key, data):
        """Queue a frame; a pending frame with the same key is replaced."""
        def _put():
            if key not in self._pending:
                self._order.append(key)
            self._pending[key] = data
            if self._wake:
                self._wake.set()
        self._loop.call_soon_threadsafe(_put)

    def send_sync(self, data, timeout=3.0):
        """Write immediately (blocking) — used on PC shutdown."""
        async def _w():
            c = self._client
            if c and c.is_connected:
                await c.write_gatt_char(WRITE_UUID, data, response=False)
                await asyncio.sleep(0.15)
                return True
            return False
        try:
            return asyncio.run_coroutine_threadsafe(_w(), self._loop).result(timeout)
        except Exception:
            return False

    def set_paused(self, paused):
        """Release the strip (disconnect) so another PC / phone can connect to it."""
        self.paused = bool(paused)
        self._loop.call_soon_threadsafe(lambda: asyncio.ensure_future(self._drop()))
        if self._wake:
            self._loop.call_soon_threadsafe(self._wake.set)

    def forget(self):
        self.address = None
        self._loop.call_soon_threadsafe(lambda: asyncio.ensure_future(self._drop()))

    def shutdown(self):
        self._stop = True
        if self._wake:
            self._loop.call_soon_threadsafe(self._wake.set)

    # ---------- internal ----------
    def _set_status(self, s, detail=""):
        self.status = s
        try:
            self.on_status(s, detail, self.name, self.address)
        except Exception:
            log.exception("status cb")

    async def _drop(self):
        if self._client:
            try:
                await self._client.disconnect()
            except Exception:
                pass

    def _run(self):
        asyncio.set_event_loop(self._loop)
        self._wake = asyncio.Event()
        self._loop.run_until_complete(self._main())

    async def _find(self):
        self._set_status("searching")
        found = {}

        def cb(dev, adv):
            n = (adv.local_name or dev.name or "").strip()
            if self.address and dev.address.upper() == self.address.upper():
                found["dev"] = dev; found["name"] = n or self.name
            elif not self.address and n.upper().startswith(NAME_PREFIXES):
                found["dev"] = dev; found["name"] = n

        async with BleakScanner(cb):
            for _ in range(80):
                if "dev" in found or self._stop:
                    break
                await asyncio.sleep(0.1)
        return found.get("dev"), found.get("name")

    async def _main(self):
        backoff = 1
        while not self._stop:
            if self.paused:
                self._pending.clear(); self._order.clear()
                self._set_status("paused", "Strip released")
                while self.paused and not self._stop:
                    await asyncio.sleep(0.3)
                continue
            try:
                dev, name = await self._find()
                if not dev:
                    self._set_status("searching", "Strip not found, retrying…")
                    await asyncio.sleep(min(backoff, 8)); backoff = min(backoff * 2, 8)
                    continue
                self.name = name
                self._set_status("connecting")
                lost = asyncio.Event()
                client = BleakClient(dev, timeout=20, disconnected_callback=lambda c: self._loop.call_soon_threadsafe(lost.set))
                await client.connect()
                self._client = client
                if (name or "").upper().startswith(("MELK", "MODELX")):
                    await client.write_gatt_char(WRITE_UUID, frame("7e0783"), response=False); await asyncio.sleep(0.6)
                    await client.write_gatt_char(WRITE_UUID, frame("7e0404"), response=False); await asyncio.sleep(0.6)
                await client.write_gatt_char(WRITE_UUID, Proto.sync_time(), response=False)
                self.address = dev.address
                self.on_device(dev.address, name)
                self._set_status("connected")
                backoff = 1
                await self._pump(client, lost)
            except Exception as e:
                log.warning("BLE: %s", e)
                self._set_status("error", str(e)[:120])
                await asyncio.sleep(2)
            finally:
                if self._client:
                    try:
                        await self._client.disconnect()
                    except Exception:
                        pass
                self._client = None

    async def _pump(self, client, lost):
        last = 0.0
        while not self._stop and not self.paused and not lost.is_set() and client.is_connected:
            if not self._order:
                self._wake.clear()
                try:
                    await asyncio.wait_for(self._wake.wait(), timeout=1.0)
                except asyncio.TimeoutError:
                    pass
                continue
            wait = self.MIN_INTERVAL - (time.monotonic() - last)
            if wait > 0:
                await asyncio.sleep(wait)
            key = self._order.pop(0)
            data = self._pending.pop(key, None)
            if data is None:
                continue
            await client.write_gatt_char(WRITE_UUID, data, response=False)
            last = time.monotonic()
        if not self.paused:
            self._set_status("searching", "Connection lost, reconnecting…")
