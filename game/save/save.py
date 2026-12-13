"""Save/load with multiple slots, metadata, atomic writes and corruption handling."""
from __future__ import annotations

import json
import os
import time

from game import config as C
from game.core.models import Army, Nation
from game.core.state import GameState, Note
from game.core.util import user_dir
from game.diplomacy.diplomacy import Diplomacy
from game.world.mapgen import generate_map

SLOTS = ("autosave", "slot1", "slot2", "slot3")


def _path(slot: str):
    return user_dir("saves") / f"{slot}.json"


def serialise(state: GameState) -> dict:
    p = state.player
    return {"version": C.SAVE_VERSION, "meta": {"nation": p.name, "turn": state.turn, "date": state.date_label(),
                                                "regions": len(state.regions_of(p.id)), "saved": time.strftime("%Y-%m-%d %H:%M")},
            "roads": [[a, b, lv] for (a, b), lv in state.roads.items()], "seed": state.seed, "kind": state.map_kind, "press": state.press[-40:], "press_uid": state.press_uid, "note_uid": state.note_uid, "turn": state.turn, "player": state.player_id, "next_army": state.next_army_id,
            "nations": [n.to_dict() for n in state.nations.values()], "regions": [r.to_state() for r in state.regions],
            "armies": [a.to_dict() for a in state.armies.values()], "diplo": state.diplo.to_dict(),
            "notes": [[n.turn, n.text, n.kind, n.region, n.uid] for n in state.notes[-60:]], "milestones": sorted(state.milestones),
            "tutorial": sorted(state.tutorial), "collapse": state.collapse_turns, "hegemon": state.hegemon}


def deserialise(d: dict, mapdata=None) -> GameState:
    if d.get("version") != C.SAVE_VERSION:
        raise ValueError("Incompatible save version.")
    kind = d.get("kind", "random")
    mapdata = mapdata if (mapdata is not None and mapdata.seed == d["seed"] and mapdata.kind == kind) else generate_map(d["seed"], kind)
    state = GameState(d["seed"], mapdata)
    for r in state.regions:
        r.reset_dynamic()
    for rs in d["regions"]:
        state.regions[rs["id"]].apply_state(rs)
    state.nations = {n["id"]: Nation.from_dict(n) for n in d["nations"]}
    state.armies = {a["id"]: Army.from_dict(a) for a in d["armies"]}
    state.diplo = Diplomacy.from_dict(d["diplo"])
    state.turn, state.player_id, state.next_army_id = d["turn"], d["player"], d["next_army"]
    state.notes = [Note(*n) for n in d["notes"]]
    state.milestones, state.tutorial = set(d["milestones"]), set(d["tutorial"])
    state.roads = {(a, b): lv for a, b, lv in d.get("roads", [])}
    state.collapse_turns, state.hegemon = d["collapse"], d["hegemon"]
    state.press, state.press_uid, state.note_uid = d.get("press", []), d.get("press_uid", 0), d.get("note_uid", 0)
    state.rng.seed(d["seed"] * 31 + state.turn)
    state.mark_map_changed()
    return state


def save_game(state: GameState, slot: str) -> tuple:
    try:
        path = _path(slot)
        tmp = path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(serialise(state), fh)
        os.replace(tmp, path)
        return True, "Game saved."
    except Exception as exc:  # noqa: BLE001
        return False, f"Save failed: {exc}"


def load_game(slot: str, mapdata=None) -> tuple:
    try:
        with open(_path(slot), "r", encoding="utf-8") as fh:
            return deserialise(json.load(fh), mapdata), "Game loaded."
    except FileNotFoundError:
        return None, "Save not found."
    except Exception as exc:  # noqa: BLE001
        return None, f"This save is damaged or incompatible ({type(exc).__name__})."


def slot_info(slot: str):
    """Metadata for the save list, or None if empty; {'error':...} if corrupt."""
    p = _path(slot)
    if not p.exists():
        return None
    try:
        with open(p, "r", encoding="utf-8") as fh:
            return json.load(fh)["meta"]
    except Exception:  # noqa: BLE001
        return {"error": "Corrupted save"}


def delete_slot(slot: str) -> None:
    try:
        _path(slot).unlink()
    except OSError:
        pass
