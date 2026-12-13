"""Balance of power: dominant empires provoke the others into cooperating against them."""
from __future__ import annotations

from game import config as C
from game.military import strength


def update(state) -> None:
    alive = [n for n in state.alive_nations()]
    if len(alive) < 3:
        state.hegemon = None
        return
    powers = {n.id: strength.nation_power(state, n.id) for n in alive}
    total = sum(powers.values()) or 1.0
    ranked = sorted(powers, key=powers.get, reverse=True)
    top, second = ranked[0], ranked[1]
    reg_share = len(state.regions_of(top)) / max(1, state.total_regions())
    heg = None
    if (powers[top] / total >= 0.30 and powers[top] >= 1.4 * powers[second]) or reg_share >= 0.33:
        heg = top
    if heg != state.hegemon:
        if heg is not None:
            nm = state.nations[heg].name
            who = state.player_id if heg == state.player_id else None
            state.notify(f"{nm} has become the dominant power. Rival states begin to fear it and look for allies.", "diplo", who=who)
            if heg == state.player_id:
                state.notify("Balance of power: neighbours will now cooperate against you. Expect coalitions.", "diplo", who=heg)
        else:
            state.notify("The balance of power has stabilised; no empire dominates the world.", "diplo", who=None)
    state.hegemon = heg
    state.rankings = {
        "power": ranked, "regions": sorted(powers, key=lambda i: -len(state.regions_of(i))),
        "income": sorted(powers, key=lambda i: -state.nations[i].stats.get("income", 0)),
        "military": sorted(powers, key=lambda i: -strength.military_power(state, i)),
    }


def coalition_members(state) -> list:
    """Nations (not the hegemon) that border the hegemon or fear it."""
    h = state.hegemon
    if h is None:
        return []
    return [n.id for n in state.alive_nations() if n.id != h and (n.id in state.foreign_neighbors(h) or state.diplo.at_war(n.id, h))]
