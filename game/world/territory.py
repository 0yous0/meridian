"""Ownership changes: conquest, claiming land, nation elimination."""
from __future__ import annotations

from game import config as C
from game.core import data


def transfer_region(state, region, new_owner: int, reason: str = "conquest") -> None:
    old = region.owner
    region.owner = new_owner
    if region.culture is None:
        region.culture = old
    region.pop = max(150.0, region.pop * 0.92)
    region.stability = min(region.stability, 35.0)
    region.conquered_timer = 12
    region.revolt_timer = 0
    region.queue = None
    region.siege_by = -1
    region.siege_progress = 0.0
    for b in list(region.buildings):
        if state.rng.random() < 0.2:
            region.buildings[b] -= 1
            if region.buildings[b] <= 0:
                del region.buildings[b]
    for a in state.armies.values():
        if a.besieging == region.id:
            a.besieging = -1
    state.mark_map_changed(region.id)
    if old is None:
        return
    onat = state.nations[old]
    if onat.capital == region.id:
        onat.capital = -1
    state.diplo.record_capture(new_owner, old)
    if not state.regions_of(old):
        eliminate_nation(state, old, new_owner)
    elif onat.capital == -1:
        cap = state.capital_of(old)
        onat.capital = cap.id if cap else -1


def eliminate_nation(state, nid: int, by: int = -1) -> None:
    n = state.nations[nid]
    n.alive = False
    for a in list(state.armies_of(nid)):
        state.remove_army(a.id)
    state.diplo.remove_nation(nid)
    if by >= 0:
        state.notify(f"{n.name} has been wiped from the map by {state.nations[by].name}.", "war", who=None)
    else:
        state.notify(f"{n.name} has collapsed.", "war", who=None)
    state.proposals = [p for p in state.proposals if p["from"] != nid]


def claim_region(state, nation, region) -> tuple:
    """Peacefully settle an adjacent unclaimed region. Returns (ok, message)."""
    from game.economy import economy
    ok, why = can_claim(state, nation, region)
    if not ok:
        return False, why
    nation.claim_cd = C.CLAIM_COOLDOWN
    region.owner = nation.id
    region.culture = nation.id
    region.pop = C.START_POP * (0.5 + 0.5 * region.fertility) * 0.7
    region.stability = 55.0
    region.conquered_timer = 4
    region.buildings = {}
    region.tier = 0
    state.mark_map_changed(region.id)
    if nation.is_player:
        state.flag("claim")
    state.notify(f"{nation.name} settles {region.name}.", "info", who=nation.id if nation.is_player else None, region=region.id)
    return True, f"{region.name} claimed."


def can_claim(state, nation, region) -> tuple:
    from game.economy import economy
    if region.owner is not None:
        return False, "Already owned."
    reachable = False
    for nid in region.neighbors:
        if state.regions[nid].owner == nation.id:
            reachable = True
    for nid in region.sea_links:
        s = state.regions[nid]
        if s.owner == nation.id and s.level("port") > 0:
            reachable = True
    if not reachable:
        return False, "Must border your territory (or be linked by a port)."
    if nation.claim_cd > 0:
        return False, f"Settlers are still preparing ({nation.claim_cd} ticks)."
    return True, ""


def army_claims(state) -> None:
    """Armies that finish a march inside unclaimed land settle it for their nation (free expansion by presence)."""
    for a in sorted(state.armies.values(), key=lambda x: x.id):
        r = state.regions[a.region]
        n = state.nations[a.owner]
        if r.owner is None and not a.path and n.claim_cd == 0:
            n.claim_cd = C.CLAIM_COOLDOWN
            r.owner, r.culture = n.id, n.id
            r.pop = C.START_POP * (0.5 + 0.5 * r.fertility) * 0.7
            r.stability, r.conquered_timer, r.buildings, r.tier = 55.0, 4, {}, 0
            state.mark_map_changed(r.id)
            state.notify(f"{n.name} settles {r.name}.", "info", who=n.id if n.is_player else None, region=r.id)
            if n.is_player:
                state.flag("claim")
