"""Milestones, world domination and defeat conditions."""
from __future__ import annotations

from game import config as C
from game.military import strength

MILESTONES = [
    ("regional", "Regional Power", "Control 8 territories."),
    ("quarter", "Rising Empire", "Control 25% of the world."),
    ("economy", "Economic Superpower", "Earn 1.5x the income of any rival (min. 60 gold per turn)."),
    ("military", "Strongest Army", "Field the strongest military, 1.3x the next (min. 3,000 men)."),
]


def progress(state) -> dict:
    p = state.player
    regs = len(state.regions_of(p.id))
    total = state.total_regions()
    share = regs / max(1, total)
    others = [n for n in state.alive_nations() if n.id != p.id]
    inc = p.stats.get("income", 0)
    best_inc = max([n.stats.get("income", 0) for n in others] or [0])
    mil = strength.military_power(state, p.id)
    best_mil = max([strength.military_power(state, n.id) for n in others] or [0])
    men = sum(a.manpower for a in state.armies_of(p.id))
    return {"regions": regs, "share": share, "regional": regs >= 8, "quarter": share >= 0.25,
            "economy": inc >= 60 and inc >= 1.5 * best_inc, "military": men >= 3000 and mil >= 1.3 * best_mil,
            "domination": share >= C.DOMINATION_SHARE or not others}


def check(state) -> None:
    p = state.player
    if state.game_over:
        return
    if not state.regions_of(p.id):
        state.game_over = {"won": False, "title": "YOUR CIVILIZATION HAS FALLEN",
                           "reason": "You lost your last territory. Without land there is no people left to rule."}
        return
    avg = sum(r.stability for r in state.regions_of(p.id)) / len(state.regions_of(p.id))
    state.collapse_turns = state.collapse_turns + 1 if avg < 12 else 0
    if state.collapse_turns >= 5:
        state.game_over = {"won": False, "title": "YOUR CIVILIZATION HAS COLLAPSED",
                           "reason": "Years of unrest, hunger and neglect tore the state apart. Stability stayed critically low for too long."}
        return
    prog = progress(state)
    for key, title, _ in MILESTONES:
        if prog[key] and key not in state.milestones:
            state.milestones.add(key)
            state.notify(f"Milestone reached: {title}!", "good", who=p.id)
    if prog["domination"]:
        state.game_over = {"won": True, "title": "WORLD DOMINATION",
                           "reason": f"{p.name} commands {prog['regions']} of {state.total_regions()} territories. No rival can challenge your rule."}
