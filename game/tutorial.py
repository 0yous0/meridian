"""Guided tutorial on a small island. Fully skippable; completing (or skipping) starts the real game."""
from __future__ import annotations

from game.military import army as armymod

STEPS = [
    ("select", "Look at your settlement", "Click your glowing territory on the map. Scroll the wheel to zoom, drag to pan.", "map"),
    ("claim", "Settle free land", "Click a neighbouring unclaimed territory (the plain markers) and press 'Settle'. Land is free; only time limits you.", "map"),
    ("troops", "Raise an army", "Soldiers cost gold. Your military budget (Empire tab) recruits automatically. Or press a Quick Recruit button.", "tab_territory"),
    ("move", "Move your army", "Select your army (click the little soldiers), then right-click a territory and choose Move here.", "map"),
    ("war", "Declare war", "Open Diplomacy (D), pick the tribe on the island and press Declare War. In a real game think twice: war has consequences!", "diplomacy"),
    ("attack", "Attack!", "Select an enemy territory and press Attack. Choose how much of your army to send: 25%, 50%, 75% or all.", "map"),
    ("capture", "Hold the ground", "Armies in an enemy territory besiege it. Stay until it falls. Watch your supplies: far from home armies starve.", "map"),
    ("news", "Read the newspaper", "Press the Newspaper button. Wars, conquests and rivalries are reported there as they happen.", "paper"),
    ("speed", "Control time", "The world runs in real time. Use the speed buttons (or Space) to pause, 2x or 4x.", "speed"),
]


def done(state, step: str, app) -> bool:
    p = state.player
    if step == "select":
        return "select" in state.tutorial
    if step == "claim":
        return len(state.regions_of(p.id)) >= 2
    if step == "troops":
        return sum(a.manpower for a in state.armies_of(p.id)) >= 300
    if step == "move":
        return "move" in state.tutorial
    if step == "war":
        return bool(state.diplo.enemies(p.id))
    if step == "attack":
        return "attack" in state.tutorial
    if step == "capture":
        return "capture" in state.tutorial or len(state.regions_of(p.id)) >= 5 and any(r.conquered_timer > 0 and r.culture != p.id for r in state.regions_of(p.id))
    if step == "news":
        return "news" in state.tutorial
    if step == "speed":
        return "speed" in state.tutorial
    return False


def current(state, app) -> int:
    for i, (sid, *_rest) in enumerate(STEPS):
        if not done(state, sid, app):
            return i
    return len(STEPS)


def give_enemy_garrison(state) -> None:
    for n in state.nations.values():
        if not n.is_player:
            r = state.regions_of(n.id)[0]
            armymod.new_army(state, n.id, r.id, {"infantry": 260})
