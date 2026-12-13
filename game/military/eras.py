"""Eras and weapon classes. The era advances with TIME ONLY (the same clock for every nation); technology never speeds it up."""
from __future__ import annotations

from game import config as C

UNIT_NAMES = {
    "infantry": ("Clubmen", "Spearmen", "Phalanx", "Musketeers", "Riflemen", "Mechanized Infantry"),
    "ranged":   ("Slingers", "Archers", "Crossbowmen", "Arquebusiers", "Machine Gunners", "Missile Troops"),
    "cavalry":  ("Beast Riders", "Chariots", "Horsemen", "Dragoons", "Tanks", "Armored Corps"),
    "siege":    ("Battering Rams", "Catapults", "Trebuchets", "Cannons", "Heavy Artillery", "Bombers"),
}
WEAPON_CLASS = {"infantry": "Melee line troops", "ranged": "Missile troops", "cavalry": "Mobile shock force", "siege": "Siege & bombardment"}
BUILDING_STYLES = ("Hide huts", "Mud-brick", "Timber & stone", "Masonry", "Brick & iron", "Concrete & glass")


def era_for_turn(turn: int) -> int:
    return max(i for i, t in enumerate(C.ERA_TURNS) if turn >= t)


def era_index(nation) -> int:
    return nation.era


def era_name(nation) -> str:
    return C.ERA_NAMES[nation.era]


def power_mult(nation) -> float:
    return C.ERA_POWER[nation.era]


def cost_mult(nation) -> float:
    return C.ERA_COST[nation.era]


def unit_label(nation, unit: str) -> str:
    return UNIT_NAMES[unit][nation.era]


def sprite_tier(nation) -> int:
    return nation.era


def next_era_in(turn: int):
    for t in C.ERA_TURNS:
        if t > turn:
            return t - turn
    return None
