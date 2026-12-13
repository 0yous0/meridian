"""Pixel-art camera, picking and dynamic layers: cities, soldiers, ships, wildlife, weather, glow and labels."""
from __future__ import annotations

import math

import pygame

from game import config as C
from game.config import Pal
from game.core.util import clamp, compact, ease_out, lerp
from game.military import eras
from game.ui import sprites, theme
from game.ui.ambient import Ambient
from game.ui import layers
from game.ui.mapart import FRAMES

P = C.CELL_PX
LEVELS = (2, 3, 4, 6, 8)


def dotted(surf, color, p1, p2, dash=6, gap=5, width=2):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    d = math.hypot(dx, dy)
    if d < 1:
        return
    ux, uy = dx / d, dy / d
    t = 0.0
    while t < d:
        e = min(d, t + dash)
        pygame.draw.line(surf, color, (p1[0] + ux * t, p1[1] + uy * t), (p1[0] + ux * e, p1[1] + uy * e), width)
        t += dash + gap


def sprite_scale(z: float) -> int:
    return max(1, int(z / 2 + 0.6))


class MapView:
    def __init__(self, art, size):
        self.art = art
        self.size = size
        self.x = self.y = 0.0
        self.zoom = self.target_zoom = 2.0
        self.t = 0.0
        self.frame_key = None
        self.frame = None
        self.army_rects: list = []
        self.city_rects: list = []
        self.tween: dict = {}
        self.flash: dict = {}
        self.ambient = Ambient(art.md, art.md.seed)
        self.sky = layers.Sky(art.md.seed)
        self.hit_items: list = []
        self._outlines: dict = {}
        self._anchor = None
        self.mouse_art = None
        self._last_mouse = None
        self.composed_ver = -1
        self.fit()

    # ------------------------------------------------------------- camera
    def set_art(self, art) -> None:
        self.art = art
        self.ambient = Ambient(art.md, art.md.seed)
        self.sky = layers.Sky(art.md.seed)
        self._outlines.clear()
        self.flash.clear()
        self.tween.clear()
        self.composed_ver = -1
        self.frame_key = None
        self.fit()

    def resize(self, size) -> None:
        self.size = size
        self.frame_key = None

    def fit_zoom(self) -> float:
        W, H = self.art.size
        return min(self.size[0] / W, self.size[1] / H)

    def fit(self) -> None:
        W, H = self.art.size
        self.zoom = self.target_zoom = self.fit_zoom()
        self.x = -(self.size[0] / self.zoom - W) / 2
        self.y = -(self.size[1] / self.zoom - H) / 2
        self.frame_key = None

    def levels(self) -> list:
        f = self.fit_zoom()
        return sorted({round(f, 3)} | {float(l) for l in LEVELS if l > f * 1.15})

    def zoom_at(self, sx, sy, factor) -> None:
        lv = self.levels()
        cur = min(range(len(lv)), key=lambda i: abs(lv[i] - self.target_zoom))
        nxt = clamp(cur + (1 if factor > 1 else -1), 0, len(lv) - 1)
        self.target_zoom = lv[int(nxt)]
        self._anchor = (sx, sy, self.to_world(sx, sy))

    def to_screen(self, wx, wy):
        return ((wx - self.x) * self.zoom, (wy - self.y) * self.zoom)

    def to_world(self, sx, sy):
        return (sx / self.zoom + self.x, sy / self.zoom + self.y)

    def pan(self, dx, dy) -> None:
        self.x -= dx / self.zoom
        self.y -= dy / self.zoom
        self._clamp()

    def center_on(self, wx, wy) -> None:
        self.x = wx - self.size[0] / self.zoom / 2
        self.y = wy - self.size[1] / self.zoom / 2
        self._clamp()

    def _clamp(self) -> None:
        W, H = self.art.size
        vw, vh = self.size[0] / self.zoom, self.size[1] / self.zoom
        self.x = clamp(self.x, -vw * 0.25, W - vw * 0.75)
        self.y = clamp(self.y, -vh * 0.25, H - vh * 0.75)

    def view_rect(self):
        return (self.x, self.y, self.x + self.size[0] / self.zoom, self.y + self.size[1] / self.zoom)

    # -------------------------------------------------------------- update
    def update(self, dt: float, state, mouse_screen=None, mouse_over_ui=False) -> None:
        self.t += dt
        if abs(self.zoom - self.target_zoom) > 0.002 and self._anchor:
            sx, sy, (wx, wy) = self._anchor
            self.zoom = lerp(self.zoom, self.target_zoom, min(1.0, dt * 14))
            if abs(self.zoom - self.target_zoom) < 0.01:
                self.zoom = self.target_zoom
            self.x, self.y = wx - sx / self.zoom, wy - sy / self.zoom
            self._clamp()
        if self.art.composed_ver != state.map_version or self.art.composed is None:
            self.art.compose(state)
            self.frame_key = None
            for rid in state.changed_regions:
                self.flash[rid] = 1.4
        for k in list(self.flash):
            self.flash[k] -= dt
            if self.flash[k] <= 0:
                del self.flash[k]
        for aid in list(self.tween):
            a, b, t = self.tween[aid]
            t += dt / 0.6
            if t >= 1:
                del self.tween[aid]
            else:
                self.tween[aid] = (a, b, t)
        mouse = None
        if mouse_screen and not mouse_over_ui:
            mouse = self.to_world(*mouse_screen)
            if self._last_mouse and math.hypot(mouse_screen[0] - self._last_mouse[0], mouse_screen[1] - self._last_mouse[1]) > 3:
                cx, cy = int(mouse[0] // P), int(mouse[1] // P)
                md = self.art.md
                if 0 <= cx < md.w and 0 <= cy < md.h and not md.terrain[cy][cx] and self.zoom >= 2:
                    self.ambient.add_ripple(*mouse)
            self._last_mouse = mouse_screen
        self.mouse_art = mouse
        cxw, cyw = self.to_world(self.size[0] / 2, self.size[1] / 2)
        rid0 = self.art.md.region_at(int(cxw // P), int(cyw // P))
        biome = self.art.md.regions[rid0].biome if rid0 >= 0 else "temperate"
        self.sky.update(dt, state.turn, biome, getattr(self, "audio", None))
        self.biome_center = biome
        self.ambient.update(dt, mouse, self.view_rect(), self.zoom, {})
        if self.zoom >= 2:
            cx, cy = self.to_world(self.size[0] / 2, self.size[1] / 2)
            rid = self.art.md.region_at(int(cx // P), int(cy // P))
            if rid >= 0 and self.ambient.rng.random() < dt * 14:
                kind = C.BIOMES[self.art.md.regions[rid].biome]["particle"]
                self.ambient.spawn_weather(kind, self.view_rect(), 1)

    def start_tweens(self, state) -> None:
        self.tween = {}
        for a in state.armies.values():
            if a.prev_region >= 0 and a.prev_region != a.region:
                self.tween[a.id] = (self.art.anchor[a.prev_region], self.art.anchor[a.region], 0.0)

    # ------------------------------------------------------------- picking
    def pick_region(self, sx, sy) -> int:
        wx, wy = self.to_world(sx, sy)
        return self.art.md.region_at(int(wx // P), int(wy // P))

    def pick_army(self, sx, sy) -> int:
        for rect, aid in reversed(self.army_rects):
            if rect.collidepoint(sx, sy):
                return aid
        return -1

    def pick_entity(self, sx, sy):
        wx, wy = self.to_world(sx, sy)
        return self.ambient.pick(wx, wy)

    # ------------------------------------------------------------- drawing
    def _background(self, surf, state) -> None:
        fi = int(self.t / 0.45) % FRAMES
        key = (round(self.x, 2), round(self.y, 2), round(self.zoom, 3), self.size, self.art.composed_ver, fi)
        if key != self.frame_key:
            self.frame_key = key
            frame = pygame.Surface(self.size)
            frame.fill(Pal.SEA)
            W, H = self.art.size
            src = pygame.Rect(int(self.x) - 1, int(self.y) - 1, math.ceil(self.size[0] / self.zoom) + 3, math.ceil(self.size[1] / self.zoom) + 3).clip(pygame.Rect(0, 0, W, H))
            if src.w > 0 and src.h > 0:
                sub = self.art.frame(fi).subsurface(src)
                dw, dh = max(1, round(src.w * self.zoom)), max(1, round(src.h * self.zoom))
                frame.blit(pygame.transform.scale(sub, (dw, dh)), (round((src.x - self.x) * self.zoom), round((src.y - self.y) * self.zoom)))
            self.frame = frame
        surf.blit(self.frame, (0, 0))

    def _glow(self, surf, rid, rgba) -> None:
        mask, (ox, oy) = self.art.region_surface(rid)
        z = self.zoom
        key = (rid, round(z, 2), rgba)
        cache = self.__dict__.setdefault("_glow_cache", {})
        s = cache.get(key)
        if s is None:
            if len(cache) > 60:
                cache.clear()
            size = (max(1, round(mask.get_width() * z)), max(1, round(mask.get_height() * z)))
            s = pygame.transform.scale(mask, size)
            s.fill(rgba, special_flags=pygame.BLEND_RGBA_MULT)
            cache[key] = s
        surf.blit(s, self.to_screen(ox, oy))

    def _outline(self, surf, rid, color, width) -> None:
        pts = self._outlines.get(rid)
        if pts is None:
            mask, (ox, oy) = self.art.region_surface(rid)
            pts = [(x + ox, y + oy) for x, y in pygame.mask.from_surface(mask).outline(3)]
            self._outlines[rid] = pts
        if len(pts) > 2:
            pygame.draw.lines(surf, color, True, [self.to_screen(*p) for p in pts], width)

    def draw(self, surf, state, sel_region, hover_region, sel_army, preview_path, time, show_labels=True) -> None:
        self._background(surf, state)
        z = self.zoom
        k = sprite_scale(z)
        art = self.art
        # glow: hover, selection, fresh conquests
        if hover_region is not None and hover_region >= 0:
            self._glow(surf, hover_region, (255, 255, 255, 38))
            self._outline(surf, hover_region, (255, 255, 255), 1)
        if sel_region is not None and sel_region >= 0:
            self._glow(surf, sel_region, (Pal.GOLD[0], Pal.GOLD[1], Pal.GOLD[2], 56))
            pulse = int((math.sin(time * 4) + 1) * 0.5)
            self._outline(surf, sel_region, Pal.GOLD if pulse else Pal.OFFWHITE, 2)
        for rid, t in self.flash.items():
            self._glow(surf, rid, (255, 244, 210, int(150 * clamp(t, 0, 1))))
        scr = lambda rid: self.to_screen(*art.anchor[rid])
        layers.draw_roads(self, surf, state, k, time)
        layers.draw_farms(self, surf, state, k)
        layers.draw_aftermath(self, surf, state, k, time)
        layers.draw_defenses(self, surf, state, k, time)
        self._ambient_layer(surf, state, k, time)
        for r in state.regions:
            for n in r.sea_links:
                if r.id < n and (r.id == sel_region or n == sel_region or (r.owner == state.player_id and r.level("port")) or (state.regions[n].owner == state.player_id and state.regions[n].level("port"))):
                    dotted(surf, Pal.GOLD_DIM, scr(r.id), scr(n), 4, 6, 1)
        if preview_path:
            pts = [scr(p) for p in preview_path]
            for a, b in zip(pts, pts[1:]):
                dotted(surf, Pal.OFFWHITE, a, b, 5, 4, 2)
            pygame.draw.circle(surf, Pal.OFFWHITE, pts[-1], 5, 2)
        layers.draw_settlements(self, surf, state, k, time, hover_region, show_labels)
        self._armies(surf, state, sel_army, k, time)
        layers.draw_fx(self, surf, state, 0.016)
        self._weather(surf, k)
        self.sky.draw(surf, self.zoom, getattr(self, "biome_center", "temperate"))

    # ------------------------------------------------------------ ambient
    def _ambient_layer(self, surf, state, k, time) -> None:
        amb, z = self.ambient, self.zoom
        W, H = self.size
        # cloud shadows and clouds (the weather you can poke)
        for c in amb.clouds:
            cs, sh = sprites.cloud(c["seed"], c["w"], c["h"])
            sx, sy = self.to_screen(c["x"] + 5, c["y"] + 8)
            ss = self._cloud_scaled(c, 1, sh)
            surf.blit(ss, (sx - ss.get_width() / 2, sy - ss.get_height() / 2))
        # fish
        for f in amb.fish:
            sx, sy = self.to_screen(f["x"], f["y"])
            if -20 < sx < W + 20 and -20 < sy < H + 20 and z >= 2:
                col = (96, 150, 176) if f["dive"] < 0.5 else (60, 90, 110)
                for i in range(f["n"]):
                    px, py = sx + (i * 4 - 4) * k * 0.5, sy + math.sin(time * 3 + i) * k
                    pygame.draw.rect(surf, col, (px, py, 2 * k, k))
                    surf.set_at((int(px + 2 * k), int(py)), col)
        # ripples from the cursor
        for rp in amb.ripples:
            sx, sy = self.to_screen(rp["x"], rp["y"])
            age = rp["age"]
            col = theme.lerp_color((150, 200, 230), Pal.SEA, age)
            pygame.draw.circle(surf, col, (int(sx), int(sy)), int(3 + age * 14 * k * 0.6), 1)
        # ships sail between ports (bobbing, with a wake)
        for s in amb.ships:
            a, b = self.art.anchor[s["a"]], self.art.anchor[s["b"]]
            wx, wy = lerp(a[0], b[0], s["t"]), lerp(a[1], b[1], s["t"])
            sx, sy = self.to_screen(wx, wy)
            if -30 < sx < W + 30 and -30 < sy < H + 30:
                owner = state.regions[s["a"]].owner
                col = state.nations[owner].color if owner is not None else (200, 200, 200)
                img = sprites.scaled(sprites.ship(state.nations[owner].era if owner is not None else 1, col, int(time * 2)), max(1, k - 1))
                bob = round(math.sin(time * 2 + s["t"] * 9))
                if s["dir"] < 0:
                    img = pygame.transform.flip(img, True, False)
                surf.blit(img, (sx - img.get_width() / 2, sy - img.get_height() / 2 + bob))
                pygame.draw.line(surf, (180, 210, 230), (sx - 5 * k, sy + 4 * k + bob), (sx + 5 * k, sy + 4 * k + bob), 1)
        # land animals
        x0, y0, x1, y1 = self.view_rect()
        if z >= 2:
            for a in amb.animals:
                if x0 - 10 < a["x"] < x1 + 10 and y0 - 10 < a["y"] < y1 + 10:
                    img = sprites.scaled(sprites.animal(a["kind"], int(time * (8 if a["scare"] > 0 else 3))), max(1, k // 2) if z < 5 else max(1, k - 1))
                    if a["face"] < 0:
                        img = pygame.transform.flip(img, True, False)
                    moving = abs(a["vx"]) + abs(a["vy"]) > 0.3
                    hop = -round(abs(math.sin(time * (14 if a["scare"] > 0 else 6))) * k) if moving else 0
                    sx, sy = self.to_screen(a["x"], a["y"])
                    surf.blit(img, (sx - img.get_width() / 2, sy - img.get_height() + hop))
        # birds
        for fl in amb.flocks:
            sx, sy = self.to_screen(fl["x"], fl["y"])
            if -30 < sx < W + 30 and -30 < sy < H + 30:
                fr = int(time * (10 if fl["scare"] > 0 else 4) + fl["ph"]) % 2
                for i in range(fl["n"]):
                    off = ((i % 3) - 1) * 5 * k * 0.8 - (i // 3) * 4 * k
                    img = sprites.scaled(sprites.bird(int(time * 7 + fl["ph"]) if fl["scare"] > 0 else int(time * 3 + fl["ph"])), max(1, k - 1) if z < 4 else k)
                    surf.blit(img, (sx + off, sy + (i // 3) * 4 * k + math.sin(time * 2 + i) * k))
        for c in amb.clouds:
            cs, _ = sprites.cloud(c["seed"], c["w"], c["h"])
            sx, sy = self.to_screen(c["x"], c["y"])
            cc = self._cloud_scaled(c, 0, cs)
            surf.blit(cc, (sx - cc.get_width() / 2, sy - cc.get_height() / 2))

    def _cloud_scaled(self, c, which, src):
        cache = self.__dict__.setdefault("_cloud_cache", {})
        key = (c["seed"], which, round(self.zoom, 2))
        img = cache.get(key)
        if img is None:
            if len(cache) > 80:
                cache.clear()
            img = pygame.transform.scale(src, (round(c["w"] * self.zoom), round(c["h"] * self.zoom)))
            cache[key] = img
        return img

    def _weather(self, surf, k) -> None:
        for p in self.ambient.particles:
            sx, sy = self.to_screen(p["x"], p["y"])
            fade = 1 - p["age"] / p["life"]
            if p["k"] == "snow":
                pygame.draw.rect(surf, (240, 246, 255), (sx, sy, k, k))
            elif p["k"] == "leaf":
                pygame.draw.rect(surf, (214, 140, 60) if int(p["x"]) % 2 else (150, 170, 70), (sx, sy, k, k))
            elif p["k"] == "dust":
                pygame.draw.line(surf, (236, 206, 150), (sx, sy), (sx + 3 * k, sy), 1)
            else:
                pygame.draw.circle(surf, theme.lerp_color((70, 110, 90), (170, 220, 190), fade), (int(sx), int(sy)), k + 1, 1)

    def _mood(self, surf, state) -> None:
        """Soft biome-coloured light at the screen centre: every region has its own atmosphere."""
        if self.zoom < 3:
            return
        cx, cy = self.to_world(self.size[0] / 2, self.size[1] / 2)
        rid = self.art.md.region_at(int(cx // P), int(cy // P))
        if rid < 0:
            return
        mood = C.BIOMES[self.art.md.regions[rid].biome]["mood"]
        tint = pygame.Surface((self.size[0] // 4, self.size[1] // 4), pygame.SRCALPHA)
        tint.fill((*mood, 22))
        surf.blit(pygame.transform.scale(tint, self.size), (0, 0))

    # ----------------------------------------------------------- armies
    def _armies(self, surf, state, sel_army, k, time) -> None:
        self.army_rects = []
        slots = {}
        z = self.zoom
        for a in sorted(state.armies.values(), key=lambda a: a.id):
            if a.id in self.tween:
                p0, p1, t = self.tween[a.id]
                e = ease_out(t)
                wx, wy = lerp(p0[0], p1[0], e), lerp(p0[1], p1[1], e)
                moving = True
            else:
                wx, wy = self.art.anchor[a.region]
                moving = bool(a.path)
            x, y = self.to_screen(wx, wy)
            i = slots.get(a.region, 0)
            slots[a.region] = i + 1
            n = state.nations[a.owner]
            tier = n.era
            dom = max(a.units, key=lambda u: a.units[u])
            count = 1 + min(4 if z >= 2 else 2, a.manpower // 700)
            frame = int(time * 5) % 2 if moving else 0
            img = sprites.scaled(sprites.soldier(dom, tier, n.color, int(time * 6) if moving else int(time * 1.5) % 2), k)
            face = -1 if (a.path and self.art.anchor[a.path[0]][0] < wx) else 1
            if face < 0:
                img = pygame.transform.flip(img, True, False)
            base_x = x + (i % 3) * 10 * k - 6 * k
            base_y = y + 9 * k + (i // 3) * 9 * k
            total_w = img.get_width() * 0.6 * (count - 1) + img.get_width()
            left = base_x - total_w / 2
            sel = a.id == sel_army
            rect = pygame.Rect(left, base_y - img.get_height() - 4 * k, total_w, img.get_height() + 6 * k)
            if sel:
                pygame.draw.rect(surf, Pal.GOLD, rect.inflate(6, 6), 2 if int(time * 4) % 2 else 1)
            for j in range(count):
                bob = -round(abs(math.sin(time * 9 + j)) * k) if moving else (round(math.sin(time * 2 + j * 1.7)) if j % 2 == 0 else 0)
                px = left + j * img.get_width() * 0.6
                pygame.draw.ellipse(surf, (0, 0, 0), (px + k, base_y - k, img.get_width() - 2 * k, k + 1))
                surf.blit(img, (px, base_y - img.get_height() + bob))
            pole_x = left - k
            pygame.draw.line(surf, sprites.PAL["o"], (pole_x, base_y), (pole_x, base_y - img.get_height() - 5 * k), 1)
            surf.blit(sprites.scaled(sprites.flag(n.id, n.color, int(time * 3)), k), (pole_x, base_y - img.get_height() - 3 * k))
            label = compact(a.manpower)
            theme.text(surf, label, (left + total_w / 2, base_y + 2), 12, Pal.OFFWHITE, anchor="midtop", shadow=True)
            self.army_rects.append((rect.inflate(8, 14), a.id))
        if sel_army is not None and sel_army in state.armies:
            a = state.armies[sel_army]
            pts = [self.to_screen(*self.art.anchor[r]) for r in [a.region] + a.path]
            for p, q in zip(pts, pts[1:]):
                dotted(surf, Pal.GOLD, p, q, 5, 4, 2)
