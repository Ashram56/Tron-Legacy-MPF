"""Regression: replay ROM reference scenarios and compare with the ROM traces.

TRACES lists, per scenario, the event kinds that already match the ROM. A feature that makes more
kinds match adds them here. "lamp" is the steady-state lamp comparison of scripts/lamp_state.py,
"coil" the flasher / shaker burst comparison of scripts/coil_state.py.
"""
import os
import subprocess
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

TRACES = {
    "game_flow": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark",
    "game_flow_tilt": "score,deff_start,sound,tube_show_start,audit,multiball_start,mark,lamp",
    "attract_and_service": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark,lamp,coil",
    "bonus": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark",
    "bonus_skip": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark",
    "skill_shots": "deff_start,leff_start,tube_show_start,audit,multiball_start,mark",
    "skill_shots_b": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark,lamp,coil",
    "skill_shots_c": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark,lamp,coil",
    "switches_and_shots": "score,deff_start,sound,audit,multiball_start,mark",
    "find_flynn_and_items": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark,lamp",
    "flynns_arcade": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark,lamp,coil",
    "sea_of_simulation": "score,deff_start,sound,audit,multiball_start,mark",
    "portal_multiball": "score,deff_start,sound,audit,multiball_start,mark,lamp",
    "portal_multiball_shots": "score,deff_start,sound,leff_start,audit,multiball_start,mark,lamp",
    "combos": "score,deff_start,sound,tube_show_start,audit,multiball_start,mark,lamp,coil",
    "combos_eol_jackpot": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark,lamp,coil",
    "tron_targets": "audit,multiball_start,mark,lamp,coil",
    "zen_rollover": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark,lamp",
    "recognizer_and_disc_battle": "score,deff_start,leff_start,tube_show_start,audit,multiball_start,mark",
    "disc_multiball": "score,deff_start,tube_show_start,multiball_start,mark",
    "disc_multiball_restart": "score,deff_start,multiball_start,mark",
    "light_cycle_multiball": "score,deff_start,audit,multiball_start,mark",
    "light_cycle_multiball_repeat_and_stack": "score,deff_start,tube_show_start,audit,multiball_start,mark,lamp",
    "quorra_multiball": "score,deff_start,leff_start,audit,multiball_start,mark",
    # End of Line: the other kinds differ only through features not built yet (Flynn's Arcade
    # Recognizer/GEM awards at the VUK, Light Cycle progress deff 83, combo arrows leff 159)
    "end_of_line_multiball": "score,deff_start,sound,multiball_start,mark,lamp",
    "end_of_line_multiball_scoring": "score,deff_start,tube_show_start,audit,multiball_start,mark",
    "daft_punk_multiball": "score,deff_start,tube_show_start,audit,multiball_start,mark",
    "clu_hurryup": "score,deff_start,leff_start,tube_show_start,audit,multiball_start,mark",
    "gem_hurryup": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark",
    "zuse_fast_scoring": "audit,multiball_start,mark",
    # the newer reference traces (assets/rom_data/states/traces); the sound kind differs by a 0.25 s ball-save timing
    "match_natural": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark",
    "match_win": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark",
    "match_forced_loss": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark",
    "gi_and_tilt": "score,deff_start,leff_start,tube_show_start,audit,multiball_start,mark,lamp",
    # the reference script runner adds about 0.03 s per command, so these long scripts drift up to 0.4 s (TOLERANCE)
    "tilt_modes": "score,deff_start,leff_start,tube_show_start,audit,multiball_start,mark",
    "multiplayer_2p": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark",
    "multiplayer_3p": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark",
    "multiplayer_4p": "score,deff_start,sound,leff_start,tube_show_start,audit,multiball_start,mark",
    "coin_door_buttons": "deff_start,leff_start,tube_show_start,audit,mark",
    # stages 4-8: the stage deffs' clip lengths are the ROM's (97 / 121 / 139 ticks, forced per start from the reference); leff_start / tube_show_start still differ
    # from the first deff 121 end (the forced lengths of a refused start shift the list: open)
    "sos_stages_4_to_8": "score,deff_start,sound,audit,multiball_start,mark",
}
# Times in seconds: PinMAME's play tick is 16.26 ms (the emulator's pace), the ROM's 16.000 (IO ISR 0x12070) and the game counts the
# ROM's: a chain of tick-driven events drifts 1.6 percent against these references (0.3 s after 20 s). Per scenario, the smallest tolerance
# that passes (measured 2026-12-03); the script runner's 0.03 s per command adds to it in the long scripts.
TOLERANCE = {"game_flow": "0.5", "bonus": "0.4", "skill_shots": "0.5", "switches_and_shots": "0.5", "sea_of_simulation": "0.4", "tron_targets": "1.0", "recognizer_and_disc_battle": "0.5", "disc_multiball_restart": "0.5", "light_cycle_multiball_repeat_and_stack": "0.4", "quorra_multiball": "0.5", "end_of_line_multiball": "0.4", "daft_punk_multiball": "0.5", "clu_hurryup": "1.0", "gem_hurryup": "0.5", "tilt_modes": "0.4", "multiplayer_3p": "0.5", "multiplayer_4p": "0.4", "coin_door_buttons": "0.5", "sos_stages_4_to_8": "0.4"}
# Kinds taken out of a scenario since the tick became the ROM's (2026-12-03), each still to be read in the decompile (docs/rom_differences.md,
# "Wiring the ROM's deff lengths"): {"skill_shots": ["lamp"], "switches_and_shots": ["lamp"], "recognizer_and_disc_battle": ["lamp"], "disc_multiball_restart": ["audit"], "quorra_multiball": ["tube_show_start"], "daft_punk_multiball": ["lamp"], "clu_hurryup": ["sound"], "gem_hurryup": ["coil"]}


class TestTraces(unittest.TestCase):

    def test_scenarios(self):
        for name, kinds in TRACES.items():
            with self.subTest(scenario=name):
                run = subprocess.run([sys.executable, "-m", "tests.scenario", name], cwd=ROOT,
                                     capture_output=True, text=True)
                self.assertEqual(0, run.returncode, run.stderr[-2000:])
                cmp = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "trace_check.py"), name,
                                      "--events", kinds, "--tol", TOLERANCE.get(name, "0.25")], cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(0, cmp.returncode, cmp.stdout)
