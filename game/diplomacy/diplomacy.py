"""Diplomacy: opinions (with explainable modifiers), wars, alliances, treaties, peace terms."""
from __future__ import annotations

from game import config as C
from game.core.util import clamp
from game.economy import economy
from game.military import strength


def pair(a: int, b: int) -> frozenset:
    return frozenset((a, b))


class Diplomacy:
    def __init__(self):
        self.opinion: dict = {}       # (a, b) -> a's view of b
        self.goodwill: dict = {}      # (a, b) -> temporary bonus from gifts
        self.grudge: dict = {}        # (a, b) -> lingering anger from wars
        self.wars: dict = {}          # frozenset -> war record
        self.alliances: set = set()
        self.trade: set = set()
        self.nap: dict = {}           # frozenset -> expiry turn
        self.truce: dict = {}         # frozenset -> expiry turn
        self.last_action: dict = {}   # (a, b, kind) -> turn

    # ----------------------------------------------------------- queries
    def at_war(self, a: int, b: int) -> bool:
        return a != b and pair(a, b) in self.wars

    def allied(self, a: int, b: int) -> bool:
        return pair(a, b) in self.alliances

    def allies_of(self, a: int) -> set:
        return {next(iter(p - {a})) for p in self.alliances if a in p}

    def enemies(self, a: int) -> list:
        return [next(iter(p - {a})) for p in self.wars if a in p]

    def get(self, a: int, b: int) -> float:
        return self.opinion.get((a, b), 0.0)

    def attitude(self, a: int, b: int) -> str:
        if self.at_war(a, b):
            return "At war"
        o = self.get(a, b)
        return next(lbl for thr, lbl in C.ATTITUDES if o >= thr)

    def has_truce(self, state, a: int, b: int) -> bool:
        return self.truce.get(pair(a, b), 0) > state.turn

    def has_nap(self, state, a: int, b: int) -> bool:
        return self.nap.get(pair(a, b), 0) > state.turn

    def is_defensive_war(self, me: int, enemy: int) -> bool:
        w = self.wars.get(pair(me, enemy))
        return bool(w) and w["aggressor"] != me

    def war(self, a: int, b: int):
        return self.wars.get(pair(a, b))

    # -------------------------------------------------------- bookkeeping
    def record_capture(self, winner: int, loser: int) -> None:
        w = self.wars.get(pair(winner, loser))
        if w:
            w["captured"][winner] = w["captured"].get(winner, 0) + 1

    def record_battle(self, winner: int, loser: int, lost_att: int, lost_def: int) -> None:
        w = self.wars.get(pair(winner, loser))
        if w:
            w["wins"][winner] = w["wins"].get(winner, 0) + 1

    def remove_nation(self, nid: int) -> None:
        self.wars = {p: w for p, w in self.wars.items() if nid not in p}
        self.alliances = {p for p in self.alliances if nid not in p}
        self.trade = {p for p in self.trade if nid not in p}

    # --------------------------------------------------------- serialise
    def to_dict(self) -> dict:
        enc = lambda d: [[list(k) if isinstance(k, (tuple, frozenset)) else k, v] for k, v in d.items()]
        return {"opinion": enc(self.opinion), "goodwill": enc(self.goodwill), "grudge": enc(self.grudge),
                "wars": [[sorted(p), {"aggressor": w["aggressor"], "start": w["start"],
                                      "captured": [[k, v] for k, v in w["captured"].items()],
                                      "wins": [[k, v] for k, v in w["wins"].items()]}] for p, w in self.wars.items()],
                "alliances": [sorted(p) for p in self.alliances], "trade": [sorted(p) for p in self.trade],
                "nap": [[sorted(p), t] for p, t in self.nap.items()], "truce": [[sorted(p), t] for p, t in self.truce.items()]}

    @staticmethod
    def from_dict(d: dict) -> "Diplomacy":
        o = Diplomacy()
        o.opinion = {tuple(k): v for k, v in d["opinion"]}
        o.goodwill = {tuple(k): v for k, v in d["goodwill"]}
        o.grudge = {tuple(k): v for k, v in d["grudge"]}
        for p, w in d["wars"]:
            o.wars[frozenset(p)] = {"aggressor": w["aggressor"], "start": w["start"],
                                    "captured": {k: v for k, v in w["captured"]}, "wins": {k: v for k, v in w["wins"]}}
        o.alliances = {frozenset(p) for p in d["alliances"]}
        o.trade = {frozenset(p) for p in d["trade"]}
        o.nap = {frozenset(p): t for p, t in d["nap"]}
        o.truce = {frozenset(p): t for p, t in d["truce"]}
        return o


# ======================================================== opinion modifiers
def opinion_modifiers(state, a: int, b: int) -> list:
    """Why nation `a` feels the way it does about `b` -> [(label, value)]."""
    d = state.diplo
    na, nb = state.nations[a], state.nations[b]
    mods = []
    if nb.infamy > 5:
        mods.append(("Aggressive expansion", -min(40.0, nb.infamy * 0.4)))
    border = state.border_count(a, b) + state.border_count(b, a)
    if border:
        mods.append(("Shared border friction", -min(12.0, 3.0 + border)))
    if d.allied(a, b):
        mods.append(("Alliance", 30.0))
    if pair(a, b) in d.trade:
        mods.append(("Trade partners", 10.0))
    common = [e for e in d.enemies(a) if d.at_war(b, e)]
    if common:
        mods.append(("Common enemies", min(24.0, 12.0 * len(common))))
    if any(d.at_war(b, al) for al in d.allies_of(a)):
        mods.append(("At war with our ally", -20.0))
    g = d.grudge.get((a, b), 0.0)
    if g > 1:
        mods.append(("Past wars", -g))
    if state.hegemon == b and a != b:
        mods.append(("Fears your dominance (balance of power)", -25.0))
    gw = d.goodwill.get((a, b), 0.0)
    if gw > 0.5:
        mods.append(("Recent gifts & goodwill", gw))
    if na.personality == "diplomatic":
        mods.append(("Diplomatic outlook", 8.0))
    if na.personality in ("aggressive", "expansionist") and border and strength.nation_power(state, a) > 1.5 * strength.nation_power(state, b):
        mods.append(("Covets your land", -10.0))
    return mods


def opinion_target(state, a: int, b: int) -> float:
    return clamp(sum(v for _, v in opinion_modifiers(state, a, b)), -100, 100)


# ============================================================ war and peace
def can_declare_war(state, a: int, b: int) -> tuple:
    d = state.diplo
    if a == b or not state.nations[b].alive:
        return False, "Invalid target."
    if d.at_war(a, b):
        return False, "Already at war."
    if d.allied(a, b):
        return False, "Break the alliance first."
    if d.has_truce(state, a, b):
        return False, "A truce is still in force."
    if b not in state.foreign_neighbors(a) and not state.armies_of(a):
        return False, "No contact with this nation yet."
    return True, ""


def declare_war(state, a: int, b: int) -> tuple:
    ok, why = can_declare_war(state, a, b)
    if not ok:
        return False, why
    d = state.diplo
    na, nb = state.nations[a], state.nations[b]
    broke_nap = d.has_nap(state, a, b)
    d.nap.pop(pair(a, b), None)
    d.trade.discard(pair(a, b))
    d.wars[pair(a, b)] = {"aggressor": a, "start": state.turn, "captured": {}, "wins": {}}
    d.grudge[(b, a)] = d.grudge.get((b, a), 0.0) + 35.0
    infamy = 12.0 + (10.0 if broke_nap else 0.0)
    na.infamy += infamy
    msg = f"{na.name} declares war on {nb.name}!" if a != state.player_id else f"You declare war on {nb.name}."
    state.notify(msg, "war", who=None if a != state.player_id else a)
    if b == state.player_id:
        state.notify(f"{na.name} has declared war on you!", "war", who=b)
    if a == state.player_id:
        state.flag("war")
    if broke_nap:
        state.notify(f"{na.name} broke a non-aggression pact with {nb.name}. Trust in them has fallen.", "diplo", who=None)
    _call_allies(state, a, b)
    return True, msg


def _call_allies(state, aggressor: int, victim: int) -> None:
    d = state.diplo
    for ally in sorted(d.allies_of(victim)):
        if ally == aggressor or d.at_war(ally, aggressor) or d.has_truce(state, ally, aggressor):
            continue
        n = state.nations[ally]
        if n.is_player:
            state.notify(f"Your ally {state.nations[victim].name} was attacked by {state.nations[aggressor].name}. Join the war if you honour the alliance.", "diplo", who=ally)
            continue
        if d.get(ally, victim) > 15 and state.rng.random() < 0.75:
            d.wars[pair(ally, aggressor)] = {"aggressor": aggressor, "start": state.turn, "captured": {}, "wins": {}}
            d.grudge[(ally, aggressor)] = d.grudge.get((ally, aggressor), 0.0) + 15
            state.notify(f"{n.name} joins the war against {state.nations[aggressor].name} to defend {state.nations[victim].name}.", "war", who=None)
            if aggressor == state.player_id:
                state.notify(f"{n.name} has entered the war against you!", "war", who=aggressor)


def war_summary(state, a: int, b: int) -> dict:
    w = state.diplo.war(a, b)
    return {"turns": state.turn - w["start"], "captured_a": w["captured"].get(a, 0), "captured_b": w["captured"].get(b, 0),
            "wins_a": w["wins"].get(a, 0), "wins_b": w["wins"].get(b, 0)}


def peace_willingness(state, receiver: int, proposer: int, demand_regions: list) -> tuple:
    """How willing `receiver` is to make peace; returns (accepts, reasons[(text, value)])."""
    n = state.nations[receiver]
    s = war_summary(state, receiver, proposer)
    pr, pp = strength.nation_power(state, receiver) + 1, strength.nation_power(state, proposer) + 1
    reasons = []
    exh = (n.war_exhaustion - 25) * 0.8
    reasons.append(("War weariness", exh))
    ratio = clamp((pp / pr - 1) * 25, -30, 40)
    reasons.append(("Enemy strength vs ours", ratio))
    lost = (s["captured_b"] - s["captured_a"]) * 12
    reasons.append(("Territory lost in the war", lost))
    if s["turns"] > 20:
        reasons.append(("Long war", 10.0))
    stub = {"aggressive": 15.0, "expansionist": 8.0, "diplomatic": -10.0, "economic": -5.0}.get(n.personality, 0.0)
    reasons.append(("National temperament", -stub))
    cost = 0.0
    for rid in demand_regions:
        r = state.regions[rid]
        cost += 25 + 12 * (r.tier + 1) + r.pop / 2500
    if cost:
        reasons.append(("Price of the demanded territory", -cost))
    if state.hegemon == proposer:
        reasons.append(("Cannot trust a dominant empire", -10.0))
    total = sum(v for _, v in reasons)
    return total >= 12, reasons


def make_peace(state, a: int, b: int, demand_regions: list | None = None, winner: int = -1) -> None:
    from game.world import territory
    d = state.diplo
    d.wars.pop(pair(a, b), None)
    d.truce[pair(a, b)] = state.turn + C.WAR_TRUCE_TURNS
    for rid in demand_regions or []:
        r = state.regions[rid]
        if r.owner is not None and winner >= 0 and r.owner != winner:
            territory.transfer_region(state, r, winner, "treaty")
    for nid in (a, b):
        nat = state.nations[nid]
        nat.war_exhaustion = max(0.0, nat.war_exhaustion - 20)
    for al in list(state.armies.values()):
        if al.owner in (a, b) and state.regions[al.region].owner in (a, b) and state.regions[al.region].owner != al.owner:
            border = [n for n in state.regions[al.region].neighbors if state.regions[n].owner == al.owner]
            if border:
                al.path, al.progress, al.retreating = [border[0]], 3.0, True
    state.notify(f"Peace between {state.nations[a].name} and {state.nations[b].name}.", "diplo",
                 who=None if state.player_id not in (a, b) else state.player_id)


# ================================================================= proposals
def propose(state, a: int, b: int, kind: str) -> tuple:
    """`a` proposes a treaty to `b`. Returns (accepted, message with reasons)."""
    d = state.diplo
    nb = state.nations[b]
    if d.at_war(a, b):
        return False, "Not possible during war."
    key = (a, b, kind)
    if d.last_action.get(key, -99) > state.turn - 3:
        return False, f"{nb.name} will not reconsider yet."
    d.last_action[key] = state.turn
    op = d.get(b, a)
    if kind == "trade":
        if pair(a, b) in d.trade:
            return False, "Already trading."
        if op >= 0:
            d.trade.add(pair(a, b))
            return True, f"{nb.name} accepts a trade agreement."
        return False, f"{nb.name} refuses: they do not like us enough (opinion {op:+.0f}, needs 0)."
    if kind == "nap":
        if d.has_nap(state, a, b):
            return False, "Already in force."
        if op >= -10:
            d.nap[pair(a, b)] = state.turn + C.NAP_TURNS
            return True, f"{nb.name} signs a non-aggression pact."
        return False, f"{nb.name} refuses: too much distrust (opinion {op:+.0f}, needs -10)."
    if kind == "alliance":
        if d.allied(a, b):
            return False, "Already allied."
        threat = state.hegemon not in (None, a, b) or bool(set(d.enemies(a)) & set(d.enemies(b)))
        need = 30 if threat else 45
        if state.hegemon == a:
            return False, f"{nb.name} refuses: nobody allies with the dominant empire they fear."
        if op >= need:
            d.alliances.add(pair(a, b))
            return True, f"{nb.name} accepts an alliance."
        return False, f"{nb.name} refuses: opinion {op:+.0f}, needs {need}" + ("" if threat else " (higher without a shared threat).")
    return False, "Unknown proposal."


def break_alliance(state, a: int, b: int) -> None:
    state.diplo.alliances.discard(pair(a, b))
    state.diplo.goodwill[(b, a)] = state.diplo.goodwill.get((b, a), 0.0) - 10
    state.notify(f"The alliance between {state.nations[a].name} and {state.nations[b].name} is dissolved.", "diplo",
                 who=None if state.player_id not in (a, b) else state.player_id)


def cancel_trade(state, a: int, b: int) -> None:
    state.diplo.trade.discard(pair(a, b))


def gift(state, a: int, b: int, amount: float = 50.0) -> tuple:
    na = state.nations[a]
    if na.gold < amount:
        return False, "Not enough gold."
    na.gold -= amount
    state.nations[b].gold += amount
    k = (b, a)
    state.diplo.goodwill[k] = min(40.0, state.diplo.goodwill.get(k, 0.0) + amount * 0.3)
    return True, f"{state.nations[b].name} appreciates the gift of {amount:.0f} gold."


# ============================================================== turn update
def process(state) -> None:
    d = state.diplo
    ids = [n.id for n in sorted(state.alive_nations(), key=lambda n: n.id)]
    for a in ids:
        for b in ids:
            if a == b:
                continue
            tgt = opinion_target(state, a, b)
            cur = d.opinion.get((a, b), 0.0)
            d.opinion[(a, b)] = clamp(cur + clamp((tgt - cur) * C.OPINION_STEP, -4, 4), -100, 100)
            if d.at_war(a, b):
                d.grudge[(a, b)] = d.grudge.get((a, b), 0.0) + 0.6
            elif d.grudge.get((a, b), 0) > 0:
                d.grudge[(a, b)] = max(0.0, d.grudge[(a, b)] - 0.8)
            if d.goodwill.get((a, b), 0) > 0:
                d.goodwill[(a, b)] *= 0.94
    for nid in ids:
        n = state.nations[nid]
        if d.enemies(nid):
            n.war_exhaustion = clamp(n.war_exhaustion + 0.6, 0, 100)
        else:
            n.war_exhaustion = max(0.0, n.war_exhaustion - 1.5)
            n.infamy = max(0.0, n.infamy - 0.5)
        n.infamy = max(0.0, n.infamy - 0.3)
    for p in list(d.trade):
        if any(not state.nations[x].alive for x in p):
            d.trade.discard(p)
