"""Rewards for total control: unify a landmass or an entire country and earn gold and lasting income."""
from __future__ import annotations

import re

_DIR = re.compile(r"^(North|South|East|West|Central|North-East|North-West|South-East|South-West|Outer)\s+")
_ROMAN = re.compile(r"\s+(II|III|IV|V|VI|VII)$")


def base_name(name: str) -> str:
    return _ROMAN.sub("", _DIR.sub("", name))


def _landmasses(state):
    if hasattr(state, "_landmass"):
        return state._landmass
    seen, groups = set(), []
    for r in state.regions:
        if r.id in seen:
            continue
        comp, stack = [], [r.id]
        seen.add(r.id)
        while stack:
            i = stack.pop()
            comp.append(i)
            for n in state.regions[i].neighbors:
                if n not in seen:
                    seen.add(n)
                    stack.append(n)
        groups.append(comp)
    state._landmass = groups
    return groups


def check(state) -> None:
    owners = {}
    for g in _landmasses(state):
        if len(g) >= 3:
            os_ = {state.regions[i].owner for i in g}
            if len(os_) == 1 and None not in os_:
                owners[("land", min(g))] = (os_.pop(), len(g), f"the landmass of {state.regions[g[0]].name}")
    by_country = {}
    for r in state.regions:
        by_country.setdefault(base_name(r.name), []).append(r)
    for nm, rs in by_country.items():
        if len(rs) >= 2 and len({r.owner for r in rs}) == 1 and rs[0].owner is not None:
            owners[("country", nm)] = (rs[0].owner, len(rs), nm)
    for key, (nid, size, label) in owners.items():
        n = state.nations[nid]
        tag = f"{key[0]}:{key[1]}"
        if tag in n.rewards:
            continue
        n.rewards.add(tag)
        gold = 60 * size if key[0] == "land" else 40 * size
        n.gold += gold
        n.bonus_tax += 0.04 if key[0] == "land" else 0.02
        for r in state.regions_of(nid):
            r.stability = min(100.0, r.stability + 8)
        what = "Continental dominion" if key[0] == "land" else "Unification"
        state.notify(f"{what}: {n.name} now controls all of {label}! Reward: {gold} gold and a lasting income bonus.", "good", who=None if nid != state.player_id else nid)
