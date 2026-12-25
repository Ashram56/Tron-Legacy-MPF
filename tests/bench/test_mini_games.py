"""The duels at the scoop (tron/features/mini_games.py; docs/rom_differences.md "Mini-games"): off by default, one ball in
play, the ball held and the buttons given to the duel, then the points and one kick."""
import os
import random
import sys
import unittest

from tests.bench.robot import Bench

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "game"))
from tron import mini_game_sims as sims        # noqa: E402


class TestSimulations(unittest.TestCase):

    def play(self, game, seed, buttons=lambda sim, n: (False, False)):
        sim = game(random.Random(seed))
        n = 0
        while not sim.over:
            sim.step(*buttons(sim, n))
            sim.state()
            n += 1
            self.assertLess(n, 60 * sims.FPS, "the duel never ends")
        return sim

    def test_every_duel_ends_and_pays_at_most_a_million(self):
        for game in sims.GAMES:
            for seed in range(12):
                rng = random.Random(seed)
                sim = self.play(game, seed, lambda s, n: (rng.random() < 0.3, rng.random() < 0.3))
                self.assertLessEqual(sim.points, 1000000)

    def test_same_seed_same_duel(self):
        for game in sims.GAMES:
            a, b = self.play(game, 5), self.play(game, 5)
            self.assertEqual((a.state(), a.steps), (b.state(), b.steps))

    def test_hands_off_loses_and_play_can_win(self):
        def follow(sim, n):              # meets the ember with the edge that sends it away from the rival
            if sim.vz < 0:
                return False, False
            to = sim.x + (1.4 if sim.rx > 0 else -1.4)
            return to < sim.px - 0.3, to > sim.px + 0.3

        def steer(sim, n):
            me, foe = sim.player, sim.rival
            turn = max((0, -1, 1), key=lambda t: sim.clear_steps(me, foe, t, 45))
            return turn < 0, turn > 0
        for game, plan in ((sims.Ember, follow), (sims.Glacier, steer)):
            idle = [self.play(game, s).won for s in range(10)]
            good = [self.play(game, s, plan).won for s in range(10)]
            self.assertGreater(sum(good), sum(idle), game.name)
            self.assertGreaterEqual(sum(good), 3, game.name)
            self.assertLessEqual(sum(idle), 2, game.name)


class TestAtTheScoop(Bench):

    def begin(self, chance=3, game=1, ready=True):
        self.mini = self.feature("mini_games")
        self.tron.game_options[2] = chance
        self.mini.force = game
        self.start_game(validate=True)
        if ready:
            self.machine.events.post("mini_games_ready")
        self.scoop()                              # Flynn's Arcade is lit at the first scoop of a game: it goes first
        self.assertFalse(self.mini.played, "an award of the ROM came with a duel")
        self.wait(3)
        self.kicks = self.pulses()

    def pulses(self):
        return self.table.coil_pulses.get("c_video_game_eject", 0)

    def into_duel(self):
        self.scoop(wait=False)
        self.wait_until(self.mini.running, 8, what="the duel")

    def test_off_by_default_and_classic_display_never_start(self):
        self.assertEqual(0, self.tron.game_options[2])
        for chance, ready in ((0, True), (3, False)):
            with self.subTest(chance=chance, ready=ready):
                self.begin(chance, ready=ready)
                self.scoop()
                self.assertFalse(self.mini.played)
                self.end_game()

    def test_each_duel_holds_the_ball_then_pays_and_kicks_once(self):
        for game in range(len(sims.GAMES)):
            with self.subTest(game=game):
                self.begin(game=game)
                self.into_duel()
                self.assertEqual((1, self.kicks), (self.table.vuk, self.pulses()))
                self.assertTrue(self.tron.timed_mode_paused())
                searches, clu = self.tron.ball_search_count, self.pd.clu_lane_bits
                m, sim = self.mark(), self.mini.sim
                while self.mini.running():
                    self.flip("left", 0.2)
                    self.wait(0.3)
                    self.assertTrue(not self.mini.running() or self.table.vuk == 1)
                self.wait_until(lambda: self.table.vuk == 0 and self.table.flight == 0, 10, what="the kick")
                self.assertEqual(self.kicks + 1, self.pulses())
                self.assertEqual((searches, clu), (self.tron.ball_search_count, self.pd.clu_lane_bits))
                self.assertEqual(sim.points, sum(self.adds(m)))
                self.wait(3)
                self.scoop()                                  # once per ball
                self.assertIsNone(self.mini.sim)
                self.end_game()

    def test_a_tilt_ends_it_without_points(self):
        self.begin()
        self.into_duel()
        m = self.mark()
        self.tilt_out()
        self.assertFalse(self.mini.running())
        self.wait_until(lambda: self.table.vuk == 0, 10, what="the kick")
        self.assertEqual(0, sum(self.adds(m)))

    def test_a_frozen_duel_lets_the_ball_go(self):
        self.begin()
        self.into_duel()
        self.mini.sim.step = lambda left, right: []
        self.wait_until(lambda: self.table.vuk == 0, 60, what="the hard limit")

    def test_not_with_a_mode_start_at_the_scoop(self):
        self.begin()
        self.light_quorra()
        self.scoop()
        self.assertFalse(self.mini.played)
