"""What each ROM display effect (deff) starts, read from the asset package.

- media/dmd/deff_NNN_*/timing.json: run length, sounds and ramp tube shows with their offsets
  (observed in emulation).
- lamp_effects.csv "started_by": lamp-matrix effects a deff starts ("effect N (deff_N_...)").
"""
import csv
import glob
import json
import os
import re

from tron.tick import TICK                       # seconds per ROM tick


class DeffInfo:
    __slots__ = ("id", "name", "seconds", "sounds", "tubes", "leffs")

    def __init__(self, deff_id, name):
        self.id, self.name = deff_id, name
        self.seconds = 0.0
        self.sounds = []        # (offset s, call)
        self.tubes = []         # (offset s, tube show)
        self.leffs = []         # lamp-matrix effects started with the deff


# Foreground deff lengths read from the ROM code instead of timing.json (ticks of 16.0 ms), measured by running the
# deff routine in assets/tools/deff_unicorn.py: the tick of its last task_sleep. deff 140 [0x0102faec]: 67 + 21 + 35
# frame loops and the final hold end at tick 324 (5.27 s; timing.json says 5.295 s). Deff 112 [0x0100d108], run with
# the caller's parameters injected (assets/tools/os_deff_runs.py --set, parameters 1, 2 and 4 alike): its body ends at
# tick 246 (4.00 s; timing.json says 251 ticks). Deff 85 [0x0101921c]: its only caller, task_92_lc_intro_queue [0x0101b228],
# sets +0x30 = 1 before queue_fullscreen_deff(0x55) [0x0101b238], so the <2 branch runs: 161 loops of 2 ticks + hold 10 = 332
# ticks (5.40 s; timing.json says 5.475 s).
CODE_TICKS = {140: 324, 112: 246, 85: 332}


# Deffs that pick one of n film clips with random_below(n) [0x0000c6b4] inside their body, and the length of each pick
# (assets/rom_data/deffs/variant_runs.csv: the deff run in the ROM with the pick forced; start to end, minus the 2 start-up
# ticks). The variants of the Sea of Simulation stages (116-124) are not here: their `alt` clip has no run yet.
VARIANT_DEFFS = (48, 49, 68, 69, 97, 108, 111)


def load_variants(assets_dir):
    """{deff: [body ticks of pick 0, pick 1, ...]} from the ROM runs."""
    out = {}
    path = os.path.join(assets_dir, "rom_data", "deffs", "variant_runs.csv")
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            deff_id, pick = int(row["deff"]), int(row["random_below_forced"])
            if deff_id in VARIANT_DEFFS:
                ticks = out.setdefault(deff_id, {})
                ticks.setdefault(pick, int(row["ticks_start_to_end"]) - 2)
    return {d: [t[k] for k in sorted(t)] for d, t in out.items()}


def load_variant_sounds(assets_dir):
    """{deff: {pick: [(offset s, sound call)]}}: the snd_play calls of each random-clip deff for each forced pick
    (assets/rom_data/deffs/variant_calls.csv, tools/os_deff_calls.py --rng K)."""
    out = {}
    path = os.path.join(assets_dir, "rom_data", "deffs", "variant_calls.csv")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                out.setdefault(int(row["deff"]), {}).setdefault(int(row["rng"]), []).append(
                    ((int(row["tick"]) - START_TICKS) * TICK, int(row["r0"], 16)))
    return out


# Deffs whose length is not the routine's alone: they wait for a sound (26, 52, 54, 105), read the caller's arguments (43, 48, 68,
# 85, 111, 112, 115, 119), pick random clips (49, 69, 97, 108, 116-124) or draw nothing (22); the game keeps its own rule for them.
# 103: 73 ticks by the replay, 74 in the capture; the order of leff 35 / 17 (0.033 s apart) in portal_multiball_shots follows that tick: open
RUN_DEPENDS_ON_STATE = {22, 26, 43, 48, 49, 52, 54, 68, 69, 85, 97, 105, 108, 111, 112, 115, 119} | set(range(116, 125))
START_TICKS = 2     # task start-up ticks counted by os_deff_runs.py before the routine runs (variant_runs.csv convention)


def _code_run_ticks(pkg):
    """{deff: ticks} of the deffs that end in the ROM's code (assets/rom_data/deffs/deff_runs.csv, tools/os_deff_runs.py: the deff
    run alone in Unicorn with the ROM's scheduler); looping and background deffs (ended = 0) are left out."""
    path = os.path.join(os.path.dirname(pkg), "rom_data", "deffs", "deff_runs.csv")
    out = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["ended"] == "1":
                    out[int(r["deff"])] = max(0, int(r["ticks"]) - START_TICKS)
    return out


def _code_sounds(pkg):
    """{deff: [(offset s, sound call)]} of every snd_play the deff's own run makes in the ROM (assets/rom_data/deffs/deff_calls.csv,
    tools/os_deff_calls.py; ticks from the deff_start call, the 2 start-up ticks removed)."""
    path = os.path.join(os.path.dirname(pkg), "rom_data", "deffs", "deff_calls.csv")
    out = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["call"].startswith("snd_play"):
                    out.setdefault(int(row["deff"]), []).append(((int(row["tick"]) - START_TICKS) * TICK, int(row["r0"], 16)))
    return out


def _code_tubes(pkg):
    """{deff: [(offset s, tube show)]} of the tube_show_start calls (not the default show 1) in each deff's own run (deff_calls.csv, `deff_runs.csv`
    length): the calls past the run's end belong to the attract tasks the harness leaves running, not to the deff."""
    base = os.path.join(os.path.dirname(pkg), "rom_data", "deffs")
    ends = _code_run_ticks(pkg)
    out = {}
    path = os.path.join(base, "deff_calls.csv")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                deff_id, tick = int(row["deff"]), int(row["tick"]) - START_TICKS
                if row["call"] == "tube_show_start" and int(row["r0"], 16) != 1 and tick <= ends.get(deff_id, 1 << 30):
                    out.setdefault(deff_id, []).append((tick * TICK, int(row["r0"], 16)))
    return out


def load(assets_dir):
    pkg = os.path.join(assets_dir, "mpf_package")
    table = {}
    for path in glob.glob(os.path.join(pkg, "media", "dmd", "deff_*", "timing.json")):
        folder = os.path.basename(os.path.dirname(path))
        deff_id = int(folder.split("_")[1])
        info = table.setdefault(deff_id, DeffInfo(deff_id, folder))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        info.seconds = float(data.get("run_seconds") or 0)
        info.sounds = [(s["t_ms"] / 1000, int(s["call"], 16)) for s in data.get("sounds", [])]
        info.tubes = [(t["t_ms"] / 1000, int(t["leff"])) for t in data.get("light_effects", [])
                      if str(t.get("from_deff", deff_id)) == str(deff_id)]
    for deff_id, ticks in _code_run_ticks(pkg).items():     # the ROM's own run, in place of the capture's run_seconds
        if deff_id in table and deff_id not in CODE_TICKS and deff_id not in RUN_DEPENDS_ON_STATE:
            table[deff_id].seconds = ticks * TICK
    for deff_id, ticks in CODE_TICKS.items():
        if deff_id in table:
            table[deff_id].seconds = ticks * TICK
    # sound calls: the ROM's own run in place of the capture's timing.json where the run makes at least the calls the capture heard (the
    # others are called by the rules, or after state the run does not have: the capture's list stays for them, listed in rom_differences.md)
    for deff_id, sounds in _code_sounds(pkg).items():
        if deff_id in table and deff_id not in RUN_DEPENDS_ON_STATE and deff_id not in VARIANT_DEFFS \
                and len(sounds) >= len(table[deff_id].sounds):
            table[deff_id].sounds = sounds
    # tube shows: the ROM's own run in place of timing.json's `light_effects` (the same shows at the same offsets, checked 2026-12-04)
    for deff_id, tubes in _code_tubes(pkg).items():
        if deff_id in table and (table[deff_id].tubes or deff_id not in RUN_DEPENDS_ON_STATE):
            table[deff_id].tubes = tubes
    with open(os.path.join(pkg, "lamp_effects.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            for m in re.finditer(r"effect (\d+) \(deff_", row["started_by"]):
                deff_id = int(m.group(1))
                table.setdefault(deff_id, DeffInfo(deff_id, "deff_%03d" % deff_id)).leffs.append(int(row["leff"]))
    return table
