"""Detects other PCs running Lumen on the local network (UDP broadcast).

Each instance announces itself every 4 s. On shutdown / sleep, Lumen only turns
the strip off if no other PC is seen online (and sends a "goodbye").
"""
import json, socket, threading, time, uuid, logging

log = logging.getLogger("peers")
PORT = 48653
TTL = 14  # seconds without news -> PC considered off


class Peers:
    def __init__(self, on_change=None, on_takeover=None):
        self.id = uuid.uuid4().hex[:12]
        self.name = socket.gethostname()
        self.peers = {}  # id -> {"name", "seen", "connected"}
        self.connected = False  # does this PC hold the BLE connection?
        self.on_change = on_change or (lambda: None)
        self.on_takeover = on_takeover or (lambda name: None)
        self._lock = threading.Lock()
        try:
            self.rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            self.rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.rx.bind(("", PORT))
            self.tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            self.tx.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except Exception as e:
            log.warning("network unavailable: %s", e)
            self.rx = self.tx = None
            return
        threading.Thread(target=self._recv, daemon=True, name="peers-rx").start()
        threading.Thread(target=self._beat, daemon=True, name="peers-tx").start()

    def _send(self, kind):
        if not self.tx:
            return
        msg = json.dumps({"app": "lumen", "kind": kind, "id": self.id, "name": self.name, "connected": self.connected}).encode()
        for addr in ("255.255.255.255", "<broadcast>"):
            try:
                self.tx.sendto(msg, (addr, PORT)); break
            except Exception:
                continue

    def _beat(self):
        while True:
            self._send("hello")
            self._expire()
            time.sleep(4)

    def _expire(self):
        now = time.time(); changed = False
        with self._lock:
            for k in [k for k, v in self.peers.items() if now - v["seen"] > TTL]:
                del self.peers[k]; changed = True
        if changed:
            self.on_change()

    def _recv(self):
        while True:
            try:
                data, _ = self.rx.recvfrom(2048)
                m = json.loads(data.decode())
            except Exception:
                continue
            if m.get("app") != "lumen" or m.get("id") == self.id:
                continue
            with self._lock:
                new = m["id"] not in self.peers
                if m.get("kind") == "takeover":
                    if m.get("target") == self.id:
                        threading.Thread(target=self.on_takeover, args=(m.get("name", "PC"),), daemon=True).start()
                    continue
                if m.get("kind") == "bye":
                    self.peers.pop(m["id"], None); new = True
                else:
                    self.peers[m["id"]] = {"name": m.get("name", "PC"), "seen": time.time(), "connected": bool(m.get("connected"))}
            if new:
                log.info("peer %s: %s", m.get("kind"), m.get("name"))
                self.on_change()

    # ---- API ----
    def announce(self):
        self._send("hello")

    def others_online(self):
        self._expire()
        with self._lock:
            return [v["name"] for v in self.peers.values()]

    def holder(self):
        """(id, name) of another PC that currently holds the Bluetooth connection, or None."""
        self._expire()
        with self._lock:
            for k, v in self.peers.items():
                if v["connected"]:
                    return k, v["name"]
        return None

    def take_over(self, target_id):
        """Ask another PC to release the strip so this one can connect."""
        if not self.tx:
            return
        msg = json.dumps({"app": "lumen", "kind": "takeover", "id": self.id, "name": self.name, "target": target_id}).encode()
        for _ in range(3):
            try:
                self.tx.sendto(msg, ("255.255.255.255", PORT))
            except Exception:
                pass
            time.sleep(0.05)

    def goodbye(self):
        for _ in range(3):
            self._send("bye"); time.sleep(0.05)
