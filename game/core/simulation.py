"""Turn processing. Order: PLAYER (done by UI) -> AI -> WORLD UPDATE -> NEXT TURN."""
from __future__ import annotations

from game import config as C
from game.ai import nation_ai
from game.diplomacy import balance, diplomacy
from game.economy import economy, stability
from game.events import events
from game.military import army as armymod, combat, logistics, siege
from game import press, rewards
from game.military import aftermath, eras
from game.core import victory
from game.world import territory


def end_turn(state) -> None:
    if state.game_over:
        return
    state.changed_regions = []
    for n in state.nations.values():
        n.era = eras.era_for_turn(state.turn)
    # --- AI PHASE
    for n in sorted(state.alive_nations(), key=lambda x: x.id):
        n.claim_cd = max(0, n.claim_cd - 1)
        if n.is_player:
            nation_ai.auto_manage(state, n)
        else:
            nation_ai.take_turn(state, n)
    # --- WORLD UPDATE (fixed, documented order)
    armymod.process_movement(state)       # 1 movement
    territory.army_claims(state)          # 1b armies settle unclaimed land
    combat.process(state)                 # 2 battles
    siege.process(state)                  # 3 sieges / conquest
    logistics.process(state)              # 4 supply, attrition, morale
    aftermath.process(state)              # 4b burial of the dead, fading blood
    economy.process(state)                # 5 income, food, production, research, population, construction
    stability.process(state)              # 6 stability, rebellion
    diplomacy.process(state)              # 7 opinions, war weariness
    balance.update(state)                 # 8 balance of power
    events.process(state)                 # 9 events
    for r in state.regions:
        r.recruited_this_turn = 0
    rewards.check(state)                  # 9b rewards for full control
    victory.check(state)                  # 10 milestones, victory, defeat
    press.collect(state)                  # 11 the newspaper reports it all
    state.proposals = [p for p in state.proposals if state.turn - p["turn"] <= 6 and state.nations[p["from"]].alive]
    state.turn += 1
    state.flag("end_turn")
