"""Power estimates used by diplomacy, balance of power and AI."""
from __future__ import annotations

from game.core import data
from game.economy import economy


def army_power(state, army) -> float:
    ud = data.units()
    men = sum(n * (ud[u]["attack"] + ud[u]["defense"]) / 2 for u, n in army.units.items())
    return men * (0.55 + 0.45 * army.morale / 100) * (0.6 + 0.4 * min(1.0, army.supplies / 60)) * (1 + 0.04 * army.commander.skill)


def military_power(state, nid: int) -> float:
    n = state.nations[nid]
    from game.technology import tech
    from game.military import eras
    mult = (1 + tech.bonus(n, "army_attack") + tech.bonus(n, "army_defense")) * eras.power_mult(n)
    return sum(army_power(state, a) for a in state.armies_of(nid)) * mult


def nation_power(state, nid: int) -> float:
    """Military + economic + demographic weight in a single comparable number."""
    ver, cache = state._power_turn
    key = (state.turn, state.map_version, sum(a.manpower for a in state.armies.values()) // 200)
    if ver != key:
        cache = {}
        state._power_turn = (key, cache)
    if nid not in cache:
        owned = state.regions_of(nid)
        n = state.nations[nid]
        eco = n.stats.get("income", 0.0) * 6 + sum(r.pop for r in owned) / 150.0 + len(owned) * 40
        cache[nid] = military_power(state, nid) + eco
    return cache[nid]
