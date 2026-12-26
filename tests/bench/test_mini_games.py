"""MEMORY RUN at the scoop (tron/features/mini_games.py; docs/rom_differences.md "Mini-games"): off by default, one ball in
play, the ball held and the buttons given to the game, then the points and one kick."""
import os
import random
import sys
import unittest

from tests.bench.robot import Bench

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "game"))
from tron import mini_game_sims as sims        # noqa: E402
from tron.features.mini_games import HARD_LIMIT    # noqa: E402


def pilot(sim, late=0):
    """The simulation's own player, `late` steps behind."""
    seen = []

    def buttons():
        seen.append(sim.pilot())
        return seen[-1 - late] if len(seen) > late else (False, False)
    return buttons


class TestSimulation(unittest.TestCase):

    def play(self, seed, player=lambda sim: lambda: (False, False), check=None):
        sim = sims.MemoryRun(random.Random(seed))
        buttons = player(sim)
        while not sim.over:
            sim.step(*(buttons() if sim.phase == "play" else (False, False)))
            state = sim.state()
            if check:
                check(sim, state)
            self.assertLess(sim.t, HARD_LIMIT - 1, "the scoop would let the ball go before the game's end")
        return sim

    def test_same_seed_same_game(self):
        a, b = self.play(5), self.play(5)
        self.assertEqual((a.t, a.z, a.points), (b.t, b.z, b.points))

    def test_every_course_can_be_finished_and_hands_off_cannot(self):
        good = [self.play(s, pilot) for s in range(12)]
        self.assertTrue(all(s.won for s in good))
        self.assertGreaterEqual(sum(s.balls == sims.BALLS for s in good), 5)
        idle = [self.play(s) for s in range(12)]
        self.assertFalse(any(s.won or s.balls for s in idle))
        slow = [self.play(s, lambda sim: pilot(sim, 8)) for s in range(12)]
        self.assertLess(sum(s.points for s in slow), sum(s.points for s in good) / 3)

    def test_jackpots_rise_and_count_the_balls_left(self):
        paid = []

        def check(sim, state):
            for e in state.get("e", []):
                if e[0] == "level":
                    self.assertEqual(sims.PRIZE[e[1] - 1] * sim.balls, e[2])
                    paid.append(e[2])
        for seed in range(6):
            paid.clear()
            self.assertEqual(self.play(seed, pilot, check).points, sum(paid))
        self.assertEqual(sorted(sims.PRIZE), list(sims.PRIZE))

    def test_high_data_is_passed_and_low_data_breaks_the_ball(self):
        for high in (True, False):
            sim = sims.MemoryRun(random.Random(1))
            sim.go("play")
            sim.blocks = [sims.Block(sim.z + 0.5, sim.x, 5 if high else 1, 2, 0, high, False, 0)]
            sim.step(False, False)
            self.assertEqual(sims.BALLS if high else sims.BALLS - 1, sim.balls)

    def test_each_level_is_harder(self):
        for table, rising in ((sims.SPEED, 1), (sims.ROW, 1), (sims.SWAP, 1), (sims.SLIDE, 1), (sims.CLEAR, -1)):
            steps = [(b - a) * rising for a, b in zip(table, table[1:])]
            self.assertTrue(all(s >= 0 for s in steps) and any(steps), table)

    def test_both_buttons_skip_the_demonstration(self):
        sim = sims.MemoryRun(random.Random(1))
        sim.step(True, True)
        self.assertEqual("count", sim.phase)

    def test_the_words_show_the_prizes_paid(self):
        with open(os.path.join(os.path.dirname(sims.__file__), "mini_game_hud.gd"), encoding="utf-8") as f:
            self.assertIn("const PRIZE := %s" % list(sims.PRIZE), f.read())


class TestAtTheScoop(Bench):

    def begin(self, chance=3, ready=True):
        self.mini = self.feature("mini_games")
        self.tron.game_options[2] = chance
        self.start_game(validate=True)
        if ready:
            self.machine.events.post("mini_games_ready")
        self.scoop()                              # Flynn's Arcade is lit at the first scoop of a game: it goes first
        self.assertFalse(self.mini.played, "an award of the ROM came with a mini-game")
        self.wait(3)
        self.kicks = self.pulses()

    def pulses(self):
        return self.table.coil_pulses.get("c_video_game_eject", 0)

    def into_game(self):
        self.scoop(wait=False)
        self.wait_until(self.mini.running, 8, what="the mini-game")

    def test_off_by_default_and_classic_display_never_start(self):
        self.assertEqual(0, self.tron.game_options[2])
        for chance, ready in ((0, True), (3, False)):
            with self.subTest(chance=chance, ready=ready):
                self.begin(chance, ready=ready)
                self.scoop()
                self.assertFalse(self.mini.played)
                self.end_game()

    def test_it_holds_the_ball_then_pays_and_kicks_once(self):
        self.begin()
        self.into_game()
        self.assertEqual((1, self.kicks), (self.table.vuk, self.pulses()))
        self.assertTrue(self.tron.timed_mode_paused())
        searches, clu = self.tron.ball_search_count, self.pd.clu_lane_bits
        m, sim = self.mark(), self.mini.sim
        while self.mini.running():
            self.flip("left", 0.2)
            self.wait(0.3)
            self.assertTrue(not self.mini.running() or self.table.vuk == 1)
        self.assertGreater(sim.t, sims.DIVE + sims.SHOW + sims.COUNT)
        self.wait_until(lambda: self.table.vuk == 0 and self.table.flight == 0, 10, what="the kick")
        self.assertEqual(self.kicks + 1, self.pulses())
        self.assertEqual((searches, clu), (self.tron.ball_search_count, self.pd.clu_lane_bits))
        self.assertEqual(sim.points, sum(self.adds(m)))
        self.wait(3)
        self.scoop()                                          # once per ball
        self.assertIsNone(self.mini.sim)

    def test_a_tilt_ends_it_without_points(self):
        self.begin()
        self.into_game()
        m = self.mark()
        self.tilt_out()
        self.assertFalse(self.mini.running())
        self.wait_until(lambda: self.table.vuk == 0, 10, what="the kick")
        self.assertEqual(0, sum(self.adds(m)))

    def test_a_frozen_game_lets_the_ball_go(self):
        self.begin()
        self.into_game()
        self.mini.sim.step = lambda left, right: []
        self.wait_until(lambda: self.table.vuk == 0, 90, what="the hard limit")

    def test_not_with_a_mode_start_at_the_scoop(self):
        self.begin()
        self.light_quorra()
        self.scoop()
        self.assertFalse(self.mini.played)
