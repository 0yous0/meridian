"""Technology tree helpers: bonuses, availability, research progress."""
from __future__ import annotations

from game.core import data


def bonus(nation, key: str) -> float:
    """Sum of a numeric effect over all technologies the nation has researched."""
    tree = data.techs()
    return sum(tree[t]["effects"].get(key, 0.0) for t in nation.techs if t in tree)


def unlocked_buildings(nation) -> set:
    tree = data.techs()
    out = {b for b, d in data.buildings().items() if d["unlock"] is None}
    for t in nation.techs:
        out.update(tree[t]["effects"].get("unlock", []))
    return out


def available(nation) -> list:
    tree = data.techs()
    return [t for t, d in tree.items() if t not in nation.techs and all(r in nation.techs for r in d["requires"])]


def research_cost(tech_id: str) -> float:
    return data.techs()[tech_id]["cost"]


def choose_research(nation, prefer: list | None = None) -> None:
    """Pick the cheapest available tech (optionally preferring a category list)."""
    av = available(nation)
    if not av:
        nation.researching = None
        return
    tree = data.techs()
    prefer = prefer or []
    av.sort(key=lambda t: (prefer.index(tree[t]["category"]) if tree[t]["category"] in prefer else 99, tree[t]["cost"]))
    nation.researching = av[0]


def add_progress(state, nation, points: float) -> None:
    if nation.researching is None:
        choose_research(nation)
        if nation.researching is None:
            return
    nation.research += points
    cost = research_cost(nation.researching)
    if nation.research >= cost:
        nation.research -= cost
        done = nation.researching
        nation.techs.add(done)
        nation.researching = None
        state.notify(f"Research complete: {data.techs()[done]['label']}.", "tech", who=nation.id)
        if not nation.is_player:
            choose_research(nation, state.ai_research_priority(nation))
