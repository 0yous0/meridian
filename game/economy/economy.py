"""Economy: food, taxes, trade, production, population, construction and development tiers.

All formulas are small and explicit so the UI can explain *why* a number is what it is.
"""
from __future__ import annotations

import math

from game import config as C
from game.core import data
from game.core.util import clamp
from game.technology import tech


def stab_eff(stab: float) -> float:
    """Multiplier on output from a region's stability (unrest hurts income)."""
    if stab >= 50:
        return 1.0 + min(stab - 50, 50) / 500.0
    return 0.2 + 0.016 * max(stab, 0)


def _active(region) -> float:
    """Output factor: 0 during open revolt, halved while besieged."""
    if region.revolt_timer > 0:
        return 0.0
    return 0.5 if region.siege_by >= 0 else 1.0


def pop_cap(region, nation) -> float:
    base = 3000 + 9000 * region.fertility + (1500 if region.river else 0) + (1500 if region.coastal else 0)
    return (base * (1 + 0.14 * sum(region.houses)) * (1 + tech.bonus(nation, "pop_cap"))
            * C.TIER_CAP[region.tier])


def food_production(region, nation) -> float:
    base = 2 + 8 * region.fertility + (1.5 if region.river else 0)
    if region.coastal:
        base += 2.0 + 1.5 * region.level("port")
    food = base * (1 + 0.35 * region.level("farm")) * (1 + tech.bonus(nation, "food_mult"))
    return food * (1.0 if region.stability >= 35 else 0.8) * _active(region)


def food_consumption(region) -> float:
    return region.pop / 1000.0 * C.FOOD_PER_1000


def tax_income(region, nation) -> float:
    pol = C.TAX_POLICIES[nation.tax]["mult"]
    v = (region.pop / 1000.0 * C.TAX_PER_1000 * pol * (1 + 0.08 * region.tier)
         * (1 + 0.25 * region.level("market") + tech.bonus(nation, "tax_mult")))
    return v * stab_eff(region.stability) * _active(region)


def trade_income(region, nation) -> float:
    res = 0.0
    if region.resource and C.RESOURCES[region.resource]["kind"] == "trade":
        res = 3.0 * (1.0 if (region.level("market") or region.level("port")) else 0.4)
    v = (1.5 * region.level("market") + 2.5 * region.level("port") + 0.5 * region.fleet + res) * (1 + tech.bonus(nation, "trade_mult"))
    return v * stab_eff(region.stability) * _active(region) * (1 + nation.bonus_tax)


def production(region, nation) -> float:
    v = ((region.pop / 1000.0) ** 0.85 * 0.9 * region.terrain_info["mat"] * (1 + 0.5 * region.level("workshop"))
         * (1 + tech.bonus(nation, "prod_mult")))
    return v * stab_eff(region.stability) * _active(region)


def building_upkeep(region) -> float:
    return C.BUILDING_UPKEEP * region.infrastructure


def research_output(state, nation) -> float:
    owned = state.regions_of(nation.id)
    raw = 1.5 + sum(r.pop / 1000.0 * 0.25 + 3.0 * r.level("university") for r in owned if r.revolt_timer == 0)
    return raw * (1 + tech.bonus(nation, "research_mult"))


def admin_capacity(state, nation) -> float:
    return (C.BASE_ADMIN_CAPACITY + tech.bonus(nation, "admin_capacity")
            + 3 * sum(r.level("admin_center") for r in state.regions_of(nation.id)))


def overextension(state, nation) -> float:
    return max(0.0, len(state.regions_of(nation.id)) - admin_capacity(state, nation))


def recruit_cap(region, nation) -> float:
    return (C.RECRUIT_BASE_CAP + 400 * region.level("barracks")) * (1 + tech.bonus(nation, "recruit_cap"))


def fort_value(region, nation) -> float:
    base = C.TIER_FORT[region.tier] + 14 * region.level("walls") + 8 * region.level("barracks")
    fort = (base * (1 + tech.bonus(nation, "fort_defense")) + region.pop * 0.003) * region.terrain_info["defense"]
    return fort * (1 + 0.08 * region.fleet)


def construction_speed(state, nation) -> float:
    owned = state.regions_of(nation.id)
    if not owned:
        return 1.0
    per_region = nation.stats.get("production", 0.0) / len(owned)
    return 1.0 + min(0.8, per_region * 0.12)


def troop_cap(state, nid: int) -> float:
    """Houses and castles hold your soldiers: more of them, more troops."""
    from game.world import roads
    owned = state.regions_of(nid)
    raw = C.BASE_TROOP_CAP + sum(C.HOUSE_TROOPS * sum(r.houses) + C.CASTLE_TROOPS * r.level("barracks") for r in owned)
    return raw * roads.network_mult(state, nid)


def house_cost(level_now: int) -> tuple:
    return round(35 * 1.55 ** level_now), round(6 * 1.4 ** level_now)


def claim_cost(state, nation) -> float:
    return C.CLAIM_BASE_COST + C.CLAIM_PER_REGION * len(state.regions_of(nation.id))


def building_cost(bid: str, level_now: int) -> tuple:
    if bid == "house":
        return house_cost(level_now)
    d = data.buildings()[bid]
    mult = 1 + 0.6 * level_now
    return round(d["gold"] * mult), round(d["mat"] * mult)


def trade_agreement_income(state, nid: int) -> float:
    total = 0.0
    for pair in state.diplo.trade:
        if nid in pair:
            other = next(iter(pair - {nid}))
            if not state.nations[other].alive:
                continue
            levels = sum(r.level("market") + r.level("port") for r in state.regions_of(nid) + state.regions_of(other))
            total += 2.0 + 0.4 * levels
    return total


def next_tier_needs(region, nation) -> list:
    """Human-readable list of what is missing for the next development tier."""
    if region.tier >= len(C.TIER_NAMES) - 1:
        return []
    t = region.tier + 1
    out = []
    if region.pop < C.TIER_POP[t]:
        out.append(f"Population {int(region.pop):,} / {C.TIER_POP[t]:,}")
    if region.infrastructure < C.TIER_INFRA[t]:
        out.append(f"Building levels {region.infrastructure} / {C.TIER_INFRA[t]}")
    if len(nation.techs) < C.TIER_TECHS[t]:
        out.append(f"Technologies {len(nation.techs)} / {C.TIER_TECHS[t]}")
    if region.stability < 40:
        out.append(f"Stability {region.stability:.0f} / 40")
    return out


def region_report(state, region) -> dict:
    n = state.nations[region.owner]
    return {"food": food_production(region, n) - food_consumption(region), "tax": tax_income(region, n),
            "trade": trade_income(region, n), "prod": production(region, n), "cap": pop_cap(region, n),
            "fort": fort_value(region, n), "upkeep": building_upkeep(region)}


# ------------------------------------------------------------------ turn step
def army_upkeep(state, nid: int) -> float:
    ud = data.units()
    from game.military import eras
    mult = eras.cost_mult(state.nations[nid])
    return mult * sum(sum(n / 100.0 * ud[u]["upkeep"] for u, n in a.units.items()) for a in state.armies_of(nid))


def process(state) -> None:
    """Economy, food, population and construction for every nation (deterministic order)."""
    for nation in sorted(state.alive_nations(), key=lambda n: n.id):
        _process_nation(state, nation)


def _process_nation(state, nation) -> None:
    owned = state.regions_of(nation.id)
    tax = sum(tax_income(r, nation) for r in owned)
    from game.world import roads as _roads
    trade = (sum(trade_income(r, nation) for r in owned) + trade_agreement_income(state, nation.id)) * _roads.network_mult(state, nation.id)
    prod = sum(production(r, nation) for r in owned)
    f_prod = sum(food_production(r, nation) for r in owned)
    f_cons = sum(food_consumption(r) for r in owned)
    f_army = sum(a.manpower for a in state.armies_of(nation.id)) / 1000.0 * C.ARMY_FOOD_PER_1000
    upkeep_army = army_upkeep(state, nation.id) + 1.5 * sum(r.fleet for r in owned) * eras_cost(nation)
    upkeep_bld = sum(building_upkeep(r) for r in owned)
    over = overextension(state, nation)
    upkeep_admin = 0.5 * over * len(owned) ** 0.5
    income = tax + trade
    expenses = upkeep_army + upkeep_bld + upkeep_admin
    nation.gold += income - expenses
    nation.unpaid = False
    if nation.gold < 0:
        nation.gold = 0.0
        nation.unpaid = True
        state.notify("The treasury is empty - unpaid soldiers are deserting.", "bad", who=nation.id)
    # food
    spoil = nation.food * (0.012 if "granaries" in nation.techs else 0.03)
    nation.food += f_prod - f_cons - f_army - spoil
    nation.starve = 0.0
    if nation.food < 0:
        need = f_cons + f_army
        nation.starve = clamp(-nation.food / max(need, 1.0), 0.0, 1.0) * (1 - tech.bonus(nation, "famine_resist") * 0.5)
        nation.food = 0.0
        state.notify("Famine: food stores are exhausted. Population and stability are suffering.", "bad", who=nation.id)
    nation.materials += prod
    rp = research_output(state, nation)
    tech.add_progress(state, nation, rp)
    speed = construction_speed(state, nation)
    nation.stats = {"income": income, "tax": tax, "trade": trade, "expenses": expenses, "upkeep_army": upkeep_army,
                    "upkeep_bld": upkeep_bld, "upkeep_admin": upkeep_admin, "net": income - expenses,
                    "food_prod": f_prod, "food_cons": f_cons + f_army, "food_net": f_prod - f_cons - f_army,
                    "production": prod, "research": rp, "pop": sum(r.pop for r in owned),
                    "regions": len(owned), "over": over, "capacity": admin_capacity(state, nation)}
    for r in owned:
        _construct(state, nation, r, speed)
        _grow(state, nation, r)
        _update_tier(state, nation, r)


def eras_cost(nation) -> float:
    from game.military import eras
    return eras.cost_mult(nation)


def _construct(state, nation, r, speed) -> None:
    q = r.queue
    if not q or r.revolt_timer > 0:
        return
    q["progress"] += speed
    if q["progress"] >= q["turns"]:
        if q["building"] == "house":
            idx = q.get("idx", len(r.houses))
            if idx >= len(r.houses):
                r.houses.append(q["level"])
            else:
                r.houses[idx] = q["level"]
            label = "House"
        else:
            r.buildings[q["building"]] = q["level"]
            label = data.buildings()[q["building"]]["label"]
        r.queue = None
        state.notify(f"{label} (level {q['level']}) completed in {r.name}.", "good", who=nation.id, region=r.id)


def _grow(state, nation, r) -> None:
    cap = pop_cap(r, nation)
    if r.revolt_timer > 0:
        return
    if nation.starve > 0:
        growth = -0.03 * nation.starve
    elif r.pop > cap:
        growth = -0.01
    else:
        stab = clamp((r.stability - 20) / 50.0, 0.1, 1.0)
        growth = 0.035 * (1 - r.pop / cap) * stab
    r.pop = max(150.0, r.pop * (1 + growth) + (1.0 if growth > 0 else 0))


def _update_tier(state, nation, r) -> None:
    t = r.tier
    nxt = t + 1
    if nxt < len(C.TIER_NAMES) and not next_tier_needs(r, nation):
        r.tier = nxt
        state.notify(f"{r.name} has grown into a {C.TIER_NAMES[nxt]}!", "good", who=nation.id, region=r.id)
    elif t > 0 and r.pop < C.TIER_POP[t] * 0.75:
        r.tier = t - 1
        state.notify(f"{r.name} has shrunk to a {C.TIER_NAMES[t - 1]}.", "bad", who=nation.id, region=r.id)
