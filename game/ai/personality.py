"""AI personality weights used by every utility score."""
PERSONALITIES = {
    "balanced":     dict(expand=1.0, military=1.0, economy=1.0, diplomacy=1.0, aggression=1.0, war_threshold=22, army_pct=0.05),
    "expansionist": dict(expand=1.5, military=1.0, economy=0.9, diplomacy=0.7, aggression=1.1, war_threshold=17, army_pct=0.06),
    "defensive":    dict(expand=0.8, military=1.1, economy=1.0, diplomacy=1.0, aggression=0.4, war_threshold=60, army_pct=0.06),
    "economic":     dict(expand=0.9, military=0.7, economy=1.6, diplomacy=1.1, aggression=0.5, war_threshold=40, army_pct=0.035),
    "diplomatic":   dict(expand=0.9, military=0.8, economy=1.0, diplomacy=1.6, aggression=0.5, war_threshold=40, army_pct=0.04),
    "aggressive":   dict(expand=1.1, military=1.5, economy=0.8, diplomacy=0.6, aggression=1.6, war_threshold=12, army_pct=0.075),
}


def weights(nation) -> dict:
    return PERSONALITIES.get(nation.personality, PERSONALITIES["balanced"])
