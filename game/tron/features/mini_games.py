"""Mini-games at the scoop: this game's own addition, not in the ROM (docs/rom_differences.md).

With GAME OPTIONS > MINI GAMES on, a scoop shot that starts nothing else draws for one of two 3D duels
(tron/mini_game_sims.py), at most once per ball. The scoop keeps the ball (switches.vuk_kickout waits on
os.mini_game_running), the flippers are off and their buttons play. Mode clocks are paused meanwhile.

Only on the HD display: Godot (tron/mini_games.gd) answers "mini_games_ready" to the "mini_game_hello" sent at each
ball start when it draws in HD. The classic 128x32 DMD never answers, so nothing starts there.

The simulation runs here; Godot only draws the states it is sent. The generator is the module's own, seeded from the
machine's state without drawing from it, so the ROM's draws keep their order and a replay plays the same duel.
"""
import json
import random

from tron.features import Feature
from tron.mini_game_sims import DT, GAMES

ORDER = 90
CHANCE = (0, 25, 50, 100)             # percent, by the option's value (settings.GAME_OPTION_ITEMS)
OPTION = 2
SLIDE = "mini_game"
PRIORITY = 900                        # above every deff (0-255), below the service menu
INTRO_SECONDS, RESULT_SECONDS = 2.5, 2.0
HARD_LIMIT = 45.0                     # seconds: the ball is released whatever happened
SOS_FLAG = 0x34
DISC_RESTART_TASK = 0xad
BUTTONS = ("s_left_flipper", "s_right_flipper")


class MiniGames(Feature):
    name = "mini_games"
    HOOKS = ("ball_start", "ball_end", "tilt", "scoop_draw")

    def __init__(self, os_):
        super().__init__(os_)
        self.ready = False
        self.sim = None
        self.played = False               # one per ball
        self.phase = ""
        self.force = None                 # tests: index of the game to play
        self._handle = None
        self._pressed = set()             # taps shorter than a step
        events = self.machine.events
        events.add_handler("mini_games_ready", self._ready)
        events.add_handler("game_ended", self.stop)
        for name in BUTTONS:
            self.machine.switch_controller.add_switch_handler(name, self._press, state=1,
                                                              callback_kwargs={"name": name})

    def running(self):
        return self.sim is not None

    # ------------------------------------------------------------------ start

    def ball_start(self):
        self.played = False
        if self.os.game_options[OPTION]:
            self.ready = False            # Godot may have restarted
            self._send("mini_game_hello")

    def _ready(self, **kwargs):
        self.ready = True

    def can_start(self):
        """The scoop holds the only ball in play and nothing else starts or runs."""
        os_ = self.os
        return (self.ready and not self.played and not self.running() and os_.in_play and os_.ball_held
                and not os_.state & 0x311 and os_.rom_balls_in_play() == 0 and not os_.any_multiball()
                and not os_.flag(SOS_FLAG) and not os_.task_running("multiball") and not os_.mb_save_running()
                and not os_.task_running(DISC_RESTART_TASK) and not os_.show_running()
                and not os_.hook("timed_feature_running"))

    def scoop_draw(self):
        """The scoop shot is done with its own awards (switches.vuk_settled): draw for a mini-game."""
        chance = CHANCE[self.os.game_options[OPTION]]
        if not chance or not self.can_start():
            return False
        rom = self.os.random                 # tron/rom_rng.py RomRandom, or a test's random.Random
        rng = random.Random(repr((getattr(rom, "state", None) or rom.getstate(), self.os.current_score())))
        if rng.randrange(100) >= chance:
            return False
        self.start(GAMES[rng.randrange(len(GAMES)) if self.force is None else self.force](rng))
        return True

    def start(self, sim):
        os_ = self.os
        self.sim, self.played = sim, True
        self._pressed.clear()
        self._ends_at = os_.now + HARD_LIMIT
        for flipper in self.machine.flippers.values():
            flipper.disable()
        os_.deff_stop(27)                 # INSTANT INFO
        os_.trace.log("mini_game_start", name=sim.name)
        os_.media.text_show(SLIDE, [], PRIORITY)
        self._phase("intro", INTRO_SECONDS)
        self._handle = self.machine.clock.schedule_interval(self._step, DT)
        self._show(["start"])

    # ------------------------------------------------------------------ play

    def _press(self, name):
        if self.running():
            self._pressed.add(name)

    def _phase(self, phase, seconds=0.0):
        self.phase, self._phase_end = phase, self.os.now + seconds

    def _step(self, *_):
        now = self.os.now
        sounds = []
        if now >= self._ends_at:
            self.finish()
            return
        if self.phase == "intro":
            if now < self._phase_end:
                return
            self._pressed.clear()
            self._phase("play")
        elif self.phase == "play":
            left, right = (bool(self.machine.switches[n].state) or n in self._pressed for n in BUTTONS)
            self._pressed.clear()
            sounds = self.sim.step(left, right)
            if self.sim.over:
                self._phase("result", RESULT_SECONDS)
        elif now >= self._phase_end:
            self.finish()
            return
        else:
            return
        self._show(sounds)

    def _show(self, sounds=()):
        state = dict(self.sim.state(), ph=self.phase, pts=self.sim.points, s=list(sounds))
        self._send("mini_game", state=json.dumps(state, separators=(",", ":")))

    def _send(self, name, **kwargs):
        media = self.os.media
        if media.connected(need_data=False):
            client = self.machine.bcp.transport.get_named_client("local_display")
            self.machine.bcp.interface.bcp_trigger_client(client=client, name=name, **kwargs)

    # ------------------------------------------------------------------ end

    def finish(self):
        """The game's own end: the points, the flippers back, and the scoop lets the ball go."""
        points, name, won = self.sim.points, self.sim.name, self.sim.won
        self.stop()
        os_ = self.os
        for flipper in self.machine.flippers.values():
            flipper.enable()
        os_.trace.log("mini_game_end", name=name, won=won, points=points)
        if points:
            os_.score_add(points)

    def stop(self, **kwargs):
        """Tilt, end of ball or of the game: no points; whoever ended it looks after the flippers."""
        if not self.running():
            return
        self.sim = None
        self.machine.clock.unschedule(self._handle)
        self._handle = None
        self._send("mini_game", state="{}")
        self.os.media.text_hide(SLIDE)

    ball_end = tilt = stop


feature = MiniGames
