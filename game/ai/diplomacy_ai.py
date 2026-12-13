"""AI diplomacy: treaties, war declarations (incl. coalitions against a hegemon) and peace."""
from __future__ import annotations

from game.ai.personality import weights
from game.diplomacy import balance, diplomacy as dip
from game.military import strength


def run(state, n) -> None:
    d = state.diplo
    if (state.turn + n.id) % 2 == 0:
        _peace(state, n)
    if (state.turn + n.id) % 3 != 0:
        return
    _treaties(state, n)
    if not d.enemies(n.id) or weights(n)["aggression"] >= 1.4:
        _consider_war(state, n)


# ------------------------------------------------------------------- treaties
def _treaties(state, n) -> None:
    d = state.diplo
    w = weights(n)
    for o in sorted(state.foreign_neighbors(n.id) | set(state.diplo.allies_of(n.id))):
        if o == n.id or not state.nations[o].alive or d.at_war(n.id, o):
            continue
        no = state.nations[o]
        opinion = d.get(o, n.id)
        mine = d.get(n.id, o)
        if o == state.player_id:
            _offer_to_player(state, n, o, mine)
            continue
        if mine > 0 and (n.id, o) and dip.pair(n.id, o) not in d.trade and state.rng.random() < 0.5 * w["economy"] * w["diplomacy"]:
            dip.propose(state, n.id, o, "trade")
        if mine > -5 and not d.has_nap(state, n.id, o) and not d.allied(n.id, o) and n.ai_target != o and state.rng.random() < 0.3 * w["diplomacy"]:
            dip.propose(state, n.id, o, "nap")
        threat = state.hegemon not in (None, n.id, o)
        if (mine > 30 or (threat and mine > 15)) and len(d.allies_of(n.id)) < 3 and state.rng.random() < 0.35 * w["diplomacy"]:
            dip.propose(state, n.id, o, "alliance")


def _offer_to_player(state, n, pid: int, mine: float) -> None:
    d = state.diplo
    if any(p["from"] == n.id and p["type"] != "peace" for p in state.proposals):
        return
    w = weights(n)
    if mine > 20 and dip.pair(n.id, pid) not in d.trade and state.rng.random() < 0.25 * w["diplomacy"]:
        state.proposals.append({"type": "trade", "from": n.id, "turn": state.turn})
        state.notify(f"{n.name} proposes a trade agreement.", "diplo", who=pid)
    elif mine > 40 and not d.allied(n.id, pid) and state.rng.random() < 0.2 * w["diplomacy"]:
        state.proposals.append({"type": "alliance", "from": n.id, "turn": state.turn})
        state.notify(f"{n.name} proposes an alliance.", "diplo", who=pid)
    elif mine > 5 and not d.has_nap(state, n.id, pid) and state.rng.random() < 0.2 * w["diplomacy"]:
        state.proposals.append({"type": "nap", "from": n.id, "turn": state.turn})
        state.notify(f"{n.name} proposes a non-aggression pact.", "diplo", who=pid)


# ------------------------------------------------------------------------ war
def war_score(state, n, t: int) -> float:
    d = state.diplo
    w = weights(n)
    my, th = strength.nation_power(state, n.id), strength.nation_power(state, t)
    allies = sum(strength.nation_power(state, a) for a in d.allies_of(t))
    ratio = my / (th + 0.5 * allies + 1)
    score = (ratio - 1) * 30 * w["aggression"]
    score += min(state.border_count(n.id, t), 4) * 3
    score += 8 if d.get(n.id, t) < -20 else 0
    score -= 8 * len(d.allies_of(t))
    score -= n.war_exhaustion * 0.5
    score -= n.infamy * 0.3
    if state.hegemon == t and n.id in balance.coalition_members(state):
        score += 16 + 6 * sum(1 for e in d.enemies(t))      # coalition against the dominant power
    return score


def _consider_war(state, n) -> None:
    d = state.diplo
    if n.ai_state in ("RECOVER",) or n.ai_timer < 4 and n.ai_state == "RECOVER":
        return
    if len(d.enemies(n.id)) >= (2 if weights(n)["aggression"] >= 1.4 else 1):
        return
    best, best_score = -1, -99.0
    for t in sorted(state.foreign_neighbors(n.id)):
        if d.allied(n.id, t) or d.at_war(n.id, t) or d.has_truce(state, n.id, t) or d.has_nap(state, n.id, t):
            continue
        s = war_score(state, n, t)
        if s > best_score:
            best, best_score = t, s
    if best < 0:
        return
    thr = weights(n)["war_threshold"]
    if best_score < thr:
        if n.ai_state == "PREPARE":
            n.ai_target = -1
        return
    if n.ai_state != "PREPARE" or n.ai_target != best:
        n.ai_state, n.ai_target, n.ai_timer = "PREPARE", best, 0
        return
    ready = strength.military_power(state, n.id) >= 0.9 * strength.military_power(state, best) and n.stats.get("net", 0) > -5
    hurry = n.ai_timer > 14
    if ready or hurry:
        ok, _ = dip.declare_war(state, n.id, best)
        if ok:
            n.ai_target = -1


# ------------------------------------------------------------------------ peace
def _wants_peace(state, n, e: int) -> bool:
    s = dip.war_summary(state, n.id, e)
    pr = strength.nation_power(state, n.id) + 1
    pe = strength.nation_power(state, e) + 1
    if n.war_exhaustion > 55 or (s["captured_b"] - s["captured_a"]) >= 2 or pe / pr > 1.7 or s["turns"] > 30:
        return True
    if state.hegemon not in (None, n.id, e) and s["turns"] > 6 and e != state.hegemon and n.id != state.hegemon:
        return True        # rivals stop fighting each other when a dominant empire looms
    return False


def _peace(state, n) -> None:
    d = state.diplo
    for e in list(d.enemies(n.id)):
        if not d.at_war(n.id, e) or not _wants_peace(state, n, e):
            continue
        s = dip.war_summary(state, n.id, e)
        winning = s["captured_a"] > s["captured_b"]
        demand = []
        if winning:
            cands = [r for r in state.regions_of(e) if any(state.regions[x].owner == n.id for x in r.neighbors)]
            if cands:
                demand = [max(cands, key=lambda r: r.pop + 2000 * r.tier).id]
        if e == state.player_id:
            if any(p["type"] == "peace" and p["from"] == n.id for p in state.proposals):
                continue
            state.proposals.append({"type": "peace", "from": n.id, "turn": state.turn, "demand": demand})
            what = f"demands {state.regions[demand[0]].name}" if demand else "offers white peace"
            state.notify(f"{n.name} {what} to end the war.", "diplo", who=e)
            continue
        for terms in ([demand, []] if demand else [[]]):
            ok, _ = dip.peace_willingness(state, e, n.id, terms)
            if ok:
                dip.make_peace(state, n.id, e, terms, winner=n.id if terms else -1)
                break
