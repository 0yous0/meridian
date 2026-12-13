"""The living world: wildlife, birds, fish, ships, clouds, weather and water ripples.
Pure logic in art-pixel coordinates; the map view draws it. Everything reacts to the mouse cursor."""
from __future__ import annotations

import math
import random

from game import config as C
from game.ui.sprites import ANIMAL_LABEL

P = C.CELL_PX


class Ambient:
    def __init__(self, md, seed: int):
        self.md = md
        self.rng = random.Random(seed + 77)
        self.W, self.H = md.w * P, md.h * P
        self.t = 0.0
        self.animals, self.fish, self.flocks, self.clouds, self.ships, self.ripples, self.particles = [], [], [], [], [], [], []
        rng = self.rng
        for reg in md.regions:
            fauna = C.BIOMES[reg.biome]["fauna"]
            for _ in range(1 if len(reg.cells) < 40 else 2):
                cx, cy = rng.choice(reg.cells)
                self.animals.append({"kind": rng.choice(fauna), "x": cx * P + P / 2, "y": cy * P + P / 2, "vx": 0.0, "vy": 0.0,
                                     "rid": reg.id, "think": rng.random() * 3, "scare": 0.0, "face": 1})
        sea_cells = [(x, y) for y in range(md.h) for x in range(md.w) if not md.terrain[y][x]]
        for _ in range(110):
            x, y = rng.choice(sea_cells)
            self.fish.append({"x": x * P + P / 2, "y": y * P + P / 2, "vx": rng.uniform(-3, 3), "vy": rng.uniform(-1, 1), "dive": 0.0, "n": rng.randint(2, 4)})
        for _ in range(16):
            self.flocks.append(self._new_flock())
        for i in range(10):
            self.clouds.append({"x": rng.uniform(0, self.W), "y": rng.uniform(0, self.H), "w": rng.randint(20, 44), "h": rng.randint(8, 14),
                                "seed": rng.randint(0, 999), "v": rng.uniform(1.5, 3.5)})
        links = [(a.id, b) for a in md.regions for b in a.sea_links if a.id < b and a.coastal and md.regions[b].coastal]
        rng.shuffle(links)
        def mostly_sea(a, b):
            (ax, ay), (bx, by) = md.regions[a].center, md.regions[b].center
            land = sum(1 for i in range(12) if md.terrain[int(ay + (by - ay) * i / 11)][int(ax + (bx - ax) * i / 11)])
            return land <= 4
        links = [l for l in links if mostly_sea(*l)]
        for a, b in links[:14]:
            self.ships.append({"a": a, "b": b, "t": rng.random(), "dir": 1, "speed": rng.uniform(0.015, 0.03)})

    def _new_flock(self):
        r = self.rng
        a = r.uniform(0, 6.28)
        return {"x": r.uniform(0, self.W), "y": r.uniform(0, self.H), "vx": math.cos(a) * 9, "vy": math.sin(a) * 4, "n": r.randint(3, 6), "scare": 0.0, "ph": r.random() * 6}

    # ------------------------------------------------------------------ logic
    def update(self, dt: float, mouse, view, zoom: float, owners: dict) -> None:
        """mouse = art-pixel position or None; view = (x0, y0, x1, y1) in art pixels."""
        self.t += dt
        md, rng = self.md, self.rng
        mx, my = mouse if mouse else (-9999, -9999)
        x0, y0, x1, y1 = view
        pad = 60
        for a in self.animals:
            if not (x0 - pad < a["x"] < x1 + pad and y0 - pad < a["y"] < y1 + pad):
                continue
            a["think"] -= dt
            d = math.hypot(a["x"] - mx, a["y"] - my)
            if d < 14 and mouse:
                a["scare"] = 1.2
                ang = math.atan2(a["y"] - my, a["x"] - mx)
                a["vx"], a["vy"] = math.cos(ang) * 14, math.sin(ang) * 14
            elif a["think"] <= 0:
                a["think"] = rng.uniform(1.5, 4)
                if rng.random() < 0.55:
                    ang = rng.uniform(0, 6.28)
                    sp = rng.uniform(1.5, 3.5)
                    a["vx"], a["vy"] = math.cos(ang) * sp, math.sin(ang) * sp
                else:
                    a["vx"] = a["vy"] = 0.0
            a["scare"] = max(0.0, a["scare"] - dt)
            nx, ny = a["x"] + a["vx"] * dt, a["y"] + a["vy"] * dt
            cx, cy = int(nx // P), int(ny // P)
            if md.region_at(cx, cy) == a["rid"] and md.terrain[cy][cx] != "mountain":
                a["x"], a["y"] = nx, ny
                if abs(a["vx"]) > 0.2:
                    a["face"] = 1 if a["vx"] > 0 else -1
            else:
                a["vx"], a["vy"] = -a["vx"], -a["vy"]
        for f in self.fish:
            d = math.hypot(f["x"] - mx, f["y"] - my)
            if d < 16 and mouse:
                ang = math.atan2(f["y"] - my, f["x"] - mx)
                f["vx"], f["vy"], f["dive"] = math.cos(ang) * 16, math.sin(ang) * 16, 1.0
            f["dive"] = max(0.0, f["dive"] - dt * 0.8)
            nx, ny = f["x"] + f["vx"] * dt, f["y"] + f["vy"] * dt
            cx, cy = int(nx // P), int(ny // P)
            if 0 <= cx < md.w and 0 <= cy < md.h and not md.terrain[cy][cx]:
                f["x"], f["y"] = nx, ny
            else:
                f["vx"], f["vy"] = -f["vx"] * 0.8, -f["vy"] * 0.8 + rng.uniform(-1, 1)
            if rng.random() < 0.01:
                f["vx"], f["vy"] = rng.uniform(-3, 3), rng.uniform(-1.2, 1.2)
        for fl in self.flocks:
            d = math.hypot(fl["x"] - mx, fl["y"] - my)
            if d < 24 and mouse:
                fl["scare"] = 1.5
                ang = math.atan2(fl["y"] - my, fl["x"] - mx)
                fl["vx"], fl["vy"] = math.cos(ang) * 24, math.sin(ang) * 14
            if fl["scare"] > 0:
                fl["scare"] -= dt
            elif math.hypot(fl["vx"], fl["vy"]) > 12:
                fl["vx"] *= 0.97
                fl["vy"] *= 0.97
            fl["x"] += fl["vx"] * dt
            fl["y"] += fl["vy"] * dt + math.sin(self.t + fl["ph"]) * 2 * dt
            if fl["x"] < -30 or fl["x"] > self.W + 30 or fl["y"] < -20 or fl["y"] > self.H + 20:
                fl.update(self._new_flock())
                side = rng.choice((0, 1))
                fl["x"] = -20 if side else self.W + 20
                fl["vx"] = abs(fl["vx"]) * (1 if side else -1)
                fl["y"] = rng.uniform(0, self.H)
        for c in self.clouds:
            c["x"] += c["v"] * dt
            if c["x"] > self.W + 60:
                c["x"] = -60
                c["y"] = rng.uniform(0, self.H)
        for s in self.ships:
            s["t"] += s["dir"] * s["speed"] * dt
            if s["t"] > 1 or s["t"] < 0:
                s["dir"] *= -1
                s["t"] = max(0.0, min(1.0, s["t"]))
        for rp in self.ripples:
            rp["age"] += dt
        self.ripples = [r for r in self.ripples if r["age"] < 1.0]
        for p in self.particles:
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["age"] += dt
            d = math.hypot(p["x"] - mx, p["y"] - my)
            if d < 18 and mouse:                       # the cursor stirs the air
                p["x"] += (p["x"] - mx) * dt * 2
                p["y"] += (p["y"] - my) * dt * 2
        self.particles = [p for p in self.particles if p["age"] < p["life"]]

    def spawn_weather(self, kind: str, view, count: int = 1) -> None:
        if len(self.particles) > 160:
            return
        x0, y0, x1, y1 = view
        r = self.rng
        for _ in range(count):
            x, y = r.uniform(x0, x1), r.uniform(y0, y1)
            if kind == "snow":
                self.particles.append({"k": kind, "x": x, "y": y0, "vx": r.uniform(-2, 2), "vy": r.uniform(4, 8), "age": 0, "life": 6})
            elif kind == "leaf":
                self.particles.append({"k": kind, "x": x, "y": y0, "vx": r.uniform(2, 6), "vy": r.uniform(3, 6), "age": 0, "life": 6})
            elif kind == "dust":
                self.particles.append({"k": kind, "x": x0, "y": y, "vx": r.uniform(8, 14), "vy": r.uniform(-1, 1), "age": 0, "life": 6})
            else:
                self.particles.append({"k": kind, "x": x, "y": y, "vx": r.uniform(-1, 1), "vy": r.uniform(-2, -0.5), "age": 0, "life": 4})

    def add_ripple(self, x: float, y: float) -> None:
        if len(self.ripples) < 14:
            self.ripples.append({"x": x, "y": y, "age": 0.0})

    # -------------------------------------------------------------- picking
    def pick(self, x: float, y: float):
        """Return (label, kind, obj) for the entity under an art-pixel position, or None."""
        for a in self.animals:
            if abs(a["x"] - x) < 5 and abs(a["y"] - y) < 4:
                return (ANIMAL_LABEL[a["kind"]] + f" ({C.BIOMES[self.md.regions[a['rid']].biome]['label']})", "animal", a)
        for fl in self.flocks:
            if abs(fl["x"] - x) < 10 and abs(fl["y"] - y) < 7:
                return ("Flock of birds", "birds", fl)
        for f in self.fish:
            if abs(f["x"] - x) < 6 and abs(f["y"] - y) < 4:
                return ("School of fish", "fish", f)
        for c in self.clouds:
            if abs(c["x"] - x) < c["w"] / 2 and abs(c["y"] - y) < c["h"] / 2:
                return ("Drifting cloud", "cloud", c)
        return None

    def startle(self, kind: str, obj) -> None:
        if kind == "birds":
            obj["scare"] = 2.0
            obj["vx"], obj["vy"] = self.rng.choice((-1, 1)) * 28, self.rng.uniform(-12, 12)
        elif kind == "animal":
            ang = self.rng.uniform(0, 6.28)
            obj["scare"] = 2.0
            obj["vx"], obj["vy"] = math.cos(ang) * 14, math.sin(ang) * 14
        elif kind == "fish":
            obj["dive"] = 1.0
            obj["vx"], obj["vy"] = self.rng.choice((-1, 1)) * 18, self.rng.uniform(-6, 6)
        elif kind == "cloud":
            obj["v"] *= 3
