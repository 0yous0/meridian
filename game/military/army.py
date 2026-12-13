"""Armies: recruiting, merging, splitting, pathfinding and movement."""
from __future__ import annotations

import heapq
import math

from game import config as C
from game.core import data
from game.core.models import Army, Commander, UNIT_TYPES
from game.core.util import person_name
from game.economy import economy
from game.military import eras
from game.world import roads
from game.technology import tech


# ----------------------------------------------------------------- pathing
def move_cost(state, nid: int, a: int, b: int):
    ra, rb = state.regions[a], state.regions[b]
    if rb.owner not in (None, nid) and not (state.diplo.at_war(nid, rb.owner) or state.diplo.allied(nid, rb.owner)):
        return None
    if b in ra.neighbors:
        cost = rb.terrain_info["move"]
        cost *= 1 - 0.17 * roads.level(state, a, b)
        return cost
    if b in ra.sea_links and ra.owner in (nid,) and ra.level("port") > 0:
        return 2.0
    return None


def find_path(state, nid: int, start: int, goal: int):
    """Dijkstra over regions. Returns (path_without_start, total_cost) or (None, 0)."""
    if start == goal:
        return [], 0.0
    best, prev, heap = {start: 0.0}, {}, [(0.0, start)]
    while heap:
        d, rid = heapq.heappop(heap)
        if rid == goal:
            break
        if d > best.get(rid, 1e9):
            continue
        r = state.regions[rid]
        for n in r.neighbors | r.sea_links:
            c = move_cost(state, nid, rid, n)
            if c is None:
                continue
            nd = d + c
            if nd < best.get(n, 1e9):
                best[n], prev[n] = nd, rid
                heapq.heappush(heap, (nd, n))
    if goal not in prev:
        return None, 0.0
    path, cur = [], goal
    while cur != start:
        path.append(cur)
        cur = prev[cur]
    return path[::-1], best[goal]


def move_points(state, army) -> float:
    ud = data.units()
    total = max(army.manpower, 1)
    speed = sum(n * ud[u]["speed"] for u, n in army.units.items()) / total
    mp = C.BASE_MOVE_POINTS * (1 + tech.bonus(state.nations[army.owner], "move_speed")) * (0.6 + 0.4 * speed)
    mp *= roads.network_mult(state, army.owner) ** 0.5
    if army.supplies < 30:
        mp *= 0.6
    if army.org < 25:
        mp *= 0.8
    return mp


def eta_turns(state, army, cost: float) -> int:
    return max(1, math.ceil(max(cost - army.progress, 0.01) / move_points(state, army)))


def order_move(state, army, goal: int) -> tuple:
    path, cost = find_path(state, army.owner, army.region, goal)
    if path is None:
        return False, "No route: blocked by borders or unreachable by sea."
    army.path, army.retreating = path, False
    army.besieging = -1 if path else army.besieging
    if army.owner == state.player_id and path:
        state.flag("move")
    return True, f"{army.name} marches for {state.regions[goal].name} (about {eta_turns(state, army, cost)} turns)."


# --------------------------------------------------------------- creation
def _commander(state) -> Commander:
    return Commander(person_name(state.rng), state.rng.choice((1, 2, 2, 3, 3, 4)))


def new_army(state, nid: int, region: int, units: dict, name: str = "") -> Army:
    aid = state.new_army_id()
    nation = state.nations[nid]
    a = Army(aid, nid, region, {u: float(units.get(u, 0)) for u in UNIT_TYPES}, _commander(state),
             name or f"{nation.adjective} Host {aid}", 60.0, 70.0, 100.0)
    a.prev_region = region
    state.armies[aid] = a
    return a


def has_resource(state, nid: int, res: str) -> bool:
    return any(r.resource == res and r.revolt_timer == 0 for r in state.regions_of(nid))


def can_recruit(state, nation, region, unit: str, count: int) -> tuple:
    ud = data.units()[unit]
    if region.owner != nation.id:
        return False, "Not your territory."
    if region.revolt_timer > 0:
        return False, "Region is in revolt."
    if ud["requires"] and not has_resource(state, nation.id, ud["requires"]):
        return False, f"Requires access to {C.RESOURCES[ud['requires']]['label']}."
    if region.pop < count + 400:
        return False, "Not enough population to recruit."
    total = sum(a.manpower for a in state.armies_of(nation.id))
    if total + count > economy.troop_cap(state, nation.id):
        return False, f"Troop capacity reached ({int(economy.troop_cap(state, nation.id)):,}). Build or upgrade houses and castles."
    cap = economy.recruit_cap(region, nation) * roads.network_mult(state, nation.id)
    left = cap - region.recruited_this_turn
    if count > left:
        return False, f"Recruitment limit reached this turn ({int(cap)} per region; build Barracks)."
    cm = eras.cost_mult(nation)
    gold, mat = ud["cost"] * cm * count / 100.0, ud["mat"] * cm * count / 100.0
    if nation.gold < gold:
        return False, f"Needs {gold:.0f} gold."
    if nation.materials < mat:
        return False, f"Needs {mat:.0f} materials."
    return True, ""


def recruit(state, nation, region, unit: str, count: int = C.RECRUIT_BATCH) -> tuple:
    ok, why = can_recruit(state, nation, region, unit, count)
    if not ok:
        return False, why
    ud = data.units()[unit]
    cm = eras.cost_mult(nation)
    nation.gold -= ud["cost"] * cm * count / 100.0
    nation.materials -= ud["mat"] * cm * count / 100.0
    region.pop -= count
    region.recruited_this_turn += count
    here = [a for a in state.armies_in(region.id) if a.owner == nation.id and not a.path]
    if here:
        a = here[0]
        old = a.manpower
        a.units[unit] = a.units.get(unit, 0) + count
        a.morale = (a.morale * old + 60 * count) / (old + count)
    else:
        a = new_army(state, nation.id, region.id, {unit: count})
    if nation.is_player:
        state.flag("recruit")
    return True, f"Recruited {count} {eras.unit_label(nation, unit).lower()} in {region.name}."


def merge_in_region(state, nid: int, rid: int) -> int:
    """Merge all idle friendly armies in a region into one. Returns merged count."""
    group = [a for a in state.armies_in(rid) if a.owner == nid and not a.path and a.besieging < 0]
    if len(group) < 2:
        return 0
    group.sort(key=lambda a: -a.manpower)
    main = group[0]
    for o in group[1:]:
        tot = main.manpower + o.manpower
        main.morale = (main.morale * main.manpower + o.morale * o.manpower) / tot
        main.org = (main.org * main.manpower + o.org * o.manpower) / tot
        main.supplies = (main.supplies * main.manpower + o.supplies * o.manpower) / tot
        for u, n in o.units.items():
            main.units[u] = main.units.get(u, 0) + n
        if o.commander.skill > main.commander.skill:
            main.commander = o.commander
        state.remove_army(o.id)
    return len(group) - 1


def split(state, army) -> tuple:
    if army.manpower < 400:
        return False, "Army too small to split."
    half = {u: float(int(n / 2)) for u, n in army.units.items()}
    for u in half:
        army.units[u] -= half[u]
    b = new_army(state, army.owner, army.region, half)
    b.morale, b.org, b.supplies = army.morale, army.org, army.supplies
    return True, f"{army.name} split in two."


def disband(state, army) -> None:
    region = state.regions[army.region]
    if region.owner == army.owner:
        region.pop += army.manpower * 0.8
    state.remove_army(army.id)


# --------------------------------------------------------------- movement
def process_movement(state) -> None:
    arm = sorted(state.armies.values(), key=lambda a: a.id)
    for a in arm:
        a.moved = False
        a.prev_region = a.region
    for a in arm:
        if a.id not in state.armies:
            continue
        if not a.path:
            a.progress = 0.0
            continue
        a.progress = min(a.progress + move_points(state, a), 5.0)
        while a.path:
            nxt = a.path[0]
            cost = move_cost(state, a.owner, a.region, nxt)
            if cost is None:
                a.path.clear()
                a.progress = 0.0
                state.notify(f"{a.name} cannot continue: the way is closed.", "info", who=a.owner)
                break
            if a.progress < cost:
                break
            a.progress -= cost
            a.region = nxt
            a.path.pop(0)
            a.moved = True
            a.besieging = -1
            r = state.regions[nxt]
            hostile_army = any(o.owner != a.owner and state.diplo.at_war(a.owner, o.owner) for o in state.armies_in(nxt))
            hostile_land = r.owner not in (None, a.owner) and state.diplo.at_war(a.owner, r.owner)
            if hostile_army or hostile_land:
                a.path.clear()
                a.progress = 0.0
                break
        if a.moved and not a.path:
            a.retreating = False
            state.notify(f"{a.name} has reached {state.regions[a.region].name}.", "info", who=a.owner, region=a.region)
