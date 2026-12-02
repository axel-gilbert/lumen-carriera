"""Lumen — Bluetooth LED strip controller (MELK / ELK-BLEDOM / duoCo StripX)."""
import json, os, sys, threading, time, logging, colorsys, math
import webview
from ble import LedController, Proto
import fx, power, peers, updater

APP_NAME = "Lumen"
DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
os.makedirs(DATA_DIR, exist_ok=True)
SETTINGS = os.path.join(DATA_DIR, "settings.json")
logging.basicConfig(filename=os.path.join(DATA_DIR, "lumen.log"), level=logging.INFO,
                    format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("app")


def res(*p):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *p)


SCENES = {
    "cinema": {"label": "Cinema", "color": [255, 110, 30], "brightness": 12},
    "lecture": {"label": "Reading", "color": [255, 196, 130], "brightness": 85},
    "chill": {"label": "Chill", "color": [120, 70, 255], "brightness": 40},
    "fete": {"label": "Party", "effect": 83, "speed": 80, "brightness": 100},
    "reveil": {"label": "Sunrise", "sunrise": 300},
    "nuit": {"label": "Night", "color": [255, 25, 0], "brightness": 4},
}

DEFAULTS = {
    "address": None, "name": None, "power": True, "color": [255, 160, 80], "brightness": 100,
    "effect": None, "speed": 50, "scene": None,
    "favorites": [[255, 160, 80], [255, 255, 255], [255, 40, 90], [60, 120, 255], [0, 220, 170], [170, 70, 255]],
    "schedules": [], "close_to_tray": True, "autostart": False, "music_sensitivity": 60,
    "custom_fx": [], "fav_anims": [], "led_count": 150, "pin_order": "RGB",
    "soft_fx": None, "off_on_shutdown": True, "off_on_sleep": True, "off_on_lock": True, "auto_update": True,
    "ambi_monitor": 1, "ambi_smooth": 55, "ambi_boost": True, "ambi_dual": True,
}


class State:
    def __init__(self):
        self.d = dict(DEFAULTS)
        try:
            with open(SETTINGS, encoding="utf-8") as f:
                self.d.update(json.load(f))
        except Exception:
            pass
        self._lock = threading.Lock()
        self._dirty_at = 0

    def __getitem__(self, k):
        return self.d[k]

    def set(self, **kw):
        with self._lock:
            self.d.update(kw)
            self._dirty_at = time.time()

    def save_now(self):
        with self._lock:
            tmp = SETTINGS + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.d, f, indent=1)
            os.replace(tmp, SETTINGS)
            self._dirty_at = 0

    def autosave_loop(self):
        while True:
            time.sleep(1)
            if self._dirty_at and time.time() - self._dirty_at > 0.8:
                try:
                    self.save_now()
                except Exception:
                    log.exception("save")


class App:
    def __init__(self):
        self.state = State()
        self.window = None
        self.tray = None
        self.status = ("searching", "", None, None)
        self.sleep_at = None
        self._music = None
        self._sunrise_token = 0
        self._runner = None
        self._sync_autostart_flag()
        self.led = LedController(self.state["address"], on_status=self._on_status, on_device=self._on_device)
        threading.Thread(target=self.state.autosave_loop, daemon=True).start()
        threading.Thread(target=self._scheduler_loop, daemon=True).start()
        self.taken_by = None
        self.peers = peers.Peers(on_change=lambda: self.push(), on_takeover=self._on_takeover)
        self.update_msg = None
        self.updater = updater.Updater(enabled=lambda: self.state["auto_update"],
                                       on_status=self._on_update_status, before_install=self.state.save_now)
        try:
            power.watch(self._on_shutdown, self._on_suspend, self._on_resume, self._on_lock, self._on_unlock)
        except Exception:
            log.exception('power watch')

    # ---------------- BLE callbacks ----------------
    def _on_device(self, addr, name):
        self.state.set(address=addr, name=name)
        log.info("connected to %s (%s), restoring state: power=%s effect=%s", name, addr, self.state["power"], self.state["effect"])
        self.apply_full()
        # right after connecting, the controller sometimes drops the first frames:
        # send the saved state again a little later so the strip really comes back on
        for delay in (1.5, 4.0):
            t = threading.Timer(delay, lambda: self.status[0] == "connected" and not self._runner and not self._music and self.apply_full())
            t.daemon = True; t.start()
        if self.state["power"] and self.state["soft_fx"] and not self._runner:
            self.set_soft_fx(self.state["soft_fx"])

    def _on_status(self, s, detail, name, addr):
        self.status = (s, detail, name, addr)
        if getattr(self, "peers", None):
            was = self.peers.connected
            self.peers.connected = s == "connected"
            if was != self.peers.connected:
                self.peers.announce()
        self.push()
        self._update_tray()

    def apply_full(self):
        """Re-send the saved state to the strip (after (re)connecting)."""
        st = self.state
        if st["led_count"]:
            self.led.send("points", Proto.points(int(st["led_count"])))
        self.led.send("power", Proto.power(st["power"]))
        if not st["power"]:
            return
        if st["effect"] is not None:
            self.led.send("effect", Proto.effect(st["effect"]))
            self.led.send("speed", Proto.speed(st["speed"]))
        else:
            self.led.send("color", Proto.color(*st["color"]))
        self.led.send("brightness", Proto.brightness(st["brightness"]))

    # ---------------- push to the UI ----------------
    def snapshot(self):
        s, detail, name, addr = self.status
        d = dict(self.state.d)
        d.update(status=s, detail=detail, devname=name or d.get("name"), devaddr=addr or d.get("address"),
                 music=self._music is not None,
                 ambi=bool(self._runner and self._runner["kind"] == "ambi"),
                 soft_fx=self._runner["key"] if self._runner and self._runner["kind"] == "fx" else None,
                 paused=self.led.paused, taken_by=self.taken_by, version=updater.VERSION, update_msg=self.update_msg,
                 holder=(self.peers.holder() or (None, None))[1] if getattr(self, "peers", None) else None, peers=self.peers.others_online() if getattr(self, "peers", None) else [], live=list(getattr(self, 'live', d['color'])),
                 sleep_left=max(0, int(self.sleep_at - time.time())) if self.sleep_at else 0,
                 scenes={k: v["label"] for k, v in SCENES.items()})
        return d

    def push(self):
        if self.window:
            try:
                self.window.evaluate_js(f"window.onState && window.onState({json.dumps(self.snapshot())})")
            except Exception:
                pass

    # ---------------- actions ----------------
    def _stop_dynamic(self, keep_music=False):
        self._sunrise_token += 1
        self._stop_runner()
        if not keep_music:
            self.stop_music()

    # ---------------- PC animation engine (software effects + ambilight) ----------------
    def _stop_runner(self):
        r = self._runner
        if r:
            r["stop"].set()
            self._runner = None
            if r["kind"] == "fx":
                self.state.set(soft_fx=None)

    def _start_runner(self, kind, key, step, fps=20):
        self._stop_dynamic()
        stop = threading.Event()
        self._runner = {"kind": kind, "key": key, "stop": stop}
        if not self.state["power"]:
            self.state.set(power=True); self.led.send("power", Proto.power(True))
        self.led.send("brightness", Proto.brightness(self.state["brightness"]))

        def loop():
            t0 = time.perf_counter(); last = None
            while not stop.is_set():
                try:
                    c = step(time.perf_counter() - t0)
                except Exception:
                    log.exception("runner %s", key); break
                if c is not None:
                    c = tuple(max(0, min(255, int(round(x)))) for x in c)
                    if c != last:
                        self.led.send("color", Proto.color(*c)); last = c; self.live = c
                stop.wait(1 / fps)
        threading.Thread(target=loop, daemon=True, name=kind).start()
        self.push(); self._update_tray()

    def _custom(self, cid):
        return next((c for c in self.state["custom_fx"] if c.get("id") == cid), None)

    def set_soft_fx(self, key, params=None):
        """key: Lumen animation ('fire'…), user creation ('custom:<id>') or preview ('preview' + params)."""
        if params is None and key.startswith("custom:"):
            params = self._custom(key[7:])
            if not params:
                return
        if params is not None:
            g = fx.custom_step(params)
            f = lambda t, base: g(t)
            if "speed" in params:
                self.state.set(speed=int(params["speed"]))
        else:
            e = fx.BY_KEY.get(key)
            if not e:
                return
            f = e[3]
        self.state.set(effect=None, scene=None)
        clock = {"t": 0.0, "prev": None}

        def step(real_t):
            # speed (0-100) scales time: 0.25x to 3x
            sp = 0.25 + (self.state["speed"] / 100) ** 1.3 * 2.75
            dt = 0 if clock["prev"] is None else real_t - clock["prev"]
            clock["prev"] = real_t; clock["t"] += dt * sp
            return f(clock["t"], tuple(self.state["color"]))
        self._start_runner("fx", key, step, fps=22)
        self.state.set(soft_fx=key)
        self.push()

    def start_ambilight(self):
        try:
            import mss, numpy as np
        except Exception as e:
            log.warning("ambilight: %s", e); return False
        self.state.set(effect=None, scene=None)
        ctx = {"sct": None, "cur": None}

        def step(_t):
            if ctx["sct"] is None:
                ctx["sct"] = getattr(mss, "MSS", mss.mss)()
            mons = ctx["sct"].monitors
            m = mons[min(max(1, int(self.state["ambi_monitor"])), len(mons) - 1)]
            raw = ctx["sct"].grab(m)
            a = np.frombuffer(raw.bgra, dtype=np.uint8).reshape(raw.height, raw.width, 4)[::12, ::12, 2::-1].astype(np.float32)
            mx = a.max(axis=2); mn = a.min(axis=2)
            sat = (mx - mn) / (mx + 1)
            w = 0.15 + sat * 2.0 + (mx / 255) * 0.5  # favour colourful, bright pixels
            if self.state.d.get("ambi_dual", True):
                # two zones (left / right): the strip slowly drifts between the two dominant colours
                hw = a.shape[1] // 2
                cl = (a[:, :hw] * w[:, :hw, None]).sum(axis=(0, 1)) / w[:, :hw].sum()
                cr = (a[:, hw:] * w[:, hw:, None]).sum(axis=(0, 1)) / w[:, hw:].sum()
                k = (math.sin(_t * 2.2) * 0.5 + 0.5)
                col = cl + (cr - cl) * k
            else:
                col = (a * w[..., None]).sum(axis=(0, 1)) / w.sum()
            lum = float(mx.mean())
            if self.state["ambi_boost"]:
                h, s, v = colorsys.rgb_to_hsv(*(col / 255))
                col = np.array(colorsys.hsv_to_rgb(h, min(1, s * 1.45), min(1, v * 1.25))) * 255
            # very dark screen -> very dim light
            col = col * min(1.0, 0.08 + lum / 90)
            k = 1 - (self.state["ambi_smooth"] / 100) * 0.9
            ctx["cur"] = col if ctx["cur"] is None else ctx["cur"] + (col - ctx["cur"]) * k
            return ctx["cur"]
        self._start_runner("ambi", "ambilight", step, fps=24)
        return True

    def stop_ambilight(self):
        if self._runner and self._runner["kind"] == "ambi":
            self._stop_runner(); self.apply_full(); self.push(); self._update_tray()

    def monitors(self):
        try:
            import mss
            with getattr(mss, "MSS", mss.mss)() as s:
                return [f"Display {i} · {m['width']}x{m['height']}" for i, m in enumerate(s.monitors) if i > 0]
        except Exception:
            return ["Display 1"]

    # ---------------- PC shutdown / sleep / lock ----------------
    def _others_on(self):
        o = self.peers.others_online() if getattr(self, "peers", None) else []
        if o:
            log.info("other Lumen PC(s) online: %s -> leaving the strip on", ", ".join(o))
        return bool(o)

    def _lights_out(self, reason):
        """Turn the strip off (without changing the saved state) unless another PC is on."""
        if self._others_on():
            self._released_by = None
            self.led.set_paused(True)          # release Bluetooth for the other PC
            self._released_by = reason
            return
        self._resume_runner = self._runner and (self._runner["kind"], self._runner["key"])
        self._stop_dynamic()
        self.led.send_sync(Proto.power(False))
        self._dark_by = reason

    def _lights_back(self, reason):
        if getattr(self, "_released_by", None) == reason:
            self._released_by = None
            self.led.set_paused(False)
            return
        if getattr(self, "_dark_by", None) != reason:
            return
        self._dark_by = None
        self.apply_full()
        rr = getattr(self, "_resume_runner", None)
        if rr and self.state["power"]:
            self.set_soft_fx(rr[1]) if rr[0] == "fx" else self.start_ambilight()

    def _on_shutdown(self):
        log.info("Windows shutdown")
        if self.state["off_on_shutdown"] and not self._others_on():
            self._stop_dynamic()
            self.led.send_sync(Proto.power(False))
        if getattr(self, "peers", None):
            self.peers.goodbye()
        try:
            self.state.save_now()
        except Exception:
            pass

    def _on_suspend(self):
        log.info("suspend")
        if self.state["off_on_sleep"]:
            self._lights_out("sleep")
        if getattr(self, "peers", None):
            self.peers.goodbye()

    def _on_resume(self):
        log.info("resume")
        self._lights_back("sleep")

    def _on_lock(self):
        log.info("session locked")
        if self.state["off_on_lock"]:
            self._lights_out("lock")

    def _on_unlock(self):
        log.info("session unlocked")
        self._lights_back("lock")

    def _on_update_status(self, msg):
        self.update_msg = msg
        self.push()

    def _on_takeover(self, name):
        """Another PC asked for the strip: release it and tell the user who took it."""
        if self.taken_by == name and self.led.paused:
            return  # the request is sent several times on purpose
        log.info("%s took control of the strip", name)
        self._stop_dynamic()
        self.taken_by = name
        self.led.set_paused(True)
        self.push(); self._update_tray()
        self.show()

    def take_control(self):
        """Take the strip back from whichever PC holds it."""
        self.taken_by = None
        h = self.peers.holder() if getattr(self, "peers", None) else None
        if h:
            self.peers.take_over(h[0])
        self.led.set_paused(False)
        self.push(); self._update_tray()

    def set_paused(self, p):
        self.led.set_paused(p)
        if not p:
            self.push()
        self._update_tray()

    def set_power(self, on):
        self.state.set(power=bool(on))
        self.led.send("power", Proto.power(bool(on)))
        if on:
            self.apply_full()
        else:
            self._stop_dynamic()
        self.push(); self._update_tray()

    def set_color(self, r, g, b):
        r_ = self._runner
        if r_ and r_["kind"] == "fx" and r_["key"] in fx.BY_KEY and fx.BY_KEY[r_["key"]][4] is None:
            # "My color" effect: just change the base colour
            self.state.set(color=[int(r), int(g), int(b)]); return
        self._stop_dynamic()
        if not self.state["power"]:
            self.state.set(power=True); self.led.send("power", Proto.power(True))
        self.state.set(color=[int(r), int(g), int(b)], effect=None, scene=None)
        self.led.send("color", Proto.color(int(r), int(g), int(b)))

    def set_brightness(self, v):
        self.state.set(brightness=int(v))
        self.led.send("brightness", Proto.brightness(int(v)))

    def set_effect(self, code):
        self._stop_dynamic()
        if not self.state["power"]:
            self.state.set(power=True); self.led.send("power", Proto.power(True))
        self.state.set(effect=int(code), scene=None)
        self.led.send("effect", Proto.effect(int(code)))
        self.led.send("speed", Proto.speed(self.state["speed"]))

    def set_speed(self, v):
        self.state.set(speed=int(v))
        self.led.send("speed", Proto.speed(int(v)))

    def apply_scene(self, key):
        sc = SCENES.get(key)
        if not sc:
            return
        self._stop_dynamic()
        self.state.set(power=True, scene=key)
        self.led.send("power", Proto.power(True))
        if "sunrise" in sc:
            self._start_sunrise(sc["sunrise"])
        elif "effect" in sc:
            self.state.set(effect=sc["effect"], speed=sc["speed"], brightness=sc["brightness"])
            self.led.send("effect", Proto.effect(sc["effect"]))
            self.led.send("speed", Proto.speed(sc["speed"]))
            self.led.send("brightness", Proto.brightness(sc["brightness"]))
        else:
            self.state.set(effect=None, color=sc["color"], brightness=sc["brightness"])
            self.led.send("color", Proto.color(*sc["color"]))
            self.led.send("brightness", Proto.brightness(sc["brightness"]))
        self.state.set(scene=key)
        self.push(); self._update_tray()

    def _start_sunrise(self, seconds):
        self._sunrise_token += 1
        tok = self._sunrise_token
        self.state.set(effect=None)

        def run():
            steps = 150
            for i in range(steps + 1):
                if tok != self._sunrise_token:
                    return
                t = i / steps
                # deep red -> orange -> warm white
                r = 255
                g = int(20 + 190 * t ** 1.2)
                b = int(0 + 150 * t ** 2.2)
                br = max(1, int(100 * t ** 1.6))
                self.led.send("color", Proto.color(r, g, b))
                self.led.send("brightness", Proto.brightness(br))
                self.state.set(color=[r, g, b], brightness=br)
                if i % 10 == 0:
                    self.push()
                time.sleep(seconds / steps)
        threading.Thread(target=run, daemon=True).start()

    # ---------------- music ----------------
    def start_music(self):
        if self._music:
            return True
        try:
            import soundcard as sc  # noqa
        except Exception as e:
            log.warning("soundcard: %s", e)
            return False
        self._stop_dynamic()
        if not self.state["power"]:
            self.state.set(power=True); self.led.send("power", Proto.power(True))
        stop = threading.Event()
        self._music = stop
        threading.Thread(target=self._music_loop, args=(stop,), daemon=True).start()
        self.push()
        return True

    def stop_music(self):
        if self._music:
            self._music.set()
            self._music = None
            self.apply_full()
            self.push()

    def _music_loop(self, stop):
        import numpy as np
        import soundcard as sc
        try:
            import comtypes  # noqa
            import ctypes
            ctypes.windll.ole32.CoInitializeEx(None, 0)
        except Exception:
            pass
        rate, block = 44100, 1024
        try:
            spk = sc.default_speaker()
            mic = sc.get_microphone(spk.name, include_loopback=True)
        except Exception as e:
            log.warning("loopback: %s", e)
            self._music = None; self.push(); return
        hue = 0.0
        avg = 1e-3
        peak_env = 0.0
        last = 0
        win = np.hanning(block)
        freqs = np.fft.rfftfreq(block, 1 / rate)
        bass = (freqs > 30) & (freqs < 180)
        mid = (freqs >= 180) & (freqs < 2000)
        high = freqs >= 2000
        try:
            with mic.recorder(samplerate=rate, channels=2, blocksize=block) as rec:
                while not stop.is_set():
                    data = rec.record(numframes=block)
                    mono = data.mean(axis=1) if data.ndim > 1 else data
                    if len(mono) < block:
                        continue
                    spec = np.abs(np.fft.rfft(mono[-block:] * win))
                    eb, em, eh = spec[bass].mean(), spec[mid].mean(), spec[high].mean()
                    energy = eb * 1.6 + em + eh * 0.6
                    avg = avg * 0.985 + energy * 0.015
                    sens = self.state["music_sensitivity"] / 50.0
                    level = min(1.0, (energy / (avg * 2.2 + 1e-6)) * sens)
                    peak_env = max(level, peak_env * 0.82)
                    tot = eb + em + eh + 1e-9
                    hue = (hue + 0.002 + 0.03 * (eb / tot) * level) % 1.0
                    h = (hue + 0.33 * (eh / tot)) % 1.0
                    r, g, b = colorsys.hsv_to_rgb(h, 1.0, 1.0)
                    now = time.monotonic()
                    if now - last > 0.045:
                        last = now
                        if energy < 1e-4:
                            br = 3
                        else:
                            br = int(6 + 94 * peak_env)
                        self.live = (int(r * 255 * br / 100), int(g * 255 * br / 100), int(b * 255 * br / 100)); self.led.send("color", Proto.color(int(r * 255), int(g * 255), int(b * 255)))
                        self.led.send("brightness", Proto.brightness(br))
        except Exception as e:
            log.exception("music: %s", e)
            self._music = None
            self.push()

    # ---------------- sleep timer / schedules ----------------
    def set_sleep(self, minutes):
        self.sleep_at = time.time() + minutes * 60 if minutes else None
        self.push()

    def _scheduler_loop(self):
        last_min = None
        while True:
            time.sleep(1)
            now = time.time()
            if self.sleep_at and now >= self.sleep_at:
                self.sleep_at = None
                self.set_power(False)
            if self.sleep_at and int(now) % 5 == 0:
                self.push()
            lt = time.localtime()
            key = (lt.tm_yday, lt.tm_hour, lt.tm_min)
            if key == last_min:
                continue
            last_min = key
            hm = f"{lt.tm_hour:02d}:{lt.tm_min:02d}"
            for s in self.state["schedules"]:
                if not s.get("enabled", True) or s.get("time") != hm:
                    continue
                days = s.get("days") or list(range(7))
                if lt.tm_wday not in days:
                    continue
                a = s.get("action")
                log.info("schedule %s %s", hm, a)
                if a == "on":
                    self.set_power(True)
                elif a == "off":
                    self.set_power(False)
                elif a in SCENES:
                    self.apply_scene(a)

    # ---------------- start with Windows ----------------
    def _sync_autostart_flag(self):
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run")
            winreg.QueryValueEx(k, APP_NAME)
            self.state.set(autostart=True)
        except Exception:
            self.state.set(autostart=False)

    def set_autostart(self, on):
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
            if on:
                exe = sys.executable if getattr(sys, "frozen", False) else f'"{sys.executable}" "{os.path.abspath(__file__)}"'
                cmd = f'"{exe}" --tray' if getattr(sys, "frozen", False) else exe + " --tray"
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError:
                    pass
            self.state.set(autostart=bool(on))
        except Exception:
            log.exception("autostart")
        self.push()

    # ---------------- system tray ----------------
    def _tray_icon(self):
        from PIL import Image
        return Image.open(res("assets", "icon.png"))

    def start_tray(self):
        import pystray
        from pystray import MenuItem as Item, Menu

        def scene_item(k):
            return Item(SCENES[k]["label"], lambda: self.apply_scene(k), checked=lambda i: self.state["scene"] == k, radio=True)

        menu = Menu(
            Item(lambda i: self._tray_title(), None, enabled=False),
            Menu.SEPARATOR,
            Item("Open Lumen", lambda: self.show(), default=True),
            Item("On", lambda: self.set_power(not self.state["power"]), checked=lambda i: self.state["power"]),
            Item("Ambilight (screen)", lambda: self.stop_ambilight() if self._runner and self._runner["kind"] == "ambi" else self.start_ambilight(),
                 checked=lambda i: bool(self._runner and self._runner["kind"] == "ambi")),
            Item("Music sync", lambda: self.stop_music() if self._music else self.start_music(), checked=lambda i: self._music is not None),
            Item("Turn off in", Menu(*[Item(f"{m} min", (lambda m=m: lambda: self.set_sleep(m))()) for m in (15, 30, 60, 120)],
                                       Item("Cancel", lambda: self.set_sleep(0)))),
            Menu.SEPARATOR,
            Item("Release the strip (other PC / phone)", lambda: self.set_paused(not self.led.paused), checked=lambda i: self.led.paused),
            Item("Quit", lambda: self.quit()),
        )
        self.tray = pystray.Icon(APP_NAME, self._tray_icon(), APP_NAME, menu)
        self.tray.run_detached()

    def _tray_title(self):
        s = self.status[0]
        return {"connected": f"Connected · {self.status[2] or 'strip'}", "searching": "Searching for the strip…",
                "connecting": "Connecting…", "error": "Bluetooth error", "paused": "Strip released"}.get(s, "Lumen")

    def _update_tray(self):
        if self.tray:
            try:
                self.tray.title = f"{APP_NAME} — {self._tray_title()}"
                self.tray.update_menu()
            except Exception:
                pass

    def show(self):
        if self.window:
            self.window.show(); self.window.restore()

    def quit(self):
        self._quitting = True
        try:
            self.state.save_now()
        except Exception:
            pass
        self.led.shutdown()
        if self.tray:
            self.tray.stop()
        if self.window:
            self.window.destroy()
        os._exit(0)


class Api:
    """Methods called from the UI (JS)."""

    def __init__(self, app):
        self._app = app

    def get_state(self): return self._app.snapshot()
    def live(self):
        a = self._app; r = a._runner
        return {"live": list(getattr(a, "live", a.state["color"])) if (r or a._music) else a.state["color"],
                "power": a.state["power"], "brightness": a.state["brightness"], "effect": a.state["effect"],
                "speed": a.state["speed"], "dynamic": bool(r or a._music)}
    def power(self, on): self._app.set_power(on)
    def color(self, r, g, b): self._app.set_color(r, g, b)
    def brightness(self, v): self._app.set_brightness(v)
    def effect(self, code): self._app.set_effect(code)
    def speed(self, v): self._app.set_speed(v)
    def scene(self, key): self._app.apply_scene(key)
    def music(self, on): return self._app.start_music() if on else self._app.stop_music()
    def music_sensitivity(self, v): self._app.state.set(music_sensitivity=int(v))
    def soft_fx(self, key): self._app.set_soft_fx(key)
    def patterns(self): return fx.pattern_list()
    def builtin_pattern(self, key): return fx.BUILTIN_PATTERN.get(key, "fondu")
    def custom_preview(self, params): self._app.set_soft_fx("preview", params)
    def custom_save(self, item):
        import uuid
        st = self._app.state; lst = [c for c in st["custom_fx"] if c.get("id") != item.get("id")]
        item = dict(item); item.setdefault("id", uuid.uuid4().hex[:8]); item["id"] = item["id"] or uuid.uuid4().hex[:8]
        lst.append(item); st.set(custom_fx=lst); self._app.set_soft_fx("custom:" + item["id"]); return item["id"]
    def custom_delete(self, cid):
        st = self._app.state; st.set(custom_fx=[c for c in st["custom_fx"] if c.get("id") != cid]); self._app.push()
    def fav_anims(self, lst): self._app.state.set(fav_anims=list(lst)[:60]); self._app.push()
    def led_count(self, n):
        n = max(0, min(2000, int(n))); self._app.state.set(led_count=n)
        if n: self._app.led.send("points", Proto.points(n))
    def pin_order(self, order):
        order = order.upper()
        if sorted(order) == ["B", "G", "R"]:
            self._app.state.set(pin_order=order); self._app.led.send("pins", Proto.pins(order))
    def ambilight(self, on): return self._app.start_ambilight() if on else self._app.stop_ambilight()
    def ambi_opt(self, k, v):
        if k in ("ambi_monitor", "ambi_smooth", "ambi_boost", "ambi_dual"):
            self._app.state.set(**{k: v}); self._app.push()
    def monitors(self): return self._app.monitors()
    def effects_catalog(self): return fx.catalog()
    def pixel_catalog(self):
        with open(res("pixel_modes.json"), encoding="utf-8") as f:
            return json.load(f)
    def pause(self, p): self._app.set_paused(p)
    def take_control(self): self._app.take_control()
    def dismiss_taken(self): self._app.taken_by = None; self._app.push()
    def opt(self, k, v):
        if k in ("off_on_shutdown", "off_on_sleep", "off_on_lock", "auto_update"):
            self._app.state.set(**{k: bool(v)}); self._app.push()
    def sleep(self, minutes): self._app.set_sleep(int(minutes))
    def autostart(self, on): self._app.set_autostart(on)
    def close_to_tray(self, on): self._app.state.set(close_to_tray=bool(on)); self._app.push()

    def favorites(self, favs):
        self._app.state.set(favorites=favs[:24]); self._app.push()

    def schedules(self, items):
        self._app.state.set(schedules=items); self._app.push()

    def forget_device(self):
        self._app.state.set(address=None, name=None)
        self._app.led.forget()

    def minimize(self): self._app.window.minimize()
    def close(self):
        if self._app.state["close_to_tray"]:
            self._app.window.hide()
        else:
            self._app.quit()


SINGLE_PORT = 48654


def already_running():
    """Single instance: if Lumen is already running, ask it to show its window."""
    import ctypes, socket
    ctypes.windll.kernel32.CreateMutexW(None, False, r"Local\LumenSingleInstance")
    if ctypes.windll.kernel32.GetLastError() != 183:  # ERROR_ALREADY_EXISTS
        return False
    if "--tray" not in sys.argv:
        try:
            with socket.create_connection(("127.0.0.1", SINGLE_PORT), timeout=2) as c:
                c.sendall(b"show")
        except Exception:
            pass
    return True


def listen_show(app):
    import socket
    def run():
        srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            srv.bind(("127.0.0.1", SINGLE_PORT)); srv.listen(2)
        except Exception:
            return
        while True:
            try:
                c, _ = srv.accept(); c.recv(16); c.close(); app.show()
            except Exception:
                pass
    threading.Thread(target=run, daemon=True).start()


def main():
    if already_running():
        return
    app = App()
    listen_show(app)
    start_hidden = "--tray" in sys.argv
    win = webview.create_window(
        APP_NAME, res("ui", "index.html"), js_api=Api(app), width=1180, height=860, min_size=(980, 720),
        frameless=True, easy_drag=False, background_color="#0b0b0f", hidden=start_hidden)
    app.window = win

    def on_closing():
        if getattr(app, "_quitting", False):
            return True
        if app.state["close_to_tray"]:
            win.hide()
            return False
        app.quit()

    win.events.closing += on_closing

    def started():
        app.start_tray()
        app.push()

    webview.start(started, gui="edgechromium", debug="--debug" in sys.argv,
                  storage_path=os.path.join(DATA_DIR, "webview"), private_mode=False)


if __name__ == "__main__":
    main()
