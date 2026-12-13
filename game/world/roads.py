"""Road network: roads connect territories (and the castles, houses and ports inside them).
More road levels = faster marches, better supply, richer trade and quicker recruitment."""
from __future__ import annotations

from game import config as C


def key(a: int, b: int) -> tuple:
    return (a, b) if a < b else (b, a)


def level(state, a: int, b: int) -> int:
    ra, rb = state.regions[a], state.regions[b]
    if ra.owner is None or rb.owner is None:
        return 0
    if ra.owner != rb.owner and not state.diplo.allied(ra.owner, rb.owner):
        return 0
    return state.roads.get(key(a, b), 0)


def total_levels(state, nid: int) -> int:
    t = 0
    for (a, b), lv in state.roads.items():
        if state.regions[a].owner == nid and state.regions[b].owner == nid:
            t += lv
    return t


def network_mult(state, nid: int) -> float:
    """Empire-wide bonus: every road level makes trade, recruitment and marches a little better."""
    return 1.0 + min(0.6, 0.03 * total_levels(state, nid))


def cost(state, nation, a: int, b: int) -> float:
    from game.military import eras
    return C.ROAD_COST * (1 + state.roads.get(key(a, b), 0)) * eras.cost_mult(nation) * 0.6


def can_build(state, nation, a: int, b: int) -> tuple:
    ra, rb = state.regions[a], state.regions[b]
    if b not in ra.neighbors:
        return False, "Roads only join bordering territories."
    if ra.owner != nation.id or rb.owner != nation.id:
        return False, "Both territories must be yours."
    lv = state.roads.get(key(a, b), 0)
    if lv >= C.ROAD_MAX_LEVEL:
        return False, "Road is at its best level."
    c = cost(state, nation, a, b)
    if nation.gold < c:
        return False, f"Needs {c:.0f} gold."
    return True, ""


def build(state, nation, a: int, b: int) -> tuple:
    ok, why = can_build(state, nation, a, b)
    if not ok:
        return False, why
    nation.gold -= cost(state, nation, a, b)
    state.roads[key(a, b)] = state.roads.get(key(a, b), 0) + 1
    state.mark_map_changed()
    if nation.is_player:
        state.flag("road")
    return True, f"Road between {state.regions[a].name} and {state.regions[b].name} improved to level {state.roads[key(a, b)]}."


def connected_to_capital(state, nid: int) -> set:
    cap = state.capital_of(nid)
    if cap is None:
        return set()
    seen, stack = {cap.id}, [cap.id]
    while stack:
        i = stack.pop()
        for n in state.regions[i].neighbors:
            if n not in seen and level(state, i, n) > 0 and state.regions[n].owner == nid:
                seen.add(n)
                stack.append(n)
    return seen
