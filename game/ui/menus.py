"""Main menu, new-game setup, save slots, settings, pause and end screens."""
from __future__ import annotations

import pygame

from game import config as C
from game import i18n
from game.config import Pal
from game.core import setup
from game.core.util import fmt
from game.save import save as savemod
from game.ui import theme
from game.ui.windows import modal

RES = [(1280, 720), (1600, 900), (1920, 1080)]
UI_SCALES = [0.85, 1.0, 1.2, 1.4]


def _dim(surf, a=120):
    d = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    d.fill((8, 9, 12, a))
    surf.blit(d, (0, 0))


def draw_main(app, surf) -> None:
    W, H = surf.get_size()
    ui = app.ui
    _dim(surf, 150)
    k = min(1.0, app.mode_time / 0.8)
    x = max(80, W // 12)
    y = int(H * 0.2)
    theme.spaced(surf, C.TITLE, (x, y), int(H * 0.1), Pal.OFFWHITE, int(H * 0.012), True, anchor="topleft")
    pygame.draw.line(surf, Pal.GOLD, (x, y + int(H * 0.14)), (x + 160, y + int(H * 0.14)), 2)
    theme.spaced(surf, C.SUBTITLE.upper(), (x, y + int(H * 0.16)), 15, Pal.GOLD, 5, True, anchor="topleft")
    by = y + int(H * 0.26)
    items = [("New Game", "primary", lambda: app.set_mode("NEW_GAME")), ("Load Game", "secondary", lambda: app.open_slots(False, "MAIN_MENU")),
             ("Settings", "secondary", lambda: app.open_settings("MAIN_MENU")), ("Exit", "secondary", app.quit)]
    for i, (label, kind, fn) in enumerate(items):
        off = int((1 - min(1.0, max(0.0, k * 2 - i * 0.2))) * 40)
        if ui.button(surf, (x - off, by + i * 56, 280, 44), label, kind, size=17):
            fn()
    theme.text(surf, f"v{C.VERSION}  -  Python / Pygame", (x, H - 36), 12, Pal.DIM)
    st = app.settings
    if ui.button(surf, (W - 150, 20, 130, 34), "العربية" if st.get("lang", "en") == "en" else "English", "secondary", tip="Language / اللغة", key=("lang_menu",)):
        st["lang"] = "ar" if st.get("lang", "en") == "en" else "en"
        i18n.set_lang(st["lang"])
        theme.reset_fonts()
        app.save_settings()


def draw_newgame(app, surf) -> pygame.Rect:
    W, H = surf.get_size()
    ui = app.ui
    left = pygame.Rect(24, 24, 340, H - 48)
    theme.shadowed_panel(surf, left)
    x, y, w = left.x + 20, left.y + 18, left.w - 40
    theme.text(surf, "New Game", (x, y), 28, Pal.OFFWHITE, serif=True, bold=True)
    y += 44
    theme.text(surf, "YOUR NATION", (x, y), 11, Pal.GOLD_DIM)
    app.nation_name = ui.text_input(surf, "name", (x, y + 18, w, 32), app.nation_name, 28)
    y += 62
    theme.text(surf, "TRIBE COLOUR", (x, y), 11, Pal.GOLD_DIM)
    for i, col in enumerate(C.TRIBE_COLORS):
        r = pygame.Rect(x + (i % 6) * 40, y + 16 + (i // 6) * 28, 34, 24)
        sel = tuple(app.tribe_color) == tuple(col)
        hov = ui.over(r)
        pygame.draw.rect(surf, col, r)
        pygame.draw.rect(surf, Pal.GOLD if sel else (Pal.OFFWHITE if hov else Pal.LINE), r, 3 if sel else 1)
        if hov:
            ui.tip = "Choose your tribe's colour"
            if ui.clicked:
                ui.clicked = False
                app.tribe_color = col
                ui.sound("click")
    y += 78
    theme.text(surf, "WORLD", (x, y), 11, Pal.GOLD_DIM)
    bw = (w - 6) // 2
    for i, (kind, label, tip) in enumerate((("world", "Real World", "The real Earth: real countries, climates and coasts."),
                                            ("random", "New World", "A freshly generated world. Every seed is different."))):
        if ui.button(surf, (x + i * (bw + 6), y + 18, bw, 32), label, "primary" if app.map_kind == kind else "secondary", tip=tip, size=14, key=("kind", kind)):
            if app.map_kind != kind:
                app.regenerate(int(app.seed_text or 1), kind)
    y += 60
    if app.map_kind == "random":
        theme.text(surf, "SEED", (x, y), 11, Pal.GOLD_DIM)
        app.seed_text = ui.text_input(surf, "seed", (x, y + 16, w - 110, 30), app.seed_text, 9, digits=True)
        if ui.button(surf, (x + w - 104, y + 16, 104, 30), "Reroll", "secondary", size=13, tip="Generate a different world."):
            import random as _r
            app.regenerate(_r.randint(1000, 999999), "random")
        y += 56
    app.tutorial_on = ui.toggle(surf, (x, y, w, 28), "Play tutorial first", app.tutorial_on)
    ui.hover_tip(pygame.Rect(x, y, w, 28), "A short guided game on a small island. You can skip it at any time.")
    y += 40
    theme.paragraph(surf, "Click a territory on the map to see its starting conditions, or let fate decide.", (x, y), w, 13, Pal.MUTED)
    y += 56
    if ui.button(surf, (x, y, w, 38), "Random Starting Location", "secondary", icon="star", tip="Pick a random land territory."):
        app.random_start()
    y += 48
    ok = app.start_region is not None
    if ui.button(surf, (x, y, w, 44), "Found Settlement", "primary", ok, icon="crown", size=16, tip=None if ok else "Choose a starting territory first."):
        app.begin_game()
    if ui.button(surf, (x, left.bottom - 56, w, 36), "Back", "secondary"):
        app.set_mode("MAIN_MENU")
    rects = [left]
    if app.start_region is not None:
        r = app.mapdata.regions[app.start_region]
        info = setup.describe_start(r)
        pr = pygame.Rect(W - 372, 24, 348, H - 48)
        rects.append(pr)
        theme.shadowed_panel(surf, pr)
        px, py, pw = pr.x + 20, pr.y + 18, pr.w - 40
        theme.text(surf, r.name, (px, py), 26, Pal.OFFWHITE, serif=True, bold=True)
        py += 38
        theme.text(surf, f"{r.terrain_info['label']}{'  -  Coastal' if r.coastal else ''}{'  -  River' if r.river else ''}", (px, py), 14, Pal.GOLD)
        py += 28
        for lbl, val in (("Population potential", info["potential"]), ("Neighbouring territories", str(len(r.neighbors))), ("Resource", C.RESOURCES[r.resource]["label"] if r.resource else "None")):
            theme.text(surf, lbl, (px, py), 14, Pal.MUTED)
            theme.text(surf, val, (px + pw, py), 14, Pal.OFFWHITE, anchor="topright")
            py += 24
        py += 10
        theme.text(surf, "ADVANTAGES", (px, py), 11, Pal.GOOD)
        py += 20
        for t in info["pros"]:
            py += theme.paragraph(surf, "+ " + t, (px, py), pw, 13, Pal.OFFWHITE)
        py += 10
        theme.text(surf, "DISADVANTAGES", (px, py), 11, Pal.BAD)
        py += 20
        for t in info["cons"]:
            py += theme.paragraph(surf, "- " + t, (px, py), pw, 13, Pal.OFFWHITE)
        py += 12
        theme.text(surf, "NEARBY", (px, py), 11, Pal.GOLD_DIM)
        py += 20
        theme.paragraph(surf, ", ".join(app.mapdata.regions[n].name for n in sorted(r.neighbors)), (px, py), pw, 13, Pal.MUTED)
    return rects


def draw_slots(app, surf) -> None:
    ui = app.ui
    saving = app.slots_save
    rect = modal(app, surf, 700, 470, "Save Game" if saving else "Load Game", "Choose a slot")
    y = rect.y + 90
    for slot in savemod.SLOTS:
        info = savemod.slot_info(slot)
        row = pygame.Rect(rect.x + 24, y, rect.w - 48, 68)
        pygame.draw.rect(surf, Pal.PANEL, row, border_radius=0)
        pygame.draw.rect(surf, Pal.LINE, row, 1, border_radius=0)
        name = "Autosave" if slot == "autosave" else f"Slot {slot[-1]}"
        theme.text(surf, name, (row.x + 16, row.y + 10), 16, Pal.GOLD, serif=True)
        if info is None:
            theme.text(surf, "Empty", (row.x + 16, row.y + 36), 13, Pal.DIM)
        elif "error" in info:
            theme.text(surf, info["error"], (row.x + 16, row.y + 36), 13, Pal.BAD)
        else:
            theme.text(surf, f"{info['nation']}  -  {info['date']}  (turn {info['turn']})  -  {info['regions']} territories", (row.x + 16, row.y + 32), 13, Pal.OFFWHITE)
            theme.text(surf, f"Saved {info['saved']}", (row.x + 16, row.y + 49), 11, Pal.MUTED)
        bx = row.right - 110
        if saving:
            if slot != "autosave" and ui.button(surf, (bx, row.y + 17, 96, 34), "Save", "primary", key=("save", slot)):
                ok, msg = savemod.save_game(app.state, slot)
                app.toast(msg, "good" if ok else "bad")
        else:
            can = info is not None and "error" not in info
            if ui.button(surf, (bx, row.y + 17, 96, 34), "Load", "primary", can, key=("load", slot)):
                app.load_slot(slot)
            if info is not None and ui.button(surf, (bx - 82, row.y + 17, 72, 34), "Delete", "danger", size=12, key=("del", slot)):
                savemod.delete_slot(slot)
        y += 76


def draw_settings(app, surf) -> None:
    ui = app.ui
    st = app.settings
    rect = modal(app, surf, 520, 640, "Settings", "Sound and display")
    x, y, w = rect.x + 36, rect.y + 90, rect.w - 72
    for key, label in (("master", "Master volume"), ("music", "Music volume"), ("sfx", "Sound effects")):
        v = ui.slider(surf, (x, y, w, 40), label, st[key])
        if abs(v - st[key]) > 1e-4:
            st[key] = v
            app.audio.refresh_volume()
        y += 56
    y += 6
    fs = ui.toggle(surf, (x, y, w, 30), "Fullscreen", st["fullscreen"])
    if fs != st["fullscreen"]:
        st["fullscreen"] = fs
        app.apply_display()
    y += 46
    theme.text(surf, "Resolution", (x, y + 8), 15, Pal.OFFWHITE)
    if ui.button(surf, (x + w - 170, y, 170, 34), f"{RES[st['res']][0]} x {RES[st['res']][1]}", "secondary", tip="Click to cycle."):
        st["res"] = (st["res"] + 1) % len(RES)
        app.apply_display()
    y += 50
    theme.text(surf, "UI scale", (x, y + 8), 15, Pal.OFFWHITE)
    if ui.button(surf, (x + w - 170, y, 170, 34), f"{int(100 / UI_SCALES[st['ui']])}%", "secondary", tip="Click to cycle. Larger scale makes text bigger."):
        st["ui"] = (st["ui"] + 1) % len(UI_SCALES)
        app.apply_display()
    y += 50
    theme.text(surf, "Language", (x, y + 8), 15, Pal.OFFWHITE)
    if ui.button(surf, (x + w - 170, y, 170, 34), "العربية" if st.get("lang") == "en" else "English", "secondary", tip="Switch between English and Arabic.", key=("lang",)):
        st["lang"] = "ar" if st.get("lang", "en") == "en" else "en"
        i18n.set_lang(st["lang"])
        theme.reset_fonts()
    y += 50
    if ui.button(surf, (rect.centerx - 80, rect.bottom - 60, 160, 38), "Done", "primary"):
        app.save_settings()
        app.close_modal()


def draw_pause(app, surf) -> None:
    ui = app.ui
    rect = modal(app, surf, 400, 440, "Paused", app.state.player.name)
    y = rect.y + 92
    for label, kind, fn in (("Resume", "primary", app.close_modal), ("Save Game", "secondary", lambda: app.open_slots(True, "PAUSE")),
                            ("Load Game", "secondary", lambda: app.open_slots(False, "PAUSE")), ("Settings", "secondary", lambda: app.open_settings("PAUSE")),
                            ("Main Menu", "secondary", app.to_main_menu), ("Quit to Desktop", "danger", app.quit)):
        if ui.button(surf, (rect.x + 50, y, rect.w - 100, 42), label, kind, size=16):
            fn()
        y += 52


def draw_end(app, surf, won: bool) -> None:
    W, H = surf.get_size()
    ui = app.ui
    go = app.state.game_over
    k = min(1.0, app.mode_time / 1.0)
    d = pygame.Surface((W, H), pygame.SRCALPHA)
    d.fill((6, 6, 9, int(215 * k)))
    surf.blit(d, (0, 0))
    col = Pal.GOLD if won else Pal.BAD
    theme.spaced(surf, "VICTORY" if won else "DEFEAT", (W // 2, int(H * 0.16)), 18, col, 8, True)
    theme.text(surf, go["title"], (W // 2, int(H * 0.22)), 44, Pal.OFFWHITE, serif=True, bold=True, anchor="midtop")
    pygame.draw.line(surf, col, (W // 2 - 90, int(H * 0.22) + 70), (W // 2 + 90, int(H * 0.22) + 70), 2)
    theme.paragraph(surf, go["reason"], (W // 2 - 300, int(H * 0.22) + 92), 600, 17, Pal.MUTED, True)
    s = app.state
    p = s.player
    y = int(H * 0.22) + 200
    for lbl, val in (("Turns survived", str(s.turn - 1)), ("Territories", str(len(s.regions_of(p.id)))), ("Population", fmt(p.stats.get("pop", 0))),
                     ("Technologies", f"{len(p.techs)} / 30"), ("Battles fought", str(sum(1 for b in s.battle_log if p.id in (b['attacker'], b['defender']))))):
        theme.text(surf, lbl, (W // 2 - 140, y), 15, Pal.MUTED)
        theme.text(surf, val, (W // 2 + 140, y), 15, Pal.OFFWHITE, anchor="topright")
        y += 26
    y += 20
    if won and ui.button(surf, (W // 2 - 150, y, 300, 42), "Keep Playing", "secondary", size=16):
        s.game_over = None
        app.set_mode("WORLD_MAP")
        y += 52
    if not won and ui.button(surf, (W // 2 - 150, y, 300, 42), "Load Game", "secondary", size=16):
        app.open_slots(False, "GAME_OVER")
        y += 52
    if ui.button(surf, (W // 2 - 150, y, 300, 42), "Main Menu", "primary", size=16):
        app.to_main_menu()
