"""AI army control: assemble a doom-stack at a rally point, pick targets, retreat when starving."""
from __future__ import annotations

from game.economy import economy
from game.military import army as armymod
from game.military import siege, strength


def rally_region(state, n):
    """Owned region closest to the current target / enemy (fallback: biggest region)."""
    owned = [r for r in state.regions_of(n.id) if r.revolt_timer == 0]
    if not owned:
        return None
    targets = [state.regions[x] for x in _enemy_ids(state, n)]
    if not targets:
        cap = state.capital_of(n.id)
        return cap if cap in owned else owned[0]
    def score(r):
        d = min((abs(r.center[0] - t.center[0]) + abs(r.center[1] - t.center[1])) for t in targets)
        return d - r.pop / 4000.0
    return min(owned, key=score)


def _enemy_ids(state, n) -> list:
    enemies = set(state.diplo.enemies(n.id))
    if not enemies and n.ai_target >= 0 and n.ai_state == "PREPARE":
        enemies = {n.ai_target}
    return [r.id for e in enemies for r in state.regions_of(e)]


def _nearest_owned(state, a):
    owned = [r for r in state.regions_of(a.owner)]
    if not owned:
        return None
    return min(owned, key=lambda r: abs(r.center[0] - state.regions[a.region].center[0]) + abs(r.center[1] - state.regions[a.region].center[1]))


def run(state, n) -> None:
    for rid in {a.region for a in state.armies_of(n.id)}:
        armymod.merge_in_region(state, n.id, rid)
    armies = state.armies_of(n.id)
    enemies = state.diplo.enemies(n.id)
    owned_ids = {r.id for r in state.regions_of(n.id)}
    rally = rally_region(state, n)
    for a in armies:
        if a.id not in state.armies or a.retreating:
            continue
        if not enemies:
            if a.path:
                continue
            dest = rally if rally else _nearest_owned(state, a)
            if dest and a.region != dest.id:
                armymod.order_move(state, a, dest.id)
            continue
        _wartime(state, n, a, enemies, owned_ids, rally)


def _wartime(state, n, a, enemies, owned_ids, rally) -> None:
    here = state.regions[a.region]
    if a.supplies < 30 or a.morale < 30:
        home = _nearest_owned(state, a)
        if home and a.region != home.id:
            armymod.order_move(state, a, home.id)
            a.retreating = True
        return
    if a.besieging >= 0 and state.regions[a.besieging].owner in enemies:
        return
    # enemy armies threatening adjacent own regions
    my_power = strength.army_power(state, a)
    for nid in here.neighbors:
        foes = [o for o in state.armies_in(nid) if o.owner in enemies]
        if foes and nid in owned_ids and my_power > 1.15 * sum(strength.army_power(state, f) for f in foes):
            armymod.order_move(state, a, nid)
            return
    if a.path:
        return
    # assemble before marching: wait for the rally stack unless already large
    if rally and a.region != rally.id and a.region in owned_ids and a.manpower < 2500:
        armymod.order_move(state, a, rally.id)
        return
    targets = [r for r in state.regions if r.owner in enemies]
    if not targets:
        return
    targets.sort(key=lambda r: abs(r.center[0] - here.center[0]) + abs(r.center[1] - here.center[1]))
    best, best_score = None, -1e9
    av = siege.attack_value(state, [a])
    for t in targets[:7]:
        path, cost = armymod.find_path(state, n.id, a.region, t.id)
        if path is None:
            continue
        fort = economy.fort_value(t, state.nations[t.owner])
        if av < 0.4 * fort:
            continue
        foes = sum(strength.army_power(state, o) for o in state.armies_in(t.id) if o.owner in enemies)
        if foes > 1.2 * my_power:
            continue
        score = 6 + t.pop / 1500 + t.tier * 3 - cost * 1.2 - fort / 12
        if score > best_score:
            best, best_score = t, score
    if best is not None and a.region != best.id:
        armymod.order_move(state, a, best.id)
