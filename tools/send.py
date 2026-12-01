"""Send hex frames to the strip.

Usage: send.py [--addr XX:XX:XX:XX:XX:XX] [--login] "7e...ef" [pause] "7e...ef" ...

Without --addr, scans for ~8 s and uses the first device whose name starts
with MELK, ELK-, BLEDOM, DUOCO or LEDBLE.
"""
import asyncio, sys
from bleak import BleakClient, BleakScanner

W = "0000fff3-0000-1000-8000-00805f9b34fb"
PREFIXES = ("MELK", "ELK-", "BLEDOM", "DUOCO", "LEDBLE")


async def find_addr():
    for d in await BleakScanner.discover(timeout=8.0):
        if (d.name or "").upper().startswith(PREFIXES):
            print("found", d.name, d.address)
            return d.address
    return None


async def main(args):
    addr = None
    if args and args[0] == "--addr":
        addr, args = args[1], args[2:]
    if addr is None:
        addr = await find_addr()
        if addr is None:
            sys.exit("No compatible strip found.")
    async with BleakClient(addr, timeout=20) as c:
        if args and args[0] == "--login":
            args = args[1:]
            await c.write_gatt_char(W, bytes.fromhex("7e0783"), response=False); await asyncio.sleep(1)
            await c.write_gatt_char(W, bytes.fromhex("7e0404"), response=False); await asyncio.sleep(1)
        for a in args:
            try:
                await asyncio.sleep(float(a)); continue
            except ValueError:
                pass
            print("->", a); await c.write_gatt_char(W, bytes.fromhex(a.replace(" ", "")), response=False)
            await asyncio.sleep(0.3)

asyncio.run(main(sys.argv[1:]))
