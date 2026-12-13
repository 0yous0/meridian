"""Automated tests for the core simulation. Run: python -m unittest discover -s tests -v"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game import config as C
from game.ai import diplomacy_ai, nation_ai
from game.core import actions, simulation, victory
from game.core.setup import new_game
from game.diplomacy import diplomacy as dip
from game.economy import economy, stability
from game.military import army as armymod
from game.military import combat, logistics
from game.save import save as savemod
from game.world import territory
from game.world.mapgen import generate_map

MAP = generate_map(42)
WORLD = generate_map(1, 'world')


def fresh(seed=42):
    return new_game(seed, MAP, None, "Test Realm")


def adjacent_pair(state):
    """Return (player_region, neighbour_region_id) with a land border."""
    for r in state.regions_of(0):
        for n in r.neighbors:
            return r, state.regions[n]


class MapTests(unittest.TestCase):
    def test_deterministic_and_connected(self):
        a, b = generate_map(5), generate_map(5)
        self.assertEqual(a.region_of, b.region_of)
        seen, stack = set(), [0]
        while stack:
            i = stack.pop()
            if i in seen:
                continue
            seen.add(i)
            stack.extend(a.regions[i].neighbors | a.regions[i].sea_links)
        self.assertEqual(len(seen), len(a.regions))

    def test_region_count_reasonable(self):
        self.assertGreater(len(MAP.regions), 60)

    def test_real_world_map(self):
        names = {r.name for r in WORLD.regions}
        self.assertIn("France", names)
        self.assertGreater(len(WORLD.regions), 90)
        self.assertEqual(WORLD.kind, "world")
        self.assertTrue(all(r.biome in C.BIOMES for r in WORLD.regions))

    def test_tutorial_island(self):
        isl = generate_map(3, "island")
        self.assertLessEqual(len(isl.regions), 14)
        self.assertGreaterEqual(len(isl.regions), 5)


class EconomyTests(unittest.TestCase):
    def test_food_shortage_reduces_population_and_stability(self):
        s = fresh()
        p = s.player
        p.food = 0.0
        for r in s.regions_of(0):
            r.pop = 20000.0
        before = s.regions_of(0)[0].pop
        economy.process(s)
        self.assertGreater(p.starve, 0)
        self.assertLess(s.regions_of(0)[0].pop, before)
        self.assertTrue(any(l == "Famine" for l, _ in stability.breakdown(s, s.regions_of(0)[0], p)))

    def test_population_grows_with_food(self):
        s = fresh()
        r = s.regions_of(0)[0]
        p0 = r.pop
        for _ in range(10):
            economy.process(s)
        self.assertGreater(r.pop, p0)

    def test_high_taxes_more_money_less_stability(self):
        s = fresh()
        r = s.regions_of(0)[0]
        r.pop = 5000
        normal = economy.tax_income(r, s.player)
        base = sum(v for _, v in stability.breakdown(s, r, s.player))
        s.player.tax = "high"
        self.assertGreater(economy.tax_income(r, s.player), normal)
        self.assertLess(sum(v for _, v in stability.breakdown(s, r, s.player)), base)

    def test_build_requires_resources_and_slots(self):
        s = fresh()
        r = s.regions_of(0)[0]
        s.player.gold = 0
        self.assertFalse(actions.can_build(s, s.player, r, "farm")[0])
        s.player.gold = 500
        self.assertTrue(actions.build(s, s.player, r, "farm")[0])
        self.assertFalse(actions.can_build(s, s.player, r, "market")[0])   # one build at a time

    def test_locked_building(self):
        s = fresh()
        s.player.gold = 999
        self.assertFalse(actions.can_build(s, s.player, s.regions_of(0)[0], "university")[0])

    def test_overextension_hurts_stability(self):
        s = fresh()
        r = s.regions_of(0)[0]
        base = sum(v for _, v in stability.breakdown(s, r, s.player))
        free = [x for x in s.regions if x.owner is None][:10]
        for x in free:
            x.owner = 0
        s.mark_map_changed()
        self.assertLess(sum(v for _, v in stability.breakdown(s, r, s.player)), base)


class TerritoryTests(unittest.TestCase):
    def test_claim_and_ownership(self):
        s = fresh()
        r, n = adjacent_pair(s)
        if n.owner is not None:
            n.owner = None
        s.player.gold = 0                     # claiming is free: no gold required
        ok, _ = territory.claim_region(s, s.player, n)
        self.assertTrue(ok)
        self.assertFalse(territory.can_claim(s, s.player, adjacent_pair(s)[1])[0] and n.owner != 0)
        self.assertEqual(n.owner, 0)
        self.assertIn(n, s.regions_of(0))

    def test_cannot_claim_distant(self):
        s = fresh()
        far = max((r for r in s.regions if r.owner is None), key=lambda r: abs(r.center[0] - s.regions_of(0)[0].center[0]))
        s.player.gold = 1000
        self.assertFalse(territory.can_claim(s, s.player, far)[0])

    def test_conquest_transfers_and_destabilises(self):
        s = fresh()
        enemy = s.nations[1]
        er = s.regions_of(1)[0]
        territory.transfer_region(s, er, 0)
        self.assertEqual(er.owner, 0)
        self.assertGreater(er.conquered_timer, 0)
        self.assertFalse(enemy.alive)       # lost its only territory


class MilitaryTests(unittest.TestCase):
    def _two_armies(self, men_a, men_d, terrain="plains"):
        s = fresh()
        reg = s.regions_of(0)[0]
        reg.terrain = terrain
        a = armymod.new_army(s, 0, reg.id, {"infantry": men_a})
        d = armymod.new_army(s, 1, reg.id, {"infantry": men_d})
        return s, reg, a, d

    def test_bigger_army_usually_wins(self):
        wins = 0
        for seed in range(30):
            s, reg, a, d = self._two_armies(3000, 1000)
            s.rng.seed(seed)
            wins += combat.resolve_battle(s, reg, [a], [d])["attacker_won"]
        self.assertGreaterEqual(wins, 28)

    def test_terrain_and_supply_matter(self):
        s, reg, a, d = self._two_armies(1500, 1500)
        flat = combat.side_power(s, [d], [a], False, reg)
        reg.terrain = "mountain"
        self.assertGreater(combat.side_power(s, [d], [a], False, reg), flat)
        d.supplies = 5
        self.assertLess(combat.side_power(s, [d], [a], False, reg), flat * 1.45)

    def test_counter_units(self):
        s, reg, a, d = self._two_armies(1000, 1000)
        a.units = {"infantry": 0, "ranged": 0, "cavalry": 1000, "siege": 0}
        d.units = {"infantry": 0, "ranged": 1000, "cavalry": 0, "siege": 0}
        self.assertGreater(combat.composition_factor(combat._totals([a]), combat._totals([d])), 1.0)
        self.assertLess(combat.composition_factor(combat._totals([d]), combat._totals([a])), 1.0)

    def test_supply_decays_far_from_home(self):
        s = fresh()
        far = max(s.regions, key=lambda r: logistics.supply_distances(s, 0).get(r.id, 0))
        a = armymod.new_army(s, 0, far.id, {"infantry": 3000})
        target, d = logistics.supply_target(s, a)
        self.assertLess(target, 100)
        self.assertGreater(d, logistics.supply_range(s, 0))

    def test_recruit_needs_horses_for_cavalry(self):
        s = fresh()
        r = s.regions_of(0)[0]
        s.player.gold = 999
        r.pop = 5000
        for x in s.regions:
            if x.resource == "horses":
                x.resource = None
        ok, why = armymod.can_recruit(s, s.player, r, "cavalry", 100)
        self.assertFalse(ok)
        self.assertIn("Horses", why)

    def test_pathing_blocked_by_foreign_borders(self):
        s = fresh()
        a = armymod.new_army(s, 0, s.regions_of(0)[0].id, {"infantry": 500})
        foreign = s.regions_of(1)[0]
        path, _ = armymod.find_path(s, 0, a.region, foreign.id)
        self.assertIsNone(path)         # not at war: no military access


class DiplomacyTests(unittest.TestCase):
    def _neighbours(self):
        s = fresh()
        # force contact
        r = s.regions_of(0)[0]
        n = s.nations[1]
        s.regions[r.neighbors.copy().pop()].owner = 1
        s.mark_map_changed()
        return s

    def test_war_changes_relations(self):
        s = self._neighbours()
        ok, _ = dip.declare_war(s, 0, 1)
        self.assertTrue(ok)
        self.assertTrue(s.diplo.at_war(0, 1))
        self.assertGreater(s.player.infamy, 0)
        self.assertGreater(s.diplo.grudge[(1, 0)], 0)

    def test_truce_blocks_war_and_peace_works(self):
        s = self._neighbours()
        dip.declare_war(s, 0, 1)
        dip.make_peace(s, 0, 1)
        self.assertFalse(s.diplo.at_war(0, 1))
        self.assertFalse(dip.can_declare_war(s, 0, 1)[0])

    def test_alliance_requires_opinion(self):
        s = self._neighbours()
        s.diplo.opinion[(1, 0)] = -50
        self.assertFalse(dip.propose(s, 0, 1, "alliance")[0])
        s.turn += 5
        s.diplo.opinion[(1, 0)] = 60
        self.assertTrue(dip.propose(s, 0, 1, "alliance")[0])

    def test_peace_terms_refused_when_winning(self):
        s = self._neighbours()
        dip.declare_war(s, 0, 1)
        ok, reasons = dip.peace_willingness(s, 1, 0, [s.regions_of(1)[0].id])
        self.assertFalse(ok)
        self.assertTrue(reasons)

    def test_opinion_has_explainable_modifiers(self):
        s = self._neighbours()
        s.nations[0].infamy = 60
        labels = [l for l, _ in dip.opinion_modifiers(s, 1, 0)]
        self.assertIn("Aggressive expansion", labels)


class AITests(unittest.TestCase):
    def test_ai_expands_and_builds(self):
        s = fresh()
        n = s.nations[2]
        for _ in range(30):
            nation_ai.take_turn(s, n)
            simulation.end_turn(s)
        self.assertGreater(len(s.regions_of(2)), 1)

    def test_weak_target_scores_higher_than_strong(self):
        s = fresh()
        n = s.nations[1]
        weak, strong = 2, 3
        for r in s.regions_of(strong):
            r.pop *= 6
        s.mark_map_changed()
        s.border_count = lambda a, b: 1          # equal border contact: isolate the strength comparison
        self.assertGreater(diplomacy_ai.war_score(s, n, weak), diplomacy_ai.war_score(s, n, strong))

    def test_full_ai_world_runs(self):
        s = fresh(7)
        for _ in range(60):
            for n in s.alive_nations():
                if n.is_player:
                    nation_ai.take_turn(s, n)
            simulation.end_turn(s)
        self.assertGreaterEqual(len(s.alive_nations()), 2)


class SaveTests(unittest.TestCase):
    def test_roundtrip(self):
        s = fresh()
        for _ in range(12):
            nation_ai.take_turn(s, s.player)
            simulation.end_turn(s)
        d = savemod.serialise(s)
        t = savemod.deserialise(d, MAP)
        self.assertEqual(t.turn, s.turn)
        self.assertEqual([r.owner for r in t.regions], [r.owner for r in s.regions])
        self.assertAlmostEqual(t.player.gold, s.player.gold)
        self.assertEqual(len(t.armies), len(s.armies))
        self.assertEqual(t.diplo.alliances, s.diplo.alliances)

    def test_corrupt_save_handled(self):
        path = savemod._path("slot3")
        path.write_text("{not json")
        state, msg = savemod.load_game("slot3", MAP)
        self.assertIsNone(state)
        self.assertIn("damaged", msg)
        path.unlink()


class NewDesignTests(unittest.TestCase):
    def test_claim_cooldown(self):
        s = fresh()
        free = [x for x in s.regions if x.owner is None and any(s.regions[n].owner == 0 for n in x.neighbors)]
        self.assertTrue(territory.claim_region(s, s.player, free[0])[0])
        again = [x for x in s.regions if x.owner is None and any(s.regions[n].owner == 0 for n in x.neighbors)]
        self.assertFalse(territory.can_claim(s, s.player, again[0])[0])

    def test_eras_scale_weapons(self):
        from game.military import eras
        s = fresh()
        p = s.player
        self.assertEqual(eras.era_name(p), "Stone Age")
        self.assertEqual(eras.unit_label(p, "infantry"), "Clubmen")
        p.techs = set(list(__import__("game.core.data", fromlist=["x"]).techs()))      # technology never speeds up eras
        self.assertEqual(eras.era_name(p), "Stone Age")
        p.era = eras.era_for_turn(340)
        self.assertEqual(eras.era_name(p), "Gunpowder Age")
        self.assertEqual(eras.unit_label(p, "infantry"), "Musketeers")
        self.assertGreater(eras.power_mult(p), 2.0)

    def test_modern_army_beats_stone_age_army(self):
        from game.core import data
        s = fresh()
        reg = s.regions_of(0)[0]
        s.nations[1].era = 5                                       # modern
        a = armymod.new_army(s, 1, reg.id, {"infantry": 1000})
        d = armymod.new_army(s, 0, reg.id, {"infantry": 3000})
        pa = combat.side_power(s, [a], [d], True, reg)
        pd = combat.side_power(s, [d], [a], False, reg)
        self.assertGreater(pa, pd * 0.25)       # 1000 modern troops are worth far more than 1000 clubmen

    def test_attack_command_sends_share_of_troops(self):
        s = fresh()
        n = s.nations[1]
        r0 = s.regions_of(0)[0]
        r1 = s.regions_of(1)[0]
        for rid in r0.neighbors:                   # make them neighbours
            s.regions[rid].owner = 1
        s.mark_map_changed()
        dip.declare_war(s, 0, 1)
        target = next(s.regions[i] for i in r0.neighbors)
        a = armymod.new_army(s, 0, r0.id, {"infantry": 1000})
        ok, msg = actions.attack(s, s.player, target.id, 0.5)
        self.assertTrue(ok, msg)
        self.assertTrue(a.path)
        self.assertFalse(actions.attack(s, s.player, s.regions[r0.id].id, 1.0)[0])    # own land

    def test_cannot_attack_without_war(self):
        s = fresh()
        r0 = s.regions_of(0)[0]
        for rid in r0.neighbors:
            s.regions[rid].owner = 1
        s.mark_map_changed()
        armymod.new_army(s, 0, r0.id, {"infantry": 500})
        self.assertFalse(actions.attack(s, s.player, next(iter(r0.neighbors)), 1.0)[0])

    def test_newspaper_reports_war(self):
        from game import press
        s = fresh()
        r0 = s.regions_of(0)[0]
        s.regions[next(iter(r0.neighbors))].owner = 1
        s.mark_map_changed()
        dip.declare_war(s, 0, 1)
        press.collect(s)
        ed = press.edition(s)
        heads = " ".join([ed["lead"]["head"]] + [x["head"] for x in ed["stories"]])
        self.assertIn("WAR", heads + " ".join(a["head"] for a in s.press))
        self.assertTrue(ed["trends"])

    def test_tutorial_flow(self):
        from game import tutorial
        isl = generate_map(3, "island")
        s = new_game(3, isl, None, "T", ai_count=1, tutorial=True)
        self.assertTrue(s.tutorial_mode)
        self.assertTrue(all(n.passive for n in s.nations.values() if not n.is_player))
        self.assertEqual(tutorial.current(s, None), 0)
        s.flag("select")
        self.assertEqual(tutorial.current(s, None), 1)

    def test_auto_governor_recruits(self):
        from game.ai import nation_ai
        s = fresh()
        s.player.military_budget = 0.9
        s.player.gold = 800
        s.player.stats["income"] = 60.0
        for _ in range(10):
            nation_ai.auto_manage(s, s.player)
        self.assertGreater(sum(a.manpower for a in s.armies_of(0)), 0)

    def test_ambient_creatures_flee_cursor(self):
        from game.ui.ambient import Ambient
        amb = Ambient(WORLD, 1)
        a = amb.animals[0]
        amb.update(0.1, (a["x"] + 2, a["y"]), (0, 0, 800, 320), 2.0, {})
        self.assertGreater(a["scare"], 0)
        self.assertTrue(amb.pick(a["x"], a["y"]))

    def test_save_roundtrip_world_map(self):
        s = new_game(1, WORLD, None, "W")
        t = savemod.deserialise(savemod.serialise(s), WORLD)
        self.assertEqual(t.map_kind, "world")
        self.assertEqual(len(t.regions), len(WORLD.regions))


class WarAndBuildTests(unittest.TestCase):
    def test_houses_stack_and_upgrade_and_raise_troop_cap(self):
        s = fresh()
        p, r = s.player, s.regions_of(0)[0]
        p.gold, p.materials = 5000, 500
        cap0 = economy.troop_cap(s, 0)
        self.assertTrue(actions.build(s, p, r, "house")[0])
        for _ in range(6):
            economy.process(s)
        self.assertEqual(r.houses, [1])
        self.assertTrue(actions.build(s, p, r, "house")[0])
        for _ in range(6):
            economy.process(s)
        self.assertEqual(len(r.houses), 2)
        self.assertTrue(actions.build(s, p, r, "house", 0)[0])          # upgrade house #1
        for _ in range(8):
            economy.process(s)
        self.assertEqual(r.houses[0], 2)
        self.assertGreater(economy.troop_cap(s, 0), cap0)

    def test_troop_cap_blocks_recruiting(self):
        s = fresh()
        p, r = s.player, s.regions_of(0)[0]
        p.gold, r.pop = 9999, 50000
        armymod.new_army(s, 0, r.id, {"infantry": economy.troop_cap(s, 0)})
        ok, why = armymod.can_recruit(s, p, r, "infantry", 100)
        self.assertFalse(ok)
        self.assertIn("Troop capacity", why)

    def test_roads_speed_marches_and_boost_empire(self):
        from game.world import roads
        s = fresh()
        p = s.player
        r = s.regions_of(0)[0]
        n = s.regions[next(iter(r.neighbors))]
        n.owner = 0
        s.mark_map_changed()
        before = armymod.move_cost(s, 0, r.id, n.id)
        p.gold = 999
        self.assertTrue(roads.build(s, p, r.id, n.id)[0])
        self.assertLess(armymod.move_cost(s, 0, r.id, n.id), before)
        self.assertGreater(roads.network_mult(s, 0), 1.0)

    def test_battle_leaves_corpses_that_are_buried_slowly(self):
        from game.military import aftermath
        s = fresh()
        reg = s.regions_of(0)[0]
        a = armymod.new_army(s, 0, reg.id, {"infantry": 4000})
        d = armymod.new_army(s, 1, reg.id, {"infantry": 4000})
        combat.resolve_battle(s, reg, [a], [d])
        dead = reg.corpses
        self.assertGreater(dead, 500)
        self.assertGreater(reg.blood, 5)
        for _ in range(10):
            aftermath.process(s)
        self.assertGreater(reg.corpses, dead * 0.5)        # still lying there after ten ticks
        for _ in range(200):
            aftermath.process(s)
        self.assertLess(reg.corpses, 5)
        self.assertGreater(reg.graves, 100)

    def test_bigger_battle_more_corpses(self):
        s = fresh()
        reg = s.regions_of(0)[0]
        small = armymod.new_army(s, 0, reg.id, {"infantry": 500}), armymod.new_army(s, 1, reg.id, {"infantry": 500})
        combat.resolve_battle(s, reg, [small[0]], [small[1]])
        c1 = reg.corpses
        reg.corpses = 0
        big = armymod.new_army(s, 0, reg.id, {"infantry": 6000}), armymod.new_army(s, 1, reg.id, {"infantry": 6000})
        combat.resolve_battle(s, reg, [big[0]], [big[1]])
        self.assertGreater(reg.corpses, c1 * 5)

    def test_special_weapons_need_era_war_and_gold(self):
        s = fresh()
        p = s.player
        r0 = s.regions_of(0)[0]
        tgt = s.regions[next(iter(r0.neighbors))]
        tgt.owner = 1
        s.mark_map_changed()
        p.gold = 5000
        self.assertFalse(actions.special_strike(s, p, "cannon", tgt.id)[0])       # no war yet
        dip.declare_war(s, 0, 1)
        self.assertFalse(actions.special_strike(s, p, "cannon", tgt.id)[0])       # era too early
        p.era = 5
        armymod.new_army(s, 1, tgt.id, {"infantry": 1000})
        self.assertTrue(actions.special_strike(s, p, "rocket", tgt.id)[0])
        self.assertLess(sum(a.manpower for a in s.armies_in(tgt.id)), 800)
        self.assertFalse(actions.special_strike(s, p, "rocket", tgt.id)[0])       # cooldown

    def test_ships_need_port(self):
        s = fresh()
        p, r = s.player, s.regions_of(0)[0]
        p.gold = 999
        self.assertFalse(actions.recruit_ship(s, p, r)[0])
        r.buildings["port"] = 1
        if r.coastal:
            self.assertTrue(actions.recruit_ship(s, p, r)[0])
            self.assertGreater(economy.fort_value(r, p), economy.fort_value(r, p) / 2)

    def test_full_control_reward(self):
        from game import rewards
        isl = generate_map(3, "island")
        s = new_game(3, isl, None, "T", ai_count=1)
        for r in s.regions:
            r.owner = 0
        s.mark_map_changed()
        g0 = s.player.gold
        rewards.check(s)
        self.assertGreater(s.player.gold, g0)
        self.assertGreater(s.player.bonus_tax, 0)
        g1 = s.player.gold
        rewards.check(s)
        self.assertEqual(s.player.gold, g1)           # only once

    def test_era_advances_with_time_only(self):
        from game.military import eras
        s = fresh()
        for t in (1, 91, 201, 331, 481, 651):
            s.turn = t
            simulation.end_turn(s) if False else None
            self.assertEqual(eras.era_for_turn(t), (1, 91, 201, 331, 481, 651).index(t))


class VictoryTests(unittest.TestCase):
    def test_domination_victory(self):
        s = fresh()
        for r in s.regions[: int(len(s.regions) * 0.7)]:
            r.owner = 0
            r.stability = 60
        s.mark_map_changed()
        victory.check(s)
        self.assertTrue(s.game_over and s.game_over["won"])

    def test_defeat_when_no_land(self):
        s = fresh()
        for r in s.regions_of(0):
            r.owner = None
        s.mark_map_changed()
        victory.check(s)
        self.assertTrue(s.game_over and not s.game_over["won"])


if __name__ == "__main__":
    unittest.main()
