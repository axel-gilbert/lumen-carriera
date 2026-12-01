"""BLE scan: lists nearby devices and flags likely LED controllers."""
import asyncio, sys
from bleak import BleakScanner, BleakClient

HINTS = ("ELK", "MELK", "BLEDOM", "DUOCO", "STRIP", "LED", "ELK-BLE", "DMX", "SP", "BJ_LED", "TRIONES", "QHM", "HM")
SVC_HINTS = ("fff0", "ffe0", "ffd0", "ffd5", "ae00", "ee01")


def is_candidate(name, uuids):
    n = (name or "").upper()
    if any(h in n for h in ("ELK", "MELK", "BLEDOM", "DUOCO", "STRIP", "LED", "DMX", "TRIONES", "BJ_LED")):
        return True
    return any(any(u.lower().startswith("0000" + s) for s in SVC_HINTS) for u in uuids)


async def main(timeout=10.0, deep=True):
    found = await BleakScanner.discover(timeout=timeout, return_adv=True)
    rows = []
    for addr, (dev, adv) in found.items():
        name = adv.local_name or dev.name or ""
        rows.append((adv.rssi, addr, name, adv.service_uuids, adv.manufacturer_data))
    rows.sort(reverse=True)
    print(f"{len(rows)} BLE devices found\n")
    cands = []
    for rssi, addr, name, uuids, mfr in rows:
        c = is_candidate(name, uuids)
        mark = "  <== CANDIDATE" if c else ""
        print(f"{rssi:>4} dBm  {addr}  {name!r:28} svc={[u[4:8] for u in uuids]} mfr={ {k: v.hex() for k, v in mfr.items()} }{mark}")
        if c:
            cands.append((addr, name))
    if deep:
        for addr, name in cands:
            print(f"\n=== GATT {name} ({addr}) ===")
            try:
                async with BleakClient(addr, timeout=15) as cl:
                    for s in cl.services:
                        print(f" service {s.uuid}  {s.description}")
                        for ch in s.characteristics:
                            print(f"   char {ch.uuid}  h={ch.handle}  {','.join(ch.properties)}  {ch.description}")
            except Exception as e:
                print("  connection failed:", e)


if __name__ == "__main__":
    asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 10.0))
