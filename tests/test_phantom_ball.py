"""A ball MPF counts on the playfield that is not there (MPF Monitor: a click on the shooter lane switch while the ball is in play) must not stop
the next ball: Vincent's test 2026-12-04, the log shows "Playfields still contain balls. Waiting for those to drain" with the four balls in the
trough. The ROM counts the balls in play as the installed ones minus the ones in devices (0x0001e4a8)."""
from tests.tron_test import TronTestCase


class PhantomBallTest(TronTestCase):
    TROUGH = ("s_trough_1_r", "s_trough_2", "s_trough_3", "s_trough_4_l")

    def test_next_ball_after_the_drain_with_phantom_balls_counted(self):
        self.drain_with_phantoms(playfield=True, game=False)

    def test_next_ball_when_the_game_counts_phantom_balls_too(self):
        self.drain_with_phantoms(playfield=True, game=True)

    def drain_with_phantoms(self, playfield, game):
        m = self.machine
        self.fill_trough()
        self.hit_and_release_switch("s_start_button")
        self.advance_time_and_run(4)
        self.release_switch_and_run("s_shooter_lane", 1)         # plunged
        self.advance_time_and_run(3)
        self.hit_and_release_switch("s_left_orbit")              # an orbit validates the playfield at once
        self.advance_time_and_run(12)                            # past the ball saver (adj 38: 5 s, then a 218-tick grace)
        self.assertTrue(self.tron.pf_valid)
        pf = m.playfield
        pf.balls += 2                                            # two phantom balls
        pf.available_balls += 2
        if game:
            m.game.balls_in_play += 2                            # MPF's game count: this drain would look like a multiball drain
        free = [n for n in self.TROUGH if not m.switches[n].state]
        self.hit_switch_and_run(free[0], 1)                      # the real ball drains
        self.advance_time_and_run(60)
        self.assertEqual(2, m.game.player.ball, "ball 2 is served")
        self.assertEqual(1, m.switches["s_shooter_lane"].state, "the ball is in the shooter lane")
