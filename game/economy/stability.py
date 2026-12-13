"""Stability: every region drifts toward a target built from clearly named factors."""
from __future__ import annotations

from game import config as C
from game.core.util import clamp
from game.economy import economy
from game.technology import tech


def breakdown(state, region, nation) -> list:
    """Return [(label, value)] explaining the region's target stability."""
    parts = [("Base order", 62.0)]
    pol = C.TAX_POLICIES[nation.tax]
    if pol["stab"]:
        parts.append((pol["label"], float(pol["stab"])))
    gar = 1.5 * region.level("barracks")
    if gar:
        parts.append(("Garrison barracks", gar))
    if region.corpses > 150:
        parts.append(("Unburied dead", -min(15.0, region.corpses / 150)))
    adm = 3.0 * region.level("admin_center")
    if adm:
        parts.append(("Administrative center", adm))
    pros = region.level("market") + region.level("roads")
    if pros:
        parts.append(("Prosperity & roads", float(pros)))
    t = tech.bonus(nation, "stability")
    if t:
        parts.append(("Technology & law", t))
    if region.id == nation.capital:
        parts.append(("Seat of government", 6.0))
    if nation.starve > 0:
        parts.append(("Famine", -(12 + 18 * nation.starve)))
    if nation.war_exhaustion > 0:
        parts.append(("War exhaustion", -0.25 * nation.war_exhaustion))
    if region.conquered_timer > 0:
        parts.append(("Recent conquest", -1.6 * region.conquered_timer))
    if region.culture is not None and region.culture != nation.id:
        parts.append(("Foreign culture", -8.0))
    over = economy.overextension(state, nation)
    if over > 0:
        parts.append(("Overextended empire", -C.OVEREXTENSION_STAB * over))
    if nation.unpaid:
        parts.append(("Unpaid soldiers", -6.0))
    if any(a.owner == nation.id for a in state.armies_in(region.id)):
        parts.append(("Army presence", 4.0))
    return parts


def label(stab: float) -> str:
    return "Prosperous" if stab >= 75 else "Stable" if stab >= 50 else "Uneasy" if stab >= 35 else "Unrest" if stab >= 20 else "Rebellious"


def process(state) -> None:
    for nation in sorted(state.alive_nations(), key=lambda n: n.id):
        for r in state.regions_of(nation.id):
            target = clamp(sum(v for _, v in breakdown(state, r, nation)), 0.0, 100.0)
            r.stability = clamp(r.stability + clamp(target - r.stability, -3.0, 3.0), 0.0, 100.0)
            if r.conquered_timer > 0:
                r.conquered_timer -= 1
            if r.culture != nation.id and r.culture is not None and r.conquered_timer == 0 and state.rng.random() < 0.025:
                r.culture = nation.id
                state.notify(f"{r.name} has assimilated into {nation.adjective} culture.", "good", who=nation.id, region=r.id)
            _revolt_check(state, nation, r)


def _revolt_check(state, nation, r) -> None:
    if r.revolt_timer > 0:
        r.revolt_timer -= 1
        return
    if r.stability >= 20:
        return
    risk = (20 - r.stability) / 100.0 + 0.05
    if any(a.owner == nation.id for a in state.armies_in(r.id)):
        risk *= 0.3
    if state.rng.random() >= risk:
        return
    r.revolt_timer = 3
    r.pop *= 0.93
    if r.buildings:
        b = state.rng.choice(sorted(r.buildings))
        r.buildings[b] -= 1
        if r.buildings[b] <= 0:
            del r.buildings[b]
    state.notify(f"Rebellion in {r.name}! Output is halted and buildings were damaged.", "bad", who=nation.id, region=r.id)
    if r.stability < 8 and not any(a.owner == nation.id for a in state.armies_in(r.id)) and state.rng.random() < 0.4:
        r.owner = None
        r.revolt_timer = 0
        r.queue = None
        r.siege_by = -1
        state.mark_map_changed(r.id)
        state.notify(f"{r.name} has broken away from {nation.name}!", "bad", who=None, region=r.id)
