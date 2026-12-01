"""Animated effects computed on the PC and streamed to the strip (~20 frames/s).

Each effect: f(t, base) -> (r, g, b) in 0..255, t in seconds already scaled by speed.
"""
import math, random, colorsys

TAU = math.tau


def hsv(h, s=1.0, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0, min(1, s)), max(0, min(1, v)))
    return r * 255, g * 255, b * 255


def mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))


def scale(c, k):
    return tuple(x * max(0.0, min(1.0, k)) for x in c)


def palette(cols, t):
    """Looping fade through a list of colours (t in "number of colours")."""
    n = len(cols)
    i = int(math.floor(t)) % n
    k = t - math.floor(t)
    k = k * k * (3 - 2 * k)
    return mix(cols[i], cols[(i + 1) % n], k)


def noise(t, seed=0.0):
    """Smooth 1D noise (sum of incommensurate sines)."""
    return (math.sin(t * 1.0 + seed) * 0.5 + math.sin(t * 2.31 + seed * 1.7) * 0.3 + math.sin(t * 5.17 + seed * 2.3) * 0.2) * 0.5 + 0.5


class _State:
    def __init__(self):
        self.v = {}


_s = _State()


def rainbow(t, base): return hsv(t * 0.08)
def rainbow_pastel(t, base): return hsv(t * 0.06, 0.45)
def rainbow_pulse(t, base): return scale(hsv(t * 0.05), 0.35 + 0.65 * (math.sin(t * 2.2) * 0.5 + 0.5))


def breathe(t, base):
    k = (math.exp(math.sin(t * 1.4)) - 0.3679) / 2.3504
    return scale(base, 0.04 + 0.96 * k)


def heartbeat(t, base):
    p = (t * 0.9) % 1.0
    k = math.exp(-((p - 0.1) / 0.04) ** 2) + 0.7 * math.exp(-((p - 0.28) / 0.05) ** 2)
    return scale(base if sum(base) > 60 else (255, 0, 30), 0.08 + 0.92 * min(1, k))


def fire(t, base):
    n = noise(t * 3.1) * 0.6 + random.random() * 0.4
    return mix((140, 12, 0), (255, 150, 20), n)


def candle(t, base):
    n = noise(t * 2.0, 3) * 0.75 + random.random() * 0.25
    return scale((255, 120, 25), 0.45 + 0.55 * n)


def lava(t, base):
    return mix((120, 0, 0), (255, 70, 0), noise(t * 0.6, 7))


def aurora(t, base):
    return palette([(0, 255, 120), (0, 180, 255), (120, 40, 255), (0, 255, 200), (40, 90, 255)], t * 0.35)


def ocean(t, base):
    return scale(palette([(0, 60, 255), (0, 170, 255), (0, 230, 200), (0, 90, 200)], t * 0.3), 0.6 + 0.4 * noise(t, 2))


def forest(t, base):
    return scale(palette([(20, 160, 30), (90, 200, 20), (10, 120, 60), (160, 200, 40)], t * 0.25), 0.55 + 0.45 * noise(t * 0.8, 5))


def sunset(t, base):
    return palette([(255, 80, 0), (255, 30, 60), (180, 0, 120), (90, 0, 160), (255, 120, 20)], t * 0.15)


def tropical(t, base):
    return palette([(0, 230, 220), (120, 255, 0), (255, 150, 0), (255, 40, 120)], t * 0.4)


def pastel(t, base):
    return palette([(255, 170, 200), (200, 170, 255), (160, 220, 255), (170, 255, 210), (255, 230, 170)], t * 0.3)


def cyberpunk(t, base):
    k = (math.sin(t * 1.6) * 0.5 + 0.5)
    c = mix((255, 0, 200), (0, 230, 255), k)
    if random.random() < 0.015:
        c = (255, 255, 255)
    return c


def police(t, base):
    p = (t * 2.0) % 1.0
    on = int(p * 8) % 2 == 0
    if not on:
        return (0, 0, 0)
    return (255, 0, 0) if p < 0.5 else (0, 40, 255)


def strobe(t, base):
    return (base if sum(base) > 60 else (255, 255, 255)) if (t * 6) % 1.0 < 0.18 else (0, 0, 0)


def disco(t, base):
    i = int(t * 3)
    rnd = random.Random(i)
    return hsv(rnd.random())


def storm(t, base):
    st = _s.v.setdefault("storm", {"until": 0, "next": 0, "lvl": 0})
    if t > st["next"]:
        st["until"] = t + random.uniform(0.05, 0.25)
        st["next"] = t + random.uniform(0.8, 6)
        st["lvl"] = random.uniform(0.6, 1)
    if t < st["until"] and random.random() > 0.3:
        return scale((200, 210, 255), st["lvl"])
    return scale((10, 20, 80), 0.4 + 0.3 * noise(t * 0.5))


def starry(t, base):
    tw = noise(t * 4, 11)
    c = (8, 14, 60)
    if tw > 0.82:
        c = mix(c, (200, 210, 255), (tw - 0.82) * 5)
    return c


def christmas(t, base):
    return palette([(255, 0, 0), (0, 200, 30), (255, 170, 30)], t * 0.7)


def halloween(t, base):
    c = palette([(255, 80, 0), (120, 0, 200)], t * 0.4)
    return scale(c, 0.3 + 0.7 * (random.random() if random.random() < 0.08 else 1))


def matrix(t, base):
    return scale((0, 255, 60), 0.15 + 0.85 * noise(t * 4, 13) ** 2)


def glitch(t, base):
    i = int(t * 8)
    rnd = random.Random(i)
    return hsv(rnd.random(), 1, 1) if rnd.random() < 0.3 else scale(base if sum(base) > 60 else (0, 200, 255), 0.5)


def fireworks(t, base):
    st = _s.v.setdefault("fw", {"t0": -9, "c": (255, 255, 255), "next": 0})
    if t > st["next"]:
        st["t0"], st["c"], st["next"] = t, hsv(random.random(), 0.9), t + random.uniform(0.7, 2.2)
    age = t - st["t0"]
    flash = mix((255, 255, 255), st["c"], min(1, age * 6))
    return scale(flash, math.exp(-age * 2.2))


def shimmer(t, base):
    b = base if sum(base) > 60 else (255, 160, 80)
    return scale(b, 0.55 + 0.45 * noise(t * 2.5, 17))


def chase(t, base):
    """Alternates the chosen colour and its complement."""
    b = base if sum(base) > 60 else (255, 0, 120)
    h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in b))
    return mix(b, hsv(h + 0.5, s, 1), (math.sin(t * 2) * 0.5 + 0.5))


def ice(t, base):
    return palette([(180, 240, 255), (60, 160, 255), (230, 250, 255), (0, 120, 255)], t * 0.3)


def love(t, base):
    return palette([(255, 0, 60), (255, 60, 160), (200, 0, 255), (255, 20, 90)], t * 0.4)


def lighthouse(t, base):
    p = (t * 0.5) % 1.0
    return scale((255, 230, 170), 0.05 + 0.95 * math.exp(-((p - 0.5) / 0.08) ** 2))


# (key, display name, category, function, preview colours)
EFFECTS = [
    ("rainbow", "Rainbow", "Colors", rainbow, ["#ff3b3b", "#ffd23b", "#2ee66b", "#3be6ff", "#3b6bff", "#ff3bd8"]),
    ("rainbow_pastel", "Pastel rainbow", "Colors", rainbow_pastel, ["#ffb3b3", "#fff0b3", "#b3ffcf", "#b3d4ff", "#e6b3ff"]),
    ("rainbow_pulse", "Pulsing rainbow", "Colors", rainbow_pulse, ["#ff3b3b", "#000", "#3b6bff", "#000", "#2ee66b"]),
    ("disco", "Disco", "Colors", disco, ["#ff00aa", "#00ffcc", "#ffee00", "#5500ff"]),
    ("pastel", "Pastel dream", "Colors", pastel, ["#ffaac8", "#c8aaff", "#a0dcff", "#aaffd2"]),
    ("tropical", "Tropical", "Colors", tropical, ["#00e6dc", "#78ff00", "#ff9600", "#ff2878"]),
    ("cyberpunk", "Cyberpunk neon", "Colors", cyberpunk, ["#ff00c8", "#00e6ff"]),
    ("love", "Love", "Colors", love, ["#ff003c", "#ff3ca0", "#c800ff"]),
    ("fire", "Fireplace", "Nature", fire, ["#8c0c00", "#ff9614", "#ff5000"]),
    ("candle", "Candle", "Nature", candle, ["#ff7819", "#7a3a0c"]),
    ("lava", "Lava", "Nature", lava, ["#780000", "#ff4600"]),
    ("aurora", "Northern lights", "Nature", aurora, ["#00ff78", "#00b4ff", "#7828ff"]),
    ("ocean", "Ocean", "Nature", ocean, ["#003cff", "#00aaff", "#00e6c8"]),
    ("forest", "Forest", "Nature", forest, ["#14a01e", "#5ac814", "#0a783c"]),
    ("sunset", "Sunset", "Nature", sunset, ["#ff5000", "#ff1e3c", "#b40078", "#5a00a0"]),
    ("ice", "Glacier", "Nature", ice, ["#b4f0ff", "#3ca0ff", "#0078ff"]),
    ("storm", "Storm", "Nature", storm, ["#0a1450", "#c8d2ff", "#0a1450"]),
    ("starry", "Starry night", "Nature", starry, ["#080e3c", "#c8d2ff", "#080e3c"]),
    ("breathe", "Breathe", "My color", breathe, None),
    ("shimmer", "Sparkle", "My color", shimmer, None),
    ("chase", "Complementary", "My color", chase, None),
    ("heartbeat", "Heartbeat", "My color", heartbeat, None),
    ("strobe", "Strobe", "My color", strobe, None),
    ("lighthouse", "Lighthouse", "Mood", lighthouse, ["#000", "#ffe6aa", "#000"]),
    ("fireworks", "Fireworks", "Party", fireworks, ["#000", "#ff3b3b", "#000", "#3be6ff"]),
    ("police", "Police", "Party", police, ["#ff0000", "#000", "#0028ff"]),
    ("christmas", "Christmas", "Party", christmas, ["#ff0000", "#00c81e", "#ffaa1e"]),
    ("halloween", "Halloween", "Party", halloween, ["#ff5000", "#7800c8"]),
    ("matrix", "Matrix", "Party", matrix, ["#00ff3c", "#002a0a"]),
    ("glitch", "Glitch", "Party", glitch, ["#00c8ff", "#ff00aa", "#ffffff"]),
]
BY_KEY = {e[0]: e for e in EFFECTS}


def catalog():
    return [{"key": k, "name": n, "cat": c, "cols": cols} for k, n, c, f, cols in EFFECTS]


# ---------------------------------------------------------------------------
# Custom animation engine: pattern + palette (1 to 6 colours) + intensity
# ---------------------------------------------------------------------------
def _hex(c):
    if isinstance(c, (list, tuple)):
        return tuple(c)
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _pal_at(cols, x):
    return palette(cols, x) if len(cols) > 1 else cols[0]


def p_fondu(t, cols, k):      return _pal_at(cols, t * 0.35)
def p_respiration(t, cols, k):
    c = cols[int(t * 0.22) % len(cols)]
    b = (math.exp(math.sin(t * 1.4)) - 0.3679) / 2.3504
    return scale(c, 1 - k + k * b)
def p_saut(t, cols, k):       return cols[int(t * 1.2) % len(cols)]
def p_flash(t, cols, k):
    on = (t * 2.5) % 1.0 < 0.5
    return cols[int(t * 2.5) % len(cols)] if on else scale(cols[0], 1 - k)
def p_strobe(t, cols, k):     return cols[int(t * 8) % len(cols)] if (t * 8) % 1.0 < 0.25 else (0, 0, 0)
def p_scintille(t, cols, k):
    base = _pal_at(cols, t * 0.15)
    return scale(base, 1 - k * 0.6 + k * 0.6 * noise(t * 3, 9) + (k * 0.3 if random.random() < 0.04 else 0))
def p_feu(t, cols, k):
    n = noise(t * 3.1) * (1 - k * 0.4) + random.random() * k * 0.4
    return _pal_at(cols, n * (len(cols) - 1)) if len(cols) > 1 else scale(cols[0], 0.4 + 0.6 * n)
def p_vague(t, cols, k):
    return scale(_pal_at(cols, t * 0.25), 1 - k + k * (math.sin(t * 2.0) * 0.5 + 0.5))
def p_alterne(t, cols, k):
    a, b = cols[0], cols[1] if len(cols) > 1 else (0, 0, 0)
    return mix(a, b, (math.sin(t * 1.8) * 0.5 + 0.5) ** (1 + k * 3))
def p_coeur(t, cols, k):
    p = (t * 0.9) % 1.0
    kk = math.exp(-((p - 0.1) / 0.04) ** 2) + 0.7 * math.exp(-((p - 0.28) / 0.05) ** 2)
    return scale(cols[int(t * 0.9) % len(cols)], 1 - k + k * min(1, kk))
def p_eclair(t, cols, k):
    st = _s.v.setdefault("ecl", {"until": 0, "next": 0})
    if t > st["next"]:
        st["until"] = t + random.uniform(0.05, 0.2); st["next"] = t + random.uniform(0.6, 4)
    flash = cols[1] if len(cols) > 1 else (255, 255, 255)
    return flash if t < st["until"] and random.random() > 0.3 else scale(cols[0], 1 - k * 0.6)


PATTERNS = {
    "fondu": ("Fade", p_fondu), "respiration": ("Breathe", p_respiration), "vague": ("Wave", p_vague),
    "scintille": ("Sparkle", p_scintille), "feu": ("Flame", p_feu), "alterne": ("Ping-pong", p_alterne),
    "saut": ("Jump", p_saut), "flash": ("Flash", p_flash), "strobe": ("Strobe", p_strobe),
    "coeur": ("Heartbeat", p_coeur), "eclair": ("Storm", p_eclair),
}

# closest pattern used to "customise" an existing Lumen animation
BUILTIN_PATTERN = {
    "rainbow": "fondu", "rainbow_pastel": "fondu", "rainbow_pulse": "vague", "disco": "saut", "pastel": "fondu",
    "tropical": "fondu", "cyberpunk": "alterne", "love": "fondu", "fire": "feu", "candle": "feu", "lava": "feu",
    "aurora": "fondu", "ocean": "vague", "forest": "vague", "sunset": "fondu", "ice": "fondu", "storm": "eclair",
    "starry": "scintille", "breathe": "respiration", "shimmer": "scintille", "chase": "alterne", "heartbeat": "coeur",
    "strobe": "strobe", "lighthouse": "respiration", "fireworks": "flash", "police": "flash", "christmas": "fondu",
    "halloween": "feu", "matrix": "scintille", "glitch": "saut",
}


def custom_step(params):
    cols = [_hex(c) for c in (params.get("colors") or ["#ff0000"])][:6] or [(255, 0, 0)]
    f = PATTERNS.get(params.get("pattern"), PATTERNS["fondu"])[1]
    k = max(0, min(100, int(params.get("intensity", 70)))) / 100
    return lambda t: f(t, cols, k)


def pattern_list():
    return [{"key": k, "name": v[0]} for k, v in PATTERNS.items()]
