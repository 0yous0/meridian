"""Dynamic map layers: roads, farms, settlements that grow with level and era, defensive lines, war aftermath
(blood, corpses, graves, bodies drifting out to sea), fleets, explosions, and the sky (seasons, day/night, rain, storms)."""
from __future__ import annotations

import math
import random

import pygame

from game import config as C
from game.config import Pal
from game.core.util import clamp, lerp
from game.ui import sprites as S
from game.ui import theme
from game.world import roads as roadmod

P = C.CELL_PX
BUILD_NAMES = {"barracks": "Castle", "walls": "Defensive Line", "market": "Market", "workshop": "Workshop", "port": "Port",
               "university": "University", "admin_center": "Administrative Center", "farm": "Farm"}


# ================================================================ plot geometry
def plots(art, region) -> dict:
    """Stable, spaced building positions inside a region (art pixels)."""
    cache = art.__dict__.setdefault("_plots", {})
    if region.id in cache:
        return cache[region.id]
    md = art.md
    rng = random.Random(region.id * 977 + 13)
    cells = [c for c in region.cells if md.terrain[c[1]][c[0]] != "mountain"] or list(region.cells)
    cx, cy = art.anchor[region.id]
    cells.sort(key=lambda c: (c[0] * P + P / 2 - cx) ** 2 + (c[1] * P + P / 2 - cy) ** 2)
    pts = [(cx, cy)]
    for gap in (11, 8, 6, 4):
        for c in cells:
            x, y = c[0] * P + rng.randrange(1, P - 1), c[1] * P + rng.randrange(2, P)
            if all((x - px) ** 2 + (y - py) ** 2 >= gap * gap for px, py in pts):
                pts.append((x, y))
            if len(pts) >= 26:
                break
        if len(pts) >= 26:
            break
    port = None
    best = 1e9
    for x, y in region.cells:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < md.w and 0 <= ny < md.h) or not md.terrain[ny][nx]:
                d = (x * P - cx) ** 2 + (y * P - cy) ** 2
                if d < best:
                    best, port = d, (x * P + P / 2 + dx * 3, y * P + P / 2 + dy * 3)
    sea = []
    for x, y in region.cells:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < md.w and 0 <= ny < md.h and not md.terrain[ny][nx]:
                sea.append(((nx + 0.5) * P + dx * P, (ny + 0.5) * P + dy * P))
    rng.shuffle(sea)
    out = {"pts": pts, "port": port or pts[0], "sea": sea[:8]}
    cache[region.id] = out
    return out


def edges_by_region(art) -> dict:
    d = art.__dict__.get("_edges")
    if d is None:
        d = {}
        for (x, y, w, h, rid, other) in art.border_edges:
            d.setdefault(rid, []).append((x, y, other))
        art._edges = d
    return d


# ===================================================================== drawing
def _blit_bottom(mv, surf, img, ax, ay, k, items, tip=None):
    sx, sy = mv.to_screen(ax, ay)
    im = S.scaled(img, k)
    r = im.get_rect(midbottom=(sx, sy))
    surf.blit(im, r)
    if tip:
        items.append((r, tip))
    return r


def draw_roads(mv, surf, state, k, time) -> None:
    art = mv.art
    z = mv.zoom
    for (a, b), lv in state.roads.items():
        if roadmod.level(state, a, b) <= 0:
            continue
        p1, p2 = mv.to_screen(*art.anchor[a]), mv.to_screen(*art.anchor[b])
        mid = ((p1[0] + p2[0]) / 2 + math.sin(a + b) * 6 * z * 0.5, (p1[1] + p2[1]) / 2 + math.cos(a * b) * 5 * z * 0.5)
        col = [(176, 140, 96), (150, 146, 140), (92, 94, 102), (60, 62, 70)][lv - 1]
        edge = [(120, 92, 62), (104, 100, 96), (40, 42, 48), (30, 30, 36)][lv - 1]
        w = max(2, int(z * (1.5 + lv * 0.5)))
        pts = [p1, mid, p2]
        pygame.draw.lines(surf, edge, False, pts, w + 2)
        pygame.draw.lines(surf, col, False, pts, w)
        if lv >= 3:
            pygame.draw.lines(surf, (230, 210, 120), False, pts, 1)
    # footpaths from the centre to every building in a settlement
    for r in state.regions:
        if r.owner is None or (not r.houses and not r.buildings):
            continue
        pl = plots(art, r)
        n = min(len(pl["pts"]), len(r.houses) + len(r.buildings) + 1)
        c = mv.to_screen(*pl["pts"][0])
        for pt in pl["pts"][1:n]:
            pygame.draw.line(surf, (170, 140, 98), c, mv.to_screen(*pt), max(1, int(z * 0.8)))


def draw_farms(mv, surf, state, k) -> None:
    art = mv.art
    for r in state.regions:
        lv = r.level("farm")
        if r.owner is None or lv <= 0:
            continue
        era = state.nations[r.owner].era
        pl = plots(art, r)
        for i in range(min(lv + 1, 5)):
            pt = pl["pts"][min(len(pl["pts"]) - 1, 3 + i * 2)]
            sx, sy = mv.to_screen(pt[0] + 5, pt[1] + 5)
            w, h = int(14 * mv.zoom), int(8 * mv.zoom)
            rect = pygame.Rect(sx - w // 2, sy - h // 2, w, h)
            base = [(150, 120, 60), (170, 140, 70), (160, 150, 70), (130, 160, 70), (120, 170, 80), (110, 180, 90)][era]
            pygame.draw.rect(surf, base, rect)
            for yy in range(rect.y + 1, rect.bottom - 1, max(2, int(2 * mv.zoom))):
                pygame.draw.line(surf, _tint(base, 0.78), (rect.x + 1, yy), (rect.right - 2, yy))
                for xx in range(rect.x + 2, rect.right - 2, max(3, int(3 * mv.zoom))):
                    surf.set_at((xx, yy - 1), (190, 220, 90) if era < 3 else (240, 220, 100))
            pygame.draw.rect(surf, _tint(base, 0.55), rect, 1)


def _tint(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def draw_defenses(mv, surf, state, k, time) -> None:
    art = mv.art
    eb = edges_by_region(art)
    W, H = mv.size
    for r in state.regions:
        lv = r.level("walls")
        if r.owner is None or lv <= 0:
            continue
        era = state.nations[r.owner].era
        tile = S.scaled(S.defense_tile(era, lv, int(time * 2)), k)
        step = max(1, 5 - lv)
        for i, (x, y, other) in enumerate(eb.get(r.id, [])):
            if i % step:
                continue
            if other >= 0 and state.regions[other].owner == r.owner:
                continue
            sx, sy = mv.to_screen(x, y)
            if -20 < sx < W + 20 and -20 < sy < H + 20:
                surf.blit(tile, (sx - tile.get_width() // 2, sy - tile.get_height() + 3 * k))


def draw_aftermath(mv, surf, state, k, time) -> None:
    art = mv.art
    md = art.md
    W, H = mv.size
    for r in state.regions:
        if r.corpses <= 1 and r.blood <= 1 and r.graves <= 1 and r.sea_dead <= 1:
            continue
        sx0, sy0 = mv.to_screen(*art.anchor[r.id])
        if not (-200 < sx0 < W + 200 and -200 < sy0 < H + 200):
            continue
        rng = random.Random(r.id * 131)
        cells = r.cells
        tint = state.nations[r.owner].color if r.owner is not None else (150, 150, 150)

        def spot(i):
            c = cells[(i * 7919 + r.id * 31) % len(cells)]
            return c[0] * P + (i * 37) % P, c[1] * P + (i * 53) % P

        for i in range(min(40, int(r.blood / 2.5))):
            bx, by = spot(i + 100)
            sx, sy = mv.to_screen(bx, by)
            img = S.scaled(S.blood(i, 1 + (i % 3)), k)
            surf.blit(img, (sx - img.get_width() // 2, sy - img.get_height() // 2))
        for i in range(min(36, int(r.graves / 18))):
            gx, gy = spot(i + 300)
            sx, sy = mv.to_screen(gx, gy)
            img = S.scaled(S.grave(i), k)
            surf.blit(img, (sx - img.get_width() // 2, sy - img.get_height()))
        for i in range(min(70, int(r.corpses / 28))):
            cx, cy = spot(i)
            sx, sy = mv.to_screen(cx, cy)
            img = S.scaled(S.corpse(i, tint if i % 2 else (170, 150, 120)), k)
            if i % 3 == 0:
                img = pygame.transform.flip(img, True, False)
            surf.blit(img, (sx - img.get_width() // 2, sy - img.get_height() // 2))
        if r.corpses > 250 and mv.zoom >= 2:                           # carrion birds circle the dead
            for j in range(3):
                a = time * 0.8 + j * 2.1
                bx = sx0 + math.cos(a) * 18 * mv.zoom * 0.6
                by = sy0 + math.sin(a) * 9 * mv.zoom * 0.6 - 10 * mv.zoom * 0.5
                surf.blit(S.scaled(S.bird(int(time * 5 + j), (30, 28, 32)), k), (bx, by))
        for i, (px, py) in enumerate(plots(art, r)["sea"][:min(8, int(r.sea_dead / 8))]):
            sx, sy = mv.to_screen(px + math.sin(time * 0.6 + i) * 3, py + math.cos(time * 0.5 + i) * 2)
            pygame.draw.circle(surf, (130, 40, 44), (int(sx), int(sy)), max(3, int(3 * mv.zoom)), 1)
            surf.blit(S.scaled(S.corpse(i + 2, (170, 150, 120)), max(1, k - 1)), (sx - 6, sy - 3))


def draw_settlements(mv, surf, state, k, time, hover, labels) -> None:
    """Houses (multiple, each with its own level), castles, markets, ports... sorted by depth."""
    art = mv.art
    W, H = mv.size
    z = mv.zoom
    items = []                                        # (sort_y, callable)
    mv.city_rects = []
    mv.hit_items = []
    for r in state.regions:
        sx0, sy0 = mv.to_screen(*art.anchor[r.id])
        if not (-80 < sx0 < W + 80 and -80 < sy0 < H + 80):
            continue
        if r.owner is None:
            pygame.draw.rect(surf, Pal.DIM, (sx0 - k, sy0 - k, 2 * k, 2 * k), 1)
            if z >= 4 and labels:
                theme.text(surf, r.name, (sx0, sy0 + 4 * k), 12, Pal.DIM, anchor="midtop", shadow=True)
            continue
        n = state.nations[r.owner]
        era = n.era
        pl = plots(art, r)
        pts = pl["pts"]
        slot = 1
        # castle in the centre
        cl = r.level("barracks")
        if cl:
            items.append((pts[0][1], ("castle", r, pts[0], S.castle(era, cl, n.color), f"Castle level {cl}: trains soldiers faster")))
        elif not r.houses and r.tier == 0:
            items.append((pts[0][1], ("hut", r, pts[0], S.house(era, 1, n.color), "Settlement")))
        for bid, kind in (("admin_center", "admin"), ("university", "university"), ("market", "market"), ("workshop", "workshop")):
            lv = r.level(bid)
            if lv:
                pt = pts[min(slot, len(pts) - 1)]
                slot += 1
                items.append((pt[1], (bid, r, pt, S.structure(kind, era, lv, n.color), f"{BUILD_NAMES[bid]} level {lv}")))
        if r.level("port"):
            items.append((pl["port"][1], ("port", r, pl["port"], S.structure("port", era, r.level("port"), n.color), f"Port level {r.level('port')}")))
        for i, hl in enumerate(r.houses):
            pt = pts[min(slot + i, len(pts) - 1)]
            items.append((pt[1] + 0.01 * i, ("house", r, pt, S.house(era, hl, n.color), f"House level {hl}")))
    items.sort(key=lambda it: it[0])
    fr = int(time * 2.5) % 3
    for _, (kind, r, pt, img, tip) in items:
        n = state.nations[r.owner]
        big = r.id == hover
        rect = _blit_bottom(mv, surf, img, pt[0], pt[1], k, mv.hit_items, tip + f" - {r.name}")
        if kind in ("castle", "admin") or (kind == "house" and False):
            surf.blit(S.scaled(S.flag(n.id, n.color, fr), k), (rect.right - 3 * k, rect.y - 5 * k))
        if kind in ("house", "workshop", "castle") and n.era >= 3 and z >= 2:                  # chimney smoke drifting with the wind
            wind = mv.sky.wind[0]
            for i in range(3):
                ph = (time * 0.4 + i / 3 + r.id * 0.17) % 1
                cx = rect.x + rect.w * 0.72 + wind * ph * 10 * k
                cy = rect.y - ph * 10 * k
                surf.fill(theme.lerp_color((200, 200, 206), (70, 72, 82), ph), (cx, cy, max(1, k + int(ph * 2)), max(1, k)))
        if n.era <= 1 and kind == "hut" and z >= 2:
            pygame.draw.rect(surf, (255, 150 + int(math.sin(time * 9) * 40), 50), (rect.centerx, rect.bottom - 3 * k, k, 2 * k))
        if n.era >= 4 and z >= 3 and (kind in ("house", "castle")) and mv.sky.night > 0.25:
            for i in range(2):
                surf.fill((250, 226, 130), (rect.x + 3 * k + i * 4 * k, rect.y + rect.h // 2, k, k))
    for r in state.regions:
        if r.owner is None:
            continue
        x, y = mv.to_screen(*art.anchor[r.id])
        if not (-60 < x < W + 60 and -60 < y < H + 60):
            continue
        n = state.nations[r.owner]
        mv.city_rects.append((pygame.Rect(x - 12 * k, y - 14 * k, 24 * k, 20 * k), r.id))
        if r.id == n.capital:
            theme.icon(surf, "star", (x, y - 20 * k), 9 + 2 * k, Pal.GOLD)
        if r.siege_by >= 0:
            for i in range(5):
                fx = x + (i - 2) * 4 * k
                fh = (2 + (int(time * 9 + i) % 3)) * k
                pygame.draw.rect(surf, (240, 120, 40), (fx, y - fh, k + 1, fh))
                pygame.draw.rect(surf, (250, 210, 90), (fx, y - fh // 2, k, fh // 2))
            theme.text(surf, f"SIEGE {r.siege_progress:.0f}%", (x, y - 22 * k), 12, Pal.BAD, anchor="midbottom", shadow=True)
        if r.revolt_timer > 0 or r.stability < 20:
            theme.text(surf, "!", (x - 14 * k, y - 8 * k), 18, Pal.WARN, anchor="center", shadow=True)
        if r.fought > 0:                                                      # battle clash: sparks and dust
            rng = random.Random(int(time * 12) + r.id)
            for _ in range(10):
                px, py = x + rng.randint(-10, 10) * k * 0.6, y + rng.randint(-6, 8) * k * 0.6
                surf.fill(rng.choice(((255, 240, 150), (255, 255, 255), (230, 90, 70))), (px, py, k, k))
        if labels and z >= 3:
            theme.text(surf, r.name, (x, y + 4 * k), 13 if z < 5 else 15, Pal.OFFWHITE, anchor="midtop", shadow=True)
        if r.fleet > 0:
            sea = plots(art, r)["sea"]
            for i in range(min(r.fleet, len(sea), 4)):
                sx, sy = mv.to_screen(sea[i][0] + math.sin(time * 0.5 + i) * 4, sea[i][1] + math.cos(time * 0.4 + i) * 3)
                img = S.scaled(S.ship(n.era, n.color, int(time * 2 + i)), max(1, k - 1) if z < 3 else k)
                surf.blit(img, (sx - img.get_width() / 2, sy - img.get_height() / 2 + math.sin(time * 2 + i)))
                mv.hit_items.append((pygame.Rect(sx - 12, sy - 8, 24, 16), f"Guard fleet of {r.name}: {r.fleet} ships"))
    if z < 3 and labels:
        for n in state.alive_nations():
            cap = state.capital_of(n.id)
            if cap:
                x, y = mv.to_screen(*art.anchor[cap.id])
                theme.text(surf, n.adjective.upper(), (x, y - 24 * k), 12, Pal.OFFWHITE, anchor="midbottom", shadow=True)


def draw_fx(mv, surf, state, dt) -> None:
    for fx in list(state.fx):
        fx["age"] += dt
        if fx["age"] > 1.6:
            state.fx.remove(fx)
            continue
        x, y = mv.to_screen(*mv.art.anchor[fx["region"]])
        t = fx["age"] / 1.6
        rng = random.Random(int(fx["age"] * 30))
        for i in range(28):
            a = rng.random() * 6.28
            d = (0.15 + t * rng.random()) * 60 * mv.zoom * 0.5
            col = theme.lerp_color((255, 230, 120), (90, 80, 80), t) if i % 3 else (255, 255, 255)
            surf.fill(col, (x + math.cos(a) * d, y + math.sin(a) * d - t * 14, max(2, int(mv.zoom)), max(2, int(mv.zoom))))
        if fx["kind"] == "rocket":
            pygame.draw.line(surf, (255, 220, 140), (x, y - 200 * (1 - min(1, t * 3))), (x, y), 2)


# ======================================================================= sky
class Sky:
    """Seasons, wind, day/night and weather in periods: clear -> cloudy -> rain -> thunderstorm (snow when cold)."""

    def __init__(self, seed: int):
        self.rng = random.Random(seed + 5)
        self.state, self.target = "clear", "clear"
        self.inten = 0.0
        self.timer = self.rng.uniform(25, 50)
        self.wind = [4.0, 0.5]
        self.gust = 0.0
        self.t = 0.0
        self.flash = 0.0
        self.bolt = None
        self.next_bolt = 4.0
        self.night = 0.0
        self.drops: list = []
        self.thunder_pending = 0.0
        self.season = "Spring"

    @staticmethod
    def season_of(turn: int) -> str:
        m = ((turn - 1) % 12)
        return "Winter" if m in (11, 0, 1) else "Spring" if m in (2, 3, 4) else "Summer" if m in (5, 6, 7) else "Autumn"

    def update(self, dt, turn, biome, audio=None) -> None:
        self.t += dt
        self.season = self.season_of(turn)
        self.timer -= dt
        if self.timer <= 0:
            cold = self.season == "Winter" or biome in ("tundra", "taiga")
            choices = ["clear", "cloudy", "rain", "storm"] if not cold else ["clear", "cloudy", "snow", "snow"]
            if self.season == "Summer":
                choices += ["storm"]
            self.target = self.rng.choice(choices)
            self.timer = self.rng.uniform(30, 70)
        goal = {"clear": 0.0, "cloudy": 0.35, "rain": 0.7, "storm": 1.0, "snow": 0.7}[self.target]
        if self.target != self.state and self.inten < 0.05:
            self.state = self.target
        self.inten += (goal - self.inten) * min(1, dt * 0.25) if self.target == self.state else (0 - self.inten) * min(1, dt * 0.5)
        ang = math.sin(self.t * 0.05) * 0.8
        self.gust = max(0.0, self.gust * 0.98 + (self.rng.random() < dt * 0.1) * 6)
        sp = 4 + 4 * self.inten + self.gust + math.sin(self.t * 0.3) * 1.5
        self.wind = [math.cos(ang) * sp, math.sin(ang) * sp * 0.4]
        self.night = clamp(0.5 - 0.5 * math.cos(2 * math.pi * ((self.t / 240.0) % 1.0)), 0.0, 1.0) ** 1.3
        self.flash = max(0.0, self.flash - dt * 4)
        if self.state == "storm" and self.inten > 0.6:
            self.next_bolt -= dt
            if self.next_bolt <= 0:
                self.next_bolt = self.rng.uniform(3, 9)
                self.flash = 1.0
                self.bolt = (self.rng.random(), self.rng.random() * 0.4 + 0.3, 0.45)
                self.thunder_pending = self.rng.uniform(0.4, 1.2)
        if self.thunder_pending > 0:
            self.thunder_pending -= dt
            if self.thunder_pending <= 0 and audio:
                audio.play("thunder")
        if self.bolt:
            self.bolt = (self.bolt[0], self.bolt[1], self.bolt[2] - dt)
            if self.bolt[2] <= 0:
                self.bolt = None

    def draw(self, surf, zoom, biome_center) -> None:
        W, H = surf.get_size()
        tints = {"Winter": (200, 218, 245, 24), "Autumn": (232, 150, 70, 18), "Spring": (150, 220, 150, 10), "Summer": (255, 236, 150, 8)}
        tr_, tg_, tb_, ta_ = tints[self.season]
        dark = min(190, int(150 * self.night + 80 * self.inten * (1 if self.state in ("rain", "storm") else 0.4)))
        key = (self.season, dark // 4, W, H)
        if getattr(self, "_ov_key", None) != key:             # one cached full-screen light layer: season tint + night + storm gloom
            a_total = min(210, ta_ + dark)
            wd = dark / max(1, ta_ + dark)
            col = (int(tr_ * (1 - wd) + 14 * wd), int(tg_ * (1 - wd) + 24 * wd), int(tb_ * (1 - wd) + 44 * wd), a_total)
            self._ov = pygame.Surface((W, H), pygame.SRCALPHA)
            self._ov.fill(col)
            self._ov_key = key
        surf.blit(self._ov, (0, 0))
        desert = biome_center in ("desert",)
        if self.state in ("rain", "storm", "snow") and self.inten > 0.05 and not desert:
            want = int(self.inten * (220 if self.state != "snow" else 140))
            while len(self.drops) < want:
                self.drops.append([self.rng.uniform(0, W), self.rng.uniform(-H, 0), self.rng.uniform(0.7, 1.3)])
            wx = self.wind[0] * 5
            for d in self.drops:
                if self.state == "snow":
                    d[0] += (wx * 0.4 + math.sin(self.t + d[1] * 0.02) * 20) * 0.016
                    d[1] += 60 * d[2] * 0.016
                    surf.fill((246, 250, 255), (d[0], d[1], 2, 2))
                else:
                    d[0] += wx * 0.016 * 4
                    d[1] += 520 * d[2] * 0.016
                    pygame.draw.line(surf, (170, 196, 230), (d[0], d[1]), (d[0] + wx * 0.05, d[1] + 8))
                if d[1] > H or d[0] > W + 20:
                    d[0], d[1] = self.rng.uniform(-20, W), self.rng.uniform(-60, 0)
            del self.drops[want:]
        else:
            self.drops = self.drops[:int(len(self.drops) * 0.9)]
        if self.bolt:
            bx, by, left = self.bolt
            x = bx * W
            pts = [(x, 0)]
            r2 = random.Random(int(left * 40))
            y = 0
            while y < H * by * 2:
                y += r2.randint(18, 40)
                x += r2.randint(-18, 18)
                pts.append((x, y))
            pygame.draw.lines(surf, (250, 250, 255), False, pts, 3)
            pygame.draw.lines(surf, (170, 190, 255), False, pts, 1)
        if self.flash > 0:
            fl = pygame.Surface((W // 4, H // 4), pygame.SRCALPHA)
            fl.fill((240, 244, 255, int(150 * self.flash)))
            surf.blit(pygame.transform.scale(fl, (W, H)), (0, 0))
