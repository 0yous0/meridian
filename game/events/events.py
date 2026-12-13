"""Weighted world events. Weights respond to the situation: starving nations suffer famine, etc."""
from __future__ import annotations

from game import config as C
from game.core import data
from game.technology import tech

BASE_CHANCE = {"player": 0.035, "ai": 0.035}


def _factor(state, nation, ev, region):
    """Situation multiplier for an event (0 = impossible)."""
    s = nation.stats
    eid = ev["id"]
    food_net = s.get("food_net", 0.0)
    avg = sum(r.stability for r in state.regions_of(nation.id)) / max(1, len(state.regions_of(nation.id)))
    if eid == "harvest":
        return 1.6 if food_net > 3 else 0.4
    if eid == "famine":
        return 4.0 if nation.starve > 0 else 2.0 if food_net < 0 else 0.0
    if eid == "discovery":
        return 1.0 if region and not region.resource else 0.0
    if eid == "boom":
        return min(2.0, s.get("trade", 0) / 6.0) + (0.3 if avg > 60 else 0.0)
    if eid == "crisis":
        return 2.0 if nation.gold < 20 else 0.2
    if eid == "unrest":
        return max(0.0, (45 - region.stability) / 15.0) if region else 0.0
    if eid == "disaster":
        return 1.0
    if eid == "plague":
        return (1 + region.pop / 20000.0) if region and region.pop > 6000 else 0.0
    if eid == "migration":
        return 1.0 if region and region.stability > 60 and food_net > 1 else 0.0
    if eid == "border":
        return 1.0 if state.foreign_neighbors(nation.id) else 0.0
    if eid == "scholar":
        return 1.0 if any(r.level("university") for r in state.regions_of(nation.id)) else 0.4
    if eid == "alliance_aid":
        return 1.0 if state.diplo.allies_of(nation.id) else 0.0
    return 1.0


def _candidates(state, nation) -> list:
    owned = state.regions_of(nation.id)
    out = []
    for ev in data.events():
        if ev["scope"] == "region":
            for r in owned:
                f = _factor(state, nation, ev, r)
                if f > 0:
                    out.append((ev["weight"] * f, ev, r))
        else:
            f = _factor(state, nation, ev, None)
            if f > 0:
                out.append((ev["weight"] * f, ev, None))
    return out


def _other(state, nation, ev):
    if ev["id"] == "alliance_aid":
        al = sorted(state.diplo.allies_of(nation.id))
        return state.rng.choice(al) if al else -1
    if ev["id"] == "border":
        nb = sorted(n for n in state.foreign_neighbors(nation.id) if not state.diplo.allied(nation.id, n))
        return state.rng.choice(nb) if nb else -1
    return -1


def describe(state, ev, region_id: int, other_id: int) -> str:
    return ev["text"].format(region=state.regions[region_id].name if region_id >= 0 else "your realm",
                             other=state.nations[other_id].name if other_id >= 0 else "a neighbour")


def apply_choice(state, nation, ev, idx: int, region_id: int, other_id: int) -> str:
    """Apply a choice's effects; returns a short summary of what changed."""
    region = state.regions[region_id] if region_id >= 0 else None
    owned = state.regions_of(nation.id)
    bits = []
    for e in ev["choices"][idx]["effects"]:
        op, v = e["op"], e["value"]
        if op == "gold":
            nation.gold = max(0.0, nation.gold + v)
            bits.append(f"Gold {v:+.0f}")
        elif op == "gold_pct":
            amt = max(nation.gold, 60.0) * v
            nation.gold = max(0.0, nation.gold + amt)
            bits.append(f"Gold {amt:+.0f}")
        elif op == "food":
            nation.food = max(0.0, nation.food + v)
            bits.append(f"Food {v:+.0f}")
        elif op == "research":
            tech.add_progress(state, nation, v)
            bits.append(f"Research {v:+.0f}")
        elif op == "pop_pct":
            for r in ([region] if region else owned):
                r.pop = max(150.0, r.pop * (1 + v))
            bits.append(f"Population {v * 100:+.0f}%")
        elif op == "stability_region" and region:
            region.stability = max(0.0, min(100.0, region.stability + v))
            bits.append(f"Stability {v:+.0f} in {region.name}")
        elif op == "stability_all":
            for r in owned:
                r.stability = max(0.0, min(100.0, r.stability + v))
            bits.append(f"Stability {v:+.0f} everywhere")
        elif op == "discover" and region and not region.resource:
            region.resource = state.rng.choice(C.RESOURCE_BY_TERRAIN[region.terrain])
            bits.append(f"Discovered {C.RESOURCES[region.resource]['label']}")
        elif op == "destroy_building" and region and region.buildings:
            b = state.rng.choice(sorted(region.buildings))
            region.buildings[b] -= 1
            if region.buildings[b] <= 0:
                del region.buildings[b]
            bits.append(f"A {data.buildings()[b]['label']} level was lost")
        elif op == "opinion_other" and other_id >= 0:
            k = (other_id, nation.id)
            state.diplo.goodwill[k] = max(-30.0, state.diplo.goodwill.get(k, 0.0) + v)
            bits.append(f"Relations with {state.nations[other_id].adjective} {v:+.0f}")
    return ", ".join(bits)


def process(state) -> None:
    for nation in sorted(state.alive_nations(), key=lambda n: n.id):
        chance = BASE_CHANCE["player" if nation.is_player else "ai"]
        if state.rng.random() >= chance:
            continue
        cands = _candidates(state, nation)
        if not cands:
            continue
        total = sum(w for w, _, _ in cands)
        roll, acc = state.rng.random() * total, 0.0
        pick = cands[-1]
        for c in cands:
            acc += c[0]
            if roll <= acc:
                pick = c
                break
        _, ev, region = pick
        rid = region.id if region else -1
        oid = _other(state, nation, ev)
        if ev["id"] in ("border", "alliance_aid") and oid < 0:
            continue
        if nation.is_player:
            state.popups.append({"type": "event", "event": ev, "region": rid, "other": oid})
            state.notify(f"{ev['title']}: {describe(state, ev, rid, oid)}", "event", who=nation.id, region=rid)
        else:
            idx = 0 if nation.gold > 120 else len(ev["choices"]) - 1
            apply_choice(state, nation, ev, idx, rid, oid)
            if ev["id"] in ("famine", "disaster", "plague", "crisis"):
                state.notify(f"{ev['title']} strikes {nation.name}.", "event", who=None, region=rid)
