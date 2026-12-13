"""Small shared helpers: paths, math, formatting, name generation, noise."""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path


def root_dir() -> Path:
    """Folder containing data/ and assets/ (works when frozen by PyInstaller)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[2]


def asset_path(*parts: str) -> str:
    return str(root_dir().joinpath(*parts))


def user_dir(name: str) -> Path:
    """Writable folder next to the game (saves, settings)."""
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else root_dir()
    path = base / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def ease_out(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return 1 - (1 - t) ** 3


def fmt(n: float) -> str:
    return f"{int(round(n)):,}"


def compact(n: float) -> str:
    n = float(n)
    if abs(n) >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if abs(n) >= 10_000:
        return f"{n / 1000:.0f}k"
    if abs(n) >= 1000:
        return f"{n / 1000:.1f}k"
    return f"{n:.0f}"


def signed(n: float, digits: int = 1) -> str:
    return f"{n:+.{digits}f}"


_ONSET = ["Al", "Ber", "Cal", "Dor", "El", "Fen", "Gar", "Hal", "Is", "Jor", "Kar", "Lor", "Mar", "Nor", "Ost",
          "Pel", "Quen", "Ran", "Sel", "Tor", "Ur", "Val", "Wen", "Yar", "Zan", "Bra", "Cor", "Dra", "Fal", "Gra"]
_MID = ["a", "e", "i", "o", "an", "en", "in", "or", "ar", "el", "om", "ur", ""]
_END = ["ia", "burg", "mere", "dale", "hold", "wick", "ton", "gard", "stad", "mont", "vale", "ford", "ora", "ium", "land"]


def place_name(rng: random.Random) -> str:
    return rng.choice(_ONSET) + rng.choice(_MID) + rng.choice(_END)


def person_name(rng: random.Random) -> str:
    first = rng.choice(_ONSET) + rng.choice(["a", "o", "us", "an", "ric", "wen", "ia", "mund"])
    return f"{first} {rng.choice(_ONSET)}{rng.choice(['son', 'ar', 'en', 'ius', 'wick', 'ford'])}"


def fbm_grid(rng: random.Random, w: int, h: int, scale: float, octaves: int = 4, gain: float = 0.5):
    """Fractal value noise returned as a list of rows with values in [0, 1]."""
    out = [[0.0] * w for _ in range(h)]
    amp, total = 1.0, 0.0
    for o in range(octaves):
        s = max(1.0, scale / (2 ** o))
        lw, lh = int(w / s) + 3, int(h / s) + 3
        lat = [[rng.random() for _ in range(lw)] for _ in range(lh)]
        xs = []
        for x in range(w):
            fx = x / s
            ix = int(fx)
            t = fx - ix
            xs.append((ix, t * t * (3 - 2 * t)))
        for y in range(h):
            fy = y / s
            iy = int(fy)
            u = fy - iy
            u = u * u * (3 - 2 * u)
            r0, r1, row = lat[iy], lat[iy + 1], out[y]
            for x in range(w):
                ix, t = xs[x]
                a = r0[ix] + (r0[ix + 1] - r0[ix]) * t
                b = r1[ix] + (r1[ix + 1] - r1[ix]) * t
                row[x] += (a + (b - a) * u) * amp
        total += amp
        amp *= gain
    return [[v / total for v in row] for row in out]


def dist(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])
