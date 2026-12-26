"""Mini-games at the scoop: this game's own addition, not in the ROM (docs/rom_differences.md).

With GAME OPTIONS > MINI GAMES on, a scoop shot that starts nothing else may start MEMORY RUN,
a 3D game (tron/mini_game_sims.py), at most once per ball. The scoop keeps the ball (switches.vuk_kickout waits on
os.mini_game_running), the flippers are off and their buttons play. Mode clocks are paused meanwhile.

Only on the HD display: Godot (tron/mini_games.gd) answers "mini_games_ready" to the "mini_game_hello" sent at each
ball start when it draws in HD. The classic 128x32 DMD never answers, so nothing starts there.

The player can also earn it: one of SEQUENCES (named combos, tron/features/combos.py) makes the next Flynn's Arcade
award (the mystery award) the video mode, whatever MINI GAMES' chance is. It stays earned from ball to ball until
played; the score display says so (tron/dmd_effect.gd, slides/mini_game_ready.tscn).

DOUBLE SCORING doubles its points, as every score: its clock stops with the others.

The simulation runs here; Godot only draws the states it is sent. The generator is the module's own, seeded from the
machine's state without drawing from it, so the ROM's draws keep their order and a replay plays the same game.
"""
import json
import random

from tron.features import Feature
from tron.mini_game_sims import DT, GAMES

ORDER = 90
CHANCE = (0, 25, 50, 100)             # percent, by the option's value (settings.GAME_OPTION_ITEMS)
OPTION, DIFFICULTY = 2, 3             # settings.GAME_OPTION_ITEMS
SLIDE = "mini_game"
PRIORITY = 900                        # above every deff (0-255), below the service menu
READY_SLIDE = "mini_game_ready"
READY_PRIORITY, READY_TICKS, READY_WAIT = 100, 185, 600     # the announcement: 3 s, once the combo's effect is over
SEQUENCES = ("3-MAN LIGHT JET", "LIGHT RUNNER")    # both end with left inner loop, right ramp, right orbit
DOUBLE_TASK = 0xc6                    # DOUBLE SCORING (tron_targets.py)
HURRY_UPS = (0xc0, 0xc2, 0x59)        # CLU, GEM, ZUSE
HARD_LIMIT = 70.0                     # seconds: the ball is released whatever happened
SOS_FLAG = 0x34
DISC_RESTART_TASK = 0xad
BUTTONS = ("s_left_flipper", "s_right_flipper")


class MiniGames(Feature):
    name = "mini_games"
    HOOKS = ("ball_start", "ball_end", "tilt", "scoop_draw", "scoop_award", "player_first_ball", "combo_named", "arcade_video_mode")

    def __init__(self, os_):
        super().__init__(os_)
        self.ready = False
        self.sim = None
        self.played = False               # one per ball
        self.due = False                  # the arcade gave it: it starts when the scoop's shows are over
        self.times = 1                    # 2 with DOUBLE SCORING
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
        """The scoop holds the only ball in play and no other mode starts or has the display."""
        os_ = self.os
        return (self.ready and not self.running() and os_.in_play and os_.ball_held
                and not os_.state & 0x311 and os_.rom_balls_in_play() == 0 and not os_.any_multiball()
                and not os_.flag(SOS_FLAG) and not os_.task_running("multiball") and not os_.mb_save_running()
                and not os_.task_running(DISC_RESTART_TASK) and not os_.show_running())

    def scoop_draw(self):
        """The scoop shot is done with its own awards (switches.vuk_settled): draw for a mini-game."""
        chance = CHANCE[self.os.game_options[OPTION]]
        if (not chance or self.due or self.played or not self.can_start()
                or any(self.os.task_running(t) for t in HURRY_UPS)):
            return False
        rng = self.generator()
        if rng.randrange(100) >= chance:
            return False
        self.start(self.new_game(rng))
        return True

    def generator(self):
        rom = self.os.random                 # tron/rom_rng.py RomRandom, or a test's random.Random
        return random.Random(repr((getattr(rom, "state", None) or rom.getstate(), self.os.current_score())))

    def new_game(self, rng):
        return GAMES[rng.randrange(len(GAMES))](rng, self.os.game_options[DIFFICULTY])

    # ------------------------------------------------------------------ earned by a sequence of shots

    def player_first_ball(self):
        self.pd.video_mode_ready = 0

    def earned(self):
        """The current player's next arcade award is the video mode."""
        return bool(self.ready and self.os.game_options[OPTION] and self.pd.get("video_mode_ready"))

    def combo_named(self, name):
        if name in SEQUENCES and self.ready and self.os.game_options[OPTION] and not self.pd.video_mode_ready:
            self.pd.video_mode_ready = 1
            self.os.trace.log("mini_game_earned", name=name)
            self.os.media.score_changed()
            self._announce(READY_WAIT)

    def _announce(self, wait):
        """Once no effect is on screen: what was earned and where to collect it."""
        os_ = self.os
        if not self.earned() or not os_.in_play or wait <= 0:
            return
        if os_.display_busy() or os_.show_running():
            os_.after(6, lambda: self._announce(wait - 6))
            return
        os_.media.text_show(READY_SLIDE, [], READY_PRIORITY)
        os_.after(READY_TICKS, lambda: os_.media.text_hide(READY_SLIDE))

    def arcade_video_mode(self):
        """The arcade award of this scoop shot: True = the video mode instead of the ROM's draw. Never during Sea of
        Simulation (the arcade always gives its shot there) nor in COMPETITION MODE (always 500K)."""
        os_ = self.os
        if not self.earned() or os_.flag(SOS_FLAG) or os_.adj_value(42):
            return False
        self.due = True
        return True

    def scoop_award(self):
        """Asked before each kick, the shows of the scoop shot being over: start the earned game. When a multiball
        started with the same shot, or the ball has left, the player keeps it and the arcade stays lit."""
        if not self.due:
            return False
        self.due = False
        if not self.can_start():
            self.pd.arcade_lit = 1
            self.os.hook("rules_refresh")
            return False
        self.pd.video_mode_ready = 0
        self.os.media.text_hide(READY_SLIDE)
        self.start(self.new_game(self.generator()))
        return True

    # ------------------------------------------------------------------ the game starts

    def start(self, sim):
        os_ = self.os
        self.sim, self.played = sim, True
        self.times = 2 if os_.task_running(DOUBLE_TASK) else 1
        self._pressed.clear()
        self._ends_at = os_.now + HARD_LIMIT
        for flipper in self.machine.flippers.values():
            flipper.disable()
        os_.deff_stop(27)                 # INSTANT INFO
        os_.trace.log("mini_game_start", name=sim.name)
        os_.media.text_show(SLIDE, [], PRIORITY)
        self._handle = self.machine.clock.schedule_interval(self._step, DT)
        self._show(["start"])

    # ------------------------------------------------------------------ play

    def _press(self, name):
        if self.running():
            self._pressed.add(name)

    def _step(self, *_):
        if self.os.now >= self._ends_at or self.sim.over:
            self.finish()
            return
        left, right = (bool(self.machine.switches[n].state) or n in self._pressed for n in BUTTONS)
        self._pressed.clear()
        self._show(self.sim.step(left, right))

    def _show(self, sounds=()):
        """The points shown are those paid: doubled with DOUBLE SCORING (os.score_add doubles the real ones)."""
        state = dict(self.sim.state(), s=list(sounds), x=self.times)
        state["pts"] *= self.times
        if "e" in state:
            state["e"] = [e[:2] + [e[2] * self.times] if e[0] == "level" else e for e in state["e"]]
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
        if self.due:                       # tilted before it started: the player keeps it
            self.due = False
            self.pd.arcade_lit = 1
        if not self.running():
            return
        self.sim = None
        self.machine.clock.unschedule(self._handle)
        self._handle = None
        self._send("mini_game", state="{}")
        self.os.media.text_hide(SLIDE)

    ball_end = tilt = stop


feature = MiniGames
