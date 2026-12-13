"""Application shell: window, real-time loop, state machine, input and screen routing."""
from __future__ import annotations

import json
import math
import random

import pygame

from game import config as C
from game import i18n
from game.audio import Audio
from game.config import Pal
from game.core import setup, simulation
from game.core.state import GameState
from game.core.util import user_dir
from game.military import army as armymod
from game.save import save as savemod
from game.ui import context, hud, menus, theme, windows
from game.ui.imgui import UI
from game.ui.mapart import MapArt
from game.ui.mapview import MapView
from game.world.mapgen import generate_map

MODAL = {"PAUSE", "DIPLOMACY", "CITY_VIEW", "TECHNOLOGY", "EVENT", "BATTLE", "SAVE_GAME", "LOAD_GAME", "SETTINGS", "PAPER"}
DEFAULT_SETTINGS = {"master": 0.8, "music": 0.5, "sfx": 0.8, "fullscreen": False, "res": 0, "ui": 1, "lang": "en"}


class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption(f"{C.TITLE} - {C.SUBTITLE}")
        self.settings = self._load_settings()
        i18n.set_lang(self.settings.get("lang", "en"))
        self.screen = None
        self.mapview = None
        self.apply_display()
        self.clock = pygame.time.Clock()
        self.audio = Audio(self.settings)
        self.ui = UI(self.audio)
        self.state: GameState | None = None
        self.mode, self.mode_time, self.running = "MAIN_MENU", 0.0, True
        self.seed_text = str(random.randint(1000, 999999))
        self.nation_name = "Republic of Meridia"
        self.tribe_color = C.TRIBE_COLORS[0]
        self.map_kind = "world"
        self.tutorial_on = True
        self.start_region = None
        self.real_pending = None
        self.mapdata = self.art = self.preview = None
        self.regenerate(int(self.seed_text), self.map_kind)
        self.tab, self.right_h = 0, 400
        self.sel_region = self.sel_army = None
        self.move_mode = False
        self.city_region = self.dip_target = -1
        self.dip_tab = 0
        self.dip_msg: list = []
        self.popup = None
        self.toasts: list = []
        self.log_collapsed = False
        self.slots_save = False
        self.modal_return = "WORLD_MAP"
        self.drag, self.was_drag = None, False
        self.speed, self.resume_speed, self.tick_acc = 1, 1, 0.0
        self.hl: dict = {}
        self.ctx = None
        self.ctx_rect = pygame.Rect(0, 0, 0, 0)
        self.frame_rects: list = []
        self.mapview.audio = self.audio
        self.audio.set_music("menu")

    # ------------------------------------------------------------ settings
    def _load_settings(self) -> dict:
        st = dict(DEFAULT_SETTINGS)
        try:
            with open(user_dir("saves") / "settings.json", "r", encoding="utf-8") as fh:
                st.update({k: v for k, v in json.load(fh).items() if k in st})
        except Exception:  # noqa: BLE001
            pass
        return st

    def save_settings(self) -> None:
        try:
            with open(user_dir("saves") / "settings.json", "w", encoding="utf-8") as fh:
                json.dump(self.settings, fh)
        except OSError:
            pass

    def apply_display(self) -> None:
        res = menus.RES[self.settings["res"]]
        sc = menus.UI_SCALES[self.settings["ui"]]
        size = (int(res[0] / sc), int(res[1] / sc))
        flags = pygame.SCALED | (pygame.FULLSCREEN if self.settings["fullscreen"] else 0)
        try:
            self.screen = pygame.display.set_mode(size, flags)
        except pygame.error:
            self.screen = pygame.display.set_mode(size)
        if self.mapview:
            self.mapview.resize(size)
            self.mapview.fit()

    def _splash(self, msg: str) -> None:
        self.screen.fill(Pal.INK)
        W, H = self.screen.get_size()
        theme.spaced(self.screen, C.TITLE, (W // 2, H // 2 - 40), 40, Pal.OFFWHITE, 10, True)
        theme.text(self.screen, msg, (W // 2, H // 2 + 30), 15, Pal.GOLD, anchor="midtop")
        pygame.display.flip()
        pygame.event.pump()

    # --------------------------------------------------------------- worlds
    def regenerate(self, seed: int, kind: str) -> None:
        self._splash("Charting the world...")
        self.map_kind = kind
        self.mapdata = generate_map(seed, kind)
        self.art = MapArt(self.mapdata)
        self.preview = GameState(seed, self.mapdata)
        for r in self.mapdata.regions:
            r.reset_dynamic()
        self.preview.mark_map_changed()
        self.start_region = None
        self.seed_text = str(seed)
        if self.mapview is None:
            self.mapview = MapView(self.art, self.screen.get_size())
        else:
            self.mapview.set_art(self.art)

    def random_start(self) -> None:
        cands = [r.id for r in self.mapdata.regions if len(r.neighbors) >= 2]
        self.start_region = random.choice(cands)
        self.mapview.center_on(*self.art.anchor[self.start_region])

    def begin_game(self) -> None:
        name = self.nation_name.strip() or "Republic of Meridia"
        self.real_pending = (int(self.seed_text or 1), self.map_kind, self.start_region, name, self.tribe_color)
        if self.tutorial_on:
            self._start_tutorial(name)
        else:
            self.start_real_game()

    def _start_tutorial(self, name: str) -> None:
        self._splash("Preparing the practice island...")
        seed = random.randint(1000, 99999)
        md = generate_map(seed, "island")
        art = MapArt(md)
        state = setup.new_game(seed, md, None, name, ai_count=1, tutorial=True, color=self.tribe_color)
        self._enter_game(state, md, art)
        self.toast("Welcome! Follow the tutorial card at the bottom. You can skip it any time.", "good")

    def start_real_game(self) -> None:
        seed, kind, region, name, color = self.real_pending
        self._splash("Founding your nation...")
        if self.mapdata.seed != seed or self.mapdata.kind != kind:
            self.mapdata = generate_map(seed, kind)
            self.art = MapArt(self.mapdata)
        state = setup.new_game(seed, self.mapdata, region, name, color=color)
        self._enter_game(state, self.mapdata, self.art)
        self.toast("Your people look to you. Settle land, raise soldiers, and watch your rivals.", "good")

    def _enter_game(self, state, md, art) -> None:
        self.state = state
        if self.mapview.art is not art:
            self.mapview.set_art(art)
        else:
            self.mapview.composed_ver = -1
        art.composed_ver = -1
        self.mapview.tween = {}
        cap = state.capital_of(state.player_id)
        self.sel_region = cap.id if cap else None
        self.sel_army, self.move_mode, self.tab, self.popup, self.toasts = None, False, 0, None, []
        self.speed, self.resume_speed, self.tick_acc = 1, 1, 0.0
        self.mapview.zoom = self.mapview.target_zoom = max(self.mapview.fit_zoom() * 1.01, 4.0 if md.kind != "world" else 3.0)
        if cap:
            self.mapview.center_on(*art.anchor[cap.id])
        self.set_mode("WORLD_MAP")
        self.audio.set_music("game")

    def load_slot(self, slot: str) -> None:
        self._splash("Loading...")
        state, msg = savemod.load_game(slot, self.mapdata)
        if state is None:
            self.toast(msg, "bad")
            return
        art = self.art if state.map is self.mapdata else MapArt(state.map)
        self._enter_game(state, state.map, art)
        self.toast(msg, "good")

    def to_main_menu(self) -> None:
        self.state = None
        self.mapview.set_art(self.art)
        for r in self.mapdata.regions:
            r.reset_dynamic()
        self.preview.mark_map_changed()
        self.set_mode("MAIN_MENU")
        self.audio.set_music("menu")

    # ------------------------------------------------------------- helpers
    def set_mode(self, mode: str) -> None:
        self.mode, self.mode_time = mode, 0.0
        if mode in ("MAIN_MENU", "NEW_GAME") and self.mapview:
            self.mapview.fit()

    def toast(self, text: str, kind: str = "info") -> None:
        if text:
            self.toasts.append({"text": text, "kind": kind, "age": 0.0, "life": 4.0})

    def focus_region(self, rid: int) -> None:
        self.sel_region, self.tab = rid, 0
        self.mapview.center_on(*self.mapview.art.anchor[rid])

    def open_city(self, rid: int) -> None:
        self.city_region = rid
        self.set_mode("CITY_VIEW")

    def open_diplomacy(self, nid: int | None = None) -> None:
        if nid is not None:
            self.dip_target, self.dip_msg = nid, []
        self.set_mode("DIPLOMACY")

    def open_tech(self) -> None:
        self.set_mode("TECHNOLOGY")

    def open_paper(self) -> None:
        self.state.flag("news")
        self.set_mode("PAPER")

    def open_pause(self) -> None:
        self.set_mode("PAUSE")

    def open_slots(self, saving: bool, back: str) -> None:
        self.slots_save, self.modal_return = saving, back
        self.set_mode("SAVE_GAME" if saving else "LOAD_GAME")

    def open_settings(self, back: str) -> None:
        self.modal_return = back
        self.set_mode("SETTINGS")

    def set_tab(self, t: int) -> None:
        self.tab = t

    def set_speed(self, sp: int) -> None:
        self.speed = sp
        if sp:
            self.resume_speed = sp
        if self.state:
            self.state.flag("speed")

    def close_modal(self) -> None:
        if self.mode in ("EVENT", "BATTLE"):
            return
        if self.mode in ("SAVE_GAME", "LOAD_GAME", "SETTINGS"):
            self.set_mode(self.modal_return)
        else:
            self.set_mode("WORLD_MAP")

    def finish_popup(self) -> None:
        self.set_mode("WORLD_MAP")
        self.speed = self.resume_speed

    def quit(self) -> None:
        self.running = False

    # ---------------------------------------------------------- time flow
    def tick(self) -> None:
        s = self.state
        if not s or s.game_over or s.popups:
            return
        simulation.end_turn(s)
        self.mapview.start_tweens(s)
        fresh = [n for n in s.notes if n.turn == s.turn - 1 and n.kind in ("war", "bad", "good", "diplo", "tech", "event")]
        fresh.sort(key=lambda n: {"war": 0, "bad": 1, "diplo": 2, "good": 3, "tech": 4, "event": 5}[n.kind])
        for n in fresh[:3]:
            self.toast(n.text, n.kind)
        if any(n.kind == "war" for n in fresh):
            self.audio.play("battle")
        elif fresh:
            self.audio.play("notify")
        if self.sel_army is not None and self.sel_army not in s.armies:
            self.sel_army = None
        if s.turn % 20 == 0 and not s.tutorial_mode:
            savemod.save_game(s, "autosave")
        if s.game_over:
            self.set_mode("VICTORY" if s.game_over["won"] else "GAME_OVER")

    end_turn = tick

    def _next_popup(self) -> None:
        s = self.state
        if self.mode == "WORLD_MAP" and s and s.popups and not s.game_over:
            self.popup = s.popups.pop(0)
            self.resume_speed = self.speed or self.resume_speed
            self.speed = 0
            self.audio.play("notify")
            self.set_mode("EVENT" if self.popup["type"] == "event" else "BATTLE")

    # --------------------------------------------------------------- events
    def _handle_events(self, events) -> None:
        for e in events:
            if e.type == pygame.QUIT:
                self.running = False
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                self.drag = [e.pos, False]
            elif e.type == pygame.MOUSEMOTION and self.drag and e.buttons[0]:
                if self.drag[1] or math.hypot(e.pos[0] - self.drag[0][0], e.pos[1] - self.drag[0][1]) > 6:
                    self.drag[1] = True
                    if self.mode in ("WORLD_MAP", "NEW_GAME") and not self._over_ui(self.drag[0]):
                        self.mapview.pan(*e.rel)
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                self.was_drag = bool(self.drag and self.drag[1])
                self.drag = None
            elif e.type == pygame.MOUSEWHEEL and self.mode in ("WORLD_MAP", "NEW_GAME") and not self._over_ui(pygame.mouse.get_pos()):
                self.mapview.zoom_at(*pygame.mouse.get_pos(), 1.5 if e.y > 0 else 0.6)
            elif e.type == pygame.KEYDOWN:
                self._key(e)

    def _key(self, e) -> None:
        if self.ui.focus:
            if e.key in (pygame.K_RETURN, pygame.K_ESCAPE):
                self.ui.focus = None
            return
        k, m = e.key, self.mode
        if m == "WORLD_MAP" and self.state:
            if k in (pygame.K_SPACE, pygame.K_RETURN):
                self.set_speed(0 if self.speed else self.resume_speed or 1)
            elif k == pygame.K_1:
                self.set_speed(1)
            elif k == pygame.K_2:
                self.set_speed(2)
            elif k == pygame.K_3:
                self.set_speed(4)
            elif k == pygame.K_ESCAPE:
                if self.ctx:
                    self.ctx = None
                elif self.move_mode:
                    self.move_mode = False
                else:
                    self.open_pause()
            elif k == pygame.K_d:
                self.open_diplomacy()
            elif k == pygame.K_t:
                self.open_tech()
            elif k == pygame.K_n:
                self.open_paper()
            elif k == pygame.K_a:
                self.tab = 1
            elif k == pygame.K_e:
                self.tab = 2
            elif k == pygame.K_F5:
                ok, msg = savemod.save_game(self.state, "slot1")
                self.toast("Quicksaved to slot 1." if ok else msg, "good" if ok else "bad")
            elif k == pygame.K_TAB:
                mine = sorted(self.state.armies_of(self.state.player_id), key=lambda a: a.id)
                if mine:
                    ids = [a.id for a in mine]
                    nxt = ids[(ids.index(self.sel_army) + 1) % len(ids)] if self.sel_army in ids else ids[0]
                    self.sel_army, self.tab = nxt, 1
                    self.mapview.center_on(*self.mapview.art.anchor[self.state.armies[nxt].region])
            elif k in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.mapview.zoom_at(self.screen.get_width() / 2, self.screen.get_height() / 2, 1.5)
            elif k in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.mapview.zoom_at(self.screen.get_width() / 2, self.screen.get_height() / 2, 0.6)
        elif k == pygame.K_ESCAPE:
            if m == "NEW_GAME":
                self.set_mode("MAIN_MENU")
            elif m in MODAL:
                self.close_modal()

    def _over_ui(self, pos) -> bool:
        return any(r.collidepoint(pos) for r in self.frame_rects)

    # --------------------------------------------------------------- update
    def update(self, dt: float) -> None:
        self.mode_time += dt
        for t in self.toasts:
            t["age"] += dt
        self.toasts = [t for t in self.toasts if t["age"] < t["life"]]
        st = self.state if (self.state and self.mode not in ("MAIN_MENU", "NEW_GAME")) else self.preview
        if self.mode == "WORLD_MAP" and self.state:
            if self.speed and not self.state.popups:
                self.tick_acc += dt * self.speed
                n = 0
                while self.tick_acc >= C.TICK_SECONDS and n < 4:
                    self.tick_acc -= C.TICK_SECONDS
                    self.tick()
                    n += 1
            keys = pygame.key.get_pressed()
            if not self.ui.focus:
                dx = keys[pygame.K_LEFT] - keys[pygame.K_RIGHT]
                dy = keys[pygame.K_UP] - keys[pygame.K_DOWN]
                if dx or dy:
                    self.mapview.pan(dx * 600 * dt, dy * 600 * dt)
        over = self._over_ui(self.ui.mouse) or self.mode in ("PAUSE", "DIPLOMACY", "CITY_VIEW", "TECHNOLOGY", "EVENT", "BATTLE", "PAPER", "SAVE_GAME", "LOAD_GAME", "SETTINGS")
        self.mapview.update(dt, st, self.ui.mouse, over)
        if self.audio.ok and int(self.ui.time * 2) % 6 == 0:
            self.audio.set_weather(self.mapview.sky.inten, self.mapview.sky.state == "storm")
        self._next_popup()

    # ----------------------------------------------------------------- draw
    def _region_tip(self, st, rid: int) -> str:
        r = st.regions[rid]
        lines = [f"{r.name}  ({C.BIOMES[r.biome]['label']}, {r.terrain_info['label']})"]
        if r.owner is None:
            lines.append("Unclaimed land")
        else:
            lines.append(f"{st.owner_name(rid)}  -  {r.tier_name}")
            lines.append(f"Population {int(r.pop):,}   Stability {r.stability:.0f}")
        if r.resource:
            lines.append(f"Resource: {C.RESOURCES[r.resource]['label']}")
        return "\n".join(lines)

    def draw(self) -> None:
        s, ui, mode = self.screen, self.ui, self.mode
        W, H = s.get_size()
        self.frame_rects, self.hl = [], {}
        in_game = self.state is not None and mode not in ("MAIN_MENU", "NEW_GAME") and not (mode in ("LOAD_GAME", "SETTINGS") and self.modal_return == "MAIN_MENU")
        st = self.state if in_game else self.preview
        hover = None
        if mode in ("WORLD_MAP", "NEW_GAME") and not self._over_ui(ui.mouse):
            hover = self.mapview.pick_region(*ui.mouse)
        sel = self.sel_region if in_game else self.start_region
        preview_path = self._preview_path(hover) if in_game else None
        self.mapview.draw(s, st, sel if (in_game or mode == "NEW_GAME") else None, hover if mode in ("WORLD_MAP", "NEW_GAME") else None,
                          self.sel_army if in_game else None, preview_path, ui.time, show_labels=True)
        if in_game:
            modal_open = mode in MODAL or mode in ("GAME_OVER", "VICTORY")
            ui.enabled = not modal_open
            hud.draw_topbar(self, s)
            right = hud.draw_right(self, s)
            hud.draw_bottom(self, s)
            hud.draw_log(self, s)
            hud.draw_ticker(self, s)
            hud.draw_toasts(self, s)
            self.frame_rects = ([self.ctx_rect] if self.ctx else []) + [pygame.Rect(0, 0, W, 50), right, pygame.Rect(0, H - 48, W, 48),
                                pygame.Rect(10, H - 46 - 8 - (26 if self.log_collapsed else 148), 400, 26 if self.log_collapsed else 148),
                                pygame.Rect(W // 2 - 260, 54, 520, 24)]
            if st.tutorial_mode:
                self.frame_rects += [pygame.Rect(W // 2 - 280, H - 46 - 8 - 112, 560, 112), pygame.Rect(W - 510, 54, 160, 28)]
                self._tutorial_glow(st)
            hud.draw_tutorial(self, s)
            ui.enabled = True
            if self.state is None:
                return
            if mode == "WORLD_MAP":
                self._map_input(hover)
                self._map_tooltips(st, hover)
        if mode == "MAIN_MENU" or (mode in ("LOAD_GAME", "SETTINGS") and not in_game):
            menus.draw_main(self, s)
        if mode == "NEW_GAME":
            self.frame_rects = menus.draw_newgame(self, s)
            self._newgame_input(hover)
            self._map_tooltips(st, hover)
        draws = {"CITY_VIEW": windows.draw_city, "DIPLOMACY": windows.draw_diplomacy, "TECHNOLOGY": windows.draw_tech, "PAPER": windows.draw_paper,
                 "PAUSE": menus.draw_pause, "SAVE_GAME": menus.draw_slots, "LOAD_GAME": menus.draw_slots, "SETTINGS": menus.draw_settings}
        if mode in draws:
            draws[mode](self, s)
        elif mode == "EVENT" and self.popup:
            windows.draw_event(self, s)
        elif mode == "BATTLE" and self.popup:
            windows.draw_battle(self, s)
        elif mode == "GAME_OVER":
            menus.draw_end(self, s, False)
        elif mode == "VICTORY":
            menus.draw_end(self, s, True)
        ui.draw_tooltip(s)

    def _tutorial_glow(self, st) -> None:
        from game import tutorial
        idx = tutorial.current(st, self)
        if idx >= len(tutorial.STEPS):
            return
        sid = tutorial.STEPS[idx][0]
        p = st.player
        targets = []
        if sid == "select":
            cap = st.capital_of(p.id)
            targets = [cap.id] if cap else []
        elif sid == "claim":
            targets = [n for r in st.regions_of(p.id) for n in r.neighbors if st.regions[n].owner is None][:3]
        elif sid in ("attack", "capture"):
            targets = [r.id for e in st.diplo.enemies(p.id) for r in st.regions_of(e)][:3]
        pulse = 1 + int(self.ui.time * 3) % 2
        for rid in targets:
            self.mapview._outline(self.screen, rid, Pal.GOLD, pulse + 1)

    def _map_tooltips(self, st, hover) -> None:
        ui = self.ui
        if self._over_ui(ui.mouse) or ui.tip:
            return
        for rect, text in getattr(self.mapview, "hit_items", []):
            if rect.collidepoint(ui.mouse):
                ui.tip = text
                return
        ent = self.mapview.pick_entity(*ui.mouse) if self.mode in ("WORLD_MAP", "NEW_GAME") else None
        if ent and self.mapview.zoom >= 2:
            ui.tip = ent[0] + "\n(click to startle)"
            self._entity = ent
        else:
            self._entity = None
            if hover is not None and hover >= 0:
                ui.tip = self._region_tip(st, hover)

    def _preview_path(self, hover):
        s = self.state
        if self.sel_army is None or self.sel_army not in s.armies or hover is None or hover < 0:
            return None
        a = s.armies[self.sel_army]
        if a.owner != s.player_id or hover == a.region:
            return None
        path, cost = armymod.find_path(s, a.owner, a.region, hover)
        if path is None:
            return None
        self.ui.tip = f"March to {s.regions[hover].name}: about {armymod.eta_turns(s, a, cost)} ticks"
        return [a.region] + path

    def _click_entity(self) -> bool:
        ent = getattr(self, "_entity", None)
        if ent:
            self.mapview.ambient.startle(ent[1], ent[2])
            return True
        return False

    def _map_input(self, hover) -> None:
        ui, s = self.ui, self.state
        over = self._over_ui(ui.mouse)
        if self.ctx:
            context.draw(self, self.screen)
            if self.ctx and ui.clicked:
                self.ctx = None
            return
        if ui.clicked and not over and not self.was_drag:
            ui.clicked = False
            aid = self.mapview.pick_army(*ui.mouse)
            if self.move_mode and self.sel_army in s.armies and hover is not None and hover >= 0:
                ok, msg = armymod.order_move(s, s.armies[self.sel_army], hover)
                self.toast(msg, "info" if ok else "bad")
                self.move_mode = False
            elif aid >= 0:
                self.sel_army = aid
                if s.armies[aid].owner == s.player_id:
                    self.tab = 1
                else:
                    self.sel_region, self.tab = s.armies[aid].region, 0
            elif self._click_entity():
                pass
            elif hover is not None and hover >= 0:
                self.sel_region, self.tab = hover, 0
                s.flag("select")
                ui.sound("click")
            else:
                self.sel_region = None
        elif ui.clicked and self.was_drag:
            ui.clicked = False
        if ui.rclicked and not over:
            context.open_menu(self, ui.mouse)
        self.was_drag = False

    def _newgame_input(self, hover) -> None:
        ui = self.ui
        if ui.clicked and not self._over_ui(ui.mouse) and not self.was_drag:
            ui.clicked = False
            if not self._click_entity() and hover is not None and hover >= 0:
                self.start_region = hover
        if self.was_drag:
            ui.clicked = False
        self.was_drag = False

    # ------------------------------------------------------------------ run
    def run(self, max_frames: int | None = None) -> None:
        frames = 0
        while self.running:
            dt = min(self.clock.tick(60) / 1000.0, 0.05)
            events = pygame.event.get()
            self._handle_events(events)
            self.ui.begin(events, dt)
            self.update(dt)
            self.draw()
            pygame.display.flip()
            frames += 1
            if max_frames and frames >= max_frames:
                break
        pygame.quit()
