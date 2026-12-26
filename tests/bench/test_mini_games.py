"""MEMORY RUN at the scoop (tron/features/mini_games.py; docs/rom_differences.md "Mini-games"): off by default, one ball in
play, the ball held and the buttons given to the game, then the points and one kick."""
import json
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

    def play(self, seed, player=lambda sim: lambda: (False, False), check=None, difficulty=sims.MEDIUM):
        sim = sims.MemoryRun(random.Random(seed), difficulty)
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
        late = []
        for difficulty in (sims.EASY, sims.MEDIUM, sims.HARD):
            with self.subTest(difficulty=difficulty):
                good = [self.play(s, pilot, difficulty=difficulty) for s in range(12)]
                self.assertTrue(all(s.won and s.balls == sims.BALLS for s in good))
                idle = [self.play(s, difficulty=difficulty) for s in range(12)]
                self.assertFalse(any(s.won for s in idle))
                slow = [self.play(s, lambda sim: pilot(sim, 5), difficulty=difficulty) for s in range(12)]
                late.append(sum(s.points for s in slow))
        self.assertGreater(late[0], late[1])
        self.assertGreater(late[1], late[2])

    def test_no_low_data_on_the_way_of_the_lights(self):
        for difficulty in (sims.EASY, sims.MEDIUM, sims.HARD):
            sim = sims.MemoryRun(random.Random(3), difficulty)
            lights, blocks = [], []
            while not sim.over:
                sim.step(*(sim.pilot() if sim.phase == "play" else (False, False)))
                state = sim.state()
                lights += state.get("o", [])
                blocks += [b for b in state.get("c", []) if not b[5]]
            for z, x in lights:
                self.assertFalse([b for b in blocks if abs(b[0] - z) < 2.5 and abs(b[1] - x) < b[3] / 2 + 1])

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
        for grades in sims.GRADES:
            self.assertEqual(sorted(set(grades)), list(grades))
        for easier, harder in zip(sims.GRADES, sims.GRADES[1:]):
            self.assertTrue(all(a <= b for a, b in zip(easier, harder)))
            self.assertTrue(all(a < b for a, b in zip(easier[:2], harder[:2])))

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

    def test_the_option_sets_the_difficulty(self):
        self.assertEqual(sims.MEDIUM, self.tron.game_options[3])
        self.tron.game_options[3] = sims.HARD
        self.begin()
        self.into_game()
        self.assertEqual(sims.GRADES[sims.HARD], self.mini.sim.grades)

    def light_x2(self):
        """DOUBLE SCORING running, as the TRON targets start it."""
        targets = self.feature("tron_targets")
        self.pd.tron_lit = 1
        targets.start_lit()
        self.wait(6)                              # its effect is over
        return targets

    def finish(self, sim):
        """Play the running game to the end as a good player; the points it adds to the score."""
        m = self.mark()
        sim.step, step = (lambda left, right: step(*(sim.pilot() if sim.phase == "play" else (left, right)))), sim.step
        self.wait_until(lambda: not self.mini.running(), 80, what="the end of the game")
        self.wait(0.1)
        return self.adds(m)

    def test_double_scoring_doubles_it_and_waits_for_it(self):
        self.begin()
        targets = self.light_x2()
        self.into_game()
        sim, left = self.mini.sim, targets.secs[1]
        self.assertGreater(left, 0)
        states = []
        self.mini._send = lambda name, state: states.append(json.loads(state))
        score = self.tron.current_score()
        added = self.finish(sim)
        self.assertTrue(sim.won)
        self.assertGreaterEqual(targets.secs[1], left - 1, "DOUBLE SCORING ran out during the game")
        self.assertEqual([sim.points], added)
        self.assertEqual(2 * sim.points, self.tron.current_score() - score)
        shown = [s for s in states if s]
        self.assertEqual((2, 2 * sim.points), (shown[-1]["x"], shown[-1]["pts"]))
        self.assertEqual(2 * sim.points, sum(e[2] for s in shown for e in s.get("e", []) if e[0] == "level"))

    def earn(self):
        self.shots("left_loop", "right_ramp", "right_orbit")

    def test_the_sequence_makes_the_next_award_the_video_mode(self):
        self.begin(chance=1)
        self.mini.played = True                                  # the chance is used for this ball
        self.assertFalse(self.mini.earned())
        self.shots("right_ramp", "right_orbit")
        self.assertFalse(self.mini.earned())
        self.wait(8)
        self.earn()
        self.assertTrue(self.mini.earned())
        self.assertTrue(self.pd.arcade_lit)
        args = self.tron.media.score_display_args()
        self.assertEqual((1, "VIDEO MODE READY"), (args["video"], args["replay"]))
        self.wait(8)
        audits = [self.tron.audits.get(n) for n in range(0x53, 0x5f)]
        self.into_game()
        self.assertEqual(audits, [self.tron.audits.get(n) for n in range(0x53, 0x5f)])
        self.assertFalse(self.mini.earned() or self.pd.arcade_lit)
        self.assertEqual(0, self.tron.media.score_display_args()["video"])
        self.finish(self.mini.sim)
        self.wait_until(lambda: self.table.vuk == 0 and self.table.flight == 0, 10, what="the kick")
        self.assertEqual(self.kicks + 1, self.pulses())

    def test_the_sequence_does_nothing_when_off_or_on_the_classic_display(self):
        for chance, ready in ((0, True), (3, False)):
            with self.subTest(chance=chance, ready=ready):
                self.begin(chance, ready=ready)
                self.earn()
                self.assertFalse(self.mini.earned())
                self.end_game()

    def test_an_earned_game_waits_behind_a_multiball_and_a_lost_ball(self):
        self.begin()
        self.pd.video_mode_ready = self.pd.arcade_lit = 1
        self.light_quorra()
        self.scoop()                                             # the arcade and QUORRA MULTIBALL at the same shot
        self.assertFalse(self.mini.running())
        self.assertTrue(self.tron.any_multiball())
        self.assertTrue(self.mini.earned() and self.pd.arcade_lit)
        self.end_ball()
        self.machine.events.post("mini_games_ready")
        self.wait(1)
        self.assertTrue(self.mini.earned())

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
