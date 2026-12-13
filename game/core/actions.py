"""Player/AI actions. Both sides use these so the rules are identical."""
from __future__ import annotations

from game import config as C
from game.core import data
from game.economy import economy
from game.military import army as armymod
from game.technology import tech
from game.world import territory


def can_build(state, nation, region, bid: str, idx=None) -> tuple:
    if region.owner != nation.id:
        return False, "Not your territory."
    if region.revolt_timer > 0:
        return False, "Region is in revolt."
    if region.queue:
        return False, "Another building is already under construction here."
    if bid == "house":
        if idx is None:
            idx = len(region.houses) if region.plots_used < region.slots else (min(range(len(region.houses)), key=lambda i: region.houses[i]) if region.houses else None)
            if idx is None:
                return False, "No free plots."
        lvl = region.houses[idx] if idx < len(region.houses) else 0
        if lvl >= C.HOUSE_MAX_LEVEL:
            return False, "Houses are already at their best."
        if idx >= len(region.houses) and region.plots_used >= region.slots:
            return False, f"No free plots ({region.slots} max for a {region.tier_name})."
        gold, mat = economy.house_cost(lvl)
    else:
        d = data.buildings()[bid]
        if bid not in tech.unlocked_buildings(nation):
            return False, f"Requires the {data.techs()[d['unlock']]['label']} technology."
        if d.get("coastal") and not region.coastal:
            return False, "Requires a coastal region."
        lvl = region.level(bid)
        if lvl >= d["max"]:
            return False, "Already at maximum level."
        if lvl == 0 and region.plots_used >= region.slots:
            return False, f"No free plots ({region.slots} max for a {region.tier_name}: grow the settlement)."
        gold, mat = economy.building_cost(bid, lvl)
    if nation.gold < gold:
        return False, f"Needs {gold} gold."
    if nation.materials < mat:
        return False, f"Needs {mat} materials."
    return True, ""


def build(state, nation, region, bid: str, idx=None) -> tuple:
    ok, why = can_build(state, nation, region, bid, idx)
    if not ok:
        return False, why
    if bid == "house":
        if idx is None:
            idx = len(region.houses) if region.plots_used < region.slots else min(range(len(region.houses)), key=lambda i: region.houses[i])
        lvl = region.houses[idx] if idx < len(region.houses) else 0
        gold, mat = economy.house_cost(lvl)
        region.queue = {"building": "house", "level": lvl + 1, "idx": idx, "progress": 0.0, "turns": 2 + lvl // 2}
        name = "House" if lvl == 0 else f"House (level {lvl + 1})"
    else:
        d = data.buildings()[bid]
        lvl = region.level(bid)
        gold, mat = economy.building_cost(bid, lvl)
        region.queue = {"building": bid, "level": lvl + 1, "progress": 0.0, "turns": d["turns"] + lvl // 2}
        name = d["label"]
    nation.gold -= gold
    nation.materials -= mat
    if nation.is_player:
        state.flag("develop")
    return True, f"Construction of {name} started in {region.name}."


def cancel_build(state, nation, region) -> tuple:
    if not region.queue:
        return False, "Nothing under construction."
    q = region.queue
    gold, mat = economy.building_cost(q["building"], q["level"] - 1)
    nation.gold += gold * 0.5
    nation.materials += mat * 0.5
    region.queue = None
    return True, "Construction cancelled (half the cost refunded)."


def set_tax(state, nation, policy: str) -> None:
    nation.tax = policy
    if nation.is_player:
        state.flag("economy")


def set_research(state, nation, tech_id: str) -> tuple:
    if tech_id not in tech.available(nation):
        return False, "Not available yet."
    if nation.researching != tech_id:
        nation.researching = tech_id
    return True, f"Researching {data.techs()[tech_id]['label']}."


claim = territory.claim_region
recruit = armymod.recruit


def attack(state, nation, target_rid: int, fraction: float) -> tuple:
    """OpenFront-style order: send a share of your field troops at a territory."""
    target = state.regions[target_rid]
    if target.owner == nation.id:
        return False, "That territory is already yours."
    if target.owner is not None and not state.diplo.at_war(nation.id, target.owner):
        return False, f"You are not at war with {state.nations[target.owner].name}. Declare war first (Diplomacy)."
    cands = []
    for a in state.armies_of(nation.id):
        if a.retreating:
            continue
        path, cost = armymod.find_path(state, nation.id, a.region, target_rid)
        if path is None:
            continue
        cands.append((cost, a.id))
    if not cands:
        return False, "None of your armies can reach that territory."
    cands.sort()
    total = sum(state.armies[i].manpower for _, i in cands)
    want, sent, n = total * fraction, 0, 0
    for _, aid in cands:
        a = state.armies[aid]
        if sent >= want and n > 0:
            break
        armymod.order_move(state, a, target_rid)
        sent += a.manpower
        n += 1
    if nation.is_player:
        state.flag("attack")
    return True, f"{n} army{'s' if n > 1 else ''} ({int(sent):,} men) march on {target.name}."


def recruit_ship(state, nation, region) -> tuple:
    from game.military import eras
    if region.owner != nation.id:
        return False, "Not your territory."
    if region.level("port") < 1:
        return False, "Needs a Port."
    if region.fleet >= 3 + 2 * region.level("port"):
        return False, "The harbour cannot hold more ships."
    gold = C.SHIP_COST * eras.cost_mult(nation)
    if nation.gold < gold:
        return False, f"Needs {gold:.0f} gold."
    nation.gold -= gold
    region.fleet += 1
    if nation.is_player:
        state.flag("fleet")
    return True, f"A ship joins the fleet guarding {region.name}."


def special_strike(state, nation, kind: str, target_rid: int) -> tuple:
    """Costly late-era weapons: cannon barrage, dynamite, rocket strike."""
    from game.military import eras
    label, min_era, gold, hops, kill, wall_dmg, stab, cd = C.SPECIALS[kind]
    if nation.era < min_era:
        return False, f"{label} needs the {C.ERA_NAMES[min_era]}."
    target = state.regions[target_rid]
    if target.owner is None or not state.diplo.at_war(nation.id, target.owner):
        return False, "You can only strike regions of a nation you are at war with."
    if nation.cooldowns.get(kind, 0) > state.turn:
        return False, f"Not ready ({nation.cooldowns[kind] - state.turn} ticks)."
    if nation.gold < gold:
        return False, f"Needs {gold} gold."
    near = {r.id for r in state.regions_of(nation.id)}
    frontier, d = set(near), 0
    while d < hops and target_rid not in frontier:
        frontier |= {n for i in frontier for n in state.regions[i].neighbors}
        d += 1
    if target_rid not in frontier:
        return False, f"Out of range ({hops} territories from your border)."
    nation.gold -= gold
    nation.cooldowns[kind] = state.turn + cd
    dead = 0
    for a in state.armies_in(target_rid):
        if a.owner != nation.id and state.diplo.at_war(nation.id, a.owner):
            for u in a.units:
                cut = a.units[u] * kill
                a.units[u] -= cut
                dead += cut
            a.morale = max(0.0, a.morale - 25)
    for _ in range(wall_dmg):
        for b in ("walls", "barracks"):
            if target.buildings.get(b):
                target.buildings[b] -= 1
                if target.buildings[b] <= 0:
                    del target.buildings[b]
                break
    target.stability = max(0.0, target.stability - stab)
    target.pop *= 1 - kill * 0.15
    from game.military import aftermath
    aftermath.add_casualties(state, target, dead + target.pop * kill * 0.02)
    target.fought = 3
    state.diplo.grudge[(target.owner, nation.id)] = state.diplo.grudge.get((target.owner, nation.id), 0.0) + 5
    state.notify(f"{label} hits {target.name}: about {int(dead):,} soldiers fall.", "war", who=None if nation.id != state.player_id else nation.id, region=target_rid)
    state.fx.append({"kind": kind, "region": target_rid, "age": 0.0})
    return True, f"{label} on {target.name}."
