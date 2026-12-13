"""Modal windows: city view, diplomacy, technology, events and battle reports."""
from __future__ import annotations

import pygame

from game import config as C
from game.config import Pal
from game.core import actions, data
from game.core.util import compact, fmt, signed
from game.diplomacy import diplomacy as dip
from game.economy import economy, stability
from game import press
from game.events import events as evmod
from game.military import army as armymod
from game.military import eras, logistics, strength
from game.technology import tech
from game.ui import theme
from game.ui import sprites as S
from game.ui.hud import dip_power_line, stab_color
from game.world import roads


def modal(app, surf, w, h, title, subtitle="") -> pygame.Rect:
    W, H = surf.get_size()
    dim = pygame.Surface((W, H), pygame.SRCALPHA)
    dim.fill((6, 7, 10, 170))
    surf.blit(dim, (0, 0))
    k = min(1.0, app.mode_time / 0.18)
    rect = pygame.Rect(0, 0, w, h)
    rect.center = (W // 2, H // 2 + int(14 * (1 - k)))
    theme.shadowed_panel(surf, rect, alpha=250)
    theme.text(surf, title, (rect.x + 24, rect.y + 16), 24, Pal.OFFWHITE, serif=True, bold=True)
    if subtitle:
        theme.text(surf, subtitle, (rect.x + 26, rect.y + 48), 13, Pal.GOLD)
    if app.ui.button(surf, (rect.right - 44, rect.y + 12, 32, 30), "X", "secondary", tip="Close (Esc)", size=14):
        app.close_modal()
    pygame.draw.line(surf, Pal.LINE, (rect.x + 20, rect.y + 70), (rect.right - 20, rect.y + 70))
    return rect


# ================================================================ city view
def draw_city(app, surf) -> None:
    s, ui = app.state, app.ui
    p = s.player
    r = s.regions[app.city_region]
    rect = modal(app, surf, 1080, 640, r.name, f"{r.tier_name}  -  {r.terrain_info['label']}  -  {C.BIOMES[r.biome]['label']}  -  plots {r.plots_used}/{r.slots}")
    x, y, w = rect.x + 24, rect.y + 84, 250
    rep = economy.region_report(s, r)
    theme.text(surf, "TERRITORY", (x, y), 11, Pal.GOLD_DIM)
    y += 20
    for lbl, val, col in (("Population", f"{fmt(r.pop)} / {fmt(rep['cap'])}", Pal.OFFWHITE), ("Food", signed(rep["food"]), Pal.GOOD if rep["food"] >= 0 else Pal.BAD),
                          ("Income", f"{rep['tax'] + rep['trade']:.1f}", Pal.GOLD), ("Production", f"{rep['prod']:.1f}", Pal.OFFWHITE), ("Fortification", f"{rep['fort']:.0f}", Pal.OFFWHITE),
                          ("Troop capacity", f"{fmt(economy.troop_cap(s, p.id))}", Pal.OFFWHITE)):
        theme.text(surf, lbl, (x, y), 14, Pal.MUTED)
        theme.text(surf, val, (x + w, y), 14, col, anchor="topright")
        y += 22
    ui.hover_tip(pygame.Rect(x, y - 22, w, 22), "Houses and castles across your empire hold your soldiers. More of them, more troops.")
    y += 8
    theme.text(surf, "STABILITY", (x, y), 11, Pal.GOLD_DIM)
    theme.text(surf, f"{r.stability:.0f} {stability.label(r.stability)}", (x + w, y), 13, stab_color(r.stability), anchor="topright")
    y += 20
    for lbl, v in stability.breakdown(s, r, p):
        theme.text(surf, lbl, (x, y), 12, Pal.MUTED)
        theme.text(surf, f"{v:+.0f}", (x + w, y), 12, Pal.GOOD if v > 0 else Pal.BAD if v < 0 else Pal.MUTED, anchor="topright")
        y += 17
    if r.corpses > 5 or r.graves > 5:
        y += 8
        theme.text(surf, "AFTERMATH", (x, y), 11, Pal.GOLD_DIM)
        y += 18
        theme.text(surf, f"Unburied dead: {int(r.corpses):,}", (x, y), 12, Pal.BAD if r.corpses > 150 else Pal.MUTED)
        y += 16
        theme.text(surf, f"Graves: {int(r.graves):,}", (x, y), 12, Pal.MUTED)
        ui.hover_tip(pygame.Rect(x, y - 16, w, 32), "The fallen are buried slowly; coastal lands push some out to sea. Many unburied dead cause disease and unrest.")
        y += 16
    if r.tier < len(C.TIER_NAMES) - 1:
        y += 8
        theme.text(surf, f"NEXT: {C.TIER_NAMES[r.tier + 1].upper()}", (x, y), 11, Pal.GOLD_DIM)
        y += 18
        needs = economy.next_tier_needs(r, p)
        for n in needs or ["All requirements met."]:
            theme.text(surf, n, (x, y), 12, Pal.WARN if needs else Pal.GOOD)
            y += 17
    # ---- middle: houses + buildings (scrolling)
    bx, by, bw, bh = rect.x + 300, rect.y + 84, 450, rect.h - 100
    ox = ui.begin_scroll(surf, "citymid", (bx, by, bw, bh), 160 + 48 * len(data.buildings()) + 40 * max(1, len(r.houses)))
    yy = by - ox
    theme.text(surf, f"HOUSES ({len(r.houses)})  -  each one holds {C.HOUSE_TROOPS}+ troops per level", (bx, yy), 11, Pal.GOLD_DIM)
    yy += 20
    for i, hl in enumerate(r.houses):
        row = pygame.Rect(bx, yy, bw - 12, 36)
        pygame.draw.rect(surf, Pal.PANEL_HI, row)
        pygame.draw.rect(surf, Pal.LINE, row, 1)
        img = S.scaled(S.house(p.era, hl, p.color), 1)
        surf.blit(img, img.get_rect(midleft=(bx + 6, yy + 18)).clamp(row))
        theme.text(surf, f"House {i + 1}  -  level {hl}/{C.HOUSE_MAX_LEVEL}", (bx + 56, yy + 10), 14, Pal.OFFWHITE)
        ok, why = actions.can_build(s, p, r, "house", i)
        gold, mat = economy.house_cost(hl)
        lbl = "Max" if hl >= C.HOUSE_MAX_LEVEL else f"Upgrade {gold}g"
        if ui.button(surf, (row.right - 130, yy + 4, 124, 28), lbl, "primary" if ok else "secondary", ok, tip=why or f"Level {hl + 1}: bigger, better house. {gold} gold, {mat} materials.", size=12, key=("hu", i)):
            app.toast(actions.build(s, p, r, "house", i)[1], "good")
        yy += 40
    ok, why = actions.can_build(s, p, r, "house", len(r.houses))
    gold, mat = economy.house_cost(0)
    if ui.button(surf, (bx, yy, bw - 12, 32), f"+ Build a new house ({gold}g {mat}m)", "gold", ok, tip=why or "Add another house: it raises troop capacity and population room.", size=13):
        app.toast(actions.build(s, p, r, "house", len(r.houses))[1], "good")
    yy += 46
    theme.text(surf, "BUILDINGS", (bx, yy), 11, Pal.GOLD_DIM)
    yy += 20
    unlocked = tech.unlocked_buildings(p)
    for bid, d in data.buildings().items():
        lvl = r.level(bid)
        row = pygame.Rect(bx, yy, bw - 12, 44)
        pygame.draw.rect(surf, Pal.PANEL_HI if lvl else Pal.PANEL, row)
        pygame.draw.rect(surf, Pal.LINE, row, 1)
        theme.icon(surf, d["icon"], (bx + 20, yy + 22), 20, Pal.GOLD if lvl else Pal.DIM)
        theme.text(surf, f"{d['label']}  {lvl}/{d['max']}", (bx + 40, yy + 5), 14, Pal.OFFWHITE)
        theme.text(surf, d["desc"][:70], (bx + 40, yy + 24), 11, Pal.MUTED)
        ok, why = actions.can_build(s, p, r, bid)
        gold, mat = economy.building_cost(bid, lvl)
        label = "Locked" if bid not in unlocked else ("Max" if lvl >= d["max"] else f"{gold}g {mat}m")
        if ui.button(surf, (row.right - 98, yy + 7, 92, 30), label, "primary" if ok else "secondary", ok, tip=why or f"{'Upgrade' if lvl else 'Build'} {d['label']}: {gold} gold, {mat} materials.", size=12, key=("b", bid)):
            app.toast(actions.build(s, p, r, bid)[1], "good")
        yy += 48
    if r.queue:
        lbl = "House" if r.queue["building"] == "house" else data.buildings()[r.queue["building"]]["label"]
        theme.text(surf, f"Under construction: {lbl} {r.queue['progress']:.0f}/{r.queue['turns']}", (bx, yy + 2), 13, Pal.GOLD)
    ui.end_scroll(surf)
    # ---- right: recruitment, fleet, roads
    rx, ry, rw = rect.right - 300, rect.y + 84, 276
    theme.text(surf, "RECRUITMENT", (rx, ry), 11, Pal.GOLD_DIM)
    cap = economy.recruit_cap(r, p)
    theme.text(surf, f"{int(r.recruited_this_turn)}/{int(cap)} this tick", (rx + rw, ry), 11, Pal.MUTED, anchor="topright")
    ui.hover_tip(pygame.Rect(rx, ry, rw, 16), "Castles raise how many men a region can train each tick.")
    ry += 20
    for u, d in data.units().items():
        pygame.draw.rect(surf, Pal.PANEL, (rx, ry, rw, 52))
        pygame.draw.rect(surf, Pal.LINE, (rx, ry, rw, 52), 1)
        img = S.scaled(S.soldier(u, p.era, p.color, 0), 1)
        surf.blit(img, (rx + 4, ry + 14))
        cm = eras.cost_mult(p)
        theme.text(surf, eras.unit_label(p, u), (rx + 30, ry + 5), 13, Pal.OFFWHITE)
        theme.text(surf, f"{d['cost'] * cm:.0f}g" + (f" {d['mat'] * cm:.0f}m" if d["mat"] else ""), (rx + 30, ry + 30), 12, Pal.GOLD)
        ui.hover_tip(pygame.Rect(rx, ry, rw, 20), d["desc"] + (f" Requires {C.RESOURCES[d['requires']]['label']}." if d["requires"] else ""))
        for i, cnt in enumerate((100, 500)):
            ok, why = armymod.can_recruit(s, p, r, u, cnt)
            if ui.button(surf, (rx + 110 + i * 82, ry + 10, 76, 32), f"+{cnt}", "primary" if ok else "secondary", ok, tip=why or f"Recruit {cnt} men.", size=13, key=(u, cnt)):
                app.toast(armymod.recruit(s, p, r, u, cnt)[1], "good")
        ry += 56
    pygame.draw.rect(surf, Pal.PANEL, (rx, ry, rw, 44))
    pygame.draw.rect(surf, Pal.LINE, (rx, ry, rw, 44), 1)
    img = S.scaled(S.ship(p.era, p.color, 0), 1)
    surf.blit(img, (rx + 4, ry + 8))
    theme.text(surf, f"Guard ships: {r.fleet}", (rx + 36, ry + 6), 13, Pal.OFFWHITE)
    ok, why = actions.recruit_ship(s, p, r) if False else (True, "")
    can = r.level("port") >= 1 and r.fleet < 3 + 2 * r.level("port") and p.gold >= C.SHIP_COST * eras.cost_mult(p)
    if ui.button(surf, (rx + 150, ry + 6, 120, 32), f"+ Ship {C.SHIP_COST * eras.cost_mult(p):.0f}g", "primary" if can else "secondary", can,
                 tip="Needs a Port. Ships patrol the coast, strengthen its defence and protect trade." if not can else "Station another ship to guard this coast.", size=12):
        app.toast(actions.recruit_ship(s, p, r)[1], "good")
    ry += 56
    theme.text(surf, "ROADS", (rx, ry), 11, Pal.GOLD_DIM)
    ry += 18
    for nb in sorted(r.neighbors):
        nr = s.regions[nb]
        if nr.owner != p.id:
            continue
        lv = s.roads.get(roads.key(r.id, nb), 0)
        ok, why = roads.can_build(s, p, r.id, nb)
        if ui.button(surf, (rx, ry, rw, 28), f"{nr.name[:16]}  lvl {lv}  +{roads.cost(s, p, r.id, nb):.0f}g", "primary" if ok else "secondary", ok, tip=why or "Better roads: faster marches, better supply, richer trade, quicker recruiting.", size=12, key=("rd", nb)):
            app.toast(roads.build(s, p, r.id, nb)[1], "good")
        ry += 32
        if ry > rect.bottom - 40:
            break


# ============================================================== diplomacy
def draw_diplomacy(app, surf) -> None:
    s, ui = app.state, app.ui
    p = s.player
    rect = modal(app, surf, 1000, 620, "Diplomacy", "Courts, treaties and the balance of power")
    app.dip_tab = ui.tabs(surf, (rect.x + 24, rect.y + 78, 300, 28), ["Nations", f"Proposals ({len(s.proposals)})"], app.dip_tab)
    x, y = rect.x + 24, rect.y + 116
    others = [n for n in s.alive_nations() if n.id != p.id]
    nb = s.foreign_neighbors(p.id)
    others.sort(key=lambda n: (n.id not in nb, n.id))
    if app.dip_tab == 1:
        _proposals(app, surf, rect)
        return
    list_h = rect.h - 150
    off = ui.begin_scroll(surf, "diplist", (x, y, 300, list_h), len(others) * 54)
    yy = y - off
    for n in others:
        row = pygame.Rect(x, yy, 292, 48)
        sel = n.id == app.dip_target
        hov = ui.over(row)
        pygame.draw.rect(surf, Pal.PANEL_HI if (sel or hov) else Pal.PANEL, row, border_radius=0)
        pygame.draw.rect(surf, Pal.GOLD if sel else Pal.LINE, row, 1, border_radius=0)
        theme.emblem(surf, n.id, (x + 18, yy + 24), 8, n.color)
        theme.text(surf, n.name, (x + 36, yy + 6), 14, Pal.OFFWHITE)
        att = s.diplo.attitude(p.id, n.id)
        theme.text(surf, f"{att}{'  - neighbour' if n.id in nb else ''}", (x + 36, yy + 26), 12, Pal.BAD if att in ("At war", "Hostile") else Pal.GOOD if att == "Friendly" else Pal.MUTED)
        if hov and ui.clicked:
            ui.clicked = False
            app.dip_target = n.id
            app.dip_msg = []
        yy += 54
    ui.end_scroll(surf)
    if app.dip_target not in s.nations or not s.nations[app.dip_target].alive or app.dip_target == p.id:
        app.dip_target = others[0].id if others else -1
    if app.dip_target < 0:
        return
    _nation_detail(app, surf, pygame.Rect(rect.x + 346, rect.y + 84, rect.w - 370, rect.h - 100))


def _nation_detail(app, surf, area) -> None:
    s, ui = app.state, app.ui
    p = s.player
    t = s.nations[app.dip_target]
    x, y, w = area.x, area.y, area.w
    theme.emblem(surf, t.id, (x + 12, y + 16), 10, t.color)
    theme.text(surf, t.name, (x + 34, y), 22, Pal.OFFWHITE, serif=True, bold=True)
    theme.text(surf, f"{t.personality.title()} temperament  -  {len(s.regions_of(t.id))} territories", (x + 34, y + 28), 13, Pal.GOLD)
    pl = dip_power_line(s, p.id, t.id)
    theme.text(surf, pl[0], (x + w, y + 8), 14, pl[1], anchor="topright")
    ui.hover_tip(pygame.Rect(x + w - 120, y, 120, 24), "Their overall power relative to yours.")
    y += 58
    d = s.diplo
    op = d.get(t.id, p.id)
    status = []
    if d.at_war(p.id, t.id):
        status.append("AT WAR")
    if d.allied(p.id, t.id):
        status.append("Allied")
    if dip.pair(p.id, t.id) in d.trade:
        status.append("Trade agreement")
    if d.has_nap(s, p.id, t.id):
        status.append("Non-aggression pact")
    if d.has_truce(s, p.id, t.id):
        status.append("Truce")
    theme.text(surf, "  |  ".join(status) or "No treaties", (x, y), 13, Pal.BAD if "AT WAR" in status else Pal.MUTED)
    y += 24
    theme.text(surf, f"Their opinion of you: {d.attitude(p.id, t.id)} ({op:+.0f})", (x, y), 14, Pal.OFFWHITE)
    y += 22
    ui.bar(surf, (x, y, 250, 8), (op + 100) / 200, Pal.GOOD if op > 0 else Pal.BAD)
    y += 18
    theme.text(surf, "WHY THEY FEEL THIS WAY", (x, y), 11, Pal.GOLD_DIM)
    y += 18
    mods = dip.opinion_modifiers(s, t.id, p.id)
    for lbl, v in mods[:7] or [("No strong feelings", 0)]:
        theme.text(surf, lbl, (x, y), 12, Pal.MUTED)
        theme.text(surf, f"{v:+.0f}", (x + 330, y), 12, Pal.GOOD if v > 0 else Pal.BAD if v < 0 else Pal.MUTED, anchor="topright")
        y += 17
    # ---- actions
    ax = x + 370
    ay = area.y + 100
    aw = w - 370
    theme.text(surf, "ACTIONS", (ax, ay - 22), 11, Pal.GOLD_DIM)
    war = d.at_war(p.id, t.id)
    def act(label, kind, enabled, tip, fn, ic=None):
        nonlocal ay
        if ui.button(surf, (ax, ay, aw, 32), label, kind, enabled, tip=tip, icon=ic, size=13):
            fn()
        ay += 38
    def treaty(kind):
        ok, msg = dip.propose(s, p.id, t.id, kind)
        app.dip_msg = [msg]
        app.toast(msg, "good" if ok else "bad")
        app.audio.play("notify" if ok else "click")
    act("Propose Alliance", "gold", not war and not d.allied(p.id, t.id), "Allies join defensive wars and trust each other. Needs good relations.", lambda: treaty("alliance"))
    act("Propose Trade Agreement", "secondary", not war and dip.pair(p.id, t.id) not in d.trade, "Both nations earn extra income from markets and ports.", lambda: treaty("trade"))
    act("Propose Non-Aggression Pact", "secondary", not war and not d.has_nap(s, p.id, t.id), f"{C.NAP_TURNS} turns of safety. Breaking it brings infamy.", lambda: treaty("nap"))
    act("Send Gift (50 gold)", "secondary", not war, "Improves their opinion for a while.", lambda: app.toast(dip.gift(s, p.id, t.id)[1], "good"))
    if d.allied(p.id, t.id):
        act("Dissolve Alliance", "danger", True, "Their opinion of you falls.", lambda: dip.break_alliance(s, p.id, t.id))
    ok, why = dip.can_declare_war(s, p.id, t.id)
    if not war:
        cs = " Breaks your pact: infamy!" if d.has_nap(s, p.id, t.id) else ""
        act("Declare War", "danger", ok, (why or "War brings casualties, war exhaustion and diplomatic consequences. Aggression raises your infamy.") + cs, lambda: _confirm_war(app, t.id), "war")
    # peace
    if war:
        _peace_panel(app, surf, pygame.Rect(x, y + 6, w, area.bottom - y - 6), t)
    elif app.dip_msg:
        yy = y + 8
        for line in app.dip_msg:
            yy += theme.paragraph(surf, line, (x, yy), w - 20, 13, Pal.WARN)


def _confirm_war(app, tid) -> None:
    ok, msg = dip.declare_war(app.state, app.state.player_id, tid)
    app.toast(msg, "war" if ok else "bad")
    app.audio.play("battle")


def _peace_panel(app, surf, area, t) -> None:
    s, ui = app.state, app.ui
    p = s.player
    sm = dip.war_summary(s, p.id, t.id)
    theme.text(surf, "THE WAR", (area.x, area.y), 11, Pal.GOLD_DIM)
    y = area.y + 18
    theme.text(surf, f"{sm['turns']} turns  -  territories taken: you {sm['captured_a']}, them {sm['captured_b']}  -  battles won: you {sm['wins_a']}, them {sm['wins_b']}", (area.x, y), 12, Pal.MUTED)
    y += 22
    theme.text(surf, f"War exhaustion: you {p.war_exhaustion:.0f}, them {t.war_exhaustion:.0f}", (area.x, y), 12, Pal.MUTED)
    y += 26
    def try_peace(demand):
        ok, reasons = dip.peace_willingness(s, t.id, p.id, demand)
        if ok:
            dip.make_peace(s, p.id, t.id, demand, winner=p.id if demand else -1)
            app.toast("Peace agreed.", "good")
            app.audio.play("notify")
            app.dip_msg = []
        else:
            app.dip_msg = [f"{t.name} refuses. " + "; ".join(f"{l} {v:+.0f}" for l, v in reasons if abs(v) >= 1) + "  (they need a total of +12)"]
    if ui.button(surf, (area.x, y, 230, 30), "Offer White Peace", "primary", size=13, tip="End the war with no territorial change."):
        try_peace([])
    cands = [r for r in s.regions_of(t.id) if any(s.regions[n].owner == p.id for n in r.neighbors)][:3]
    bx = area.x + 240
    for r in cands:
        if ui.button(surf, (bx, y, 176, 30), f"Demand {r.name[:12]}", "gold", size=13, tip=f"Demand {r.name} (pop {fmt(r.pop)}) as the price of peace. Costlier regions are harder to extract."):
            try_peace([r.id])
        bx += 182
    y += 40
    for line in app.dip_msg:
        y += theme.paragraph(surf, line, (area.x, y), area.w - 10, 13, Pal.WARN)


def _proposals(app, surf, rect) -> None:
    s, ui = app.state, app.ui
    x, y = rect.x + 24, rect.y + 126
    if not s.proposals:
        theme.text(surf, "No proposals waiting. Other nations will approach you when they like you.", (x, y), 15, Pal.MUTED)
        return
    for pr in list(s.proposals):
        n = s.nations[pr["from"]]
        row = pygame.Rect(x, y, rect.w - 48, 58)
        pygame.draw.rect(surf, Pal.PANEL, row, border_radius=0)
        pygame.draw.rect(surf, Pal.LINE, row, 1, border_radius=0)
        theme.emblem(surf, n.id, (x + 20, y + 29), 9, n.color)
        label = {"trade": "proposes a trade agreement", "alliance": "proposes an alliance", "nap": "proposes a non-aggression pact", "peace": "offers peace"}[pr["type"]]
        extra = ""
        if pr["type"] == "peace":
            extra = f" - demanding {s.regions[pr['demand'][0]].name}" if pr.get("demand") else " - white peace"
        theme.text(surf, f"{n.name} {label}{extra}", (x + 44, y + 10), 15, Pal.OFFWHITE)
        theme.text(surf, f"Opinion of you: {s.diplo.attitude(s.player_id, n.id)}", (x + 44, y + 32), 12, Pal.MUTED)
        if ui.button(surf, (row.right - 200, y + 14, 90, 30), "Accept", "primary", size=13, key=("acc", id(pr))):
            _accept(app, pr)
        if ui.button(surf, (row.right - 100, y + 14, 90, 30), "Decline", "secondary", size=13, key=("dec", id(pr))):
            s.proposals.remove(pr)
        y += 66


def _accept(app, pr) -> None:
    s, p, d = app.state, app.state.player, app.state.diplo
    n = pr["from"]
    if pr["type"] == "trade":
        d.trade.add(dip.pair(p.id, n))
    elif pr["type"] == "nap":
        d.nap[dip.pair(p.id, n)] = s.turn + C.NAP_TURNS
    elif pr["type"] == "alliance":
        d.alliances.add(dip.pair(p.id, n))
    elif pr["type"] == "peace" and d.at_war(p.id, n):
        dip.make_peace(s, n, p.id, pr.get("demand", []), winner=n if pr.get("demand") else -1)
    app.toast("Agreement concluded.", "good")
    app.audio.play("notify")
    s.proposals.remove(pr)


# ============================================================== technology
CATS = ["agriculture", "infrastructure", "military", "administration", "science", "industry"]


def draw_tech(app, surf) -> None:
    s, ui = app.state, app.ui
    p = s.player
    rect = modal(app, surf, 1080, 620, "Technology", "Knowledge shapes every system of your realm")
    tree = data.techs()
    y = rect.y + 80
    rp = p.stats.get("research", 0.0)
    if p.researching:
        cost = tech.research_cost(p.researching)
        eta = max(1, int((cost - p.research) / max(rp, 0.1) + 0.99))
        theme.text(surf, f"Researching {tree[p.researching]['label']}", (rect.x + 24, y), 16, Pal.GOLD)
        ui.bar(surf, (rect.x + 320, y + 4, 380, 12), p.research / cost, Pal.GOLD)
        theme.text(surf, f"{p.research:.0f}/{cost}  -  about {eta} turns at {rp:.1f} per turn", (rect.x + 712, y), 13, Pal.MUTED)
    else:
        theme.text(surf, "Choose a technology to research.", (rect.x + 24, y), 16, Pal.WARN)
    y += 34
    colw = (rect.w - 48) // 6
    avail = set(tech.available(p))
    for ci, cat in enumerate(CATS):
        cx = rect.x + 24 + ci * colw
        theme.text(surf, cat.upper(), (cx + colw // 2 - 6, y), 12, Pal.GOLD, serif=True, anchor="midtop")
        items = sorted([(t, d) for t, d in tree.items() if d["category"] == cat], key=lambda kv: kv[1]["tier"])
        for ri, (tid, d) in enumerate(items):
            r = pygame.Rect(cx, y + 24 + ri * 82, colw - 10, 72)
            have, cur, can = tid in p.techs, tid == p.researching, tid in avail
            hov = ui.over(r)
            bg = Pal.PANEL_HI if (have or cur) else Pal.PANEL
            pygame.draw.rect(surf, bg, r, border_radius=0)
            border = Pal.GOLD if (have or cur) else (Pal.OFFWHITE if (hov and can) else Pal.LINE)
            pygame.draw.rect(surf, border, r, 2 if cur else 1, border_radius=0)
            col = Pal.GOLD if have else Pal.OFFWHITE if can else Pal.DIM
            theme.text(surf, d["label"], (r.x + 8, r.y + 7), 13, col, bold=have)
            theme.text(surf, "Researched" if have else f"{d['cost']} RP" + ("  (active)" if cur else ""), (r.x + 8, r.y + 27), 11, Pal.GOOD if have else Pal.MUTED)
            effs = ", ".join(_eff(k, v) for k, v in d["effects"].items() if k != "unlock")
            unl = ", ".join(data.buildings()[b]["label"] for b in d["effects"].get("unlock", []))
            theme.text(surf, ("Unlocks " + unl) if unl else effs[:26], (r.x + 8, r.y + 46), 10, Pal.MUTED)
            if p.researching and cur:
                ui.bar(surf, (r.x + 6, r.bottom - 7, r.w - 12, 4), p.research / d["cost"], Pal.GOLD)
            if hov:
                need = ", ".join(tree[q]["label"] for q in d["requires"] if q not in p.techs)
                ui.tip = f"{d['label']}: {d['desc']} Effects: {effs or unl}." + (f" Requires: {need}." if need else "")
            if hov and ui.clicked and can and not have:
                ui.clicked = False
                actions.set_research(s, p, tid)
                ui.sound("click")


def _eff(k: str, v: float) -> str:
    names = {"food_mult": "food", "pop_cap": "pop cap", "tax_mult": "tax", "trade_mult": "trade", "prod_mult": "production", "research_mult": "research",
             "admin_capacity": "admin cap", "stability": "stability", "supply_range": "supply", "move_speed": "speed", "army_attack": "attack",
             "army_defense": "defense", "fort_defense": "forts", "siege_power": "siege", "recruit_cap": "recruits", "famine_resist": "famine resist"}
    if k in ("admin_capacity", "stability", "supply_range"):
        return f"+{v:g} {names.get(k, k)}"
    return f"+{v * 100:.0f}% {names.get(k, k)}"


# ================================================================== events
def draw_event(app, surf) -> None:
    s, ui = app.state, app.ui
    pop = app.popup
    ev = pop["event"]
    rect = modal(app, surf, 640, 330 + 40 * len(ev["choices"]), ev["title"], "A development in your realm")
    app.close_hidden = True
    text = evmod.describe(s, ev, pop["region"], pop["other"])
    h = theme.paragraph(surf, text, (rect.x + 28, rect.y + 90), rect.w - 56, 16, Pal.OFFWHITE, serif=True)
    y = rect.y + 110 + h
    theme.text(surf, "CHOOSE YOUR RESPONSE", (rect.x + 28, y), 11, Pal.GOLD_DIM)
    y += 24
    for i, ch in enumerate(ev["choices"]):
        if ui.button(surf, (rect.x + 28, y, rect.w - 56, 36), ch["label"], "primary" if i == 0 else "secondary", size=14, key=("ev", i)):
            res = evmod.apply_choice(s, s.player, ev, i, pop["region"], pop["other"])
            app.toast(f"{ev['title']}: {res}" if res else ev["title"], "event")
            app.popup = None
            app.finish_popup()
        y += 44


def draw_battle(app, surf) -> None:
    s, ui = app.state, app.ui
    rp = app.popup["report"]
    rect = modal(app, surf, 600, 560, rp["title"], f"Turn {rp['turn']}  -  {rp['terrain']}")
    app.close_hidden = True
    pid = s.player_id
    me_att = rp["attacker"] == pid
    mine = "att" if me_att else "def"
    theirs = "def" if me_att else "att"
    won = rp["attacker_won"] == me_att
    x, y = rect.x + 36, rect.y + 90
    my_n, en_n = s.nations[pid], s.nations[rp["defender" if me_att else "attacker"]]
    cw = (rect.w - 72) // 2
    for i, (n, key, lead) in enumerate(((my_n, mine, "Your Army"), (en_n, theirs, f"{en_n.name}"))):
        cx = x + i * cw
        theme.text(surf, lead, (cx, y), 16, Pal.GOLD, serif=True, bold=True)
        theme.text(surf, f"{fmt(rp[key + '_men'])} soldiers", (cx, y + 28), 20, Pal.OFFWHITE, bold=True)
        theme.text(surf, f"Supplies: {rp[key + '_supply']}", (cx, y + 62), 14, Pal.MUTED)
        theme.text(surf, f"Morale: {rp[key + '_morale']}", (cx, y + 84), 14, Pal.MUTED)
        theme.text(surf, f"Commander {rp[key + '_cmd']}", (cx, y + 106), 12, Pal.MUTED)
        theme.text(surf, f"Losses: {fmt(rp[key + '_lost'])}", (cx, y + 136), 16, Pal.BAD)
    y += 186
    pygame.draw.line(surf, Pal.LINE, (rect.x + 30, y), (rect.right - 30, y))
    y += 14
    theme.text(surf, "VICTORY" if won else "DEFEAT", (rect.centerx, y), 38, Pal.GOOD if won else Pal.BAD, serif=True, bold=True, anchor="midtop")
    y += 60
    why = _why(rp, me_att, won)
    theme.paragraph(surf, why, (rect.x + 40, y), rect.w - 80, 14, Pal.MUTED)
    if ui.button(surf, (rect.centerx - 80, rect.bottom - 56, 160, 36), "Continue", "primary"):
        app.popup = None
        app.finish_popup()


def _why(rp, me_att, won) -> str:
    bits = []
    if rp["fort"] and not me_att:
        bits.append("Your walls strengthened the defence." if won else "Walls were not enough.")
    if rp["terrain"] in ("Forest", "Mountains", "Hills"):
        bits.append(f"The {rp['terrain'].lower()} favoured the defender.")
    key = "att" if me_att else "def"
    if rp[key + "_supply"] in ("Low", "Starving"):
        bits.append("Your army was short of supplies, which sapped its strength.")
    if rp[("def" if me_att else "att") + "_supply"] in ("Low", "Starving"):
        bits.append("The enemy was starving and fought poorly.")
    if rp[key + "_men"] < rp[("def" if me_att else "att") + "_men"] * 0.7:
        bits.append("You were outnumbered.")
    return " ".join(bits) or "A hard-fought battle decided by unit mix, morale and leadership."


# ================================================================ newspaper
INK = (40, 32, 26)
PAPER = (222, 210, 182)
PAPER_DARK = (200, 186, 156)


def _ptext(surf, s, pos, size, color=INK, anchor="topleft"):
    return theme.text(surf, s, pos, size, color, anchor=anchor)


def _pwrap(surf, s, pos, width, size, color=INK, max_lines=99) -> int:
    y = pos[1]
    for ln in theme.wrap(s, size, width)[:max_lines]:
        _ptext(surf, ln, (pos[0], y), size, color)
        y += size + 4
    return y - pos[1]


def draw_paper(app, surf) -> None:
    s, ui = app.state, app.ui
    ed = press.edition(s)
    W, H = surf.get_size()
    dim = pygame.Surface((W, H), pygame.SRCALPHA)
    dim.fill((6, 7, 10, 190))
    surf.blit(dim, (0, 0))
    rect = pygame.Rect(0, 0, min(1060, W - 40), min(660, H - 40))
    rect.center = (W // 2, H // 2 + int(16 * (1 - min(1.0, app.mode_time / 0.2))))
    sh = pygame.Surface(rect.size, pygame.SRCALPHA)
    sh.fill((0, 0, 0, 120))
    surf.blit(sh, (rect.x + 6, rect.y + 7))
    pygame.draw.rect(surf, PAPER, rect)
    pygame.draw.rect(surf, INK, rect, 3)
    pygame.draw.rect(surf, PAPER_DARK, rect.inflate(-14, -14), 1)
    if ui.button(surf, (rect.right - 44, rect.y + 10, 32, 28), "X", "danger", size=14, tip="Close (Esc)"):
        app.close_modal()
    theme.text(surf, "THE MERIDIAN CHRONICLE", (rect.centerx, rect.y + 16), 38, INK, anchor="midtop")
    pygame.draw.line(surf, INK, (rect.x + 24, rect.y + 62), (rect.right - 24, rect.y + 62), 3)
    pygame.draw.line(surf, INK, (rect.x + 24, rect.y + 67), (rect.right - 24, rect.y + 67), 1)
    _ptext(surf, f"{ed['date']}  -  Edition No. {ed['no']}  -  Price: one gold coin", (rect.centerx, rect.y + 72), 12, (90, 74, 56), "midtop")
    x0, y0 = rect.x + 28, rect.y + 96
    colw = int((rect.w - 56) * 0.68)
    # --- lead story
    lead = ed["lead"]
    lrect = pygame.Rect(x0, y0, colw, 150)
    hov = ui.over(lrect) and lead.get("region", -1) >= 0
    y = y0
    for ln in theme.wrap(lead["head"], 30, colw):
        _ptext(surf, ln, (x0, y), 30, (150, 30, 40) if hov else INK)
        y += 32
    y += 4
    y += _pwrap(surf, lead["body"], (x0, y), colw, 15)
    hint = "Click to see it on the map" if lead.get("region", -1) >= 0 else ""
    if hint:
        _ptext(surf, hint, (x0, y + 2), 11, (120, 90, 60))
    ui.hover_tip(lrect, hint) if hint else None
    if hov and ui.clicked:
        ui.clicked = False
        app.focus_region(lead["region"])
        app.close_modal()
    # --- more stories
    sy = max(y + 20, y0 + 175)
    pygame.draw.line(surf, INK, (x0, sy - 8), (x0 + colw, sy - 8), 1)
    cw = (colw - 24) // 3
    for i, st in enumerate(ed["stories"]):
        cx = x0 + i * (cw + 12)
        r = pygame.Rect(cx, sy, cw, 200)
        hv = ui.over(r) and st.get("region", -1) >= 0
        yy = sy
        for ln in theme.wrap(st["head"], 17, cw)[:4]:
            _ptext(surf, ln, (cx, yy), 17, (150, 30, 40) if hv else INK)
            yy += 19
        _pwrap(surf, st["body"], (cx, yy + 4), cw, 12, (70, 56, 44), 7)
        if i < 2:
            pygame.draw.line(surf, PAPER_DARK, (cx + cw + 6, sy), (cx + cw + 6, sy + 190), 1)
        if hv and ui.clicked:
            ui.clicked = False
            app.focus_region(st["region"])
            app.close_modal()
    # --- briefs
    by = sy + 206
    if by < rect.bottom - 60:
        pygame.draw.line(surf, INK, (x0, by - 6), (x0 + colw, by - 6), 1)
        _ptext(surf, "IN BRIEF", (x0, by), 12, (120, 90, 60))
        by += 18
        for br in ed["briefs"][:4]:
            if by > rect.bottom - 28:
                break
            _ptext(surf, "- " + (br["body"][:96] + ("..." if len(br["body"]) > 96 else "")), (x0, by), 12, (60, 48, 38))
            by += 17
    # --- trends sidebar
    tx = x0 + colw + 24
    tw = rect.right - 28 - tx
    pygame.draw.line(surf, INK, (tx - 12, y0), (tx - 12, rect.bottom - 24), 2)
    _ptext(surf, "TRENDS OF THE WEEK", (tx, y0), 14, (150, 30, 40))
    ty = y0 + 26
    for lbl, val in ed["trends"]:
        _ptext(surf, lbl.upper(), (tx, ty), 11, (110, 86, 60))
        ty += 15
        ty += _pwrap(surf, val, (tx, ty), tw, 14, INK) + 8
    ui.hover_tip(pygame.Rect(tx, y0, tw, 200), "Trends are computed live from the world: armies, treasuries, borders and wars.")
    state_flag = s.flag("news")
