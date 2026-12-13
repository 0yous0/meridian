"""The Meridian Chronicle: turns world events into newspaper headlines, articles and trend pieces."""
from __future__ import annotations

import random
import re

from game.military import strength

PRIORITY = {"war": 5, "bad": 3, "diplo": 3, "event": 2, "good": 2, "tech": 1, "info": 1}
FLAVOR = {
    "war": ["Observers fear the conflict will spread across the frontier.", "Markets tremble as the drums of war grow louder.",
            "Refugees are already on the roads, our correspondent reports.", "Generals on both sides promise a swift end. Few believe them."],
    "bad": ["Officials urge calm while the damage is counted.", "Citizens ask hard questions of their rulers tonight.",
            "Opposition voices call the response too little, too late."],
    "diplo": ["Diplomats were seen working late into the night.", "Analysts say the move will redraw the map of alliances.",
              "Neighbouring courts are said to be watching closely."],
    "good": ["Crowds filled the squares in celebration.", "Merchants predict a prosperous season ahead.", "A rare piece of good news in anxious times."],
    "event": ["The affair has become the talk of every market square.", "Scholars call it a sign of the times."],
    "tech": ["Scholars say the breakthrough will change daily life.", "Workshops across the land are already adapting."],
    "info": ["More details are expected in the next edition."],
}
RULES = [
    (r"^(.+) is founded in (.+)\. .*$", ["{0} IS BORN IN {1}", "A NEW NATION RISES: {0}"]),
    (r"^(.+) settles (.+)\.$", ["{0} PLANTS ITS BANNER IN {1}", "SETTLERS REACH {1}"]),
    (r"^(.+) declares war on (.+)!$", ["{0} DECLARES WAR ON {1}", "WAR! {0} MARCHES AGAINST {1}", "{0} AND {1} AT WAR"]),
    (r"^You declare war on (.+)\.$", ["{P} DECLARES WAR ON {0}", "WAR! {P} MARCHES AGAINST {0}"]),
    (r"^(.+) has declared war on you!$", ["{0} STRIKES AT {P}", "{P} UNDER ATTACK BY {0}"]),
    (r"^(.+) has fallen to (.+)\.$", ["{0} FALLS TO {1}", "{1} TAKES {0}", "BANNERS CHANGE OVER {0}"]),
    (r"^(.+) lays siege to (.+)\.$", ["{1} UNDER SIEGE", "{0} BESIEGES {1}"]),
    (r"^Battle of (.+): (.+) forces prevail\.$", ["BLOOD AT {0}", "{1} FORCES WIN AT {0}"]),
    (r"^(.+) has been wiped from the map by (.+)\.$", ["{0} ERASED FROM THE MAP", "END OF {0}: {1} VICTORIOUS"]),
    (r"^(.+) has collapsed\.$", ["{0} COLLAPSES"]),
    (r"^Peace between (.+) and (.+)\.$", ["PEACE: {0} AND {1} LAY DOWN ARMS", "GUNS FALL SILENT BETWEEN {0} AND {1}"]),
    (r"^(.+) has broken away from (.+)!$", ["{0} BREAKS FREE FROM {1}", "REBELS WIN {0}"]),
    (r"^(.+) has become the dominant power\..*$", ["{0} STANDS ABOVE ALL RIVALS", "THE WORLD FEARS {0}"]),
    (r"^Milestone reached: (.+)!$", ["{P} ACHIEVES: {0}"]),
    (r"^(.+) has grown into a (.+)!$", ["{0} RISES TO {1}"]),
    (r"^(.+) joins the war against (.+) to defend (.+)\.$", ["{0} ENTERS THE WAR", "ALLIES RALLY TO {2}"]),
    (r"^Famine: .*$", ["FAMINE GRIPS {P}"]),
    (r"^(.+) strikes (.+)\.$", ["{0} STRIKES {1}"]),
]


def _article(state, note, rng) -> dict:
    head, body = None, note.text
    if note.kind == "event" and ": " in note.text:
        head = note.text.split(": ", 1)[0].upper()
        return {"turn": note.turn, "kind": note.kind, "head": head, "body": note.text.split(": ", 1)[1], "prio": 2, "region": note.region}
    for pat, heads in RULES:
        m = re.match(pat, note.text)
        if m:
            head = rng.choice(heads).format(*m.groups(), P=state.player.name).upper()
            break
    if head is None:
        head = note.text.upper().rstrip(".!")
        if len(head) > 60:
            head = head[:57] + "..."
    body = f"{note.text} {rng.choice(FLAVOR.get(note.kind, FLAVOR['info']))}"
    return {"turn": note.turn, "kind": note.kind, "head": head, "body": body, "prio": PRIORITY.get(note.kind, 1), "region": note.region}


def collect(state) -> None:
    rng = random.Random(state.seed * 7 + state.turn)
    for note in state.notes:
        if note.uid > state.press_uid:
            state.press.append(_article(state, note, rng))
            state.press_uid = note.uid
    del state.press[:-150]
    if state.turn % 4 == 0:
        _features(state, rng)
    if state.turn % 6 == 0:
        state.region_history.append({n.id: len(state.regions_of(n.id)) for n in state.alive_nations()})
        del state.region_history[:-4]


def trends(state) -> list:
    alive = state.alive_nations()
    if not alive:
        return []
    out = []
    mil = max(alive, key=lambda n: strength.military_power(state, n.id))
    men = sum(a.manpower for a in state.armies_of(mil.id))
    out.append(("Strongest army", f"{mil.name} ({men:,} troops)"))
    rich = max(alive, key=lambda n: n.stats.get("income", 0))
    out.append(("Richest treasury", f"{rich.name} (+{rich.stats.get('income', 0):.0f} per tick)"))
    big = max(alive, key=lambda n: len(state.regions_of(n.id)))
    out.append(("Largest empire", f"{big.name} ({len(state.regions_of(big.id))} territories)"))
    if state.region_history:
        old = state.region_history[0]
        grow = max(alive, key=lambda n: len(state.regions_of(n.id)) - old.get(n.id, 0))
        d = len(state.regions_of(grow.id)) - old.get(grow.id, 0)
        if d > 0:
            out.append(("Rising power", f"{grow.name} (+{d} territories recently)"))
    wars = len(state.diplo.wars)
    out.append(("War watch", f"{wars} conflict{'s' if wars != 1 else ''} raging" if wars else "The world is at peace, for now"))
    if state.hegemon is not None:
        out.append(("Balance of power", f"{state.nations[state.hegemon].name} dominates; rivals scheme"))
    return out


def edition(state) -> dict:
    recent = [a for a in state.press if a["turn"] >= state.turn - 12]
    recent.sort(key=lambda a: (-a["prio"], -a["turn"]))
    if not recent:
        recent = [{"turn": state.turn, "kind": "info", "head": "A QUIET SEASON ACROSS THE REALMS",
                   "body": "No great events were reported this week. Farmers talk of the weather; generals talk of next year.", "prio": 0, "region": -1}]
    year, month = divmod(state.turn - 1, 12)
    return {"date": state.date_label(), "no": state.turn, "lead": recent[0], "stories": recent[1:4], "briefs": recent[4:11], "trends": trends(state)}


def _features(state, rng) -> None:
    """Feature pieces keep the paper alive in quiet periods: trends, rivalries and the mood of the realms."""
    alive = state.alive_nations()
    if len(alive) < 2:
        return
    tr = dict(trends(state))
    pool = []
    big = max(alive, key=lambda n: len(state.regions_of(n.id)))
    pool.append((f"{big.name.upper()} LEADS THE REALMS IN LAND", f"With {len(state.regions_of(big.id))} territories, {big.name} now holds more land than any rival. Neighbours watch the borders closely."))
    rich = max(alive, key=lambda n: n.stats.get("income", 0))
    pool.append((f"GOLD FLOWS TO {rich.name.upper()}", f"Merchants say the treasury of {rich.name} earns {rich.stats.get('income', 0):.0f} gold every tick. Rivals are said to be envious."))
    a, b = rng.sample(alive, 2)
    op = state.diplo.get(a.id, b.id)
    if op < -20:
        pool.append((f"{a.adjective.upper()} AND {b.adjective.upper()} TRADE INSULTS", f"Relations between {a.name} and {b.name} have turned sour. Diplomats whisper of coming trouble."))
    elif op > 30:
        pool.append((f"WARM WORDS BETWEEN {a.adjective.upper()} AND {b.adjective.upper()}", f"Envoys of {a.name} and {b.name} were seen sharing a banquet. Alliance rumours spread."))
    pool.append(("MARKETS REACT TO THE SEASON", rng.choice(["Grain prices held steady while merchants from the coast reported fine weather.",
                                                              "Caravans arrived late this week; tavern talk is of bandits and bad roads.",
                                                              "Scholars, farmers and generals all agree on one thing: nothing stays quiet for long."])))
    head, body = rng.choice(pool)
    state.press.append({"turn": state.turn, "kind": "info", "head": head, "body": body, "prio": 1, "region": -1})
