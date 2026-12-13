"""A territory on the world map: static geography plus dynamic state."""
from __future__ import annotations

from typing import Optional

from game import config as C


class Region:
    def __init__(self, rid: int, name: str):
        self.id = rid
        self.name = name
        # ---- static geography (rebuilt from the world seed)
        self.cells: list = []
        self.center = (0, 0)          # capital cell (x, y)
        self.terrain = "plains"
        self.biome = "temperate"
        self.fertility = 1.0
        self.resource: Optional[str] = None
        self.coastal = False
        self.river = False
        self.neighbors: set = set()
        self.sea_links: set = set()
        self.reset_dynamic()

    # ------------------------------------------------------------ dynamic
    def reset_dynamic(self) -> None:
        self.owner: Optional[int] = None
        self.culture: Optional[int] = None
        self.pop = 0.0
        self.stability = 60.0
        self.buildings: dict = {}
        self.queue: Optional[dict] = None
        self.tier = 0
        self.conquered_timer = 0
        self.revolt_timer = 0
        self.siege_by = -1
        self.siege_progress = 0.0
        self.discovered_resource = False
        self.houses: list = []
        self.fleet = 0
        self.corpses = 0.0
        self.graves = 0.0
        self.blood = 0.0
        self.sea_dead = 0.0
        self.fought = 0
        self.last_recruit_turn = -1
        self.recruited_this_turn = 0

    def to_state(self) -> dict:
        return {"id": self.id, "owner": self.owner, "culture": self.culture, "pop": round(self.pop, 2),
                "stability": round(self.stability, 2), "buildings": self.buildings, "queue": self.queue,
                "tier": self.tier, "conquered_timer": self.conquered_timer, "revolt_timer": self.revolt_timer,
                "siege_by": self.siege_by, "siege_progress": round(self.siege_progress, 2),
                "resource": self.resource, "recruited": self.recruited_this_turn, "houses": self.houses, "fleet": self.fleet,
                "corpses": round(self.corpses, 1), "graves": round(self.graves, 1), "blood": round(self.blood, 1), "sea_dead": round(self.sea_dead, 1)}

    def apply_state(self, d: dict) -> None:
        self.owner = d["owner"]
        self.culture = d["culture"]
        self.pop = d["pop"]
        self.stability = d["stability"]
        self.buildings = dict(d["buildings"])
        self.queue = d["queue"]
        self.tier = d["tier"]
        self.conquered_timer = d["conquered_timer"]
        self.revolt_timer = d["revolt_timer"]
        self.siege_by = d["siege_by"]
        self.siege_progress = d["siege_progress"]
        self.resource = d["resource"]
        self.recruited_this_turn = d.get("recruited", 0)
        self.houses = list(d.get("houses", []))
        self.fleet = d.get("fleet", 0)
        self.corpses, self.graves, self.blood, self.sea_dead = d.get("corpses", 0.0), d.get("graves", 0.0), d.get("blood", 0.0), d.get("sea_dead", 0.0)

    # -------------------------------------------------------- derived info
    @property
    def terrain_info(self) -> dict:
        return C.TERRAIN[self.terrain]

    @property
    def infrastructure(self) -> int:
        return sum(self.buildings.values()) + sum(self.houses)

    @property
    def plots_used(self) -> int:
        return len(self.houses) + len(self.buildings)

    @property
    def tier_name(self) -> str:
        return C.TIER_NAMES[self.tier]

    @property
    def slots(self) -> int:
        return C.TIER_SLOTS[self.tier]

    def level(self, building: str) -> int:
        return self.buildings.get(building, 0)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Region {self.id} {self.name}>"
