"""Strategic AI for nations: a finite state machine (GROW / PREPARE / WAR / RECOVER)
choosing macro actions by weighted utility scores shaped by personality and threats."""
from __future__ import annotations

from game import config as C
from game.ai import army_ai, diplomacy_ai
from game.ai.personality import weights
from game.core import actions, data
from game.diplomacy import balance
from game.economy import economy
from game.military import army as armymod
from game.military import eras, strength
from game.technology import tech
from game.world import territory

UNIT_MIX = {"infantry": 0.50, "ranged": 0.25, "cavalry": 0.15, "siege": 0.10}


def take_turn(state, n) -> None:
    if n.researching is None:
        tech.choose_research(n, state.ai_research_priority(n))
    owned = state.regions_of(n.id)
    if not owned:
        return
    _update_fsm(state, n)
    if not (n.passive and not state.diplo.enemies(n.id)):
        diplomacy_ai.run(state, n)
        _macro(state, n)
        _extras(state, n)
    else:
        _macro(state, n, builds_only=True)
    army_ai.run(state, n)


def auto_manage(state, n) -> None:
    """Optional governor for the player: automatic development and a military budget (keeps the game light)."""
    if not state.regions_of(n.id):
        return
    if n.auto_develop and state.turn % 2 == 0:
        w = weights(n)
        builds = sorted((c for c in _candidates(state, n, w) if c[1] == "build" and c[0] > 0.4), key=lambda c: -c[0])
        for score, _, (r, bid) in builds[:3]:
            gold, _ = economy.building_cost(bid, r.level(bid))
            if n.gold - gold > 30 and actions.build(state, n, r, bid)[0]:
                break
    if n.military_budget > 0:
        n.recruit_credit = min(n.recruit_credit + n.military_budget * max(0.0, n.stats.get("income", 0.0)), 800.0)
        rally = army_ai.rally_region(state, n)
        men = sum(a.manpower for a in state.armies_of(n.id))
        for _ in range(8):
            unit = _pick_unit(state, n, men)
            if not rally or not unit:
                break
            cost = data.units()[unit]["cost"] * eras.cost_mult(n)
            if n.recruit_credit < cost or n.gold < cost + 20:
                break
            if not armymod.recruit(state, n, rally, unit, 100)[0]:
                break
            n.recruit_credit -= cost
            men += 100


# --------------------------------------------------------------------- FSM
def _update_fsm(state, n) -> None:
    enemies = state.diplo.enemies(n.id)
    n.ai_timer += 1
    if enemies:
        if n.ai_state != "WAR":
            n.ai_state, n.ai_timer = "WAR", 0
        return
    if n.ai_state == "WAR":
        n.ai_state, n.ai_timer = "RECOVER", 0
    elif n.ai_state == "RECOVER" and n.ai_timer > 10:
        n.ai_state, n.ai_timer = "GROW", 0
    elif n.ai_state == "PREPARE":
        t = n.ai_target
        if t < 0 or not state.nations[t].alive or state.diplo.allied(n.id, t) or state.diplo.has_truce(state, n.id, t) or n.ai_timer > 24:
            n.ai_state, n.ai_target, n.ai_timer = "GROW", -1, 0
    elif n.ai_state == "GROW" and n.ai_target >= 0:
        n.ai_state, n.ai_timer = "PREPARE", 0


def desired_army(state, n) -> float:
    w = weights(n)
    pop = n.stats.get("pop", 1000)
    pct = {"GROW": w["army_pct"], "PREPARE": w["army_pct"] * 1.8, "WAR": w["army_pct"] * 2.2, "RECOVER": w["army_pct"] * 0.6}[n.ai_state]
    if state.hegemon not in (None, n.id) and n.id in balance.coalition_members(state):
        pct *= 1.4                     # balance of power: raise military spending
    threats = sum(1 for o in state.foreign_neighbors(n.id) if state.diplo.get(o, n.id) < -20 or state.diplo.get(n.id, o) < -35)
    pct += 0.008 * threats
    surplus = max(0.0, n.gold - 350) * 1.2          # idle treasuries are turned into soldiers
    return max(250.0, pop * pct + surplus)


def _extras(state, n) -> None:
    """Roads between owned neighbours, harbour fleets and late-era strikes."""
    from game.world import roads
    from game import config as C
    owned = state.regions_of(n.id)
    if state.turn % 3 == 0 and n.gold > 120 and owned:
        for r in owned:
            for nb in r.neighbors:
                if r.id < nb and state.regions[nb].owner == n.id and roads.level(state, r.id, nb) < 2 and state.rng.random() < 0.25:
                    if roads.build(state, n, r.id, nb)[0]:
                        break
    if state.turn % 4 == 0 and n.gold > 200:
        for r in owned:
            if r.level("port") and r.fleet < 2 + r.level("port") and state.diplo.enemies(n.id):
                actions.recruit_ship(state, n, r)
                break
    if n.era >= 3 and state.diplo.enemies(n.id) and n.gold > 450 and state.turn % 3 == 0:
        for kind in ("rocket", "dynamite", "cannon"):
            if C.SPECIALS[kind][1] > n.era:
                continue
            for e in state.diplo.enemies(n.id):
                tg = [r for r in state.regions_of(e) if state.armies_in(r.id)]
                if tg and actions.special_strike(state, n, kind, tg[0].id)[0]:
                    return


# ------------------------------------------------------------------- macro
def _macro(state, n, builds_only: bool = False) -> None:
    w = weights(n)
    reserve = 25 + 15 * len(state.regions_of(n.id)) ** 0.5
    for _ in range(6):
        cands = _candidates(state, n, w)
        cands = [c for c in cands if c[0] > 0.15 and (not builds_only or c[1] == 'build')]
        if not cands:
            return
        cands.sort(key=lambda c: -c[0])
        done = False
        for score, kind, args in cands[:6]:
            if kind == "claim":
                cost = economy.claim_cost(state, n)
                if n.gold - cost < reserve * 0.5:
                    continue
                if territory.claim_region(state, n, args[0])[0]:
                    done = True
                    break
            elif kind == "build":
                r, bid = args
                gold, _ = economy.building_cost(bid, r.level(bid))
                if n.gold - gold < reserve * 0.4:
                    continue
                if actions.build(state, n, r, bid)[0]:
                    done = True
                    break
            elif kind == "recruit":
                r, unit, count = args
                if n.gold - data.units()[unit]["cost"] * count / 100 < reserve * 0.3:
                    continue
                if armymod.recruit(state, n, r, unit, count)[0]:
                    done = True
                    break
        if not done:
            return


def _candidates(state, n, w) -> list:
    out = []
    owned = state.regions_of(n.id)
    food_net = n.stats.get("food_net", 3.0)
    over = economy.overextension(state, n)
    unlocked = tech.unlocked_buildings(n)
    # ---- claim neighbouring free land
    free = {x for r in owned for x in r.neighbors if state.regions[x].owner is None}
    free |= {x for r in owned if r.level("port") for x in r.sea_links if state.regions[x].owner is None}
    for rid in free:
        r = state.regions[rid]
        s = w["expand"] * (2.2 + 1.6 * r.fertility + (0.6 if r.resource else 0.0))
        s *= 0.25 if over >= 3 else 0.5 if over >= 1 else 1.0
        if n.stats.get("net", 0) < 0:
            s *= 0.3
        out.append((s, "claim", (r,)))
    # ---- construction
    for r in owned:
        if r.queue or r.revolt_timer > 0:
            continue
        cap = economy.pop_cap(r, n)
        border_hostile = any(state.regions[x].owner is not None and state.regions[x].owner != n.id and state.diplo.get(state.regions[x].owner, n.id) < 0 for x in r.neighbors)
        if not r.queue:
            hl = min(r.houses) if len(r.houses) >= 1 else 0
            room = r.plots_used < r.slots or (r.houses and min(r.houses) < C.HOUSE_MAX_LEVEL)
            if room:
                want = 1.6 if r.pop > 0.6 * cap or len(r.houses) < 2 else 0.5
                out.append((want * w["military"] / (1 + 0.25 * len(r.houses)), "build", (r, "house")))
        for bid in unlocked:
            bd = data.buildings()[bid]
            lvl = r.level(bid)
            if lvl >= bd["max"] or (bd.get("coastal") and not r.coastal) or (lvl == 0 and r.plots_used + 1 > r.slots):
                continue
            s = {"farm": (1.8 if food_net < 3 else 0.6) * (r.fertility + 0.4),
                 "market": 0.9 * w["economy"] * (1.2 if r.pop > 3000 else 0.7),
                 "barracks": 0.55 * w["military"] * (1.6 if n.ai_state in ("PREPARE", "WAR") else 1.0),
                 "walls": 0.35 * (2.0 if border_hostile else 0.6) * (1.5 if n.ai_state == "WAR" else 1.0),
                 "workshop": 0.7 * w["economy"], "port": 1.1 if r.coastal and lvl == 0 else 0.4,
                 "university": 0.9 * w["economy"], "admin_center": 2.4 if over >= 1 else 0.3,
                 "roads": 0.0}.get(bid, 0.2)
            out.append((s / (1 + lvl) * (1.0 if r.tier == 0 else 1.15), "build", (r, bid)))
    # ---- recruitment
    men = sum(a.manpower for a in state.armies_of(n.id))
    want = desired_army(state, n)
    income = max(n.stats.get("income", 5.0), 1.0)
    affordable = n.stats.get("upkeep_army", 0.0) < 0.55 * income
    if men < want and affordable and owned:
        rally = army_ai.rally_region(state, n)
        unit = _pick_unit(state, n, men)
        if rally and unit:
            urgency = 1.4 if n.ai_state in ("PREPARE", "WAR") else 0.7
            left = int(economy.recruit_cap(rally, n) - rally.recruited_this_turn)
            count = 100 if n.gold < 600 else max(100, min(500, left // 100 * 100))
            if left >= 100:
                out.append((w["military"] * urgency * min(3.0, (want - men) / max(want, 1) * 3), "recruit", (rally, unit, count)))
    return out


def _pick_unit(state, n, men: float):
    have = {u: 0.0 for u in UNIT_MIX}
    for a in state.armies_of(n.id):
        for u, c in a.units.items():
            have[u] += c
    total = max(sum(have.values()), 1.0)
    best, gap = None, -9.0
    for u, share in UNIT_MIX.items():
        req = data.units()[u]["requires"]
        if req and not armymod.has_resource(state, n.id, req):
            continue
        if u == "siege" and men < 400:
            continue
        g = share - have[u] / total
        if g > gap:
            best, gap = u, g
    return best
