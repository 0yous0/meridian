"""Field battles. Strategic inputs decide the outcome; a small random swing adds uncertainty."""
from __future__ import annotations

import math

from game import config as C
from game.core import data
from game.core.models import UNIT_TYPES
from game.core.util import clamp
from game.military import aftermath, eras, logistics
from game.technology import tech

COUNTERS = {"infantry": "cavalry", "cavalry": "ranged", "ranged": "infantry"}   # key beats value
MOUNTED_PENALTY_TERRAIN = ("forest", "mountain")


def _matchup(mine: str, theirs: str) -> float:
    if COUNTERS.get(mine) == theirs:
        return 1.25
    if COUNTERS.get(theirs) == mine:
        return 0.8
    return 1.0


def _totals(armies) -> dict:
    t = {u: 0.0 for u in UNIT_TYPES}
    for a in armies:
        for u, n in a.units.items():
            t[u] += n
    return t


def composition_factor(mine: dict, theirs: dict) -> float:
    ms, ts = sum(mine.values()) or 1, sum(theirs.values()) or 1
    total = 0.0
    for i in UNIT_TYPES:
        si = mine[i] / ms
        total += si * sum(theirs[j] / ts * _matchup(i, j) for j in UNIT_TYPES)
    return total


def side_power(state, armies, enemy_armies, attacking: bool, region, rng_swing: float = 1.0) -> float:
    ud = data.units()
    mine, theirs = _totals(armies), _totals(enemy_armies)
    men = sum(mine.values())
    if men <= 0:
        return 0.0
    lead = max(armies, key=lambda a: a.manpower)
    nation = state.nations[lead.owner]
    stat = "attack" if attacking else "defense"
    cv = 0.0
    for u, n in mine.items():
        v = ud[u][stat]
        if u == "cavalry" and region.terrain in MOUNTED_PENALTY_TERRAIN:
            v *= 0.7
        cv += n * v
    cv *= (1 + tech.bonus(nation, "army_attack" if attacking else "army_defense")) * eras.power_mult(nation)
    w = [a.manpower for a in armies]
    avg = lambda attr: sum(getattr(a, attr) * m for a, m in zip(armies, w)) / sum(w)
    morale_f = 0.55 + 0.45 * avg("morale") / 100
    org_f = 0.7 + 0.3 * avg("org") / 100
    supply_f = 0.6 + 0.4 * min(1.0, avg("supplies") / 60)
    leader_f = 1 + 0.04 * max(a.commander.skill for a in armies)
    power = cv * composition_factor(mine, theirs) * morale_f * org_f * supply_f * leader_f
    if not attacking:
        mod = region.terrain_info["defense"]
        if region.owner == lead.owner:
            mod *= 1 + 0.12 * region.level("walls")
        power *= mod
    return power * rng_swing


def _apply_losses(armies, rate: float) -> int:
    lost = 0
    for a in armies:
        for u in a.units:
            cut = a.units[u] * rate
            a.units[u] -= cut
            lost += cut
    return int(lost)


def _retreat(state, army) -> bool:
    """Send a beaten army to the nearest friendly region it can reach."""
    allies = {army.owner} | state.diplo.allies_of(army.owner)
    here = state.regions[army.region]
    options = [n for n in here.neighbors if state.regions[n].owner in allies]
    options = [n for n in options if not any(state.diplo.at_war(army.owner, o.owner) for o in state.armies_in(n))]
    if not options:
        return False
    dest = min(options, key=lambda n: state.regions[n].terrain_info["move"])
    army.path, army.progress, army.retreating, army.besieging = [dest], 3.0, True, -1
    return True


def resolve_battle(state, region, attackers, defenders) -> dict:
    rng = state.rng
    pa = side_power(state, attackers, defenders, True, region, rng.uniform(0.9, 1.1))
    pd = side_power(state, defenders, attackers, False, region, rng.uniform(0.9, 1.1))
    men_a, men_d = sum(a.manpower for a in attackers), sum(a.manpower for a in defenders)
    att_wins = pa >= pd
    ratio = max(pa, pd) / max(min(pa, pd), 1e-6)
    loser_rate = C.BATTLE_INTENSITY * clamp(math.sqrt(ratio), 0.8, 2.0)
    winner_rate = C.BATTLE_INTENSITY * clamp(1 / math.sqrt(ratio), 0.3, 1.0) * 0.7
    win, lose = (attackers, defenders) if att_wins else (defenders, attackers)
    pre = {"attackers": (men_a, sum(a.morale for a in attackers) / len(attackers), sum(a.supplies for a in attackers) / len(attackers)),
           "defenders": (men_d, sum(a.morale for a in defenders) / len(defenders), sum(a.supplies for a in defenders) / len(defenders))}
    lost_w, lost_l = _apply_losses(win, winner_rate), _apply_losses(lose, loser_rate)
    for a in win:
        a.morale = clamp(a.morale + 6, 0, 100)
        a.org = clamp(a.org - 10, 0, 100)
    stranded = 0
    for a in lose:
        a.morale = clamp(a.morale - 25, 0, 100)
        a.org = clamp(a.org - 25, 0, 100)
        if not _retreat(state, a):
            stranded += _apply_losses([a], 0.08)
    lead_w = max(win, key=lambda a: a.manpower)
    promoted = None
    if lead_w.commander.skill < 5 and rng.random() < 0.18:
        lead_w.commander.skill += 1
        promoted = lead_w
    nat_a, nat_d = attackers[0].owner, defenders[0].owner
    lost_a, lost_d = (lost_w, lost_l + stranded) if att_wins else (lost_l + stranded, lost_w)
    state.diplo.record_battle(nat_a if att_wins else nat_d, nat_d if att_wins else nat_a, lost_a if nat_a else 0, lost_d)
    for nid, lost in ((nat_a, lost_a), (nat_d, lost_d)):
        nat = state.nations[nid]
        nat.war_exhaustion = clamp(nat.war_exhaustion + lost / 1000.0 * 1.2, 0, 100)
    region.pop = max(150.0, region.pop * 0.995)
    aftermath.add_casualties(state, region, lost_a + lost_d)
    report = {"title": f"BATTLE OF {region.name.upper()}", "turn": state.turn, "region": region.id,
              "terrain": region.terrain_info["label"], "attacker": nat_a, "defender": nat_d,
              "att_men": pre["attackers"][0], "def_men": pre["defenders"][0],
              "att_morale": logistics.morale_label(pre["attackers"][1]), "def_morale": logistics.morale_label(pre["defenders"][1]),
              "att_supply": logistics.label(pre["attackers"][2]), "def_supply": logistics.label(pre["defenders"][2]),
              "att_lost": lost_a, "def_lost": lost_d, "attacker_won": att_wins,
              "att_cmd": max(attackers, key=lambda a: a.manpower).commander.name,
              "def_cmd": max(defenders, key=lambda a: a.manpower).commander.name,
              "fort": region.level("walls") > 0 and region.owner == nat_d}
    state.battle_log.append(report)
    pid = state.player_id
    if pid in (nat_a, nat_d):
        won = (nat_a == pid) == att_wins
        state.notify(f"{report['title'].title()}: {'victory' if won else 'defeat'}.", "good" if won else "bad", who=pid, region=region.id)
        if promoted and promoted.owner == pid:
            state.notify(f"Commander {promoted.commander.name} gains renown (skill {promoted.commander.skill}).", "good", who=pid)
    else:
        state.notify(f"Battle of {region.name}: {state.nations[nat_a if att_wins else nat_d].adjective} forces prevail.", "war", who=None, region=region.id)
    return report


def process(state) -> None:
    """Resolve a battle in every region where hostile armies meet."""
    for rid in sorted({a.region for a in state.armies.values()}):
        for _ in range(3):
            here = state.armies_in(rid)
            owners = sorted({a.owner for a in here})
            pairs = [(x, y) for x in owners for y in owners if x < y and state.diplo.at_war(x, y)]
            if not pairs:
                break
            movers = [a for a in here if a.moved and any(state.diplo.at_war(a.owner, o) for o in owners)]
            att_nation = min(movers, key=lambda a: a.id).owner if movers else pairs[0][0]
            att_side = {att_nation} | {o for o in owners if state.diplo.allied(att_nation, o) and not any(state.diplo.at_war(o, p) for p in [att_nation])}
            enemies = {o for o in owners if o not in att_side and any(state.diplo.at_war(o, s) for s in att_side)}
            if not enemies:
                break
            attackers = [a for a in here if a.owner in att_side]
            defenders = [a for a in here if a.owner in enemies]
            resolve_battle(state, state.regions[rid], attackers, defenders)
            for a in attackers + defenders:
                if a.manpower < 50:
                    state.remove_army(a.id)
