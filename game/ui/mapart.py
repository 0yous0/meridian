"""Pixel-art world renderer. One cell = CELL_PX art pixels; every biome gets its own palette, decor and mood.
Water is animated through pre-rendered frames; ownership and borders are composed on top when they change."""
from __future__ import annotations

import math
import random

import pygame

from game import config as C
from game.config import Pal

P = C.CELL_PX
FRAMES = 4
SEA_BASE = (22, 38, 52)
_N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _k(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


class MapArt:
    def __init__(self, md):
        self.md = md
        w, h = md.w, md.h
        self.size = (w * P, h * P)
        W, H = self.size
        rng = random.Random(md.seed + 11)
        terr, bio, elev = md.terrain, md.biome, md.elev
        # ---------------- distance of every sea cell to land (for shallow-water rings)
        dist = [[9] * w for _ in range(h)]
        frontier = []
        for y in range(h):
            for x in range(w):
                if terr[y][x]:
                    dist[y][x] = 0
                    frontier.append((x, y))
        d = 0
        while frontier and d < 3:
            nxt = []
            for x, y in frontier:
                for dx, dy in _N4:
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and dist[ny][nx] > d + 1:
                        dist[ny][nx] = d + 1
                        nxt.append((nx, ny))
            frontier, d = nxt, d + 1
        # ---------------- sea base (shared by all frames)
        sea = pygame.Surface(self.size)
        sea.fill(Pal.SEA)
        rings = {1: (38, 62, 78), 2: (30, 48, 64), 3: (26, 38, 52)}
        for y in range(h):
            for x in range(w):
                dd = dist[y][x]
                if dd in rings:
                    sea.fill(rings[dd], (x * P, y * P, P, P))
        for gx in range(0, W, 120):
            pygame.draw.line(sea, (28, 36, 48), (gx, 0), (gx, H))
        for gy in range(0, H, 120):
            pygame.draw.line(sea, (28, 36, 48), (0, gy), (W, gy))
        self._compass(sea, (W - 60, H - 56), 24)
        # ---------------- land layer
        land = pygame.Surface(self.size, pygame.SRCALPHA)
        decor = []           # (x, y, kind, phase, color)
        for y in range(h):
            for x in range(w):
                t = terr[y][x]
                if not t:
                    continue
                b = C.BIOMES[bio[y][x]]
                ground = b["ground"]
                if t == "mountain":
                    base = _mix((150, 146, 144), ground, 0.15)
                elif t == "hills":
                    base = _mix(ground, (150, 120, 84), 0.3)
                elif t == "forest":
                    base = _mix(ground, b["tree"], 0.28)
                else:
                    base = ground
                a = elev[max(0, y - 1)][max(0, x - 1)]
                c2 = elev[min(h - 1, y + 1)][min(w - 1, x + 1)]
                k = max(0.86, min(1.12, 1 + (a - c2) * 3.2))
                col = _k(base, k)
                land.fill(col, (x * P, y * P, P, P))
                for _ in range(3):
                    px, py = x * P + rng.randrange(P), y * P + rng.randrange(P)
                    land.set_at((px, py), _k(col, rng.choice((0.9, 1.08))))
                # coastline: dark outline + sand on sea-facing edges
                for dx, dy in _N4:
                    nx, ny = x + dx, y + dy
                    if not (0 <= nx < w and 0 <= ny < h) or not terr[ny][nx]:
                        ex = x * P + (P - 1 if dx == 1 else 0)
                        ey = y * P + (P - 1 if dy == 1 else 0)
                        rect = (ex, y * P, 1, P) if dx else (x * P, ey, P, 1)
                        land.fill(_k(base, 0.55), rect)
                # decor
                r = rng.random()
                bn = bio[y][x]
                if t == "mountain" and r < 0.8:
                    decor.append((x * P + 3, y * P + 5, "peak", 0, _k(col, 0.8)))
                elif t == "hills" and r < 0.6:
                    decor.append((x * P + 3, y * P + 4, "hill", 0, _k(col, 0.8)))
                    if r < 0.15:
                        decor.append((x * P + 1, y * P + 5, "rock", 0, col))
                elif t == "forest":
                    n_trees = 2 if r < 0.55 else 1
                    for j in range(n_trees):
                        kind = "conifer" if bn in ("taiga", "tundra", "alpine") else "palm" if (bn == "jungle" and rng.random() < 0.3) else "tree"
                        decor.append((x * P + rng.randrange(0, 3) + j * 2, y * P + rng.randrange(4, 6), kind, rng.random() * 6.28, _k(b["tree"], rng.choice((0.9, 1.0, 1.12)))))
                elif bn == "desert" and r < 0.35:
                    decor.append((x * P + 2, y * P + 5, "cactus" if r < 0.12 else "dune", 0, b["tree"] if r < 0.12 else col))
                elif bn == "tundra" and r < 0.45:
                    decor.append((x * P + rng.randrange(4), y * P + rng.randrange(5), "snow", 0, (246, 250, 255)))
                elif t == "plains":
                    if r < 0.5:
                        decor.append((x * P + rng.randrange(1, P - 1), y * P + rng.randrange(2, P), "grass", rng.random() * 6.28, _k(b["tree"], 1.05)))
                    if 0.5 <= r < 0.58 and bn in ("temperate", "steppe", "savanna"):
                        decor.append((x * P + rng.randrange(P), y * P + rng.randrange(P - 1), "flower", 0, rng.choice(((236, 90, 110), (250, 220, 90), (240, 240, 250), (150, 120, 220)))))
                    elif 0.58 <= r < 0.64:
                        decor.append((x * P + rng.randrange(P - 2), y * P + rng.randrange(1, P - 2), "bush" if bn != "steppe" else "rock", rng.random() * 6.28, _k(b["tree"], 0.95)))
        for path in md.rivers:
            pts = [(x * P + P // 2, y * P + P // 2) for x, y in path]
            if len(pts) > 2:
                pygame.draw.lines(land, (118, 172, 206), False, pts, 2)
                pygame.draw.lines(land, (170, 210, 232), False, pts, 1)
        self.land_base = land
        foam = []
        for y in range(h):
            for x in range(w):
                if terr[y][x]:
                    continue
                for dx, dy in _N4:
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and terr[ny][nx]:
                        for _ in range(3):
                            foam.append((x * P + rng.randrange(P), y * P + rng.randrange(P), rng.randrange(4)))
                        break
        # ---------------- pre-render animated frames: water waves, sparkles, swaying vegetation
        self.frames = []
        sparkle_cells = [(rng.randrange(W), rng.randrange(H)) for _ in range(900)]
        for f in range(FRAMES):
            fs = sea.copy()
            for yy in range(2, H, 6):
                for xx in range(((yy * 7) + f * 3) % 18, W, 18):
                    c = fs.get_at((xx, yy))[:3]
                    if c == Pal.SEA or c == rings[3]:
                        pygame.draw.line(fs, _k(c, 1.35), (xx, yy), (xx + 3, yy))
            for i, (sx, sy) in enumerate(sparkle_cells):
                if (i + f) % FRAMES == 0 and fs.get_at((sx, sy))[:3] in (Pal.SEA, rings[3], rings[2]):
                    fs.set_at((sx, sy), (170, 205, 230))
            for (fx, fy, ph) in foam:
                if (ph + f) % 4 in (0, 1):
                    fs.set_at((fx, fy), (214, 232, 244) if (ph + f) % 4 == 0 else (150, 190, 216))
            fl = land.copy()
            for (x, y, kind, phase, col) in decor:
                self._draw_decor(fl, x, y, kind, phase, col, f)
            fs.blit(fl, (0, 0))
            self.frames.append(fs)
        # ---------------- geometry caches
        self.anchor = {r.id: (r.center[0] * P + P / 2, r.center[1] * P + P / 2) for r in md.regions}
        self.border_edges = []        # (x, y, w, h, rid, other_rid)
        for y in range(h):
            for x in range(w):
                rid = md.region_of[y * w + x]
                if rid < 0:
                    continue
                for dx, dy in _N4:
                    nx, ny = x + dx, y + dy
                    o = md.region_at(nx, ny)
                    if o != rid:
                        ex = x * P + (P - 1 if dx == 1 else 0)
                        ey = y * P + (P - 1 if dy == 1 else 0)
                        self.border_edges.append((ex, y * P, 1, P, rid, o) if dx else (x * P, ey, P, 1, rid, o))
        self._region_surfs: dict = {}
        self.composed = None
        self.composed_ver = -1

    # --------------------------------------------------------------- helpers
    @staticmethod
    def _draw_decor(s, x, y, kind, phase, col, f):
        sway = round(math.sin(phase + f * 1.57) * 1.2)
        dark, lite = _k(col, 0.62), _k(col, 1.3)
        if kind == "tree":                                   # round broadleaf with trunk, shade and highlight
            s.fill((78, 54, 36), (x + 1, y - 1, 1, 3))
            s.fill(dark, (x - 1 + sway, y - 5, 5, 4))
            s.fill(col, (x - 1 + sway, y - 6, 5, 3))
            s.fill(lite, (x + sway, y - 6, 2, 1))
            s.fill(dark, (x + 1 + sway, y - 3, 3, 1))
            s.fill(_k(col, 0.85), (x + sway, y - 7, 3, 1))
        elif kind == "conifer":                              # layered pine
            s.fill((78, 54, 36), (x + 1, y - 1, 1, 2))
            for i, wdt in enumerate((5, 3, 1)):
                oy = y - 2 - i * 2
                s.fill(dark if i % 2 else col, (x + 2 - wdt // 2 + (sway if i == 2 else sway // 2), oy, wdt, 2))
            s.set_at((x + 2 + sway, y - 8), lite)
        elif kind == "palm":
            s.fill((140, 106, 66), (x + 1, y - 5, 1, 6))
            for dx, dy in ((-3, -1), (-2, -2), (3, -1), (2, -2), (0, -3)):
                s.fill(col, (x + 1 + dx + sway, y - 6 + dy + 1, 2, 1))
            s.set_at((x + 1, y - 5), (160, 110, 50))
        elif kind == "peak":
            s.fill(col, (x - 4, y, 9, 1))
            s.fill(col, (x - 3, y - 1, 7, 1))
            s.fill(col, (x - 2, y - 3, 5, 2))
            s.fill(_k(col, 0.72), (x + 1, y - 3, 3, 4))          # shaded east face
            s.fill((240, 242, 248), (x - 1, y - 5, 3, 2))
            s.set_at((x, y - 6), (250, 252, 255))
            s.set_at((x - 2, y - 3), (240, 242, 248))
        elif kind == "hill":
            s.fill(col, (x - 3, y, 7, 1))
            s.fill(col, (x - 2, y - 1, 5, 1))
            s.fill(lite, (x - 1, y - 2, 3, 1))
            s.fill(dark, (x + 1, y, 3, 1))
        elif kind == "cactus":
            s.fill(col, (x, y - 4, 2, 5))
            s.fill(col, (x - 2, y - 3, 2, 1))
            s.fill(col, (x - 2, y - 4, 1, 2))
            s.fill(col, (x + 2, y - 2, 2, 1))
            s.fill(col, (x + 3, y - 3, 1, 2))
            s.set_at((x, y - 4), lite)
        elif kind == "snow":
            s.fill((246, 250, 255), (x, y, 2, 1))
            s.set_at((x + 1, y + 1), (200, 214, 232))
        elif kind == "grass":
            sx = x + (sway if f % 2 else 0)
            s.set_at((sx, y - 2), col)
            s.set_at((x, y - 1), dark)
            s.set_at((x + 1, y - 1), col)
            s.set_at((x - 1, y - 1), lite)
        elif kind == "flower":
            s.set_at((x, y), col)
            s.set_at((x, y + 1), (70, 120, 60))
        elif kind == "rock":
            s.fill((150, 148, 144), (x, y, 3, 2))
            s.fill((190, 188, 184), (x, y, 2, 1))
            s.fill((100, 98, 96), (x + 1, y + 1, 2, 1))
        elif kind == "bush":
            s.fill(dark, (x, y - 1, 3, 2))
            s.fill(col, (x, y - 2, 3, 1))
            s.set_at((x + 1 + sway // 2, y - 2), lite)
        elif kind == "dune":
            s.fill(lite, (x - 2, y, 5, 1))
            s.fill(dark, (x - 1, y + 1, 4, 1))

    @staticmethod
    def _compass(surf, c, r):
        col = (70, 66, 56)
        pygame.draw.circle(surf, col, c, r, 1)
        for i in range(4):
            a = i * math.pi / 2
            pygame.draw.line(surf, col, c, (c[0] + math.sin(a) * r * 1.4, c[1] - math.cos(a) * r * 1.4), 1)
        pygame.draw.polygon(surf, (150, 126, 80), [(c[0], c[1] - r * 1.5), (c[0] - 3, c[1] - r * 0.4), (c[0] + 3, c[1] - r * 0.4)])

    def frame(self, f: int) -> pygame.Surface:
        return self.composed[f % FRAMES]

    def compose(self, state) -> None:
        """Ownership tint + borders on top of the animated terrain frames."""
        W, H = self.size
        ov = pygame.Surface(self.size, pygame.SRCALPHA)
        md = self.md
        for rid, reg in enumerate(md.regions):
            if reg.owner is None:
                mood = C.BIOMES[reg.biome]["mood"]
                for x, y in reg.cells:
                    ov.fill((*mood, 34), (x * P, y * P, P, P))
                continue
            col = _mix(state.nations[reg.owner].color, C.BIOMES[reg.biome]["mood"], 0.22)
            for x, y in reg.cells:
                ov.fill((*col, 92), (x * P, y * P, P, P))
        for (x, y, w, h, rid, other) in self.border_edges:
            reg = md.regions[rid]
            if reg.owner is not None:
                col = state.nations[reg.owner].color
                bright = tuple(min(255, int(c * 1.3 + 40)) for c in col)
                if other < 0 or md.regions[other].owner != reg.owner:
                    ov.fill((*bright, 255), (x, y, w, h))
                    continue
            ov.fill((30, 26, 22, 70), (x, y, w, h))
        ov.blit(self._land_mask(), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        self.composed = []
        for fr in self.frames:
            c = fr.copy()
            c.blit(ov, (0, 0))
            self.composed.append(c)
        self.composed_ver = state.map_version

    def _land_mask(self) -> pygame.Surface:
        if not hasattr(self, "_mask"):
            m = pygame.Surface(self.size, pygame.SRCALPHA)
            m.fill((255, 255, 255, 255))
            m.blit(self.land_base, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            self._mask = m
            self._mask.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MULT) if False else None
            # keep only alpha: colour channels become white
            arr = pygame.mask.from_surface(self.land_base, 10).to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
            self._mask = arr
        return self._mask

    def region_surface(self, rid: int) -> tuple:
        """Cached white mask of a region (for hover/selection glow) with its top-left art position."""
        s = self._region_surfs.get(rid)
        if s is None:
            reg = self.md.regions[rid]
            xs = [c[0] for c in reg.cells]
            ys = [c[1] for c in reg.cells]
            x0, y0 = min(xs), min(ys)
            surf = pygame.Surface(((max(xs) - x0 + 1) * P, (max(ys) - y0 + 1) * P), pygame.SRCALPHA)
            for x, y in reg.cells:
                surf.fill((255, 255, 255, 255), ((x - x0) * P, (y - y0) * P, P, P))
            s = (surf, (x0 * P, y0 * P))
            self._region_surfs[rid] = s
        return s
