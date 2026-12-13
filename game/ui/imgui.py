"""A tiny immediate-mode UI toolkit on top of pygame: buttons, sliders, tabs, scroll areas,
tooltips and eased hover animations. Widgets draw and report input in the same call."""
from __future__ import annotations

import pygame

from game.config import Pal
from game.ui import theme


class UI:
    def __init__(self, audio=None):
        self.audio = audio
        self.mouse = (0, 0)
        self.clicked = False
        self.rclicked = False
        self.down = False
        self.wheel = 0
        self.keys: list = []
        self.typed = ""
        self.enabled = True
        self.tip = None
        self.anim: dict = {}
        self.flash: dict = {}
        self.clip = None
        self.scroll: dict = {}
        self.focus = None
        self.time = 0.0
        self.dt = 0.016

    # ---------------------------------------------------------------- frame
    def begin(self, events, dt: float) -> None:
        self.dt, self.time = dt, self.time + dt
        self.mouse = pygame.mouse.get_pos()
        self.clicked = self.rclicked = False
        self.wheel, self.keys, self.typed = 0, [], ""
        self.tip = None
        self.down = pygame.mouse.get_pressed()[0]
        for e in events:
            if e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                self.clicked = True
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 3:
                self.rclicked = True
            elif e.type == pygame.MOUSEWHEEL:
                self.wheel += e.y
            elif e.type == pygame.KEYDOWN:
                self.keys.append(e)
                if e.unicode and e.unicode.isprintable():
                    self.typed += e.unicode
        for k in list(self.flash):
            self.flash[k] -= dt
            if self.flash[k] <= 0:
                del self.flash[k]

    def over(self, rect) -> bool:
        r = pygame.Rect(rect)
        return self.enabled and r.collidepoint(self.mouse) and (self.clip is None or self.clip.collidepoint(self.mouse))

    def _ease(self, key, target: float, speed: float = 9.0) -> float:
        v = self.anim.get(key, 0.0)
        v += (target - v) * min(1.0, self.dt * speed)
        self.anim[key] = v
        return v

    def hover_tip(self, rect, tip: str) -> None:
        if tip and self.over(rect):
            self.tip = tip

    def sound(self, name: str) -> None:
        if self.audio:
            self.audio.play(name)

    # -------------------------------------------------------------- widgets
    def button(self, surf, rect, label: str, kind="secondary", enabled=True, tip=None, icon=None, size=15, key=None) -> bool:
        rect = pygame.Rect(rect)
        k = key or (label, rect.x, rect.y)
        hov = self.over(rect) and enabled
        t = self._ease(k, 1.0 if hov else 0.0)
        pulse = self.flash.get(k, 0) / 0.18
        if not enabled:
            base, border, fg = Pal.PANEL, Pal.LINE, Pal.DIM
        elif kind == "primary":
            base, border, fg = theme.lerp_color(Pal.BURGUNDY, Pal.BURG_HI, t), Pal.GOLD, Pal.OFFWHITE
        elif kind == "danger":
            base, border, fg = theme.lerp_color((70, 24, 28), (110, 34, 38), t), Pal.BAD, Pal.OFFWHITE
        elif kind == "gold":
            base, border, fg = theme.lerp_color(Pal.PANEL_HI, (58, 52, 40), t), Pal.GOLD, Pal.GOLD
        else:
            base, border, fg = theme.lerp_color(Pal.PANEL_HI, (56, 60, 70), t), theme.lerp_color(Pal.LINE, Pal.GOLD_DIM, t), Pal.OFFWHITE
        base = theme.lerp_color(base, (255, 255, 255), min(0.35, pulse * 0.35))
        r = pygame.Rect(rect)
        lift = 0 if (hov and self.down) else 2
        r.y -= int(t)
        pygame.draw.rect(surf, theme.lerp_color(base, (0, 0, 0), 0.45), (r.x, r.y + lift, r.w, r.h))      # chunky pixel "depth" edge
        r.h -= lift
        r.y += (2 - lift)
        pygame.draw.rect(surf, base, r)
        pygame.draw.rect(surf, border, r, 1)
        pygame.draw.line(surf, theme.lerp_color(base, (255, 255, 255), 0.22), (r.x + 1, r.y + 1), (r.right - 2, r.y + 1))
        cx = r.centerx
        if icon:
            theme.icon(surf, icon, (r.x + 16, r.centery), 16, fg)
            cx += 8
        theme.text(surf, label, (cx, r.centery), size, fg, anchor="center")
        if hov and tip:
            self.tip = tip
        elif self.over(rect) and not enabled and tip:
            self.tip = tip
        if hov and self.clicked:
            self.clicked = False
            self.flash[k] = 0.18
            self.sound("click")
            return True
        return False

    def toggle(self, surf, rect, label: str, value: bool) -> bool:
        rect = pygame.Rect(rect)
        theme.text(surf, label, (rect.x, rect.centery), 15, Pal.OFFWHITE, anchor="midleft")
        box = pygame.Rect(rect.right - 46, rect.centery - 11, 46, 22)
        t = self._ease((label, "tg"), 1.0 if value else 0.0, 14)
        pygame.draw.rect(surf, theme.lerp_color(Pal.PANEL_HI, Pal.BURGUNDY, t), box, border_radius=0)
        pygame.draw.rect(surf, Pal.GOLD_DIM if value else Pal.LINE, box, 1, border_radius=0)
        pygame.draw.circle(surf, Pal.GOLD if value else Pal.MUTED, (int(box.x + 11 + 24 * t), box.centery), 8)
        if self.over(box.union(rect)) and self.clicked:
            self.clicked = False
            self.sound("click")
            return not value
        return value

    def slider(self, surf, rect, label: str, value: float) -> float:
        rect = pygame.Rect(rect)
        theme.text(surf, label, (rect.x, rect.y), 15, Pal.OFFWHITE)
        theme.text(surf, f"{int(value * 100)}%", (rect.right, rect.y), 15, Pal.GOLD, anchor="topright")
        track = pygame.Rect(rect.x, rect.y + 28, rect.w, 6)
        pygame.draw.rect(surf, Pal.PANEL_HI, track, border_radius=0)
        pygame.draw.rect(surf, Pal.GOLD_DIM, (track.x, track.y, int(track.w * value), track.h), border_radius=0)
        knob = (int(track.x + track.w * value), track.centery)
        hit = track.inflate(12, 22)
        if self.over(hit) and self.down:
            value = max(0.0, min(1.0, (self.mouse[0] - track.x) / track.w))
        pygame.draw.circle(surf, Pal.GOLD, knob, 9)
        pygame.draw.circle(surf, Pal.INK, knob, 9, 2)
        return value

    def bar(self, surf, rect, frac: float, color=Pal.GOLD, back=Pal.PANEL_HI) -> None:
        rect = pygame.Rect(rect)
        pygame.draw.rect(surf, back, rect, border_radius=0)
        w = int(rect.w * max(0.0, min(1.0, frac)))
        if w > 0:
            pygame.draw.rect(surf, color, (rect.x, rect.y, w, rect.h), border_radius=0)
        pygame.draw.rect(surf, Pal.LINE, rect, 1, border_radius=0)

    def tabs(self, surf, rect, names: list, current: int) -> int:
        rect = pygame.Rect(rect)
        w = rect.w // len(names)
        for i, nm in enumerate(names):
            r = pygame.Rect(rect.x + i * w, rect.y, w, rect.h)
            active = i == current
            hov = self.over(r)
            t = self._ease(("tab", nm), 1.0 if (hov or active) else 0.0)
            theme.text(surf, nm.upper(), r.center, 13, theme.lerp_color(Pal.MUTED, Pal.GOLD if active else Pal.OFFWHITE, t), serif=True, anchor="center")
            if active:
                pygame.draw.line(surf, Pal.GOLD, (r.x + 8, r.bottom - 1), (r.right - 8, r.bottom - 1), 2)
            if hov and self.clicked:
                self.clicked = False
                self.sound("click")
                current = i
        pygame.draw.line(surf, Pal.LINE, (rect.x, rect.bottom), (rect.right, rect.bottom))
        return current

    def text_input(self, surf, key: str, rect, value: str, maxlen=28, digits=False) -> str:
        rect = pygame.Rect(rect)
        focused = self.focus == key
        pygame.draw.rect(surf, Pal.INK, rect, border_radius=0)
        pygame.draw.rect(surf, Pal.GOLD if focused else Pal.LINE, rect, 1, border_radius=0)
        caret = "|" if focused and int(self.time * 2) % 2 == 0 else ""
        theme.text(surf, value + caret, (rect.x + 8, rect.centery), 15, Pal.OFFWHITE, anchor="midleft")
        if self.clicked and self.over(rect):
            self.focus = key
            self.clicked = False
        elif self.clicked and focused:
            self.focus = None
        if focused:
            for e in self.keys:
                if e.key == pygame.K_BACKSPACE:
                    value = value[:-1]
            for ch in self.typed:
                if len(value) < maxlen and (ch.isdigit() or not digits):
                    value += ch
        return value

    # ---------------------------------------------------------------- scroll
    def begin_scroll(self, surf, key: str, rect, content_h: int) -> int:
        rect = pygame.Rect(rect)
        off = self.scroll.get(key, 0)
        max_off = max(0, content_h - rect.h)
        if self.over(rect) and self.wheel:
            off -= self.wheel * 36
        off = max(0, min(max_off, off))
        self.scroll[key] = off
        self._prev_clip = (surf.get_clip(), self.clip)
        surf.set_clip(rect)
        self.clip = rect
        if max_off > 0:
            th = max(24, int(rect.h * rect.h / content_h))
            ty = rect.y + int((rect.h - th) * off / max_off)
            pygame.draw.rect(surf, Pal.LINE, (rect.right - 4, ty, 3, th), border_radius=0)
        return off

    def end_scroll(self, surf) -> None:
        surf.set_clip(self._prev_clip[0])
        self.clip = self._prev_clip[1]

    # ---------------------------------------------------------------- tooltip
    def draw_tooltip(self, surf) -> None:
        if not self.tip:
            return
        lines = theme.wrap(self.tip, 13, 260)
        w = max(theme.font(13).size(l)[0] for l in lines) + 20
        h = len(lines) * 18 + 14
        x = min(self.mouse[0] + 16, surf.get_width() - w - 6)
        y = min(self.mouse[1] + 18, surf.get_height() - h - 6)
        theme.shadowed_panel(surf, (x, y, w, h), alpha=250, accent=False)
        for i, ln in enumerate(lines):
            theme.text(surf, ln, (x + 10, y + 7 + i * 18), 13, Pal.OFFWHITE)
