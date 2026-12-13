"""Global constants and tuning values for MERIDIAN.

Everything that a designer might want to tweak lives here so that systems
stay free of magic numbers.
"""
from __future__ import annotations

TITLE = "MERIDIAN"
SUBTITLE = "A Grand Strategy Atlas"
VERSION = "2.0.0"
SAVE_VERSION = 1

# ---------------------------------------------------------------- world map
GRID_W, GRID_H = 168, 104
CELL_PX = 6
LAND_FRACTION = 0.38
TARGET_REGIONS = 84
MIN_ISLAND_CELLS = 12
MIN_REGION_CELLS = 7
SEA_LINK_RANGE = 16.0
AI_NATION_COUNT = 9
DOMINATION_SHARE = 0.50          # share of all territories needed for world domination

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

TERRAIN = {
    "plains":   dict(label="Plains",   color=(206, 197, 168), defense=1.00, move=1.0, supply=1.0, fert=1.00, mat=0.8),
    "forest":   dict(label="Forest",   color=(152, 170, 132), defense=1.20, move=1.5, supply=1.3, fert=0.60, mat=1.3),
    "hills":    dict(label="Hills",    color=(192, 172, 138), defense=1.25, move=1.5, supply=1.4, fert=0.50, mat=1.2),
    "mountain": dict(label="Mountains", color=(168, 162, 154), defense=1.45, move=2.5, supply=2.2, fert=0.20, mat=1.6),
    "desert":   dict(label="Desert",   color=(224, 200, 146), defense=0.95, move=2.0, supply=1.8, fert=0.15, mat=0.7),
}

RESOURCES = {
    "iron":   dict(label="Iron",   kind="strategic", letter="I", color=(138, 160, 190), desc="Required to field siege engines."),
    "horses": dict(label="Horses", kind="strategic", letter="H", color=(190, 150, 108), desc="Required to field cavalry."),
    "salt":   dict(label="Salt",   kind="trade", letter="S", color=(226, 226, 226), desc="Trade good: +3 gold per turn."),
    "spices": dict(label="Spices", kind="trade", letter="P", color=(196, 98, 70),   desc="Trade good: +3 gold per turn."),
    "gold":   dict(label="Gold",   kind="trade", letter="G", color=(214, 178, 84),  desc="Trade good: +3 gold per turn."),
}
RESOURCE_BY_TERRAIN = {
    "plains": ["horses", "salt", "spices"], "forest": ["spices", "gold"],
    "hills": ["iron", "gold", "salt"], "mountain": ["iron", "gold"], "desert": ["salt", "spices", "gold"],
}

# ------------------------------------------------------------ development
TIER_NAMES = ("Settlement", "Village", "Town", "City", "Major City")
TIER_POP = (0, 2000, 6000, 15000, 40000)
TIER_INFRA = (0, 1, 3, 6, 11)
TIER_TECHS = (0, 0, 2, 6, 13)
TIER_CAP = (1.0, 1.2, 1.5, 1.9, 2.5)
TIER_SLOTS = (5, 8, 12, 17, 24)
TIER_FORT = (6, 10, 16, 24, 34)

# ---------------------------------------------------------------- economy
START_POP = 900
START_GOLD = 140
START_FOOD = 60
START_MATERIALS = 40
TAX_PER_1000 = 3.2
FOOD_PER_1000 = 1.0
ARMY_FOOD_PER_1000 = 0.8
BUILDING_UPKEEP = 0.4
TAX_POLICIES = {
    "low":    dict(label="Low taxes",    mult=0.70, stab=6),
    "normal": dict(label="Normal taxes", mult=1.00, stab=0),
    "high":   dict(label="High taxes",   mult=1.40, stab=-10),
}
BASE_ADMIN_CAPACITY = 8
OVEREXTENSION_STAB = 2.5
CLAIM_BASE_COST = 0              # claiming land is free: it is limited by time, not gold
CLAIM_PER_REGION = 0
CLAIM_COOLDOWN = 5               # ticks between peaceful claims
TICK_SECONDS = 3.0               # real seconds per game tick at 1x speed
SPEEDS = (0, 1, 2, 4)
WORLD_W, WORLD_H = 200, 80       # real-world map grid
TUTORIAL_W, TUTORIAL_H = 64, 44

# ---------------------------------------------------------------- military
RECRUIT_BATCH = 100
RECRUIT_BASE_CAP = 150
RECRUIT_PER_BARRACKS = 250
BASE_MOVE_POINTS = 2.0
SUPPLY_BASE_RANGE = 1.6
SUPPLY_FALLOFF = 24.0
SIEGE_BASE_RATE = 18.0
BATTLE_INTENSITY = 0.18
WAR_TRUCE_TURNS = 16
NAP_TURNS = 24

# --------------------------------------------------------------- diplomacy
OPINION_STEP = 0.12
ATTITUDES = ((40, "Friendly"), (0, "Neutral"), (-35, "Suspicious"), (-999, "Hostile"))

# ----------------------------------------------------------------- palette
class Pal:
    INK = (12, 13, 16)
    CHARCOAL = (22, 24, 29)
    PANEL = (29, 31, 37)
    PANEL_HI = (42, 45, 53)
    LINE = (66, 68, 77)
    OFFWHITE = (237, 230, 215)
    MUTED = (166, 160, 148)
    DIM = (118, 114, 106)
    GOLD = (198, 166, 94)
    GOLD_DIM = (140, 118, 68)
    BURGUNDY = (122, 28, 44)
    BURG_HI = (160, 46, 64)
    GOOD = (128, 178, 132)
    BAD = (214, 104, 96)
    WARN = (226, 182, 96)
    SEA = (19, 24, 31)
    SEA_MID = (24, 31, 40)
    SEA_SHALLOW = (31, 41, 52)


# ------------------------------------------------------------------ biomes
# Each biome gives a territory its own identity: palette, mood tint, weather particles, wildlife.
BIOMES = {
    "tundra":    dict(label="Tundra",    ground=(214, 224, 230), tree=(150, 172, 170), mood=(170, 205, 240), fert=0.5, particle="snow",   fauna=["bear", "goat"]),
    "taiga":     dict(label="Taiga",     ground=(150, 170, 152), tree=(58, 96, 78),    mood=(120, 165, 155), fert=0.8, particle="snow",   fauna=["deer", "bear"]),
    "temperate": dict(label="Temperate", ground=(158, 190, 108), tree=(72, 124, 74),   mood=(160, 200, 120), fert=1.0, particle="leaf",   fauna=["deer", "deer"]),
    "steppe":    dict(label="Steppe",    ground=(198, 188, 120), tree=(138, 152, 82),  mood=(215, 195, 125), fert=0.9, particle="dust",   fauna=["horse", "deer"]),
    "desert":    dict(label="Desert",    ground=(228, 198, 134), tree=(112, 150, 84),  mood=(245, 190, 118), fert=0.6, particle="dust",   fauna=["camel"]),
    "savanna":   dict(label="Savanna",   ground=(204, 178, 96),  tree=(112, 134, 62),  mood=(235, 172, 92),  fert=0.85, particle="dust",  fauna=["elephant", "horse"]),
    "jungle":    dict(label="Jungle",    ground=(84, 152, 88),   tree=(34, 98, 62),    mood=(70, 175, 120),  fert=1.1, particle="mist",   fauna=["elephant", "monkey"]),
    "alpine":    dict(label="Alpine",    ground=(176, 176, 184), tree=(96, 124, 108),  mood=(180, 200, 235), fert=0.4, particle="snow",   fauna=["goat"]),
}

# ------------------------------------------------------------------- eras
ERA_NAMES = ("Stone Age", "Bronze Age", "Iron Age", "Gunpowder Age", "Industrial Age", "Modern Age")
ERA_TURNS = (0, 90, 200, 330, 480, 650)        # ticks at which each era begins: progress depends on TIME ONLY
ERA_POWER = (1.0, 1.3, 1.7, 2.3, 3.2, 4.5)   # weapon strength multiplier
ERA_COST = (1.0, 1.2, 1.5, 1.9, 2.4, 3.0)    # unit cost / upkeep multiplier

# ------------------------------------------------- houses, roads, ships, war aftermath
HOUSE_MAX_LEVEL = 8
HOUSE_TROOPS = 45                # troop capacity per house level
CASTLE_TROOPS = 120              # troop capacity per castle level
BASE_TROOP_CAP = 300
ROAD_MAX_LEVEL = 4
ROAD_COST = 40
SHIP_COST = 90
BURIAL_RATE = 0.025              # share of unburied dead laid to rest per tick (slow on purpose)
SPECIALS = {   # kind: (label, min era, gold, range in hops, kill share, wall damage, stability hit, cooldown)
    "cannon":   ("Cannon barrage", 3, 120, 1, 0.12, 1, 4, 5),
    "dynamite": ("Dynamite charges", 4, 220, 1, 0.10, 2, 6, 6),
    "rocket":   ("Rocket strike", 5, 450, 4, 0.30, 2, 15, 8),
}
TRIBE_COLORS = [(160, 44, 66), (60, 110, 170), (70, 140, 84), (206, 150, 52), (130, 84, 160), (190, 90, 52), (60, 150, 150),
                (170, 70, 140), (110, 120, 50), (200, 190, 120), (90, 90, 130), (150, 60, 50)]
