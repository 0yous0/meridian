"""The authoritative game model. UI and AI both read and mutate this object."""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Optional

from game import config as C
from game.core import data
from game.core.models import Army, Nation


@dataclass
class Note:
    turn: int
    text: str
    kind: str = "info"
    region: int = -1
    uid: int = 0


class GameState:
    def __init__(self, seed: int, mapdata):
        self.seed = seed
        self.map = mapdata
        self.regions = mapdata.regions
        self.nations: dict = {}
        self.armies: dict = {}
        self.diplo = None
        self.turn = 1
        self.player_id = 0
        self.rng = random.Random(seed + 991)
        self.notes: list = []
        self.popups: list = []
        self.proposals: list = []
        self.battle_log: list = []
        self.next_army_id = 1
        self.map_version = 0
        self.changed_regions: list = []
        self.milestones: set = set()
        self.tutorial: set = set()
        self.game_over: Optional[dict] = None
        self.collapse_turns = 0
        self.hegemon: Optional[int] = None
        self.map_kind = getattr(mapdata, 'kind', 'random')
        self.press: list = []
        self.press_uid = 0
        self.note_uid = 0
        self.region_history: list = []
        self.roads: dict = {}
        self.fx: list = []
        self.tutorial_mode = False
        self.rankings: dict = {}
        self._owned_cache = (-1, {})
        self._power_turn = (-1, {})

    # -------------------------------------------------------------- lookups
    @property
    def player(self) -> Nation:
        return self.nations[self.player_id]

    def regions_of(self, nid: int) -> list:
        ver, cache = self._owned_cache
        if ver != self.map_version:
            cache = {}
            for r in self.regions:
                if r.owner is not None:
                    cache.setdefault(r.owner, []).append(r)
            self._owned_cache = (self.map_version, cache)
        return cache.get(nid, [])

    def alive_nations(self) -> list:
        return [n for n in self.nations.values() if n.alive]

    def armies_of(self, nid: int) -> list:
        return [a for a in self.armies.values() if a.owner == nid]

    def armies_in(self, rid: int) -> list:
        return [a for a in self.armies.values() if a.region == rid]

    def capital_of(self, nid: int):
        n = self.nations[nid]
        if n.capital >= 0 and self.regions[n.capital].owner == nid:
            return self.regions[n.capital]
        owned = self.regions_of(nid)
        return max(owned, key=lambda r: r.pop) if owned else None

    def owner_name(self, rid: int) -> str:
        o = self.regions[rid].owner
        return self.nations[o].name if o is not None else "Unclaimed"

    def foreign_neighbors(self, nid: int) -> set:
        out = set()
        for r in self.regions_of(nid):
            for n in r.neighbors | r.sea_links:
                o = self.regions[n].owner
                if o is not None and o != nid:
                    out.add(o)
        return out

    def border_count(self, a: int, b: int) -> int:
        return sum(1 for r in self.regions_of(a) for n in r.neighbors if self.regions[n].owner == b)

    def flag(self, step: str) -> None:
        self.tutorial.add(step)

    def total_regions(self) -> int:
        return len(self.regions)

    def mark_map_changed(self, rid: int = -1) -> None:
        self.map_version += 1
        if rid >= 0:
            self.changed_regions.append(rid)

    # ------------------------------------------------------------ messaging
    def notify(self, text: str, kind: str = "info", who: Optional[int] = None, region: int = -1) -> None:
        """Record a message. who=None is world news; who=<id> only shows for the player."""
        if who is not None and who != self.player_id:
            return
        self.note_uid += 1
        self.notes.append(Note(self.turn, text, kind, region, self.note_uid))
        if len(self.notes) > 400:
            del self.notes[:100]

    def date_label(self) -> str:
        year, month = divmod(self.turn - 1, 12)
        return f"{C.MONTHS[month]} {year + 1}"

    # --------------------------------------------------------------- armies
    def new_army_id(self) -> int:
        self.next_army_id += 1
        return self.next_army_id - 1

    def remove_army(self, aid: int) -> None:
        self.armies.pop(aid, None)

    # ------------------------------------------------------------ AI helper
    def ai_research_priority(self, nation) -> list:
        return {"aggressive": ["military", "industry", "agriculture"], "expansionist": ["administration", "military", "agriculture"],
                "economic": ["industry", "agriculture", "science"], "diplomatic": ["administration", "science", "agriculture"],
                "defensive": ["infrastructure", "agriculture", "military"]}.get(nation.personality, ["agriculture", "administration"])
