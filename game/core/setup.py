"""New-game creation: nations, starting regions, diplomacy."""
from __future__ import annotations

import random

from game import config as C
from game.core import data
from game.core.models import Nation
from game.core.state import GameState
from game.diplomacy.diplomacy import Diplomacy
from game.technology import tech
from game.core.util import dist


def describe_start(region) -> dict:
    """Advantages / disadvantages shown before the player commits to a location."""
    pros, cons = [], []
    t = region.terrain
    if region.coastal:
        pros += ["Coastal: fishing, trade and naval reach (Ports)"]
        cons += ["Exposed coastline"] if t == "plains" else []
    if t == "plains":
        pros += ["Fertile plains: fast population growth"]
        cons += ["Open terrain is easy to invade"]
    elif t == "mountain":
        pros += ["Highly defensible terrain", "Rich in materials"]
        cons += ["Poor farmland, slow expansion", "Mountain marches are slow"]
    elif t == "hills":
        pros += ["Defensible hills with good materials"]
        cons += ["Modest farmland"]
    elif t == "forest":
        pros += ["Timber and materials; defensible woodland"]
        cons += ["Thin soils slow early growth"]
    elif t == "desert":
        pros += ["Caravan trade goods are common"]
        cons += ["Severe food shortage risk", "Harsh logistics for armies"]
    if region.river:
        pros.append("River valley: extra food and trade")
    if region.resource:
        r = C.RESOURCES[region.resource]
        pros.append(f"Resource: {r['label']} ({r['kind']})")
    n = len(region.neighbors)
    if n >= 5:
        pros.append("Many neighbours: room to expand")
        cons.append("Many borders to defend")
    elif n <= 2:
        pros.append("Few borders: naturally secure")
        cons.append("Limited land routes for expansion")
    cap = 3000 + 9000 * region.fertility + (1500 if region.river else 0) + (1500 if region.coastal else 0)
    potential = "High" if cap > 11000 else "Medium" if cap > 6500 else "Low"
    return {"pros": pros, "cons": cons, "potential": potential, "cap": cap}


def _found(state, nation, region) -> None:
    region.owner = nation.id
    region.culture = nation.id
    region.pop = C.START_POP * (0.6 + 0.4 * region.fertility)
    region.stability = 65.0
    nation.capital = region.id


def new_game(seed: int, mapdata, start_region: int | None = None, player_name: str = "Republic of Meridia", ai_count: int | None = None, tutorial: bool = False, color: tuple | None = None) -> GameState:
    for r in mapdata.regions:
        r.reset_dynamic()
    state = GameState(seed, mapdata)
    rng = random.Random(seed + 17)
    state.diplo = Diplomacy()
    regions = mapdata.regions
    if start_region is None:
        start_region = rng.choice([r.id for r in regions if len(r.neighbors) >= 2])
    player = Nation(0, player_name, "Meridian", tuple(color) if color else (150, 42, 62), "balanced", True)
    state.nations[0] = player
    # AI nations: farthest-point spacing from all chosen starts
    pool = data.nations()[:]
    rng.shuffle(pool)
    starts = [start_region]
    ai_count = C.AI_NATION_COUNT if ai_count is None else ai_count
    for _ in range(min(ai_count, len(regions) - 1)):
        cands = [r for r in regions if r.id not in starts and len(r.neighbors) >= 1]
        pick = max(cands, key=lambda r: min(dist(r.center, regions[s].center) for s in starts) * (0.8 + 0.4 * rng.random()))
        starts.append(pick.id)
    for i, rid in enumerate(starts[1:], start=1):
        d = pool[(i - 1) % len(pool)]
        col = tuple(d["color"])
        if sum(abs(a - b) for a, b in zip(col, player.color)) < 90:        # keep rivals visually distinct from your tribe
            col = tuple(255 - c for c in col)
        state.nations[i] = Nation(i, d["name"], d["adjective"], col, d["personality"])
    for i, rid in enumerate(starts):
        n = state.nations[i]
        n.gold, n.food, n.materials = C.START_GOLD, C.START_FOOD, C.START_MATERIALS
        r = regions[rid]
        if r.coastal:
            n.gold += 20
        if r.terrain in ("mountain", "hills", "forest"):
            n.materials += 20
        if r.terrain == "desert":
            n.gold += 30
        _found(state, n, r)
        if not n.is_player:
            tech.choose_research(n, state.ai_research_priority(n))
    state.tutorial_mode = tutorial
    if tutorial:
        player.gold += 300
        player.military_budget = 0.5
        player.auto_develop = False
        for n in state.nations.values():
            n.passive = not n.is_player
        from game import tutorial
        tutorial.give_enemy_garrison(state)
    state.mark_map_changed()
    state.notify(f"{player.name} is founded in {regions[start_region].name}. Develop your settlement, then expand.", "good", who=0, region=start_region)
    return state
