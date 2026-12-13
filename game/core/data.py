"""Loads the JSON data files (units, buildings, techs, events, nations) once."""
from __future__ import annotations

import json
from functools import lru_cache

from game.core.util import asset_path


@lru_cache(maxsize=None)
def _load(folder: str, name: str):
    with open(asset_path("data", folder, name), "r", encoding="utf-8") as fh:
        return json.load(fh)


def units() -> dict:
    return _load("units", "units.json")


def buildings() -> dict:
    return _load("buildings", "buildings.json")


def techs() -> dict:
    return _load("technologies", "technologies.json")


def events() -> list:
    return _load("events", "events.json")


def nations() -> list:
    return _load("nations", "nations.json")
