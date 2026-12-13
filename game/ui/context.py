"""Right-click context menu: details and every available action for whatever you click on the map
(your land, enemy land, free land, an army, or open sea)."""
from __future__ import annotations

import pygame

from game import config as C
from game.config import Pal
from game.core import actions
from game.core.util import fmt
from game.diplomacy import diplomacy as dip
from game.military import army as armymod
from game.ui import theme
from game.world import roads, territory

P = C.CELL_PX


def open_menu(app, pos) -> None:
    s, mv = app.state, app.mapview
    aid = mv.pick_army(*pos)
    wx, wy = mv.to_world(*pos)
    rid = mv.pick_region(*pos)
    lines, acts = [], []
    p = s.player
    A = lambda label, kind, ok, tip, fn: acts.append((label, kind, ok, tip, fn))
    sel = s.armies.get(app.sel_army) if app.sel_army is not None else None
    sel = sel if sel and sel.owner == p.id else None
    if aid >= 0 and aid in s.armies:
        a = s.armies[aid]
        n = s.nations[a.owner]
        title = a.name
        lines = [f"{n.name}", f"{a.manpower:,} soldiers  -  morale {a.morale:.0f}  supplies {a.supplies:.0f}", f"In {s.regions[a.region].name}  -  commander {a.commander.name}"]
        if a.owner == p.id:
            A("Select army", "primary", True, "Select this army.", lambda: (setattr(app, "sel_army", aid), setattr(app, "tab", 1)))
            A("Split in half", "secondary", a.manpower >= 400, "Divide the army.", lambda: app.toast(armymod.split(s, a)[1], "info"))
            A("Merge idle armies here", "secondary", True, "Combine all idle armies in this territory.", lambda: app.toast(f"Merged {armymod.merge_in_region(s, p.id, a.region)} armies.", "info"))
            A("Halt", "secondary", bool(a.path), "Cancel the march.", lambda: a.path.clear())
            A("Disband", "danger", True, "Return soldiers to the population.", lambda: (armymod.disband(s, a), setattr(app, "sel_army", None)))
        else:
            at_war = s.diplo.at_war(p.id, a.owner)
            A("Attack this army (50%)", "danger", at_war, "You must be at war with them." if not at_war else "Send half your troops.", lambda: app.toast(actions.attack(s, p, a.region, 0.5)[1], "info"))
    elif rid >= 0:
        r = s.regions[rid]
        title = r.name
        owner = s.nations[r.owner].name if r.owner is not None else "Unclaimed land"
        lines = [f"{owner}  -  {r.tier_name if r.owner is not None else 'free to settle'}", f"{C.BIOMES[r.biome]['label']}  -  {r.terrain_info['label']}"
                 + ("  -  coast" if r.coastal else "") + ("  -  river" if r.river else "")]
        if r.owner is not None:
            lines.append(f"Population {fmt(r.pop)}  -  stability {r.stability:.0f}")
            if r.houses or r.buildings:
                lines.append(f"{len(r.houses)} houses, {len(r.buildings)} building types, defence {r.level('walls')}")
        if r.resource:
            lines.append(f"Resource: {C.RESOURCES[r.resource]['label']}")
        if r.corpses > 5 or r.graves > 5:
            lines.append(f"The dead: {int(r.corpses):,} unburied, {int(r.graves):,} graves")
        here = [x for x in s.armies_in(rid)]
        if here:
            lines.append(f"{sum(x.manpower for x in here):,} soldiers here")
        A("Inspect", "secondary", True, "Open this territory's panel.", lambda: app.focus_region(rid))
        if sel and sel.region != rid:
            path, cost = armymod.find_path(s, p.id, sel.region, rid)
            A(f"Move {sel.name[:14]} here", "primary", path is not None, "No route." if path is None else f"About {armymod.eta_turns(s, sel, cost)} ticks.",
              lambda: app.toast(armymod.order_move(s, sel, rid)[1], "info"))
        if r.owner is None:
            ok, why = territory.can_claim(s, p, r)
            A("Settle (free)", "primary", ok, why or "Claim this land at no cost.", lambda: app.toast(actions.claim(s, p, r)[1], "good"))
        elif r.owner == p.id:
            A("Develop territory", "primary", True, "Houses, castles, markets, ports and more.", lambda: app.open_city(rid))
            ok, why = armymod.can_recruit(s, p, r, "infantry", 100)
            A("Recruit 100 infantry", "secondary", ok, why or "Train soldiers here.", lambda: app.toast(armymod.recruit(s, p, r, "infantry", 100)[1], "good"))
            for nb in sorted(r.neighbors):
                if s.regions[nb].owner == p.id and len(acts) < 9:
                    okr, whyr = roads.can_build(s, p, rid, nb)
                    A(f"Road to {s.regions[nb].name[:14]} ({roads.cost(s, p, rid, nb):.0f}g)", "secondary", okr, whyr or "Faster marches, supply and trade.", lambda nb=nb: app.toast(roads.build(s, p, rid, nb)[1], "good"))
            if r.level("port"):
                okk, whyk = (p.gold >= C.SHIP_COST, "Needs gold.")
                A("Add guard ship", "secondary", okk, whyk, lambda: app.toast(actions.recruit_ship(s, p, r)[1], "good"))
        else:
            n = s.nations[r.owner]
            at_war = s.diplo.at_war(p.id, r.owner)
            A("Open diplomacy", "gold", True, "Treaties, alliances, peace.", lambda: app.open_diplomacy(r.owner))
            if not at_war:
                ok, why = dip.can_declare_war(s, p.id, r.owner)
                A("Declare war", "danger", ok, why or "Needed before attacking.", lambda: (app.toast(dip.declare_war(s, p.id, r.owner)[1], "war"), app.audio.play("battle")))
            else:
                men = sum(a.manpower for a in s.armies_of(p.id))
                for fr in (0.5, 1.0):
                    A(f"Attack with {int(fr * 100)}%", "danger", men > 0, "Send your troops." if men else "You have no soldiers.", lambda fr=fr: app.toast(actions.attack(s, p, rid, fr)[1], "info"))
                for kind, (label, min_era, gold, hops, *_rest) in C.SPECIALS.items():
                    ok, why = (p.era >= min_era and p.gold >= gold, f"Needs the {C.ERA_NAMES[min_era]} and {gold} gold.")
                    A(f"{label} ({gold}g)", "danger", ok, why, lambda kind=kind: app.toast(actions.special_strike(s, p, kind, rid)[1], "war"))
    else:
        title = "Open sea"
        cx, cy = int(wx // P), int(wy // P)
        near = min(s.regions, key=lambda r: (r.center[0] - cx) ** 2 + (r.center[1] - cy) ** 2)
        d = ((near.center[0] - cx) ** 2 + (near.center[1] - cy) ** 2) ** 0.5
        depth = "shallow coastal water" if d < 5 else "open water" if d < 14 else "deep ocean"
        lines = [depth.capitalize(), f"Nearest land: {near.name} ({d:.0f} cells)", f"Weather: {app.mapview.sky.state}, wind {abs(app.mapview.sky.wind[0]):.0f} knots"]
        A(f"Go to {near.name}", "secondary", True, "Centre the map there.", lambda: app.focus_region(near.id))
        own = [r for r in s.regions_of(p.id) if r.level("port")]
        if own:
            best = min(own, key=lambda r: (r.center[0] - cx) ** 2 + (r.center[1] - cy) ** 2)
            A(f"Add guard ship at {best.name[:12]}", "secondary", p.gold >= C.SHIP_COST, "Ships guard your coast.", lambda: app.toast(actions.recruit_ship(s, p, best)[1], "good"))
        else:
            A("Build a Port to use the sea", "secondary", False, "Ports unlock ships and sea transport (Seafaring).", lambda: None)
    app.ctx = {"pos": pos, "title": title, "lines": lines, "acts": acts, "t": 0.0}


def draw(app, surf) -> None:
    c = app.ctx
    if not c:
        return
    ui = app.ui
    W, H = surf.get_size()
    c["t"] += ui.dt
    w = 300
    lines = []
    for ln in c["lines"]:
        lines += theme.wrap(ln, 12, w - 24)
    h = 46 + len(lines) * 16 + 10 + len(c["acts"]) * 34 + 8
    x = min(c["pos"][0] + 6, W - w - 8)
    y = min(c["pos"][1] + 6, H - h - 8)
    slide = int(8 * max(0.0, 1 - c["t"] / 0.12))
    rect = pygame.Rect(x, y + slide, w, h)
    app.ctx_rect = rect
    theme.shadowed_panel(surf, rect, alpha=250)
    theme.text(surf, c["title"], (x + 12, rect.y + 10), 18, Pal.OFFWHITE, bold=True, shadow=True)
    yy = rect.y + 36
    pygame.draw.line(surf, Pal.GOLD_DIM, (x + 10, yy), (x + w - 10, yy))
    yy += 6
    for ln in lines:
        theme.text(surf, ln, (x + 12, yy), 12, Pal.MUTED)
        yy += 16
    yy += 8
    old = ui.enabled
    for label, kind, ok, tip, fn in c["acts"]:
        if ui.button(surf, (x + 10, yy, w - 20, 30), label, kind, ok, tip=tip, size=13, key=("ctx", label)):
            fn()
            app.ctx = None
            return
        yy += 34
    ui.enabled = old
