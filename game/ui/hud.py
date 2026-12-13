"""In-game HUD: top bar, right-hand panel (territory / armies / empire), chronicle, tutorial, toasts."""
from __future__ import annotations

import pygame

from game import config as C
from game.config import Pal
from game.core import actions, data
from game.core.util import compact, fmt, signed
from game.diplomacy import diplomacy as dip
from game.economy import economy, stability
from game.military import army as armymod
from game.military import eras, logistics, siege
from game.technology import tech
from game.ui import theme

KIND_ICON = {"good": ("star", Pal.GOOD), "bad": ("war", Pal.BAD), "war": ("war", Pal.BAD), "diplo": ("diplo", Pal.GOLD),
             "tech": ("tech", Pal.GOLD), "event": ("info", Pal.WARN), "info": ("info", Pal.MUTED)}
def stat_row(surf, x, y, w, label, value, color=Pal.OFFWHITE, tip=None, ui=None) -> int:
    theme.text(surf, label, (x, y), 14, Pal.MUTED)
    theme.text(surf, value, (x + w, y), 14, color, anchor="topright")
    if ui and tip:
        ui.hover_tip(pygame.Rect(x, y, w, 18), tip)
    return y + 22


def stab_color(v: float):
    return Pal.GOOD if v >= 50 else Pal.WARN if v >= 30 else Pal.BAD


# ================================================================= top bar
def draw_topbar(app, surf) -> None:
    W = surf.get_width()
    s, ui, p = app.state, app.ui, app.state.player
    theme.panel(surf, (0, 0, W, 48), alpha=248, accent=False)
    pygame.draw.line(surf, Pal.GOLD_DIM, (0, 48), (W, 48))
    theme.emblem(surf, p.id, (26, 24), 9, p.color)
    theme.text(surf, p.name, (46, 6), 17, Pal.OFFWHITE, bold=True, shadow=True)
    theme.text(surf, f"{s.date_label()}  -  {eras.era_name(p)}", (46, 27), 12, Pal.GOLD)
    st = p.stats
    owned = s.regions_of(p.id)
    men = sum(a.manpower for a in s.armies_of(p.id))
    avg = sum(r.stability for r in owned) / max(1, len(owned))
    over = st.get("over", 0)
    e = eras.era_index(p)
    left = eras.next_era_in(s.turn)
    chips = [
        ("army", compact(men), "troops", Pal.OFFWHITE, "Your total soldiers in the field. Raise more with the military budget (Empire tab) or Quick Recruit."),
        ("gold", fmt(p.gold), f"{signed(st.get('net', 0))}", Pal.GOLD if st.get("net", 0) >= 0 else Pal.BAD,
         f"Treasury: income {st.get('income', 0):.1f}, expenses {st.get('expenses', 0):.1f} per tick. Gold pays your army and buildings. Claiming land is free."),
        ("food", fmt(p.food), f"{signed(st.get('food_net', 0))}", Pal.GOOD if st.get("food_net", 0) >= 0 else Pal.BAD,
         "Food stores. If they hit zero: famine, shrinking population and unrest."),
        ("crown", f"{len(owned)}", "overextended!" if over > 0 else "territories", Pal.BAD if over > 0 else Pal.OFFWHITE,
         f"Territories held (administrative capacity {st.get('capacity', 8):.0f}). Beyond capacity, stability falls."),
        ("stab", f"{avg:.0f}", stability.label(avg), stab_color(avg), "Average stability. Below 35 income suffers; below 20 regions may rebel."),
        ("research", f"{e + 1}/6", eras.era_name(p).split()[0], Pal.OFFWHITE,
         f"{eras.era_name(p)}. " + (f"The next era begins in {left} ticks. Eras advance with time alone." if left else "The final era.")),
    ]
    x = 300
    cw = max(92, min(124, (W - 300 - 430) // len(chips)))
    for ic, val, sub, col, tip in chips:
        rect = pygame.Rect(x, 4, cw - 6, 40)
        if ui.over(rect):
            pygame.draw.rect(surf, Pal.PANEL_HI, rect)
        theme.icon(surf, ic, (x + 12, 17), 17, Pal.GOLD)
        theme.text(surf, val, (x + 28, 5), 16, Pal.OFFWHITE, bold=True)
        theme.text(surf, sub, (x + 28, 25), 11, col)
        ui.hover_tip(rect, tip)
        x += cw
    # ---- time controls (real time: pause, 1x, 2x, 4x)
    bx = W - 372
    app.hl["speed"] = pygame.Rect(bx, 7, 172, 34)
    app.hl["paper"] = pygame.Rect(bx + 182, 7, 150, 34)
    for sp, lbl, tip in ((0, "||", "Pause (Space)"), (1, "1x", "Normal speed"), (2, "2x", "Double speed"), (4, "4x", "Four times speed")):
        sel = app.speed == sp
        if ui.button(surf, (bx, 7, 40, 34), lbl, "primary" if sel else "secondary", tip=tip, size=14, key=("spd", sp)):
            app.set_speed(sp)
        bx += 44
    if ui.button(surf, (bx + 6, 7, 150, 34), "Newspaper", "gold", icon="diplo", tip="The Meridian Chronicle: wars, conquests and trends. (N)", size=13):
        app.open_paper()


# ============================================================== right panel
def draw_right(app, surf) -> pygame.Rect:
    W, H = surf.get_size()
    rect = pygame.Rect(W - 336, 58, 328, H - 58 - 54)
    ui = app.ui
    theme.shadowed_panel(surf, rect)
    app.tab = ui.tabs(surf, (rect.x + 8, rect.y + 6, rect.w - 16, 30), ["Territory", "Armies", "Empire"], app.tab)
    if app.tab == 2:
        app.state.flag("economy_seen")
    body = pygame.Rect(rect.x + 8, rect.y + 44, rect.w - 16, rect.h - 52)
    off = ui.begin_scroll(surf, ("right", app.tab), body, app.right_h)
    y0 = body.y - off
    if app.tab == 0:
        end = _territory(app, surf, body.x + 4, y0, body.w - 12)
    elif app.tab == 1:
        end = _armies(app, surf, body.x + 4, y0, body.w - 12)
    else:
        end = _empire(app, surf, body.x + 4, y0, body.w - 12)
    app.right_h = end - y0 + 10
    ui.end_scroll(surf)
    return rect


def _territory(app, surf, x, y, w) -> int:
    s, ui = app.state, app.ui
    p = s.player
    rid = app.sel_region
    if rid is None or rid < 0:
        theme.text(surf, "No territory selected", (x, y + 4), 18, Pal.OFFWHITE, serif=True)
        y += 36
        y += theme.paragraph(surf, "Click anywhere on the map to inspect a territory. Scroll to zoom, drag to pan.", (x, y), w, 14)
        return y
    r = s.regions[rid]
    theme.text(surf, r.name, (x, y), 24, Pal.OFFWHITE, serif=True, bold=True)
    y += 32
    sub = f"{r.tier_name if r.owner is not None else 'Unclaimed land'}  -  {r.terrain_info['label']}"
    theme.text(surf, sub, (x, y), 13, Pal.GOLD)
    y += 22
    if r.owner is not None:
        n = s.nations[r.owner]
        theme.emblem(surf, n.id, (x + 8, y + 9), 7, n.color)
        theme.text(surf, n.name, (x + 24, y), 14, Pal.OFFWHITE)
        if n.id != p.id:
            att = s.diplo.attitude(p.id, n.id)
            theme.text(surf, att, (x + w, y), 13, Pal.BAD if att in ("At war", "Hostile") else Pal.GOOD if att == "Friendly" else Pal.MUTED, anchor="topright")
        y += 26
    pygame.draw.line(surf, Pal.LINE, (x, y), (x + w, y))
    y += 10
    if r.resource:
        info = C.RESOURCES[r.resource]
        y = stat_row(surf, x, y, w, "Resource", f"{info['label']} ({info['kind']})", info["color"], info["desc"], ui)
    if r.river:
        y = stat_row(surf, x, y, w, "Geography", "River valley", Pal.OFFWHITE, "Rivers add food and trade.", ui)
    if r.coastal:
        y = stat_row(surf, x, y, w, "Coast", "Yes (Port possible)", Pal.OFFWHITE, "Coastal regions can build Ports for trade and sea transport.", ui)
    if r.owner is None:
        y = stat_row(surf, x, y, w, "Fertility", f"{r.fertility * 100:.0f}%", Pal.OFFWHITE, "How well the land supports farming and population.", ui)
        y = stat_row(surf, x, y, w, "Neighbours", str(len(r.neighbors)), Pal.OFFWHITE)
        ok, why = actions_can_claim(app, r)
        cost = economy.claim_cost(s, p)
        y += 6
        if ui.button(surf, (x, y, w, 36), "Settle (free)", "primary", ok, tip=why or "Settle this land for free. You can only settle one territory every few ticks, and overextending hurts stability.", icon="crown"):
            okc, msg = actions.claim(s, p, r)
            app.toast(msg, "good" if okc else "bad")
            app.audio.play("notify")
        y += 44
        return _attack_block(app, surf, x, y, w, r)
    rep = economy.region_report(s, r)
    y = stat_row(surf, x, y, w, "Population", f"{fmt(r.pop)}  / {fmt(rep['cap'])}", Pal.OFFWHITE, "Population and the maximum this territory can support (housing, tier, technology).", ui)
    y = stat_row(surf, x, y, w, "Food balance", f"{signed(rep['food'])}", Pal.GOOD if rep["food"] >= 0 else Pal.BAD, "Local food produced minus local consumption. Surpluses feed the whole nation.", ui)
    y = stat_row(surf, x, y, w, "Income", f"{rep['tax'] + rep['trade']:.1f} gold", Pal.GOLD, f"Tax {rep['tax']:.1f} + trade {rep['trade']:.1f}", ui)
    y = stat_row(surf, x, y, w, "Production", f"{rep['prod']:.1f}", Pal.OFFWHITE, "Materials produced here each turn.", ui)
    y = stat_row(surf, x, y, w, "Fortification", f"{rep['fort']:.0f}", Pal.OFFWHITE, "Defensive strength against sieges (walls, tier, terrain, garrison).", ui)
    theme.text(surf, "Stability", (x, y), 14, Pal.MUTED)
    theme.text(surf, f"{r.stability:.0f}  {stability.label(r.stability)}", (x + w, y), 14, stab_color(r.stability), anchor="topright")
    ui.hover_tip(pygame.Rect(x, y, w, 18), "\n".join(f"{l}: {v:+.0f}" for l, v in stability.breakdown(s, r, s.nations[r.owner])) if r.owner == p.id else "How calm the people are.")
    y += 20
    ui.bar(surf, (x, y, w, 7), r.stability / 100, stab_color(r.stability))
    y += 16
    if r.siege_by >= 0:
        theme.text(surf, f"Under siege: {r.siege_progress:.0f}%", (x, y), 14, Pal.BAD, bold=True)
        y += 22
    if r.revolt_timer > 0:
        theme.text(surf, "In open revolt!", (x, y), 14, Pal.BAD, bold=True)
        y += 22
    if r.owner == p.id:
        if r.queue:
            lbl = "House" if r.queue["building"] == "house" else data.buildings()[r.queue["building"]]["label"]
            theme.text(surf, f"Building: {lbl} ({r.queue['progress']:.0f}/{r.queue['turns']})", (x, y), 13, Pal.GOLD)
            y += 20
        y += 4
        if ui.button(surf, (x, y, w, 34), "Develop Territory", "primary", icon="crown", tip="Open the city view: buildings, recruitment, stability details."):
            app.open_city(r.id)
        y += 42
        theme.text(surf, "QUICK RECRUIT (100 men)", (x, y), 11, Pal.GOLD_DIM)
        y += 18
        bw = (w - 9) // 4
        for i, (u, ud) in enumerate(data.units().items()):
            ok, why = armymod.can_recruit(s, p, r, u, 100)
            if ui.button(surf, (x + i * (bw + 3), y, bw, 30), eras.unit_label(p, u).split()[0][:8], "secondary", ok, tip=(f"{eras.unit_label(p, u)}: {ud['cost'] * eras.cost_mult(p):.0f} gold" + (f", {ud['mat'] * eras.cost_mult(p):.0f} materials" if ud["mat"] else "") + f". {ud['desc']}" if ok else why), size=12):
                okr, msg = armymod.recruit(s, p, r, u, 100)
                app.toast(msg, "good" if okr else "bad")
        y += 40
    else:
        n = s.nations[r.owner]
        pw = dip_power_line(s, p.id, n.id)
        y = stat_row(surf, x, y, w, "Relative power", pw[0], pw[1], "Overall comparison of military, economic and demographic weight.", ui)
        y += 4
        if ui.button(surf, (x, y, w, 34), "Open Diplomacy", "gold", icon="diplo"):
            app.open_diplomacy(n.id)
        y += 42
        y = _attack_block(app, surf, x, y, w, r)
    here = [a for a in s.armies_in(r.id)]
    if here:
        theme.text(surf, "ARMIES HERE", (x, y), 11, Pal.GOLD_DIM)
        y += 18
        for a in here:
            row = pygame.Rect(x, y, w, 28)
            hov = ui.over(row)
            if hov:
                pygame.draw.rect(surf, Pal.PANEL_HI, row, border_radius=0)
            theme.emblem(surf, a.owner, (x + 10, y + 14), 5, s.nations[a.owner].color)
            theme.text(surf, f"{a.name}", (x + 24, y + 5), 13, Pal.OFFWHITE)
            theme.text(surf, compact(a.manpower), (x + w - 4, y + 5), 13, Pal.GOLD, anchor="topright")
            if hov and ui.clicked and a.owner == p.id:
                ui.clicked = False
                app.sel_army, app.tab = a.id, 1
            y += 30
    return y


def _attack_block(app, surf, x, y, w, r) -> int:
    s, ui, p = app.state, app.ui, app.state.player
    at_war = r.owner is not None and s.diplo.at_war(p.id, r.owner)
    if r.owner is not None and not at_war:
        ok, why = dip.can_declare_war(s, p.id, r.owner)
        if ui.button(surf, (x, y, w, 32), "Declare War", "danger", ok, icon="war", tip=why or "Needed before you can attack. War brings casualties and infamy."):
            app.toast(dip.declare_war(s, p.id, r.owner)[1], "war")
            app.audio.play("battle")
        return y + 40
    theme.text(surf, "ATTACK WITH", (x, y), 11, Pal.GOLD_DIM)
    y += 18
    bw = (w - 9) // 4
    men = sum(a.manpower for a in s.armies_of(p.id))
    for i, fr in enumerate((0.25, 0.5, 0.75, 1.0)):
        if ui.button(surf, (x + i * (bw + 3), y, bw, 32), f"{int(fr * 100)}%", "danger" if fr == 1.0 else "primary", men > 0, tip=f"Send {int(fr * 100)}% of your field troops ({int(men * fr):,} men) at {r.name}." if men else "You have no soldiers. Recruit some first.", size=14, key=("atk", fr)):
            ok, msg = actions.attack(s, p, r.id, fr)
            app.toast(msg, "info" if ok else "bad")
            app.audio.play("click")
    return y + 40


def actions_can_claim(app, r):
    from game.world import territory
    return territory.can_claim(app.state, app.state.player, r)


def dip_power_line(s, a, b):
    from game.military import strength
    pa, pb = strength.nation_power(s, a), strength.nation_power(s, b)
    ratio = pb / max(pa, 1)
    if ratio > 1.4:
        return "Much stronger", Pal.BAD
    if ratio > 1.1:
        return "Stronger", Pal.WARN
    if ratio > 0.8:
        return "Comparable", Pal.OFFWHITE
    if ratio > 0.5:
        return "Weaker", Pal.GOOD
    return "Much weaker", Pal.GOOD


def _armies(app, surf, x, y, w) -> int:
    s, ui = app.state, app.ui
    p = s.player
    mine = sorted(s.armies_of(p.id), key=lambda a: a.id)
    if not mine:
        theme.text(surf, "No armies", (x, y + 4), 18, Pal.OFFWHITE, serif=True)
        y += 36
        return y + theme.paragraph(surf, "Recruit troops in one of your territories (Territory tab > Quick Recruit). Troops form an army you can order around the map.", (x, y), w, 14)
    for a in mine:
        row = pygame.Rect(x, y, w, 44)
        sel = a.id == app.sel_army
        hov = ui.over(row)
        pygame.draw.rect(surf, Pal.PANEL_HI if (sel or hov) else Pal.PANEL, row, border_radius=0)
        pygame.draw.rect(surf, Pal.GOLD if sel else Pal.LINE, row, 1, border_radius=0)
        theme.text(surf, a.name, (x + 10, y + 5), 14, Pal.OFFWHITE)
        theme.text(surf, f"{s.regions[a.region].name}" + (" > moving" if a.path else ""), (x + 10, y + 24), 12, Pal.MUTED)
        theme.text(surf, compact(a.manpower), (x + w - 8, y + 6), 15, Pal.GOLD, anchor="topright", bold=True)
        if hov and ui.clicked:
            ui.clicked = False
            app.sel_army = a.id
            app.focus_region(a.region)
        y += 50
    if app.sel_army in s.armies and s.armies[app.sel_army].owner == p.id:
        y = _army_detail(app, surf, x, y + 6, w, s.armies[app.sel_army])
    return y


def _army_detail(app, surf, x, y, w, a) -> int:
    s, ui = app.state, app.ui
    pygame.draw.line(surf, Pal.GOLD_DIM, (x, y), (x + w, y))
    y += 10
    theme.text(surf, a.name, (x, y), 18, Pal.OFFWHITE, serif=True)
    y += 26
    theme.text(surf, f"Commander {a.commander.name}", (x, y), 13, Pal.MUTED)
    theme.text(surf, "*" * a.commander.skill, (x + w, y), 14, Pal.GOLD, anchor="topright")
    ui.hover_tip(pygame.Rect(x, y, w, 18), "Commander skill (1-5). Better leaders improve combat power and gain renown from victories.")
    y += 24
    ud = data.units()
    for u, n in a.units.items():
        if n >= 1:
            y = stat_row(surf, x, y, w, eras.unit_label(s.nations[a.owner], u), fmt(n), Pal.OFFWHITE, ud[u]["desc"], ui)
    y += 4
    for lbl, val, txt, tip in (("Morale", a.morale, logistics.morale_label(a.morale), "Falls with defeats, hunger and unpaid wages; rises at rest in friendly land."),
                               ("Supplies", a.supplies, logistics.label(a.supplies), "Depends on distance from friendly territory, terrain, roads and ports. Low supplies cause attrition and weaker fighting."),
                               ("Organisation", a.org, f"{a.org:.0f}", "Fatigue from marching and fighting; recovers while resting.")):
        theme.text(surf, lbl, (x, y), 13, Pal.MUTED)
        theme.text(surf, txt, (x + w, y), 13, Pal.GOOD if val >= 60 else Pal.WARN if val >= 35 else Pal.BAD, anchor="topright")
        ui.hover_tip(pygame.Rect(x, y, w, 18), tip)
        ui.bar(surf, (x, y + 18, w, 5), val / 100, Pal.GOLD)
        y += 30
    if a.besieging >= 0:
        theme.text(surf, f"Besieging {s.regions[a.besieging].name}: {s.regions[a.besieging].siege_progress:.0f}%", (x, y), 13, Pal.WARN)
        y += 22
    if ui.button(surf, (x, y, w, 32), "Cancel move order" if app.move_mode else "Order Move (or right-click map)", "primary", icon="army", tip="Then click a destination on the map. Shift-free: any reachable territory works; the dotted route shows the path."):
        app.move_mode = not app.move_mode
    y += 38
    half = (w - 6) // 2
    if ui.button(surf, (x, y, half, 30), "Split", "secondary", a.manpower >= 400, tip="Split the army in two."):
        ok, msg = armymod.split(s, a)
        app.toast(msg, "good" if ok else "bad")
    if ui.button(surf, (x + half + 6, y, half, 30), "Merge here", "secondary", tip="Merge all idle friendly armies in this region."):
        n = armymod.merge_in_region(s, a.owner, a.region)
        app.toast(f"Merged {n} armies." if n else "No other idle army here.", "info")
    y += 36
    if ui.button(surf, (x, y, half, 30), "Halt", "secondary", bool(a.path), tip="Cancel the current march."):
        a.path.clear()
    if ui.button(surf, (x + half + 6, y, half, 30), "Disband", "danger", tip="Return soldiers to the population (80%). Only inside your own territory is the population restored."):
        armymod.disband(s, a)
        app.sel_army = None
    return y + 40


def _empire(app, surf, x, y, w) -> int:
    s, ui = app.state, app.ui
    p = s.player
    st = p.stats
    theme.text(surf, "Empire", (x, y), 22, Pal.OFFWHITE, serif=True, bold=True)
    y += 34
    theme.text(surf, f"{eras.era_name(p).upper()}", (x, y), 13, Pal.GOLD)
    y += 20
    for u in data.units():
        theme.text(surf, eras.WEAPON_CLASS[u], (x, y), 12, Pal.MUTED)
        theme.text(surf, eras.unit_label(p, u), (x + w, y), 12, Pal.OFFWHITE, anchor="topright")
        ui.hover_tip(pygame.Rect(x, y, w, 16), data.units()[u]["desc"] + f" Weapons grow stronger with each era (x{eras.power_mult(p):.1f} now).")
        y += 17
    y += 8
    theme.text(surf, "GOVERNMENT", (x, y), 11, Pal.GOLD_DIM)
    y += 20
    nb = ui.slider(surf, (x, y, w, 40), "Military budget", p.military_budget)
    ui.hover_tip(pygame.Rect(x, y, w, 40), "Share of your income automatically spent on new soldiers. Set to 0 to recruit by hand.")
    p.military_budget = round(nb, 2)
    y += 52
    p.auto_develop = ui.toggle(surf, (x, y, w, 28), "Auto-develop", p.auto_develop)
    ui.hover_tip(pygame.Rect(x, y, w, 28), "A governor builds farms, markets and more for you. Turn off to manage every building yourself.")
    y += 40
    theme.text(surf, "TAX POLICY", (x, y), 11, Pal.GOLD_DIM)
    y += 18
    bw = (w - 8) // 3
    for i, (k, pol) in enumerate(C.TAX_POLICIES.items()):
        sel = p.tax == k
        kind = "primary" if sel else "secondary"
        if ui.button(surf, (x + i * (bw + 4), y, bw, 30), pol["label"].split()[0], kind, tip=f"{pol['label']}: income x{pol['mult']}, stability {pol['stab']:+d}."):
            actions.set_tax(s, p, k)
    y += 42
    theme.text(surf, "FINANCES (per turn)", (x, y), 11, Pal.GOLD_DIM)
    y += 18
    y = stat_row(surf, x, y, w, "Taxes", f"+{st.get('tax', 0):.1f}", Pal.GOOD)
    y = stat_row(surf, x, y, w, "Trade", f"+{st.get('trade', 0):.1f}", Pal.GOOD)
    y = stat_row(surf, x, y, w, "Army upkeep", f"-{st.get('upkeep_army', 0):.1f}", Pal.BAD)
    y = stat_row(surf, x, y, w, "Buildings", f"-{st.get('upkeep_bld', 0):.1f}", Pal.BAD)
    y = stat_row(surf, x, y, w, "Administration", f"-{st.get('upkeep_admin', 0):.1f}", Pal.BAD, "Extra cost of governing beyond your administrative capacity.", ui)
    y = stat_row(surf, x, y, w, "Net", f"{signed(st.get('net', 0))}", Pal.GOLD)
    y += 8
    theme.text(surf, "FOOD AND PRODUCTION", (x, y), 11, Pal.GOLD_DIM)
    y += 18
    y = stat_row(surf, x, y, w, "Food produced", f"{st.get('food_prod', 0):.1f}")
    y = stat_row(surf, x, y, w, "Food eaten", f"{st.get('food_cons', 0):.1f}")
    y = stat_row(surf, x, y, w, "Materials", f"+{st.get('production', 0):.1f}")
    y += 8
    theme.text(surf, "STRATEGIC RESOURCES", (x, y), 11, Pal.GOLD_DIM)
    y += 18
    for k, info in C.RESOURCES.items():
        have = armymod.has_resource(s, p.id, k)
        y = stat_row(surf, x, y, w, info["label"], "Access" if have else "None", Pal.GOOD if have else Pal.DIM, info["desc"], ui)
    y += 8
    from game.core import victory
    prog = victory.progress(s)
    theme.text(surf, "PATH TO DOMINATION", (x, y), 11, Pal.GOLD_DIM)
    y += 18
    ui.bar(surf, (x, y, w, 8), prog["share"] / C.DOMINATION_SHARE, Pal.GOLD)
    y += 12
    theme.text(surf, f"{prog['share'] * 100:.0f}% of the world (need {C.DOMINATION_SHARE * 100:.0f}%)", (x, y), 12, Pal.MUTED)
    y += 22
    for key, title, desc in victory.MILESTONES:
        done = key in s.milestones
        theme.text(surf, ("[x] " if done else "[ ] ") + title, (x, y), 13, Pal.GOLD if done else Pal.MUTED)
        ui.hover_tip(pygame.Rect(x, y, w, 18), desc)
        y += 20
    y += 8
    theme.text(surf, "WORLD POWERS", (x, y), 11, Pal.GOLD_DIM)
    y += 18
    for i, nid in enumerate(s.rankings.get("power", [])[:6]):
        n = s.nations[nid]
        theme.emblem(surf, n.id, (x + 8, y + 9), 5, n.color)
        theme.text(surf, n.name, (x + 22, y), 13, Pal.OFFWHITE if nid != p.id else Pal.GOLD)
        theme.text(surf, f"{len(s.regions_of(nid))} terr.", (x + w, y), 13, Pal.MUTED, anchor="topright")
        y += 21
    if s.hegemon is not None:
        theme.text(surf, f"{s.nations[s.hegemon].name} dominates the balance of power.", (x, y + 4), 12, Pal.WARN)
        y += 24
    return y


# ============================================================ bottom + log
def draw_bottom(app, surf) -> None:
    W, H = surf.get_size()
    s, ui = app.state, app.ui
    theme.panel(surf, (0, H - 46, W, 46), alpha=248, accent=False)
    pygame.draw.line(surf, Pal.GOLD_DIM, (0, H - 46), (W, H - 46))
    x = 10
    props = len(s.proposals)
    for label, ic, act, tip in (("Diplomacy" + (f" ({props})" if props else ""), "diplo", app.open_diplomacy, "Treaties, alliances, wars and peace. (D)"),
                                ("Technology", "tech", app.open_tech, "Research tree and eras. (T)"),
                                ("Armies", "army", lambda: app.set_tab(1), "Army list and orders. (A)"),
                                ("Empire", "crown", lambda: app.set_tab(2), "Policies, military budget, progress. (E)"),
                                ("Menu", "menu", app.open_pause, "Pause, save and settings. (Esc)")):
        if ui.button(surf, (x, H - 40, 126, 34), label, "gold" if props and "Diplomacy" in label else "secondary", icon=ic, tip=tip, size=13):
            act()
        x += 132
    theme.text(surf, "Right-click anything: details & actions  |  Drag: pan  |  Wheel: zoom  |  Space: pause", (W - 12, H - 23), 12, Pal.DIM, anchor="midright")
    app.hl["diplomacy"] = pygame.Rect(10, H - 40, 126, 34)


def draw_ticker(app, surf) -> None:
    """Scrolling newspaper headline; click to open the paper."""
    s, ui = app.state, app.ui
    if not s.press:
        return
    W = surf.get_width()
    head = max(s.press[-6:], key=lambda a: (a["prio"], a["turn"]))["head"]
    rect = pygame.Rect(W // 2 - 260, 54, 520, 24)
    theme.panel(surf, rect, alpha=220, accent=False)
    theme.text(surf, "NEWS", (rect.x + 10, rect.centery), 11, Pal.GOLD, anchor="midleft")
    clip = surf.get_clip()
    surf.set_clip(pygame.Rect(rect.x + 52, rect.y, rect.w - 60, rect.h))
    img = theme.render(head, 13, Pal.OFFWHITE)
    off = (ui.time * 40) % (img.get_width() + 440)
    surf.blit(img, (rect.right - 8 - off, rect.y + 5))
    surf.set_clip(clip)
    ui.hover_tip(rect, "Click to read the newspaper.")
    if ui.over(rect) and ui.clicked:
        ui.clicked = False
        app.open_paper()


def draw_tutorial(app, surf) -> None:
    s, ui = app.state, app.ui
    if not s.tutorial_mode:
        return
    from game import tutorial
    W, H = surf.get_size()
    idx = tutorial.current(s, app)
    if ui.button(surf, (W - 340 - 170, 54, 160, 28), "Skip tutorial", "secondary", size=12, tip="Leave the tutorial and start your real game now."):
        app.start_real_game()
        return
    rect = pygame.Rect(W // 2 - 280, H - 46 - 8 - 112, 560, 112)
    theme.shadowed_panel(surf, rect, alpha=250)
    if idx >= len(tutorial.STEPS):
        theme.text(surf, "Tutorial complete!", (rect.x + 20, rect.y + 14), 22, Pal.GOLD, bold=True, shadow=True)
        theme.paragraph(surf, "You know the essentials: settle, recruit, march, declare war, attack, read the news and control time. Ready for the real world?", (rect.x + 20, rect.y + 44), rect.w - 40, 14, Pal.OFFWHITE)
        if ui.button(surf, (rect.right - 220, rect.bottom - 40, 200, 32), "Begin real game", "primary", size=15):
            app.start_real_game()
        return
    sid, title, text, hl = tutorial.STEPS[idx]
    theme.text(surf, f"TUTORIAL {idx + 1}/{len(tutorial.STEPS)}", (rect.x + 20, rect.y + 10), 11, Pal.GOLD)
    theme.text(surf, title, (rect.x + 20, rect.y + 26), 20, Pal.OFFWHITE, bold=True, shadow=True)
    theme.paragraph(surf, text, (rect.x + 20, rect.y + 54), rect.w - 40, 13, Pal.MUTED)
    for i in range(len(tutorial.STEPS)):
        pygame.draw.rect(surf, Pal.GOLD if i < idx else Pal.PANEL_HI, (rect.x + 20 + i * 14, rect.bottom - 10, 10, 4))
    target = app.hl.get(hl)
    if target is not None:
        pulse = 2 + int((ui.time * 4) % 2)
        pygame.draw.rect(surf, Pal.GOLD, target.inflate(8, 8), pulse)


def draw_log(app, surf) -> None:
    W, H = surf.get_size()
    s, ui = app.state, app.ui
    w = 400
    h = 26 if app.log_collapsed else 148
    rect = pygame.Rect(10, H - 46 - 8 - h, w, h)
    h = h
    theme.panel(surf, rect, alpha=222)
    theme.text(surf, "CHRONICLE", (rect.x + 12, rect.y + 6), 11, Pal.GOLD, serif=True)
    hdr = pygame.Rect(rect.x, rect.y, rect.w, 24)
    if ui.over(hdr) and ui.clicked:
        ui.clicked = False
        app.log_collapsed = not app.log_collapsed
    theme.text(surf, "+" if app.log_collapsed else "-", (rect.right - 14, rect.y + 11), 14, Pal.MUTED, anchor="center")
    if app.log_collapsed:
        return
    y = rect.y + 28
    for note in s.notes[-6:][::-1]:
        ic, col = KIND_ICON.get(note.kind, KIND_ICON["info"])
        row = pygame.Rect(rect.x + 6, y - 1, rect.w - 12, 19)
        if note.region >= 0 and ui.over(row):
            pygame.draw.rect(surf, Pal.PANEL_HI, row, border_radius=0)
            if ui.clicked:
                ui.clicked = False
                app.focus_region(note.region)
        theme.icon(surf, ic, (rect.x + 18, y + 8), 11, col)
        txt = note.text if len(note.text) < 54 else note.text[:51] + "..."
        theme.text(surf, txt, (rect.x + 32, y), 12, Pal.OFFWHITE if note.turn >= s.turn - 1 else Pal.MUTED)
        ui.hover_tip(row, note.text) if len(note.text) >= 54 else None
        y += 19


def draw_toasts(app, surf) -> None:
    W = surf.get_width()
    y = 88
    for t in app.toasts[:4]:
        age = t["age"]
        k = min(1.0, age / 0.25) * min(1.0, (t["life"] - age) / 0.4)
        w = 420
        x = W // 2 - w // 2 - 80
        rect = pygame.Rect(x, int(y - 14 * (1 - min(1, age / 0.25))), w, 30)
        tmp = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(tmp, (*Pal.PANEL, 235), tmp.get_rect(), border_radius=0)
        pygame.draw.rect(tmp, (*KIND_ICON.get(t["kind"], KIND_ICON["info"])[1], 255), tmp.get_rect(), 1, border_radius=0)
        ic, col = KIND_ICON.get(t["kind"], KIND_ICON["info"])
        theme.icon(tmp, ic, (16, 15), 12, col)
        theme.text(tmp, t["text"][:62], (32, 15), 13, Pal.OFFWHITE, anchor="midleft")
        tmp.set_alpha(int(255 * max(0, k)))
        surf.blit(tmp, rect)
        y += 34
