"""Plain data models: commanders, armies and nations."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

UNIT_TYPES = ("infantry", "ranged", "cavalry", "siege")


@dataclass
class Commander:
    name: str
    skill: int = 2


@dataclass
class Army:
    id: int
    owner: int
    region: int
    units: dict
    commander: Commander
    name: str = ""
    morale: float = 80.0
    org: float = 80.0
    supplies: float = 100.0
    path: list = field(default_factory=list)
    progress: float = 0.0
    moved: bool = False
    retreating: bool = False
    besieging: int = -1
    prev_region: int = -1

    @property
    def manpower(self) -> int:
        return int(sum(self.units.values()))

    def to_dict(self) -> dict:
        return {"id": self.id, "owner": self.owner, "region": self.region, "units": self.units,
                "cmd": [self.commander.name, self.commander.skill], "name": self.name,
                "morale": round(self.morale, 2), "org": round(self.org, 2), "supplies": round(self.supplies, 2),
                "path": self.path, "progress": self.progress, "retreating": self.retreating,
                "besieging": self.besieging}

    @staticmethod
    def from_dict(d: dict) -> "Army":
        a = Army(d["id"], d["owner"], d["region"], {k: v for k, v in d["units"].items()},
                 Commander(d["cmd"][0], d["cmd"][1]), d["name"], d["morale"], d["org"], d["supplies"],
                 list(d["path"]), d["progress"])
        a.retreating = d.get("retreating", False)
        a.besieging = d.get("besieging", -1)
        a.prev_region = a.region
        return a


@dataclass
class Nation:
    id: int
    name: str
    adjective: str
    color: tuple
    personality: str
    is_player: bool = False
    capital: int = -1
    gold: float = 0.0
    food: float = 0.0
    materials: float = 0.0
    research: float = 0.0
    researching: Optional[str] = None
    techs: set = field(default_factory=set)
    tax: str = "normal"
    war_exhaustion: float = 0.0
    infamy: float = 0.0
    alive: bool = True
    ai_state: str = "GROW"
    ai_target: int = -1
    ai_rally: int = -1
    ai_timer: int = 0
    unpaid: bool = False
    starve: float = 0.0
    claim_cd: int = 0
    era: int = 0
    bonus_tax: float = 0.0
    rewards: set = field(default_factory=set)
    cooldowns: dict = field(default_factory=dict)
    military_budget: float = 0.35
    auto_develop: bool = True
    recruit_credit: float = 0.0
    passive: bool = False
    stats: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = {k: getattr(self, k) for k in (
            "id", "name", "adjective", "personality", "is_player", "capital", "gold", "food", "materials",
            "research", "researching", "tax", "war_exhaustion", "infamy", "alive", "ai_state", "ai_target",
            "ai_rally", "ai_timer", "unpaid", "starve", "claim_cd", "military_budget", "auto_develop", "recruit_credit", "passive", "era", "bonus_tax")}
        d["rewards"] = sorted(self.rewards)
        d["cooldowns"] = self.cooldowns
        d["color"] = list(self.color)
        d["techs"] = sorted(self.techs)
        d["stats"] = self.stats
        return d

    @staticmethod
    def from_dict(d: dict) -> "Nation":
        n = Nation(d["id"], d["name"], d["adjective"], tuple(d["color"]), d["personality"], d["is_player"])
        for k in ("capital", "gold", "food", "materials", "research", "researching", "tax", "war_exhaustion",
                  "infamy", "alive", "ai_state", "ai_target", "ai_rally", "ai_timer", "unpaid", "starve", "claim_cd", "military_budget", "auto_develop", "recruit_credit", "passive"):
            setattr(n, k, d[k])
        n.era, n.bonus_tax = d.get("era", 0), d.get("bonus_tax", 0.0)
        n.rewards, n.cooldowns = set(d.get("rewards", [])), dict(d.get("cooldowns", {}))
        n.techs = set(d["techs"])
        n.stats = d.get("stats", {})
        return n
