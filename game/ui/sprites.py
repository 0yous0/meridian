"""Procedural pixel-art sprite factory. Every sprite is drawn on a tiny canvas from coloured rectangles and then
given an automatic dark outline and light/shade pass, so soldiers, horses, siege engines, ships and buildings all
share one hand-painted pixel style. Eras (0 Stone ... 5 Modern) and building levels change the designs."""
from __future__ import annotations

import random

import pygame

OUT = (30, 24, 30)
SKIN = (240, 200, 160)
SKIN_D = (206, 160, 122)
WOOD = (132, 88, 54)
WOOD_D = (92, 60, 40)
STEEL = (200, 206, 216)
STEEL_D = (126, 134, 150)
BRONZE = (206, 150, 70)
BRONZE_D = (150, 100, 46)
LEATHER = (150, 104, 66)
STONE = (168, 164, 158)
STONE_D = (116, 112, 108)
BRICK = (170, 86, 66)
BRICK_D = (122, 60, 50)
THATCH = (206, 176, 94)
THATCH_D = (160, 132, 66)
CLAY = (206, 168, 118)
CLAY_D = (160, 124, 86)
SLATE = (84, 92, 112)
GLASS = (140, 190, 220)
DARK = (40, 40, 52)
GREEN = (84, 120, 76)
GREEN_D = (56, 84, 56)
KHAKI = (150, 140, 96)
CAMO = (84, 104, 70)

_cache: dict = {}


def _sh(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


class Canvas:
    def __init__(self, w, h):
        self.s = pygame.Surface((w, h), pygame.SRCALPHA)
        self.w, self.h = w, h

    def r(self, x, y, w, h, c):
        self.s.fill(c, (x, y, w, h))

    def p(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.s.set_at((int(x), int(y)), c)

    def line(self, x0, y0, x1, y1, c):
        pygame.draw.line(self.s, c, (x0, y0), (x1, y1))

    def poly(self, pts, c):
        pygame.draw.polygon(self.s, c, pts)

    def circle(self, x, y, r, c):
        pygame.draw.circle(self.s, c, (x, y), r)

    def finish(self, outline=True, shade=True):
        """Auto light/shade (lighter top-left, darker bottom-right) and a 1px dark outline."""
        s = self.s
        if shade:
            src = s.copy()
            for y in range(self.h):
                for x in range(self.w):
                    c = src.get_at((x, y))
                    if c.a == 0:
                        continue
                    up = x > 0 and y > 0 and src.get_at((x - 1, y - 1)).a == 0
                    dn = x < self.w - 1 and y < self.h - 1 and src.get_at((x + 1, y + 1)).a == 0
                    if up:
                        s.set_at((x, y), (min(255, c.r + 26), min(255, c.g + 26), min(255, c.b + 26), c.a))
                    elif dn:
                        s.set_at((x, y), (int(c.r * 0.78), int(c.g * 0.78), int(c.b * 0.78), c.a))
        if outline:
            src = s.copy()
            out = pygame.Surface((self.w + 2, self.h + 2), pygame.SRCALPHA)
            out.blit(src, (1, 1))
            for y in range(self.h + 2):
                for x in range(self.w + 2):
                    if out.get_at((x, y)).a:
                        continue
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < self.w + 2 and 0 <= ny < self.h + 2 and src.get_at((nx - 1, ny - 1)).a if (0 < nx <= self.w and 0 < ny <= self.h) else False:
                            out.set_at((x, y), (*OUT, 255))
                            break
            return out
        return s


# ======================================================================= soldiers
ERA_ARMOR = {0: ((150, 104, 66), (110, 76, 50)), 1: (BRONZE, BRONZE_D), 2: (STEEL_D, (96, 104, 120)), 3: None, 4: (KHAKI, (110, 104, 70)), 5: (CAMO, (60, 76, 52))}


def _legs(cv, frame, base_y, col):
    a = [0, 1, 0, -1][frame % 4]
    cv.r(6, base_y, 2, 3, col)
    cv.r(9, base_y, 2, 3, col)
    cv.r(6 + a, base_y + 2, 2, 1, WOOD_D)
    cv.r(9 - a, base_y + 2, 2, 1, WOOD_D)


def _head(cv, era, cloth, x=6, y=2):
    cv.r(x, y + 1, 4, 4, SKIN)
    cv.p(x + 3, y + 2, DARK)                       # eye
    cv.r(x, y + 4, 4, 1, SKIN_D)
    if era == 0:
        cv.r(x - 1, y, 6, 2, (92, 60, 40))          # wild hair
        cv.p(x + 5, y + 2, (92, 60, 40))
    elif era == 1:
        cv.r(x - 1, y - 1, 6, 2, BRONZE)            # bronze helm with crest
        cv.r(x + 1, y - 2, 2, 1, (200, 60, 50))
        cv.r(x - 1, y + 1, 1, 3, BRONZE_D)
    elif era == 2:
        cv.r(x - 1, y - 1, 6, 2, STEEL)             # iron helm with nasal
        cv.r(x - 1, y + 1, 1, 3, STEEL_D)
        cv.p(x + 2, y + 2, STEEL_D)
    elif era == 3:
        cv.r(x - 2, y, 8, 1, DARK)                  # tricorn
        cv.r(x - 1, y - 1, 6, 1, cloth)
        cv.p(x + 4, y - 2, (240, 240, 240))
    elif era == 4:
        cv.r(x - 1, y - 1, 6, 2, (110, 116, 100))   # steel pot helmet
        cv.r(x - 1, y + 1, 1, 2, (90, 96, 84))
    else:
        cv.r(x - 1, y - 1, 6, 2, (70, 90, 62))      # modern helmet with goggles
        cv.r(x - 1, y + 1, 6, 1, (60, 70, 60))
        cv.p(x + 3, y + 2, (120, 220, 255))


def _torso(cv, era, cloth, frame):
    dark = _sh(cloth, 0.7)
    if era == 0:
        cv.r(5, 7, 6, 5, (150, 104, 66))
        cv.r(5, 7, 6, 1, (200, 170, 120))
        cv.r(6, 9, 1, 2, (110, 76, 50))
        cv.r(5, 11, 6, 1, cloth)                   # tribal sash in nation colour
    elif era == 1:
        cv.r(5, 7, 6, 5, cloth)
        cv.r(5, 7, 6, 3, BRONZE)                    # bronze cuirass
        cv.r(5, 10, 6, 1, BRONZE_D)
        cv.r(5, 11, 6, 1, dark)
    elif era == 2:
        cv.r(5, 7, 6, 5, STEEL_D)
        for i in range(0, 6, 2):
            cv.r(5 + i, 8, 1, 3, STEEL)             # chainmail rings
        cv.r(5, 11, 6, 1, cloth)                    # tabard hem
        cv.r(7, 7, 2, 5, cloth)
    elif era == 3:
        cv.r(5, 7, 6, 5, cloth)
        cv.line(5, 7, 10, 11, (240, 240, 240))      # crossed white belts
        cv.line(10, 7, 5, 11, (240, 240, 240))
        cv.r(5, 11, 6, 1, DARK)
        cv.p(7, 8, (240, 200, 70))
    elif era == 4:
        cv.r(5, 7, 6, 5, KHAKI)
        cv.r(5, 9, 6, 1, (110, 104, 70))
        cv.r(5, 7, 2, 2, cloth)                     # shoulder patch
        cv.r(5, 11, 6, 1, DARK)
    else:
        cv.r(5, 7, 6, 5, CAMO)
        cv.r(6, 8, 4, 3, (60, 70, 56))              # armour vest
        cv.r(5, 7, 2, 1, cloth)
        cv.r(5, 11, 6, 1, DARK)
    cv.r(4, 8, 1, 3, SKIN_D)                        # rear arm
    cv.r(11, 8, 1, 3, SKIN)


def _infantry(cv, era, cloth, frame):
    _head(cv, era, cloth)
    _torso(cv, era, cloth, frame)
    leg = [(120, 84, 56), (150, 110, 70), (96, 104, 120), (240, 240, 240), (100, 94, 64), (60, 76, 52)][era]
    _legs(cv, frame, 12, leg)
    bob = [0, 0, 0, 0][frame % 4]
    if era == 0:                                    # stone club
        cv.line(13, 4 + bob, 12, 10, WOOD)
        cv.r(12, 2 + bob, 3, 3, (110, 100, 94))
        cv.r(3, 7, 3, 4, (180, 140, 90))            # hide shield
    elif era == 1:                                  # bronze spear + round shield
        cv.line(13, 0, 13, 13, WOOD)
        cv.poly([(12, 2), (13, -1), (14, 2)], BRONZE)
        cv.circle(3, 9, 3, cloth)
        cv.circle(3, 9, 1, BRONZE)
    elif era == 2:                                  # long pike + tall shield
        cv.line(14, -1, 14, 13, WOOD)
        cv.r(13, 0, 2, 3, STEEL)
        cv.r(2, 6, 3, 6, cloth)
        cv.r(2, 6, 3, 1, STEEL)
    elif era == 3:                                  # flintlock musket with bayonet
        cv.line(10, 9, 15, 6 if frame % 2 else 7, WOOD)
        cv.line(15, 6, 16, 3, STEEL)
    elif era == 4:                                  # bolt-action rifle
        cv.line(10, 9, 16, 8, WOOD)
        cv.r(13, 7, 3, 1, DARK)
    else:                                           # assault rifle
        cv.r(10, 8, 6, 2, DARK)
        cv.r(11, 10, 1, 2, DARK)
        cv.p(15, 8, (255, 220, 90) if frame == 1 else DARK)


def _ranged(cv, era, cloth, frame):
    _head(cv, era, cloth)
    _torso(cv, era, cloth, frame)
    leg = [(120, 84, 56), (150, 110, 70), (96, 104, 120), (240, 240, 240), (100, 94, 64), (60, 76, 52)][era]
    _legs(cv, frame, 12, leg)
    if era == 0:                                    # sling mid-swing
        ang = [0, 1, 2, 1][frame % 4]
        cv.line(11, 7, 11 + ang * 2, 2 + ang, LEATHER)
        cv.p(11 + ang * 2, 2 + ang, (150, 150, 150))
    elif era == 1:                                  # bow, drawn on odd frames
        cv.line(13, 3, 14, 7, WOOD)
        cv.line(14, 7, 13, 12, WOOD)
        cv.line(13, 3, 13 if frame % 2 else 14, 8, (230, 230, 220))
        cv.line(13, 12, 13 if frame % 2 else 14, 8, (230, 230, 220))
        cv.r(3, 11, 2, 3, LEATHER)                  # quiver
    elif era == 2:                                  # crossbow
        cv.r(10, 8, 6, 1, WOOD)
        cv.line(14, 5, 14, 11, STEEL_D)
        cv.p(15, 8, STEEL)
    elif era == 3:                                  # arquebus with smoke puff
        cv.line(10, 9, 15, 8, WOOD)
        if frame == 1:
            cv.circle(16, 6, 2, (230, 230, 230))
    elif era == 4:                                  # machine gun on a bipod
        cv.r(10, 8, 6, 2, DARK)
        cv.line(13, 10, 12, 13, DARK)
        cv.line(14, 10, 15, 13, DARK)
        cv.p(16, 8, (255, 230, 120) if frame % 2 else DARK)
    else:                                           # shoulder missile launcher
        cv.r(7, 5, 8, 3, (90, 96, 90))
        cv.r(14, 4, 2, 5, DARK)
        cv.r(7, 5, 2, 3, (200, 90, 60))
        if frame == 1:
            cv.r(16, 6, 2, 1, (255, 200, 80))


def _horse(cv, frame, coat=(140, 92, 58), armor=None, dy=0):
    d = _sh(coat, 0.7)
    cv.r(2, 9 + dy, 11, 4, coat)                    # barrel
    cv.r(11, 6 + dy, 3, 5, coat)                    # neck
    cv.r(13, 5 + dy, 3, 3, coat)                    # head
    cv.p(15, 6 + dy, DARK)
    cv.r(14, 5 + dy, 1, 1, d)
    cv.r(0, 9 + dy, 2, 3, d)                        # tail
    g = [0, 2, 0, -2][frame % 4]
    cv.r(3 + max(0, g), 13 + dy, 1, 3, d)
    cv.r(5 - min(0, g), 13 + dy, 1, 3, d)
    cv.r(10 - max(0, g), 13 + dy, 1, 3, d)
    cv.r(12 + min(0, g), 13 + dy, 1, 3, d)
    cv.r(11, 5 + dy, 1, 3, d)                       # mane
    if armor:
        cv.r(4, 9 + dy, 6, 3, armor)
        cv.r(13, 4 + dy, 2, 2, armor)


def _cavalry(cv, era, cloth, frame):
    if era == 0:                                    # beast rider: great boar/ox
        _horse(cv, frame, (110, 84, 62), dy=0)
        cv.p(15, 7, (240, 240, 230))
        cv.r(6, 3, 4, 7, (150, 104, 66))
        cv.r(6, 1, 4, 3, SKIN)
        cv.r(5, 0, 5, 2, (92, 60, 40))
        cv.line(10, 5, 14, 1, WOOD)
    elif era == 1:                                  # chariot
        cv.r(1, 9, 8, 3, WOOD)
        cv.r(1, 8, 8, 1, cloth)
        cv.circle(4, 13, 3, WOOD_D)
        cv.circle(4, 13, 1, BRONZE)
        _horse(cv, frame, (150, 100, 62))
        cv.r(3, 4, 3, 5, BRONZE)
        cv.r(3, 2, 3, 3, SKIN)
        cv.r(2, 1, 4, 2, BRONZE)
    elif era == 2:                                  # armoured knight with lance and barding
        _horse(cv, frame, (118, 80, 56), armor=cloth)
        cv.r(5, 3, 4, 6, STEEL)
        cv.r(5, 1, 4, 3, STEEL)
        cv.line(9, 6, 17, 3, WOOD)
        cv.poly([(16, 2), (18, 3), (16, 4)], STEEL)
        cv.r(4, 5, 2, 4, cloth)
    elif era == 3:                                  # dragoon with musket and plume
        _horse(cv, frame, (92, 70, 54))
        cv.r(5, 3, 4, 6, cloth)
        cv.r(5, 1, 4, 3, SKIN)
        cv.r(4, 0, 6, 2, DARK)
        cv.p(9, -1, (240, 240, 240))
        cv.line(9, 6, 15, 5, WOOD)
    elif era == 4:                                  # tank
        cv.r(1, 11, 15, 4, DARK)
        for i in range(2, 15, 3):
            cv.circle(i, 13, 1, STEEL_D)
        cv.r(2, 7, 13, 5, (92, 106, 78))
        cv.r(5, 4, 7, 4, (104, 118, 88))
        cv.r(11, 5, 7, 2, (60, 70, 56))
        cv.r(2, 8, 3, 2, cloth)
        if frame == 1:
            cv.r(18, 5, 2, 2, (255, 210, 90))
    else:                                           # armoured fighting vehicle with missile pods
        cv.r(1, 11, 16, 4, DARK)
        for i in range(2, 16, 3):
            cv.circle(i, 13, 1, (120, 130, 140))
        cv.r(1, 7, 15, 5, (82, 92, 104))
        cv.r(4, 3, 8, 5, (96, 108, 122))
        cv.r(10, 4, 8, 2, (40, 46, 56))
        cv.r(5, 1, 5, 2, cloth)
        cv.r(2, 8, 4, 2, GLASS)
        if frame == 1:
            cv.r(18, 4, 2, 2, (255, 210, 90))


def _siege(cv, era, cloth, frame):
    if era == 0:                                    # battering ram under a hide roof
        cv.poly([(1, 7), (9, 2), (16, 7)], (150, 104, 66))
        cv.r(1, 7, 15, 2, WOOD)
        cv.r(0, 9, 17, 2, WOOD_D)
        cv.r(14, 8, 4, 2, (110, 100, 94))
        cv.circle(3, 13, 2, WOOD_D)
        cv.circle(13, 13, 2, WOOD_D)
    elif era == 1:                                  # catapult with a swinging arm
        cv.r(1, 10, 15, 3, WOOD)
        cv.circle(3, 14, 2, WOOD_D)
        cv.circle(13, 14, 2, WOOD_D)
        arm = [(4, 3), (6, 2), (9, 4), (7, 7)][frame % 4]
        cv.line(8, 10, arm[0] + 2, arm[1], WOOD_D)
        cv.circle(arm[0] + 2, arm[1], 1, (140, 140, 140))
        cv.r(7, 6, 2, 5, WOOD)
    elif era == 2:                                  # trebuchet
        cv.line(2, 14, 8, 4, WOOD)
        cv.line(14, 14, 8, 4, WOOD)
        cv.r(1, 13, 15, 2, WOOD_D)
        a = [(2, 0), (4, 1), (11, 2), (14, 4)][frame % 4]
        cv.line(8, 4, a[0], a[1], WOOD)
        cv.circle(a[0], a[1], 1, (150, 150, 150))
        cv.r(10, 6, 3, 4, STONE_D)
    elif era == 3:                                  # cannon
        cv.line(1, 9, 14, 7, DARK)
        cv.r(1, 8, 13, 3, (60, 60, 70))
        cv.r(0, 8, 3, 4, (50, 50, 60))
        cv.circle(5, 13, 3, WOOD)
        cv.circle(5, 13, 1, WOOD_D)
        cv.r(4, 11, 4, 1, WOOD_D)
        if frame == 1:
            cv.circle(16, 6, 3, (250, 220, 110))
            cv.circle(17, 5, 2, (240, 240, 240))
    elif era == 4:                                  # heavy artillery
        cv.line(2, 10, 16, 2, (70, 78, 66))
        cv.line(2, 11, 16, 3, (96, 106, 88))
        cv.r(2, 9, 8, 4, (84, 94, 76))
        cv.r(0, 13, 12, 2, DARK)
        cv.circle(3, 14, 1, STEEL_D)
        cv.circle(9, 14, 1, STEEL_D)
        cv.r(3, 8, 3, 2, cloth)
        if frame == 1:
            cv.circle(17, 1, 2, (250, 220, 110))
    else:                                           # bomber aircraft
        y = [4, 5, 4, 3][frame % 4]
        cv.r(1, y + 2, 16, 3, (120, 130, 144))
        cv.poly([(16, y + 2), (19, y + 3), (16, y + 5)], (150, 160, 176))
        cv.poly([(6, y + 2), (10, y - 3), (12, y + 2)], (96, 106, 120))
        cv.poly([(6, y + 5), (10, y + 10), (12, y + 5)], (96, 106, 120))
        cv.r(1, y + 1, 3, 1, cloth)
        cv.r(1, y, 2, 2, (96, 106, 120))
        cv.p(15, y + 3, GLASS)
        cv.line(7, y + 6, 7, y + 9, DARK) if frame % 2 else None


_BODY = {"infantry": _infantry, "ranged": _ranged, "cavalry": _cavalry, "siege": _siege}


def soldier(unit: str, era: int, color, frame: int = 0) -> pygame.Surface:
    key = ("sol", unit, era, color, frame % 4)
    if key in _cache:
        return _cache[key]
    wide = unit in ("cavalry", "siege")
    cv = Canvas(20 if wide else 18, 18)
    _BODY[unit](cv, era, color, frame)
    out = cv.finish()
    _cache[key] = out
    return out


# ======================================================================= buildings
def _windows(cv, x, y, w, h, era, lit=False):
    c = (250, 226, 130) if lit else (GLASS if era >= 4 else DARK)
    for yy in range(y, y + h, 3):
        for xx in range(x, x + w, 3):
            cv.r(xx, yy, 2, 2, c)


def house(era: int, level: int, color) -> pygame.Surface:
    """A dwelling that grows through eight levels and changes style with every era."""
    key = ("house", era, level, color)
    if key in _cache:
        return _cache[key]
    lv = max(1, min(8, level))
    W = 14 + lv * 2
    H = 16 + lv * 2
    cv = Canvas(W, H)
    base = H - 1
    cx = W // 2
    if era == 0:                                        # hide & thatch huts; bigger huts, then a clan lodge with totem
        rw = 6 + lv // 2 * 2
        rh = 5 + lv
        cv.poly([(cx - rw // 2 - 2, base), (cx, base - rh - 2), (cx + rw // 2 + 2, base)], THATCH)
        cv.poly([(cx - rw // 2 + 1, base), (cx, base - rh), (cx + rw // 2 - 1, base)], THATCH_D)
        cv.r(cx - 1, base - 3, 3, 3, DARK)
        cv.line(cx - 3, base - 2, cx - 2, base - rh + 2, WOOD)
        if lv >= 3:
            cv.r(cx + rw // 2 + 2, base - 7, 2, 7, WOOD)               # totem
            cv.r(cx + rw // 2 + 2, base - 7, 2, 2, color)
        if lv >= 5:
            cv.r(2, base - 3, 4, 3, (150, 104, 66))                    # side hut
            cv.poly([(1, base - 3), (4, base - 7), (7, base - 3)], THATCH)
        if lv >= 7:
            cv.p(cx, base - rh - 3, (255, 150, 50))                    # smoke hole fire glow
            cv.r(W - 5, base - 2, 3, 2, (90, 80, 70))
    elif era == 1:                                      # mud-brick: flat roofs, stacked storeys, domes
        fl = 1 + lv // 3
        bw = 8 + lv
        for f in range(fl):
            y = base - (f + 1) * 6
            cv.r(cx - bw // 2 + f, y, bw - f * 2, 6, CLAY)
            cv.r(cx - bw // 2 + f, y, bw - f * 2, 1, (230, 200, 150))
            cv.r(cx - bw // 2 + f, y + 5, bw - f * 2, 1, CLAY_D)
            cv.r(cx - 1 + f, y + 2, 2, 3, DARK)
        if lv >= 4:
            cv.circle(cx, base - fl * 6, 3, (230, 220, 200))
        if lv >= 6:
            cv.r(cx + bw // 2 - 1, base - fl * 6 - 4, 2, 4, color)
        cv.r(cx - bw // 2 - 2, base - 2, 3, 2, (220, 196, 150))
    elif era == 2:                                      # timber & stone, pitched roofs, chimney, banner
        fl = 1 + lv // 3
        bw = 10 + lv
        top = base - fl * 6
        cv.r(cx - bw // 2, top, bw, fl * 6, (200, 180, 140))
        for f in range(fl):
            cv.r(cx - bw // 2, top + f * 6, bw, 1, WOOD_D)
            cv.r(cx - bw // 2 + 2, top + f * 6 + 2, 2, 2, DARK)
            cv.r(cx + bw // 2 - 4, top + f * 6 + 2, 2, 2, DARK)
        cv.r(cx - 1, base - 4, 3, 4, WOOD_D)
        cv.poly([(cx - bw // 2 - 2, top), (cx, top - 5 - lv // 2), (cx + bw // 2 + 2, top)], BRICK)
        cv.poly([(cx - bw // 2, top), (cx, top - 3 - lv // 2), (cx + bw // 2, top)], BRICK_D)
        if lv >= 2:
            cv.r(cx + bw // 2 - 3, top - 6, 2, 5, STONE_D)
        if lv >= 5:
            cv.line(cx - bw // 2, top - 2, cx - bw // 2, top - 9, WOOD)
            cv.r(cx - bw // 2 + 1, top - 9, 4, 3, color)
        if lv >= 7:
            cv.r(cx - bw // 2 - 3, base - 5, 3, 5, STONE)              # side tower
            cv.poly([(cx - bw // 2 - 4, base - 5), (cx - bw // 2 - 2, base - 9), (cx - bw // 2, base - 5)], SLATE)
    elif era == 3:                                      # masonry manor: tiled roofs, dormers, balconies
        fl = 1 + lv // 3
        bw = 12 + lv
        top = base - fl * 6
        cv.r(cx - bw // 2, top, bw, fl * 6, (216, 196, 168))
        for f in range(fl):
            _windows(cv, cx - bw // 2 + 2, top + f * 6 + 1, bw - 3, 3, era, lit=lv % 2 == 0)
        cv.r(cx - 1, base - 4, 3, 4, WOOD_D)
        cv.poly([(cx - bw // 2 - 2, top), (cx - bw // 4, top - 5), (cx + bw // 4, top - 5), (cx + bw // 2 + 2, top)], (170, 80, 70))
        cv.r(cx - bw // 4, top - 5, bw // 2, 1, (210, 120, 100))
        cv.r(cx + bw // 2 - 4, top - 8, 2, 6, BRICK_D)
        if lv >= 4:
            cv.r(cx - bw // 2 - 2, base - 6, 3, 6, (200, 180, 150))
            cv.poly([(cx - bw // 2 - 3, base - 6), (cx - bw // 2 - 1, base - 10), (cx - bw // 2 + 1, base - 6)], SLATE)
        if lv >= 6:
            cv.r(cx - 3, top - 7, 6, 3, (216, 196, 168))
            cv.poly([(cx - 4, top - 7), (cx, top - 11), (cx + 4, top - 7)], SLATE)
            cv.p(cx, top - 12, color)
    elif era == 4:                                      # brick terraces & factory chimneys
        fl = 2 + lv // 2
        bw = 12 + lv
        top = base - fl * 5
        cv.r(cx - bw // 2, top, bw, fl * 5, BRICK)
        for f in range(fl):
            _windows(cv, cx - bw // 2 + 2, top + f * 5 + 1, bw - 3, 3, era, lit=(f + lv) % 3 == 0)
            cv.r(cx - bw // 2, top + f * 5, bw, 1, BRICK_D)
        cv.r(cx - bw // 2 - 1, top - 1, bw + 2, 2, STONE_D)
        cv.r(cx + bw // 2 - 3, top - 8 - lv // 2, 3, 8 + lv // 2, (110, 70, 60))
        cv.r(cx + bw // 2 - 3, top - 9 - lv // 2, 3, 1, DARK)
        cv.r(cx - 1, base - 3, 3, 3, DARK)
        if lv >= 5:
            cv.r(cx - bw // 2 + 1, top - 5, 4, 5, STONE)
            cv.poly([(cx - bw // 2, top - 5), (cx - bw // 2 + 2, top - 9), (cx - bw // 2 + 5, top - 5)], SLATE)
        if lv >= 7:
            cv.r(cx - 3, top - 6, 7, 2, color)
    else:                                               # modern concrete and glass towers
        fl = 3 + lv
        bw = 8 + lv
        top = base - fl * 3
        cv.r(cx - bw // 2, top, bw, fl * 3, (176, 184, 196))
        cv.r(cx - bw // 2, top, 2, fl * 3, (206, 214, 226))
        for f in range(fl):
            for xx in range(cx - bw // 2 + 2, cx + bw // 2 - 1, 2):
                cv.r(xx, top + f * 3 + 1, 1, 2, GLASS if (xx + f + lv) % 5 else (250, 226, 130))
        cv.r(cx - 1, base - 3, 3, 3, DARK)
        cv.r(cx - bw // 2 - 1, top - 1, bw + 2, 1, STEEL_D)
        if lv >= 4:
            cv.line(cx, top - 1, cx, top - 6, STEEL_D)
            cv.p(cx, top - 6, (230, 60, 60))
        if lv >= 6:
            cv.r(cx - bw // 2 - 3, base - 8, 3, 8, (156, 164, 176))
            cv.r(cx + bw // 2, base - 11, 3, 11, (156, 164, 176))
    out = cv.finish()
    _cache[key] = out
    return out


def castle(era: int, level: int, color) -> pygame.Surface:
    """Fortified military complex: palisade camp, mud fort, stone keep, bastion fortress, barracks, army base."""
    key = ("castle", era, level, color)
    if key in _cache:
        return _cache[key]
    lv = max(1, min(6, level))
    W, H = 22 + lv * 3, 22 + lv * 2
    cv = Canvas(W, H)
    b = H - 1
    cx = W // 2
    if era == 0:
        for x in range(1, W - 1, 2):                            # stake palisade ring
            cv.r(x, b - 6 - (x % 3), 1, 7 + (x % 3), WOOD)
            cv.p(x, b - 7 - (x % 3), (200, 170, 120))
        cv.poly([(cx - 5, b - 2), (cx, b - 10 - lv), (cx + 5, b - 2)], (180, 140, 90))
        cv.line(cx, b - 11 - lv, cx, b - 15 - lv, WOOD)
        cv.r(cx + 1, b - 15 - lv, 4, 3, color)
        cv.p(cx - 7, b - 2, (255, 150, 50))
    elif era == 1:
        cv.r(2, b - 8, W - 4, 8, CLAY)
        for x in range(2, W - 3, 4):
            cv.r(x, b - 10, 2, 2, CLAY)
        cv.r(cx - 2, b - 5, 4, 5, DARK)
        cv.r(1, b - 14 - lv // 2, 5, 14 + lv // 2, CLAY)
        cv.r(W - 6, b - 14 - lv // 2, 5, 14 + lv // 2, CLAY)
        cv.r(2, b - 16 - lv // 2, 3, 2, CLAY)
        cv.r(W - 5, b - 16 - lv // 2, 3, 2, CLAY)
        cv.r(cx - 1, b - 14, 2, 4, color)
    elif era == 2:
        cv.r(3, b - 10, W - 6, 10, STONE)
        for x in range(3, W - 5, 3):
            cv.r(x, b - 12, 2, 2, STONE)
        cv.r(cx - 3, b - 6, 6, 6, DARK)
        cv.poly([(cx - 3, b - 6), (cx, b - 9), (cx + 3, b - 6)], DARK)
        for tx in (0, W - 7):
            cv.r(tx, b - 16 - lv, 7, 16 + lv, STONE_D)
            cv.poly([(tx - 1, b - 16 - lv), (tx + 3, b - 22 - lv), (tx + 8, b - 16 - lv)], SLATE)
            cv.r(tx + 3, b - 12, 1, 3, DARK)
        cv.r(cx - 5, b - 20 - lv, 10, 10 + lv, STONE)
        cv.line(cx, b - 21 - lv, cx, b - 27 - lv, WOOD)
        cv.r(cx + 1, b - 27 - lv, 5, 3, color)
    elif era == 3:
        cv.poly([(1, b), (cx, b - 20 - lv), (W - 1, b)], (190, 180, 160))       # star fort bastions
        cv.poly([(5, b), (cx, b - 15 - lv), (W - 5, b)], STONE)
        cv.r(2, b - 4, W - 4, 4, STONE_D)
        cv.r(cx - 3, b - 8, 6, 8, DARK)
        for dx in (-8, 8):
            cv.r(cx + dx - 2, b - 10, 5, 3, (60, 60, 70))
            cv.r(cx + dx - 1, b - 11, 3, 1, (30, 30, 36))
        cv.line(cx, b - 21 - lv, cx, b - 26 - lv, WOOD)
        cv.r(cx + 1, b - 26 - lv, 5, 3, color)
    elif era == 4:
        cv.r(1, b - 9, W - 2, 9, (150, 144, 130))
        _windows(cv, 3, b - 7, W - 6, 3, era)
        cv.r(cx - 2, b - 4, 4, 4, DARK)
        cv.r(1, b - 10, W - 2, 2, STONE_D)
        cv.r(4, b - 18, 6, 8, (130, 124, 112))
        cv.line(cx + 5, b - 10, cx + 5, b - 22 - lv, STEEL_D)
        cv.r(cx + 6, b - 22 - lv, 6, 4, color)
        for x in range(0, W, 3):
            cv.p(x, b - 1, STEEL_D)                              # barbed-wire fence
    else:
        cv.r(1, b - 7, 14 + lv, 7, (130, 138, 150))
        cv.poly([(1, b - 7), (8 + lv // 2, b - 14), (15 + lv, b - 7)], (100, 108, 120))
        cv.r(W - 10, b - 12, 8, 12, (150, 158, 170))
        _windows(cv, W - 9, b - 11, 6, 8, era)
        cv.line(cx - 6, b - 12, cx - 6, b - 20, STEEL_D)
        cv.circle(cx - 6, b - 21, 3, STEEL)
        cv.line(cx + 4, b - 13, cx + 4, b - 22, STEEL_D)
        cv.r(cx + 5, b - 22, 5, 3, color)
        cv.r(2, b - 3, 4, 3, DARK)
    out = cv.finish()
    _cache[key] = out
    return out


def structure(kind: str, era: int, level: int, color) -> pygame.Surface:
    """Market, workshop, port, university, admin centre, farmstead."""
    key = ("struct", kind, era, level, color)
    if key in _cache:
        return _cache[key]
    lv = max(1, min(6, level))
    W, H = 18 + lv * 2, 18 + lv
    cv = Canvas(W, H)
    b = H - 1
    cx = W // 2
    wall = [(200, 170, 120), CLAY, (210, 190, 150), (214, 196, 170), BRICK, (180, 188, 200)][era]
    roof = [THATCH, CLAY_D, BRICK, (170, 80, 70), SLATE, (120, 130, 142)][era]
    if kind == "market":
        for i in range(lv + 1):
            x = 1 + i * 6
            cv.r(x, b - 5, 5, 5, wall)
            cv.poly([(x - 1, b - 5), (x + 2, b - 9), (x + 6, b - 5)], color if i % 2 == 0 else (240, 240, 230))
            cv.p(x + 1, b - 2, (220, 90, 60))
            cv.p(x + 3, b - 2, (230, 200, 70))
    elif kind == "workshop":
        cv.r(2, b - 9, W - 4, 9, wall)
        cv.poly([(1, b - 9), (cx, b - 14), (W - 1, b - 9)], roof)
        cv.r(W - 7, b - 18 - lv // 2, 3, 12 + lv // 2, STONE_D)
        cv.r(3, b - 5, 4, 5, (255, 140, 50))
        cv.r(3, b - 5, 4, 1, DARK)
        cv.r(cx, b - 6, 3, 6, DARK)
    elif kind == "port":
        cv.r(0, b - 3, W, 3, WOOD_D)                             # pier
        for x in range(1, W, 4):
            cv.r(x, b - 1, 1, 2, WOOD)
        cv.r(2, b - 10, 8, 7, wall)
        cv.poly([(1, b - 10), (6, b - 14), (11, b - 10)], roof)
        cv.line(W - 5, b - 3, W - 5, b - 14 - lv, WOOD)
        cv.line(W - 5, b - 14 - lv, W - 11, b - 10, WOOD)
        cv.r(W - 10, b - 6, 3, 3, (160, 120, 70))
        if era >= 4:
            cv.r(W - 8, b - 16, 2, 8, (200, 90, 60))
    elif kind == "university":
        cv.r(2, b - 10, W - 4, 10, (226, 218, 200))
        for x in range(4, W - 4, 3):
            cv.r(x, b - 9, 1, 8, (246, 240, 226))
        cv.poly([(1, b - 10), (cx, b - 15), (W - 1, b - 10)], (206, 198, 180))
        cv.circle(cx, b - 14, 3, (190, 160, 90) if era < 4 else GLASS)
        cv.r(cx - 1, b - 5, 3, 5, DARK)
    elif kind == "admin":
        cv.r(2, b - 11, W - 4, 11, (230, 220, 200))
        for x in range(4, W - 4, 4):
            cv.r(x, b - 10, 2, 10, (250, 244, 230))
        cv.poly([(0, b - 11), (cx, b - 17), (W, b - 11)], color)
        cv.r(cx - 2, b - 6, 4, 6, DARK)
        cv.line(cx, b - 18, cx, b - 23, WOOD)
        cv.r(cx + 1, b - 23, 4, 3, color)
    else:                                                       # farm
        cv.r(1, b - 6, 7, 6, wall)
        cv.poly([(0, b - 6), (4, b - 10), (8, b - 6)], roof)
        for i in range(3):
            cv.r(10, b - 8 + i * 3, W - 11, 2, (190, 160, 70))
    out = cv.finish()
    _cache[key] = out
    return out


def defense_tile(era: int, level: int, frame: int = 0) -> pygame.Surface:
    """One 12px segment of a defensive line: palisade, mud wall, stone wall, bastion, trench, bunker."""
    key = ("def", era, min(level, 6), frame % 2)
    if key in _cache:
        return _cache[key]
    cv = Canvas(12, 12)
    lv = min(level, 6)
    if era == 0:
        for x in range(0, 12, 3):
            cv.r(x, 3 - lv // 3, 2, 8 + lv // 3, WOOD)
            cv.p(x, 2 - lv // 3, (210, 180, 130))
    elif era == 1:
        cv.r(0, 4, 12, 6, CLAY)
        cv.r(0, 3, 4, 2, CLAY)
        cv.r(8, 3, 4, 2, CLAY)
    elif era == 2:
        cv.r(0, 3, 12, 8, STONE)
        cv.r(0, 1, 3, 2, STONE)
        cv.r(5, 1, 3, 2, STONE)
        cv.r(10, 1, 2, 2, STONE)
        cv.r(5, 7, 2, 4, STONE_D)
    elif era == 3:
        cv.poly([(0, 11), (3, 3), (9, 3), (12, 11)], STONE)
        cv.r(3, 2, 6, 2, STONE_D)
        cv.r(4, 6, 4, 2, (50, 50, 60))
    elif era == 4:
        cv.r(0, 7, 12, 4, (92, 70, 50))
        cv.r(0, 8, 12, 2, (60, 44, 34))
        cv.line(0, 4, 12, 4, STEEL_D)
        for x in range(0, 12, 3):
            cv.p(x, 3, STEEL_D)
        for x in range(1, 12, 4):
            cv.r(x, 5, 2, 2, (180, 160, 110))                    # sandbags
    else:
        cv.r(0, 6, 12, 5, (170, 174, 180))
        cv.r(2, 4, 8, 3, (150, 154, 160))
        cv.r(3, 5, 6, 1, DARK)
        for x in (1, 7):
            cv.poly([(x, 11), (x + 2, 8), (x + 4, 11)], STEEL_D)     # anti-tank hedgehogs
    out = cv.finish()
    _cache[key] = out
    return out


def ship(era: int, color, frame: int = 0) -> pygame.Surface:
    key = ("ship", era, color, frame % 2)
    if key in _cache:
        return _cache[key]
    cv = Canvas(26, 20)
    b = 17
    bob = frame % 2
    hull = [WOOD, WOOD, WOOD_D, (96, 64, 44), (70, 74, 84), (120, 128, 140)][era]
    if era == 0:                                                 # dugout canoe
        cv.poly([(2, b - 3), (24, b - 3), (20, b), (6, b)], hull)
        cv.line(10, b - 4, 16, b - 8 + bob, WOOD_D)
        cv.r(11, b - 7, 3, 4, (150, 104, 66))
    elif era == 1:                                               # galley with oars and square sail
        cv.poly([(1, b - 4), (25, b - 4), (21, b + 1), (5, b + 1)], hull)
        cv.r(10, b - 15, 1, 11, WOOD_D)
        cv.r(11, b - 15, 8, 8, (240, 236, 220))
        cv.r(11, b - 12, 8, 2, color)
        for x in range(6, 21, 4):
            cv.line(x, b - 1, x - 2, b + 2 + bob, WOOD_D)
    elif era == 2:                                               # carrack
        cv.poly([(1, b - 5), (25, b - 5), (21, b + 1), (5, b + 1)], hull)
        cv.r(6, b - 6, 5, 2, WOOD_D)
        for x, h in ((9, 14), (16, 11)):
            cv.r(x, b - h - 2, 1, h, WOOD_D)
            cv.r(x + 1, b - h - 1, 6, h - 4, (240, 236, 220))
            cv.r(x + 1, b - h + 2, 6, 2, color)
    elif era == 3:                                               # galleon with gun ports
        cv.poly([(1, b - 6), (25, b - 6), (21, b + 1), (5, b + 1)], hull)
        for x in range(6, 21, 4):
            cv.r(x, b - 3, 2, 2, DARK)
        for x, h in ((8, 15), (14, 13), (20, 10)):
            cv.r(x, b - h - 3, 1, h, WOOD_D)
            cv.r(x + 1, b - h - 2, 5, h - 5, (246, 242, 228))
        cv.r(21, b - 9, 3, 3, color)
    elif era == 4:                                               # steam ironclad
        cv.poly([(1, b - 5), (25, b - 5), (22, b + 1), (4, b + 1)], hull)
        cv.r(8, b - 9, 8, 4, (90, 94, 106))
        cv.r(11, b - 15, 3, 7, (60, 60, 70))
        cv.r(11, b - 16, 3, 1, (230, 230, 230))
        cv.r(16, b - 8, 6, 2, (50, 50, 60))
        cv.r(4, b - 7, 3, 2, color)
    else:                                                        # modern warship
        cv.poly([(0, b - 4), (25, b - 6), (22, b + 1), (3, b + 1)], hull)
        cv.r(9, b - 11, 8, 6, (150, 158, 170))
        cv.r(11, b - 14, 3, 3, (130, 138, 150))
        cv.line(13, b - 14, 13, b - 19, STEEL_D)
        cv.r(17, b - 9, 6, 2, (60, 66, 76))
        cv.r(3, b - 8, 4, 3, color)
    out = cv.finish()
    _cache[key] = out
    return out


def flag(idx: int, color, frame: int) -> pygame.Surface:
    key = ("flag", idx % 6, color, frame % 3)
    if key in _cache:
        return _cache[key]
    pats = [["cccccc", "cccccc", "cccccc", "cccccc"], ["cccccc", "wwwwww", "wwwwww", "cccccc"], ["cwcwcw", "wcwcwc", "cwcwcw", "wcwcwc"],
            ["ccwwcc", "ccwwcc", "ccwwcc", "ccwwcc"], ["wwwwww", "wccccw", "wccccw", "wwwwww"], ["cwwwww", "ccwwww", "cccwww", "ccwwww"]]
    s = pygame.Surface((8, 6), pygame.SRCALPHA)
    s.fill((*OUT, 255), (0, 0, 1, 6))
    for y, row in enumerate(pats[idx % 6]):
        for x, ch in enumerate(row):
            wave = [0, 1, 0][((x + frame) // 2) % 3] if x >= 2 else 0
            yy = y + wave
            if 0 <= yy < 6:
                s.set_at((x + 1, yy), color if ch == "c" else (240, 236, 226))
    _cache[key] = s
    return s


# ======================================================================= wildlife, birds, clouds, war debris
ANIMALS = {
    "deer":     ["..o.o.....", "..ooo.....", "...bbbb...", ".oobbbbb..", "..bbbbbbbo", "..bbbbbbb.", "..b.b.b.b.", "..o.o.o.o."],
    "camel":    ["......oo..", ".....obbo.", "..o.obbo..", ".obbbbb...", ".bbbbbbb..", ".bbbbbbb..", ".b.b..b.b.", ".o.o..o.o."],
    "elephant": ["...xxxxx..", "..xxxxxxxx", ".xxxxxxxxx", "xxxxxxxxxx", "xxxxxxxxxx", ".xx.xx.xx.", ".xx.xx.xx.", ".oo.oo.oo."],
    "bear":     ["..bb......", ".bbbbb....", "bbbbbbbb..", "bbbbbbbbb.", "bbbbbbbbb.", ".b.b..b.b.", ".b.b..b.b.", ".o.o..o.o."],
}
ANIMAL_COLORS = {"deer": (160, 112, 70), "goat": (236, 236, 228), "horse": (120, 82, 54), "camel": (214, 172, 106), "elephant": (146, 150, 164),
                 "bear": (244, 244, 248), "monkey": (126, 88, 58)}
ANIMAL_SHAPE = {"deer": "deer", "goat": "deer", "horse": "deer", "camel": "camel", "elephant": "elephant", "bear": "bear", "monkey": "bear"}
ANIMAL_LABEL = {"deer": "Deer herd", "goat": "Mountain goats", "horse": "Wild horses", "camel": "Camel caravan", "elephant": "Elephant herd",
                "bear": "Bear", "monkey": "Monkeys"}


def animal(kind: str, frame: int = 0) -> pygame.Surface:
    key = ("animal", kind, frame % 2)
    if key in _cache:
        return _cache[key]
    rows = ANIMALS[ANIMAL_SHAPE[kind]]
    col = ANIMAL_COLORS[kind]
    cv = Canvas(len(rows[0]), len(rows))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            if y >= len(rows) - 2 and frame % 2 and x % 2:
                y2 = y - 1 if y == len(rows) - 1 else y
            else:
                y2 = y
            c = _sh(col, 0.5) if ch == "o" else _sh(col, 0.85) if (x + y) % 5 == 0 else col
            cv.p(x, y2, c)
    out = cv.finish(shade=True)
    _cache[key] = out
    return out


def bird(frame: int, color=(250, 250, 250)) -> pygame.Surface:
    key = ("bird", frame % 3, color)
    if key in _cache:
        return _cache[key]
    s = pygame.Surface((7, 4), pygame.SRCALPHA)
    pts = [[(0, 2), (1, 1), (2, 1), (3, 2), (4, 1), (5, 1), (6, 2)], [(0, 1), (1, 1), (2, 2), (3, 2), (4, 2), (5, 1), (6, 1)],
           [(0, 0), (1, 1), (2, 2), (3, 2), (4, 2), (5, 1), (6, 0)]][frame % 3]
    for p in pts:
        s.set_at(p, color)
    _cache[key] = s
    return s


def cloud(seed: int, w: int, h: int) -> tuple:
    key = ("cloud", seed, w, h)
    if key in _cache:
        return _cache[key]
    rng = random.Random(seed)
    c = pygame.Surface((w, h), pygame.SRCALPHA)
    sh = pygame.Surface((w, h), pygame.SRCALPHA)
    for _ in range(max(4, w // 3)):
        cx, cy, r = rng.randint(4, w - 5), rng.randint(h // 3, h - 4), rng.randint(2, max(3, h // 2))
        pygame.draw.circle(c, (255, 255, 255, 84), (cx, cy), r)
        pygame.draw.circle(c, (255, 255, 255, 60), (cx - 1, cy - 1), max(1, r - 1))
        pygame.draw.circle(sh, (10, 14, 30, 34), (cx, cy), r)
    _cache[key] = (c, sh)
    return c, sh


def corpse(variant: int, tint) -> pygame.Surface:
    """A fallen soldier lying on the ground (variants differ in pose and gear)."""
    key = ("corpse", variant % 6, tint)
    if key in _cache:
        return _cache[key]
    cv = Canvas(12, 6)
    v = variant % 6
    cloth = tint
    cv.r(3, 2, 6, 3, cloth)
    cv.r(0, 2 + (v % 2), 3, 3, SKIN)
    cv.r(9, 2, 3, 2, _sh(cloth, 0.7))
    cv.r(3, 4, 6, 1, (120, 24, 24))
    if v in (0, 3):
        cv.line(2, 1, 10, 0, STEEL)                    # fallen weapon
    if v in (1, 4):
        cv.r(4, 0, 4, 2, (170, 130, 90))               # dropped shield
    cv.p(1, 3, (140, 20, 20))
    out = cv.finish(shade=False)
    _cache[key] = out
    return out


def blood(variant: int, size: int) -> pygame.Surface:
    key = ("blood", variant % 5, size)
    if key in _cache:
        return _cache[key]
    rng = random.Random(variant * 31 + size)
    s = pygame.Surface((size * 2 + 3, size * 2 + 3), pygame.SRCALPHA)
    for _ in range(size * 3 + 3):
        x, y = rng.randint(0, size * 2 + 2), rng.randint(0, size * 2 + 2)
        if (x - size) ** 2 + (y - size) ** 2 <= (size + 1) ** 2:
            s.set_at((x, y), (rng.choice((110, 130, 150)), rng.choice((14, 20, 26)), rng.choice((18, 24, 30)), rng.choice((150, 190, 220))))
    _cache[key] = s
    return s


def grave(variant: int) -> pygame.Surface:
    key = ("grave", variant % 3)
    if key in _cache:
        return _cache[key]
    cv = Canvas(8, 9)
    cv.poly([(0, 8), (2, 5), (6, 5), (8, 8)], (112, 82, 58))
    cv.r(2, 6, 4, 1, (140, 104, 74))
    v = variant % 3
    if v == 0:
        cv.r(3, 0, 1, 5, WOOD)
        cv.r(2, 1, 3, 1, WOOD)
    elif v == 1:
        cv.r(2, 1, 3, 4, STONE)
        cv.r(3, 0, 1, 1, STONE)
    else:
        cv.line(3, 0, 3, 5, WOOD_D)
        cv.line(1, 2, 5, 2, WOOD_D)
    out = cv.finish(shade=False)
    _cache[key] = out
    return out


def scaled(surf: pygame.Surface, k: int) -> pygame.Surface:
    if k == 1:
        return surf
    key = (id(surf), k)
    s = _cache.get(key)
    if s is None:
        s = pygame.transform.scale(surf, (surf.get_width() * k, surf.get_height() * k))
        _cache[key] = s
    return s


PAL = {"o": OUT}
