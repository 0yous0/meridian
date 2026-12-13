"""Sieges: undefended hostile regions fall slowly; fortified ones need numbers or siege engines."""
from __future__ import annotations

from game import config as C
from game.core import data
from game.economy import economy
from game.military import eras
from game.technology import tech
from game.world import territory


def attack_value(state, armies) -> float:
    ud = data.units()
    nation = state.nations[armies[0].owner]
    total = 0.0
    for a in armies:
        quality = (0.6 + 0.4 * min(1.0, a.supplies / 60)) * (0.6 + 0.4 * a.morale / 100)
        for u, n in a.units.items():
            f = ud[u]["siege"] * (1 + (tech.bonus(nation, "siege_power") if u == "siege" else 0))
            total += n / 100.0 * f * quality * eras.power_mult(nation)
    return total


def process(state) -> None:
    for r in state.regions:
        if r.owner is None:
            r.siege_by = -1
            continue
        here = state.armies_in(r.id)
        besiegers = [a for a in here if state.diplo.at_war(a.owner, r.owner)]
        defenders = [a for a in here if a.owner == r.owner or state.diplo.allied(a.owner, r.owner)]
        if not besiegers or defenders:
            if r.siege_by >= 0 and not besiegers:
                r.siege_progress = max(0.0, r.siege_progress - 15.0)
                if r.siege_progress == 0:
                    r.siege_by = -1
            continue
        by_nation = {}
        for a in besiegers:
            by_nation.setdefault(a.owner, []).append(a)
        lead = max(by_nation, key=lambda n: sum(a.manpower for a in by_nation[n]))
        group = by_nation[lead]
        if r.siege_by != lead:
            r.siege_by, r.siege_progress = lead, 0.0
            state.notify(f"{state.nations[lead].name} lays siege to {r.name}.", "war",
                         who=r.owner if r.owner == state.player_id else (lead if lead == state.player_id else None), region=r.id)
        fort = economy.fort_value(r, state.nations[r.owner])
        ratio = attack_value(state, group) / max(fort, 1.0)
        for a in group:
            a.besieging = r.id
            for u in a.units:
                a.units[u] *= 0.995
        r.pop = max(150.0, r.pop * 0.995)
        r.stability = max(0.0, r.stability - 2.0)
        if ratio < 0.35:
            if state.turn % 3 == 0:
                state.notify(f"The siege of {r.name} is stalled: too few troops or siege engines for its defences.", "info", who=lead, region=r.id)
            continue
        r.siege_progress += min(45.0, C.SIEGE_BASE_RATE * ratio ** 0.8)
        if r.siege_progress >= 100:
            old = r.owner
            territory.transfer_region(state, r, lead, "siege")
            state.notify(f"{r.name} has fallen to {state.nations[lead].name}.", "war",
                         who=lead if lead == state.player_id or old == state.player_id else None, region=r.id)
            if lead == state.player_id:
                state.flag("capture")
            if not state.diplo.is_defensive_war(lead, old):
                state.nations[lead].infamy += 3
