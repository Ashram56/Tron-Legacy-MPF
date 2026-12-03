"""The pages of the attract display, deff 1 [0x01034364] (attract_and_service.md 5.1), shown as text on the
generic slide game/slides/text_page.tscn above deff 1. The pages log no rules events.

Order, one page every 2.016 s (126 ticks at 16.0 ms): the version screen at power-up (deff 5: TRON L.E. / U.S.A. / V1.74 /
ENGLISH, PinMAME capture), GAME OVER (first pass only), the credit text
(FUN_00004ff4), the last game's score of each of its players, the high-score table entries (0x01000564,
GRAND CHAMPION and HIGH SCORE #1-#4, while adj 48 allows high scores), the Tron logo (3.76 s), the
animation (3.98 s), the Stern web address, the operator's custom message (adj 2 CUSTOM MESSAGE = ON and a message
set; its place in the order is inferred), the date and time; then again from the credit page. Without a
last game the attract capture (media/dmd/deff_001_attract_score_display) shows "REPLAY AT" and the replay
level there. The right flipper button shows the next page at once, the left one the previous.
"""
from tron.features import Feature
from tron.tick import TICK

ORDER = 7
PAGE_SECONDS = 2.016
LOGO_SECONDS, ANIMATION_SECONDS = 3.76, 3.98
# deff 5, the version page of power-up [0x0103703c]: its task is created at tick 0 and deff 1's at tick 127 of the ROM run in Unicorn
# (assets/tools/os_unicorn.py, task_create caller 0x27dbc); the reference trace attract_and_service has them 129 ticks apart.
VERSION_SECONDS = 127 * TICK
VERSION_DEFF = 5                 # the boot version screen (a recorded frame, media/dmd/deff_005_boot_version)
PRIORITY = 2                     # just above deff 1 (priority 1)
PAGE_SLIDES = {"LOGO": "attract_logo", "ANIMATION": "attract_anim"}     # the bitmaps of the ROM's logo and animation pages (scripts/gen_media.py build_attract_art)


def page_layout(name, lines):
    """The layout of game/slides/text_page.tscn (its `screen`) for a page, in the ROM fonts the attract capture
    (media/dmd/deff_001_*) shows, all centred right of the status panel (x 84): 0 one line in font 15 (GAME OVER),
    1 the credit text in font 12, 2 two lines in font 15 (REPLAY AT / level), 3 three lines in font 12, a title
    too wide in font 6 (GRAND CHAMPION / initials / score). The last-game scores, the clock, the custom message
    and the web address use the layout of their line count (not in the capture)."""
    if name == "CREDITS":
        return 0
    if name == "URL":
        return 5                    # three lines in the 5-dot font, 9 dots apart (ROM code run: rows 4-8, 13-17, 22-26 in assets/rom_data/dmd_code/deff_001_pages/deff_029)
    if name == "DEFAULT MESSAGE":
        return 6                    # the factory custom message, two lines in the 5-dot font 2 (PinMAME)
    return {1: 0, 2: 2, 3: 3}.get(len(lines), 0)


class AttractPages(Feature):
    name = "attract_pages"
    HOOKS = ("attract_start",)

    def __init__(self, os_):
        super().__init__(os_)
        self.handle = None
        self.pages = []
        self.index = 0
        self.boot = False                       # the next first pass is the power-up's: the version screen comes first
        self.last_scores = []
        self.last_player = 1                    # the player whose turn was last (the panel's bright score)
        ev = self.machine.events
        ev.add_handler("game_starting", self.stop, priority=2000)
        ev.add_handler("tron_service_entered", self.stop)
        ev.add_handler("game_ending", self._game_ending, priority=2000)
        ev.add_handler("init_phase_5", self._power_up)
        sc = self.machine.switch_controller
        sc.add_switch_handler("s_right_flipper", lambda: self.step(1), state=1)
        sc.add_switch_handler("s_left_flipper", lambda: self.step(-1), state=1)

    def _power_up(self, **kwargs):
        """Power-up: deff 1 with the attract feature (attract.BOOT_SECONDS)."""
        from tron.features.attract import BOOT_SECONDS   # noqa: E402
        self.boot = True
        self.machine.clock.schedule_once(lambda dt=None: None if self.os.game else self.attract_start(),
                                         BOOT_SECONDS)

    def _game_ending(self, **kwargs):
        self.last_scores = [p.score for p in self.machine.game.player_list] if self.machine.game else []
        self.last_player = self.os.player_num or 1

    def panel(self):
        """The status panel left of every page (deff_draw_status_panel 0x010230ec, tron/score_display.gd): the last game's scores, the player of
        the last turn bright, the others dim; "00" for P1 on a fresh machine."""
        from tron.media_bridge import format_rom_text   # noqa: E402
        out = {"players": max(len(self.last_scores), 1), "player": self.last_player, "valid": True}
        for p in range(1, 5):
            out["p%d" % p] = format_rom_text("%,02lu", [self.last_scores[p - 1]]) if p <= len(self.last_scores) else ("00" if p == 1 else "")
        return out

    def page_list(self, first_pass):
        os_ = self.os
        pages = [("VERSION", [], VERSION_SECONDS)] if self.boot and first_pass else []
        self.boot = False
        pages += [("GAME OVER", ["GAME OVER"], PAGE_SECONDS)] if first_pass else []
        pages.append(("CREDITS", lambda: [os_.credit_model.text()], PAGE_SECONDS))
        for n in range(1, 5):          # table entries 2-5 (predicates 0x2eb68, 0x2eb88, 0x2eba8, 0x2ebc8 = FUN_00022a90(n) != 0): REPLAY AT for each level set
            level = os_.replay_level(n)
            if level:
                pages.append(("REPLAY" if n == 1 else "REPLAY {}".format(n), ["REPLAY AT", "{:,}".format(level)], PAGE_SECONDS))
        hs = os_.features_by_name.get("high_scores")
        for title, name, score in (hs.table() if hs else []):
            pages.append((title, [title, name, "{:,}".format(score)], PAGE_SECONDS))
        pages.append(("LOGO", [], LOGO_SECONDS))
        pages.append(("ANIMATION", [], ANIMATION_SECONDS))
        pages.append(("URL", ["LEARN MORE ABOUT", "STERN PINBALL AT", "WWW.STERNPINBALL.COM"], PAGE_SECONDS))
        text = self.machine.variables.get_machine_var("custom_message_text")
        if os_.adj[2] == 1 and text:                   # adj 2 CUSTOM MESSAGE ON with a message [0x010002dc]
            pages.append(("CUSTOM MESSAGE", [text], PAGE_SECONDS))
        elif os_.adj[2] == 1:                          # ON with no message set: the factory message (PinMAME attract, 27 s)
            pages.append(("DEFAULT MESSAGE", ["PARTICIPATE IN", "LOCAL TOURNAMENTS!"], PAGE_SECONDS))
        # No clock page: the ROM's clock page (table 0x36e10 entry 30, routine 0x32d04) has the predicate 0x32cfc, which returns 0, and
        # deff 1 (0x01034364) skips a page whose predicate returns 0 [code], so the attract never shows the date and time.
        return pages

    def attract_start(self):
        self.stop()
        self.pages = self.page_list(True)
        self.index = 0
        self.show()

    def stop(self, **kwargs):
        if self.handle:
            self.machine.clock.unschedule(self.handle)
            self.handle = None
        if self.pages:
            self.pages = []
            for slide in ("text_page",) + tuple(PAGE_SLIDES.values()):
                self.os.media.text_hide(slide)
            self.os.media.deff_stop(VERSION_DEFF)

    def show(self):
        name, lines, seconds = self.pages[self.index]
        lines = lines() if callable(lines) else lines
        self.machine.events.post("tron_attract_page", page=name, lines=lines)
        shown = PAGE_SLIDES.get(name, "text_page")
        if name == "VERSION":
            self.os.media.deff_start(VERSION_DEFF, PRIORITY)
            shown = None
        else:
            self.os.media.deff_stop(VERSION_DEFF)
        if shown is None:
            pass
        elif shown == "text_page":
            self.os.media.text_show("text_page", lines, PRIORITY, screen=page_layout(name, lines), **self.panel())
        else:
            self.os.media.text_show(shown, [], PRIORITY)
        for slide in ("text_page",) + tuple(PAGE_SLIDES.values()):
            if slide != shown:
                self.os.media.text_hide(slide)
        if self.handle:
            self.machine.clock.unschedule(self.handle)
        self.handle = self.machine.clock.schedule_once(lambda dt=None: self.step(1), seconds)

    def step(self, n):
        if not self.pages or self.os.game or self.os.in_service:
            return
        self.index += n
        if self.index >= len(self.pages):          # the list wraps to the credit page (no GAME OVER)
            self.pages = self.page_list(False)
            self.index = 0
        elif self.index < 0:
            self.index = len(self.pages) - 1
        self.show()


feature = AttractPages
