"""Typography, panels, procedural icons and emblems: the visual identity of MERIDIAN."""
from __future__ import annotations

import math
import re

import pygame

from game import i18n
from game.config import Pal
from game.core.util import asset_path

_fonts: dict = {}
_text_cache: dict = {}
_grad_cache: dict = {}
_panel_cache: dict = {}

SERIF = ["georgia", "palatinolinotype", "bookantiqua", "garamond", "cambria", "timesnewroman", "dejavuserif", "liberationserif", "serif"]
SANS = ["segoeui", "helveticaneue", "arial", "dejavusans", "liberationsans", "notosans", "sans"]


def font(size: int, serif: bool = False, bold: bool = False) -> pygame.font.Font:
    key = (size, serif, bold)
    if key not in _fonts:
        if i18n.lang == "ar":
            try:
                _fonts[key] = pygame.font.Font(asset_path("assets", "fonts", "NotoSansArabic-Regular.ttf"), max(10, int(size * 1.25)))
            except Exception:  # noqa: BLE001
                _fonts[key] = pygame.font.Font(None, max(10, int(size * 1.55)))
        else:
            _fonts[key] = pygame.font.Font(None, max(10, int(size * 1.55)))      # one crisp pixel-style face everywhere
    return _fonts[key]


def reset_fonts() -> None:
    _fonts.clear()
    _text_cache.clear()


_LATIN_RUN = re.compile(r"([A-Za-z][A-Za-z0-9 .,'\-/%+()&:!]*[A-Za-z0-9)!.%])|([A-Za-z])")


def _latin_font(size):
    key = ("latin", size)
    if key not in _fonts:
        _fonts[key] = pygame.font.Font(None, max(10, int(size * 1.55)))
    return _fonts[key]


def _render_mixed(s: str, size: int, color, bold) -> pygame.Surface:
    """Latin runs (names, English words) use the pixel font; everything else uses the Arabic font."""
    imgs, pos = [], 0
    for m in _LATIN_RUN.finditer(s):
        if m.start() > pos:
            imgs.append(font(size, False, bold).render(s[pos:m.start()], True, color))
        imgs.append(_latin_font(size).render(m.group(0), False, color))
        pos = m.end()
    if pos < len(s):
        imgs.append(font(size, False, bold).render(s[pos:], True, color))
    if not imgs:
        return font(size, False, bold).render(s, True, color)
    w = sum(i.get_width() for i in imgs)
    h = max(i.get_height() for i in imgs)
    out = pygame.Surface((max(1, w), h), pygame.SRCALPHA)
    x = 0
    for i in imgs:
        out.blit(i, (x, (h - i.get_height()) // 2))
        x += i.get_width()
    return out


def render(s: str, size: int = 16, color=Pal.OFFWHITE, serif=False, bold=False) -> pygame.Surface:
    key = (s, size, color, serif, bold, i18n.lang)
    surf = _text_cache.get(key)
    if surf is None:
        if len(_text_cache) > 2500:
            _text_cache.clear()
        shown = i18n.display(s)
        if i18n.lang == "ar" and i18n._AR_RE.search(shown) is None:
            surf = _latin_font(size).render(shown, False, color)
        elif i18n.lang == "ar":
            surf = _render_mixed(shown, size, color, bold)
        else:
            surf = font(size, serif, bold).render(shown, False, color)
        _text_cache[key] = surf
    return surf


def text(surf, s: str, pos, size=16, color=Pal.OFFWHITE, serif=False, bold=False, anchor="topleft", shadow=False, alpha=255):
    img = render(str(s), size, color, serif, bold)
    rect = img.get_rect(**{anchor: pos})
    if shadow:
        surf.blit(render(str(s), size, (0, 0, 0), serif, bold), rect.move(1, 1))
    if alpha < 255:
        img = img.copy()
        img.set_alpha(alpha)
    surf.blit(img, rect)
    return rect


def spaced(surf, s: str, pos, size=14, color=Pal.GOLD, gap=3, serif=True, anchor="midtop"):
    """Letter-spaced caps for the editorial look."""
    imgs = [render(ch, size, color, serif) for ch in s]
    w = sum(i.get_width() for i in imgs) + gap * (len(imgs) - 1)
    x = pos[0] - (w // 2 if "mid" in anchor or anchor == "center" else 0)
    for i in imgs:
        surf.blit(i, (x, pos[1]))
        x += i.get_width() + gap
    return w


def wrap(s: str, size: int, width: int, serif=False, bold=False) -> list:
    f = font(size, serif, bold)
    lines = []
    for para in i18n.tr(s).split("\n"):
        line = ""
        for word in para.split(" "):
            test = (line + " " + word).strip()
            if f.size(test)[0] <= width or not line:
                line = test
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def paragraph(surf, s, pos, width, size=14, color=Pal.MUTED, serif=False, line_gap=3) -> int:
    y = pos[1]
    for ln in wrap(s, size, width, serif):
        text(surf, ln, (pos[0], y), size, color, serif)
        y += size + line_gap + 2
    return y - pos[1]


def gradient(w: int, h: int, top, bottom) -> pygame.Surface:
    key = (w, h, top, bottom)
    if key not in _grad_cache:
        s = pygame.Surface((w, h))
        for y in range(h):
            t = y / max(1, h - 1)
            pygame.draw.line(s, [int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)], (0, y), (w, y))
        _grad_cache[key] = s
    return _grad_cache[key]


def panel(surf, rect, alpha=236, border=True, radius=0, accent=True):
    """Pixel-art window frame: stepped corners, double border, gold corner studs."""
    rect = pygame.Rect(rect)
    key = (rect.w, rect.h, alpha, border, accent)
    img = _panel_cache.get(key)
    if img is None:
        w, h = rect.size
        img = pygame.Surface((w, h), pygame.SRCALPHA)
        body = (*Pal.PANEL, alpha)
        img.fill(body, (2, 0, w - 4, h))
        img.fill(body, (0, 2, w, h - 4))
        img.fill(body, (1, 1, w - 2, h - 2))
        if border:
            line = (*Pal.LINE, 255)
            img.fill(line, (2, 0, w - 4, 1))
            img.fill(line, (2, h - 1, w - 4, 1))
            img.fill(line, (0, 2, 1, h - 4))
            img.fill(line, (w - 1, 2, 1, h - 4))
            for cx, cy in ((1, 1), (w - 2, 1), (1, h - 2), (w - 2, h - 2)):
                img.set_at((cx, cy), line)
            img.fill((0, 0, 0, 90), (3, h - 3, w - 6, 2))
            img.fill((255, 255, 255, 14), (3, 2, w - 6, 1))
        if accent and w > 30:
            for cx, cy in ((4, 4), (w - 6, 4)):
                img.fill(Pal.GOLD_DIM, (cx, cy, 2, 2))
        if len(_panel_cache) > 120:
            _panel_cache.clear()
        _panel_cache[key] = img
    surf.blit(img, rect)


def shadowed_panel(surf, rect, **kw):
    rect = pygame.Rect(rect)
    sh = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    sh.fill((0, 0, 0, 90))
    surf.blit(sh, (rect.x + 4, rect.y + 5))
    panel(surf, rect, **kw)


def lerp_color(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# --------------------------------------------------------------------- icons
def _gear(s, x, y, r, c):
    pygame.draw.circle(s, c, (x, y), int(r * 0.72), max(2, int(r * 0.28)))
    for i in range(8):
        a = i * math.pi / 4
        pygame.draw.line(s, c, (x + math.cos(a) * r * 0.6, y + math.sin(a) * r * 0.6), (x + math.cos(a) * r, y + math.sin(a) * r), max(2, int(r * 0.3)))


def _icon_draw(name, s, x, y, r, c):
    w = max(1, int(r / 5))
    if name == "gold":
        pygame.draw.circle(s, c, (x, y), r, w + 1)
        pygame.draw.circle(s, c, (x, y), int(r * 0.5), w)
    elif name == "food":
        pygame.draw.line(s, c, (x, y + r), (x, y - r), w)
        for i in range(3):
            yy = y - r + i * r * 0.7 + r * 0.4
            pygame.draw.ellipse(s, c, (x - r * 0.7, yy - r * 0.2, r * 0.6, r * 0.4))
            pygame.draw.ellipse(s, c, (x + r * 0.1, yy - r * 0.2, r * 0.6, r * 0.4))
    elif name == "pop":
        for dx in (-r * 0.45, r * 0.45):
            pygame.draw.circle(s, c, (x + dx, y - r * 0.4), int(r * 0.35))
            pygame.draw.arc(s, c, (x + dx - r * 0.5, y, r, r * 1.2), 0, math.pi, w + 1)
    elif name in ("prod", "gear"):
        _gear(s, x, y, r, c)
    elif name in ("research", "tech"):
        pygame.draw.polygon(s, c, [(x - r * 0.3, y - r), (x + r * 0.3, y - r), (x + r * 0.3, y - r * 0.2), (x + r, y + r), (x - r, y + r), (x - r * 0.3, y - r * 0.2)], w)
    elif name in ("army", "sword"):
        pygame.draw.line(s, c, (x - r * 0.8, y + r * 0.8), (x + r * 0.8, y - r * 0.8), w + 1)
        pygame.draw.line(s, c, (x - r * 0.2, y - r * 0.2 + r * 0.5), (x - r * 0.7, y + r * 0.1 + r * 0.0), w)
        pygame.draw.line(s, c, (x - r * 0.6, y + r * 0.2), (x - r * 0.1, y + r * 0.7), w)
    elif name in ("war",):
        pygame.draw.line(s, c, (x - r, y - r), (x + r, y + r), w + 1)
        pygame.draw.line(s, c, (x + r, y - r), (x - r, y + r), w + 1)
    elif name in ("shield", "stab"):
        pygame.draw.polygon(s, c, [(x - r * 0.8, y - r * 0.8), (x + r * 0.8, y - r * 0.8), (x + r * 0.8, y), (x, y + r), (x - r * 0.8, y)], w)
    elif name == "crown":
        pygame.draw.polygon(s, c, [(x - r, y + r * 0.7), (x - r, y - r * 0.5), (x - r * 0.4, y), (x, y - r * 0.8), (x + r * 0.4, y), (x + r, y - r * 0.5), (x + r, y + r * 0.7)], w)
    elif name == "port":
        pygame.draw.line(s, c, (x, y - r), (x, y + r), w)
        pygame.draw.circle(s, c, (x, y - r * 0.8), int(r * 0.25), w)
        pygame.draw.arc(s, c, (x - r, y - r * 0.4, r * 2, r * 1.6), math.pi, 2 * math.pi, w)
        pygame.draw.line(s, c, (x - r * 0.5, y - r * 0.3), (x + r * 0.5, y - r * 0.3), w)
    elif name == "road":
        pygame.draw.line(s, c, (x - r * 0.6, y + r), (x - r * 0.2, y - r), w)
        pygame.draw.line(s, c, (x + r * 0.6, y + r), (x + r * 0.2, y - r), w)
    elif name == "mat":
        for i in range(3):
            pygame.draw.rect(s, c, (x - r + (i % 2) * r * 0.5, y - r + i * r * 0.7, r * 1.4, r * 0.6), w)
    elif name == "diplo":
        pygame.draw.rect(s, c, (x - r * 0.8, y - r * 0.7, r * 1.6, r * 1.4), w, border_radius=0)
        pygame.draw.line(s, c, (x - r * 0.5, y - r * 0.2), (x + r * 0.5, y - r * 0.2), w)
        pygame.draw.line(s, c, (x - r * 0.5, y + r * 0.2), (x + r * 0.2, y + r * 0.2), w)
    elif name == "menu":
        for dy in (-r * 0.6, 0, r * 0.6):
            pygame.draw.line(s, c, (x - r * 0.8, y + dy), (x + r * 0.8, y + dy), w + 1)
    elif name == "turn":
        pygame.draw.polygon(s, c, [(x - r * 0.6, y - r * 0.8), (x + r * 0.8, y), (x - r * 0.6, y + r * 0.8)])
    elif name == "star":
        pts = [(x + math.cos(-math.pi / 2 + i * math.pi / 5) * (r if i % 2 == 0 else r * 0.45), y + math.sin(-math.pi / 2 + i * math.pi / 5) * (r if i % 2 == 0 else r * 0.45)) for i in range(10)]
        pygame.draw.polygon(s, c, pts)
    elif name == "info":
        pygame.draw.circle(s, c, (x, y), r, w)
        pygame.draw.line(s, c, (x, y - r * 0.1), (x, y + r * 0.5), w)
        pygame.draw.circle(s, c, (x, y - r * 0.45), max(1, w))
    else:
        pygame.draw.circle(s, c, (x, y), r, w)


def icon(surf, name: str, center, size: int = 16, color=Pal.GOLD):
    _icon_draw(name, surf, int(center[0]), int(center[1]), max(3, size // 2), color)


def emblem(surf, idx: int, center, r: int, fill, outline=Pal.OFFWHITE, width=2):
    """Distinct shape per nation so ownership never relies on colour alone."""
    x, y = center
    k = idx % 6
    if k == 0:
        pts = None
        pygame.draw.circle(surf, fill, (x, y), r)
        pygame.draw.circle(surf, outline, (x, y), r, width)
        return
    if k == 1:
        pts = [(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)]
    elif k == 2:
        pts = [(x, y - r * 1.25), (x + r * 1.25, y), (x, y + r * 1.25), (x - r * 1.25, y)]
    elif k == 3:
        pts = [(x, y - r * 1.2), (x + r * 1.15, y + r * 0.9), (x - r * 1.15, y + r * 0.9)]
    elif k == 4:
        pts = [(x + math.cos(i * math.pi / 3) * r * 1.15, y + math.sin(i * math.pi / 3) * r * 1.15) for i in range(6)]
    else:
        pts = [(x + math.cos(-math.pi / 2 + i * math.pi / 5) * (r * 1.3 if i % 2 == 0 else r * 0.6), y + math.sin(-math.pi / 2 + i * math.pi / 5) * (r * 1.3 if i % 2 == 0 else r * 0.6)) for i in range(10)]
    pygame.draw.polygon(surf, fill, pts)
    pygame.draw.polygon(surf, outline, pts, width)
