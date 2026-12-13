"""The cost of war made visible: blood, unburied dead, graves and bodies carried to sea.
Bigger armies leave more dead. The fallen do not vanish: they are buried slowly, and coastal lands push them out to sea."""
from __future__ import annotations

from game import config as C


def add_casualties(state, region, dead: float) -> None:
    region.corpses += dead
    region.blood = min(100.0, region.blood + dead / 45.0)
    region.fought = 3


def process(state) -> None:
    for r in state.regions:
        if r.fought > 0:
            r.fought -= 1
        elif r.corpses > 0:
            burying = max(r.corpses * C.BURIAL_RATE, 2.5)       # slow: big battlefields stay grim for a long time
            burying = min(burying, r.corpses)
            r.corpses -= burying
            if r.coastal and state.rng.random() < 0.5:
                r.sea_dead += burying * 0.4                       # pushed out to sea
                r.graves += burying * 0.3
            else:
                r.graves += burying * 0.7
        r.blood = max(0.0, r.blood * 0.975 - 0.1) if r.fought == 0 else r.blood
        r.sea_dead = max(0.0, r.sea_dead * 0.97 - 0.2)
        r.graves = min(900.0, r.graves)
        if r.corpses > 600 and r.owner is not None:               # unburied dead breed disease
            r.pop = max(150.0, r.pop * (1 - min(0.01, r.corpses / 200000)))
