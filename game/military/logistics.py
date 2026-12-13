"""Supply: armies far from friendly territory starve, lose morale and fight worse."""
from __future__ import annotations

import heapq

from game import config as C
from game.core.util import clamp
from game.technology import tech
from game.world import roads


def supply_distances(state, nid: int) -> dict:
    """Weighted distance from the nearest friendly region (own or allied) to every region."""
    friends = {nid} | state.diplo.allies_of(nid)
    dist, heap = {}, []
    for r in state.regions:
        if r.owner in friends:
            dist[r.id] = 0.0
            heap.append((0.0, r.id))
    heapq.heapify(heap)
    while heap:
        d, rid = heapq.heappop(heap)
        if d > dist.get(rid, 1e9):
            continue
        r = state.regions[rid]
        steps = [(n, state.regions[n].terrain_info["supply"] * (1 - 0.12 * roads.level(state, rid, n))) for n in r.neighbors]
        if r.owner in friends and r.level("port") > 0:
            steps += [(n, 1.5) for n in r.sea_links]
        for n, cost in steps:
            nd = d + cost
            if nd < dist.get(n, 1e9):
                dist[n] = nd
                heapq.heappush(heap, (nd, n))
    return dist


def supply_range(state, nid: int) -> float:
    return C.SUPPLY_BASE_RANGE + tech.bonus(state.nations[nid], "supply_range") + 0.04 * roads.total_levels(state, nid)


def supply_target(state, army, dists=None) -> tuple:
    d = (dists or supply_distances(state, army.owner)).get(army.region, 99.0)
    rng = supply_range(state, army.owner)
    if d == 0:
        return 100.0, d
    if d <= rng:
        return 95.0, d
    size_pen = max(0, army.manpower - 6000) / 1000.0 * 2.0
    return clamp(100 - (d - rng) * C.SUPPLY_FALLOFF - size_pen, 0, 100), d


def label(v: float) -> str:
    return "Good" if v >= 70 else "Strained" if v >= 40 else "Low" if v >= 20 else "Starving"


def morale_label(v: float) -> str:
    return "High" if v >= 70 else "Steady" if v >= 45 else "Shaken" if v >= 25 else "Breaking"


def process(state) -> None:
    """Update supplies, attrition, morale and organisation for every army."""
    cache = {}
    for a in sorted(state.armies.values(), key=lambda x: x.id):
        if a.owner not in cache:
            cache[a.owner] = supply_distances(state, a.owner)
        target, d = supply_target(state, a, cache[a.owner])
        a.supplies = clamp(a.supplies + clamp(target - a.supplies, -12, 20), 0, 100)
        if a.supplies < 40:
            rate = (40 - a.supplies) / 40.0 * 0.04
            for u in a.units:
                a.units[u] = a.units[u] * (1 - rate)
            if state.player_id == a.owner and a.supplies < 25 and state.turn % 2 == 0:
                state.notify(f"{a.name} is starving and wasting away in {state.regions[a.region].name}!", "bad", who=a.owner, region=a.region)
        friendly = d == 0
        if a.supplies < 20:
            a.morale -= 6
        elif friendly and a.supplies >= 50:
            a.morale += 3
        else:
            a.morale += 0.5
        if state.nations[a.owner].unpaid:
            a.morale -= 5
            for u in a.units:
                a.units[u] *= 0.94
        a.org = a.org - (4 if a.moved else 0) + (0 if a.moved else (8 if friendly else 3))
        a.morale, a.org = clamp(a.morale, 0, 100), clamp(a.org, 0, 100)
        if a.manpower < 50:
            state.remove_army(a.id)
