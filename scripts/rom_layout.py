"""Text layout of the display effects, read from the decompiled ROM code.

A deff draws its text with text_draw_msg / text_printf_msg (font, flags, x, y) or with
text_draw_msg_fit / FUN_00028eb0 (a list of fonts, the first that fits max_width is used). The calls
are taken from the deff's function (event_map.csv rom_function) and from the functions it calls
(two levels). Each call: msg text (from the decompiler's msg comments), font (None for a font list),
flags (2 centre, 4 right), x, y (baseline row) and, for font lists, the list address and max width.
"""
import csv
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(ROOT, "assets", "code", "tron_game_decompiled_v2.c")
EVENT_MAP = os.path.join(ROOT, "assets", "mpf_package", "event_map.csv")
N = r"(-?0x[0-9a-f]+|-?\d+)"
DIRECT = re.compile(r"\b(text_draw_msg|text_printf_msg)\((0x[0-9a-f]+),[^,]+," + N + "," + N + "," + N + "," + N + ",")
FIT = re.compile(r"\b(text_draw_msg_fit|FUN_00028eb0)\((0x[0-9a-f]+),[^,]+,\(?(?:int \*\))?&DAT_([0-9a-f]+),"
                 + N + "," + N + "," + N + ",[^,]+," + N)
# a call whose font is a variable loaded from a per-language font table (deff 80: `uVar6 =
# *(uint *)(&DAT_040d2ee8 + iVar4 * 4)`, iVar4 = FUN_0000a3b4(), the language): FONT_TABLES
VAR_FONT = re.compile(r"\b(text_draw_msg|text_printf_msg)\((0x[0-9a-f]+),[^,]+,([A-Za-z_]\w*)," + N + "," + N + ","
                      + N + ",")
TABLE_LOAD = r"\b{} = \*\(u?int \*\)\(&DAT_([0-9a-f]+) \+"
# a message picked from a table (deff 114: the stage's "SHOOT" / item lines): text "%s"
TABLE = re.compile(r"\btext_draw_msg\((?!0x)[^,]+,[^,]+," + N + "," + N + "," + N + "," + N + ",")
MSG = re.compile(r'/\* msg (0x[0-9a-f]+) "(.*?)" \*/')
CALLEE = re.compile(r"\b(FUN_[0-9a-f]{8}|[a-z_][a-z0-9_]*)\(")


def _functions():
    funcs, names, cur = {}, {}, None
    with open(SRC, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"// ==== ([0-9a-f]+) (\S+)", line)
            if m:
                cur = int(m.group(1), 16)
                funcs[cur] = []
                names[m.group(2)] = cur
            elif cur is not None:
                funcs[cur].append(line)
    return funcs, names


def _messages(funcs):
    out = {}
    for lines in funcs.values():
        for line in lines:
            for mid, text in MSG.findall(line):
                out[int(mid, 16)] = text
    return out


def _statements(lines):
    """The lines with each call that the decompiler wrapped over several lines joined into one."""
    out, cur = [], ""
    for line in lines:
        part = line.strip()
        cur = (cur + ("" if part[:1] in ",)" or cur[-1:] in ",(" else " ") + part) if cur else line.rstrip("\n")
        if cur.count("(") <= cur.count(")"):
            out.append(cur)
            cur = ""
    return out + ([cur] if cur else [])


def _calls(lines, msgs):
    out, body = [], "".join(lines)
    for line in _statements(lines):
        m = DIRECT.search(line)
        if m:
            text = msgs.get(int(m.group(2), 16))
            if text is not None:
                out.append({"text": text, "font": int(m.group(3), 0), "flags": int(m.group(4), 0),
                            "x": int(m.group(5), 0), "y": int(m.group(6), 0)})
            continue
        m = VAR_FONT.search(line)
        if m:
            text = msgs.get(int(m.group(2), 16))
            table = re.search(TABLE_LOAD.format(re.escape(m.group(3))), body)
            font = FONT_TABLES.get("0x" + table.group(1)) if table else None
            if text is not None and font is not None:
                out.append({"text": text, "font": font, "flags": int(m.group(4), 0), "x": int(m.group(5), 0),
                            "y": int(m.group(6), 0), "font_table": "0x" + table.group(1)})
            continue
        m = FIT.search(line)
        if m:
            text = msgs.get(int(m.group(2), 16))
            if text is not None:
                out.append({"text": text, "font": None, "font_list": "0x" + m.group(3),
                            "flags": int(m.group(4), 0), "x": int(m.group(5), 0), "y": int(m.group(6), 0),
                            "max_width": int(m.group(7), 0)})
            continue
        m = TABLE.search(line)
        if m:
            out.append({"text": "%s", "font": int(m.group(1), 0), "flags": int(m.group(2), 0),
                        "x": int(m.group(3), 0), "y": int(m.group(4), 0)})
    return out


def _reach(fn, funcs, names, depth=2):
    """The deff function and the game functions it calls, `depth` levels deep, in call order."""
    seen, order, todo = set(), [], [(fn, 0)]
    while todo:
        addr, d = todo.pop(0)
        if addr in seen:
            continue
        seen.add(addr)
        order.append(addr)
        if d < depth:
            for name in CALLEE.findall("".join(funcs[addr])):
                a = names.get(name)
                if a is not None and a >= 0x1000000:          # game code, not OS helpers
                    todo.append((a, d + 1))
    return order


def _deff_functions():
    with open(EVENT_MAP, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            fn = int(row["rom_function"], 16) if row["rom_function"] else None
            if fn and fn != 0x1000000:                        # 0x1000000: the generic animation player
                yield int(row["deff"]), fn


def status_panel_deffs():
    """{deff: kind} of the deffs whose code draws a panel left of x 41 under the effect: "status"
    (deff_draw_status_panel 0x010230ec: player scores, separator, timer bars) or "match"
    (FUN_0102cc48: the player scores dim, the separator bright)."""
    funcs, names = _functions()
    out = {}
    for d, fn in _deff_functions():
        if fn in funcs:
            body = "".join("".join(funcs[a]) for a in _reach(fn, funcs, names))
            if "deff_draw_status_panel(" in body:
                out[d] = "status"
            elif "FUN_0102cc48(" in body:
                out[d] = "match"
    return out


FILL = re.compile(r"\b(?:FUN_000274c0|dmd_fill_rect)\([^,]+," + N + "," + N + "," + N + "," + N + ",0\)")
SPAWN = re.compile(r"\btask_spawn_child\((FUN_[0-9a-f]{8})\b")


def _display_functions(fn, funcs, names):
    """_reach of the deff function, then the display tasks it spawns (one level of their callees):
    deff 96 draws the deff 95 screen from FUN_01032a30 and spawns its "%luK" pop-ups."""
    addrs = _reach(fn, funcs, names)
    for name in SPAWN.findall("".join(funcs[fn])):
        if names.get(name) in funcs:
            addrs += [a for a in _reach(names[name], funcs, names, 1) if a not in addrs]
    return addrs


def effect_fills():
    """{deff: [(x0, y0, x1, y1), ...]} the black boxes a deff clears in the effect area (x 41-127) after
    drawing its bitmap and before its text (FUN_000274c0 / dmd_fill_rect with colour 0, corners
    inclusive), e.g. deff 95's band under ALL TARGETS=. Read from the deff's function, its callees and
    the display tasks it spawns (deff 96 draws the deff 95 screen from a child task)."""
    funcs, names = _functions()
    out = {}
    for deff_id, fn in _deff_functions():
        if fn not in funcs:
            continue
        addrs = _display_functions(fn, funcs, names)
        boxes = []
        for a in addrs:
            for line in funcs[a]:
                m = FILL.search(line)
                if m:
                    box = tuple(int(v, 0) for v in m.groups())
                    if box[0] >= 0x29 and box not in boxes:
                        boxes.append(box)
        if boxes:
            out[deff_id] = boxes
    return out


def deff_calls():
    """{deff: [call, ...]} in code order (the deff's own function first, then its callees)."""
    funcs, names = _functions()
    msgs = {**EXTRA_MESSAGES, **_messages(funcs)}
    out = {}
    for deff_id, fn in _deff_functions():
        if fn in funcs:
            calls = []
            for addr in _display_functions(fn, funcs, names):
                calls += _calls(funcs[addr], msgs)
            out[deff_id] = calls
    return out


# Font lists of text_draw_msg_fit: the ROM data is not in the package; the fonts are the ones the
# reference captures show for these calls (by scripts/render_diff.py style matching).
FONT_LISTS = {"0x040d2834": [33], "0x040d2aa4": [15], "0x040d302c": [39], "0x040d31d4": [10, 6],
              "0x040d33a8": [11], "0x040d8a80": [12], "0x040d9194": [2],
              # deff 32 PLAYER %d - ENTER INITIALS (rows 0-4 of its capture: font 2)
              "0x040d89f8": [2],
              # deff 99's total (FUN_00028eb0, max width 0x39): font 15 on its capture (710,000); the fonts
              # for totals too wide for it are not known, the default list's are used
              "0x040d6ff4": [15, 12, 2]}
# Messages whose text the decompile does not comment (the call is wrapped over two lines): the event map's
# rom_text for the deff that prints them
EXTRA_MESSAGES = {0x348: "PLAYER %d - ENTER INITIALS"}
DEFAULT_LIST = [15, 12, 2]
# Per-language font tables (font = table[FUN_0000a3b4()], English = entry 0): not in the package; the
# font each reference capture shows for the call (every text dot of the capture matched, see
# tests/test_fonts.py). Without them these lines fell back to font 12 at a guessed row: the "n MORE"
# lines of deffs 66, 80 and 108 were drawn big over the effect.
FONT_TABLES = {"0x040d31bc": 2,     # deff 44 LEVEL %d COMPLETED
               "0x040d3238": 39,    # deff 63 IS LIT
               "0x040d3290": 39,    # deff 66 %d MORE TO / ADD BALL
               "0x040d2bec": 12,    # deff 78 %d FOLLOWING(S)
               "0x040d2ee8": 2,     # deff 80 TO LIGHT HURRY-UP
               "0x040d6f50": 4,     # deff 93 ZUSE / FAST SCORING
               "0x040d6f98": 34,    # deff 94 FAST SCORING (also in OVERRIDES)
               "0x040d6fdc": 39,    # deff 98 TIME / EXTENDED
               "0x040d700c": 3,     # deff 99 TOTAL:
               "0x040d39a8": 37,    # deffs 101-103 SKILL SHOT
               "0x040d32c4": 39,    # deff 108 %u MORE / TO ACCESS
               "0x040d2900": 39,    # deff 112 SUPER / POPS / DOUBLE / SCORING / SPINNERS
               "0x040d2918": 10}    # deff 112 SPINNERS SCORE
# The score display (deff 19) picks font and row from the score-size table (RAM 0x370ac -> ROM 0x40d3484, records
# {min score, font, y}; assets/rom_data/deffs/README.md): >= 100,000,000 font 22 row 18, >= 1,000,000 font 17 row 18,
# >= 100,000 font 24 row 21, below font 26 row 21. fit_fonts lists them from the largest minimum down; score_min picks
# by the value, not by the width.
SCORE_FIT = {"fit_fonts": [22, 17, 24, 26], "fit_ys": [18, 18, 21, 21], "score_min": [100000000, 1000000, 100000, 0],
             "fit_width": 87}
FALLBACK_FONT = 12
# Draw calls whose font or row come from ROM tables: values read off the reference capture.
# deff 38 match: "MATCH" in the font of table 0x40d3ce0 (font 37 in the capture), right-aligned at
# x 127, y = font_height - 2 = 7, for loop frames 0-29 with the brightness of table 0x40d3cf8
# (one step per two frames; capture levels 0..15); the match number only at loop frame 0x40, when
# the loop has stopped drawing its 64 bitmaps (GRAPHICS_END: the screen has no animation frame).
_CALLS_CSV = os.path.join(ROOT, "assets", "rom_data", "deffs", "deff_calls.csv")


def snd_ms(deff_id, nth, default):
    """Time (ms) of the nth sound call of the deff's own run in the ROM (assets/rom_data/deffs/deff_calls.csv, tools/os_deff_calls.py:
    the deff task run alone in Unicorn, ticks of 16.000 ms, the 2 start-up ticks removed). The text of the jackpot clips comes with that
    sound call. `default` (the PinMAME-fitted value of before) only while the asset repository does not hold the file yet."""
    if not os.path.exists(_CALLS_CSV):
        return default
    with open(_CALLS_CSV, encoding="utf-8") as f:
        ticks = [int(r["tick"]) for r in csv.DictReader(f) if int(r["deff"]) == deff_id and r["call"].startswith("snd_play")]
    return (ticks[nth] - 2) * 16 if len(ticks) > nth else default


def text_ms(deff_id, rng, default):
    """Time (ms) of the first text call of the deff's run with random_below forced to `rng` (assets/rom_data/deffs/deff_text_variants.csv,
    tools/os_deff_calls.py --rng K --text; ticks of 16.000 ms, 2 start-up ticks removed). The random-clip effects draw their text when the
    clip's last picture is reached, so this is the length of the clip."""
    path = os.path.join(ROOT, "assets", "rom_data", "deffs", "deff_text_variants.csv")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if int(r["deff"]) == deff_id and int(r["rng"]) == rng and r["first_text_tick"]:
                    return (int(r["first_text_tick"]) - 2) * 16
    return default


TICK_MS = 16.0       # ROM tick: the IO ISR 0x12070 (250 us) counts 0x40 interrupts per OS tick (assets/io/bus/timing_recompute.md); 15.41 was measured on emulator captures
OVERRIDES = {12: {"OPERATOR ALERT!": {"font": 8, "x": 64, "y": 9, "flags": 2, "source": "rom"},
                  # deff_012_operator_alert 0x010350e8: the rows are computed (iVar4 + font height 8 ...): 9, 18, 27 in the replay; "%s" is the device's name in font 6
                  "%s": {"font": 6, "x": 64, "y": 18, "flags": 2, "source": "rom"},
                  "DEVICE MALFUNCTION": {"font": 8, "x": 64, "y": 27, "flags": 2, "source": "rom"}},
             38: {"MATCH": {"font": 37, "x": 127, "y": 7, "flags": 4, "source": "rom",
                            "hide_after_frame": 30, "step_frames": 2,
                            "level_steps": [0, 1, 2, 3, 4, 5, 6, 7, 12, 13, 14, 15]},
                  "%,02lu": {"show_after_frame": 64}},
             # deff 48 (0x01008950) Disc Multiball jackpot: the clip plays bare, the text comes at 1410 ms with the sound
             # 0x05b (1420 ms), the points blinking on 4 ticks off 4: the off frames print the value with the palette 0x0 (palette_fill(pal, 0, 1, 15) at 0x01008950-ish,
             # color = that palette when (frame & 1) != 0), i.e. the glyphs drawn black over the dimmed picture (blink_dark), as deffs 49, 87-89 (same code)
             48: {"DISC MULTIBALL": {"show_after_ms": text_ms(48, 9, 1410)}, "JACKPOT": {"show_after_ms": text_ms(48, 9, 1410)},
                  "%,02lu": {"show_after_ms": text_ms(48, 9, 1410), "blink_ticks": 4, "blink_dark": True}},
             # deffs 49, 87-89 (the other jackpot clips): the same, at DIM_AFTER_MS
             49: {"DISC MULTIBALL": {"show_after_ms": text_ms(49, 5, 1865)}, "JACKPOT": {"show_after_ms": text_ms(49, 5, 1865)},
                  "%,02lu": {"show_after_ms": text_ms(49, 5, 1865), "blink_ticks": 4, "blink_dark": True}},
             # (the text comes with the deff's second sound call: snd_ms)
             87: {"JACKPOT": {"show_after_ms": snd_ms(87, 1, 1235)}, "%,02lu": {"show_after_ms": snd_ms(87, 1, 1235), "blink_ticks": 4, "blink_dark": True}},
             88: {"SUPER JACKPOT": {"show_after_ms": snd_ms(88, 1, 1473)}, "%,02lu": {"show_after_ms": snd_ms(88, 1, 1473), "blink_ticks": 4, "blink_dark": True}},
             89: {"DOUBLE": {"show_after_ms": snd_ms(89, 1, 983)}, "SUPER JACKPOT": {"show_after_ms": snd_ms(89, 1, 983)},
                  "%,02lu": {"show_after_ms": snd_ms(89, 1, 983), "blink_ticks": 4, "blink_dark": True}},
             # deffs 68, 69 (Quorra's jackpots): the clip plays bare, the text of the screen the capture shows comes at the last
             # sound call (timing.json), the points blinking like the other jackpots
             68: {"JACKPOT": {"show_after_ms": text_ms(68, 1, 1806)}, "%,02lu": {"show_after_ms": text_ms(68, 1, 1806), "blink_ticks": 4}},
             69: {"SUPER JACKPOT": {"show_after_ms": text_ms(69, 0, 2199)}, "SUPER": {"show_after_ms": text_ms(69, 0, 2199)},
                  "JACKPOT": {"show_after_ms": text_ms(69, 0, 2199)}, "%,02lu": {"show_after_ms": text_ms(69, 0, 2199), "blink_ticks": 4}},
             # deff 73 (deff_073_clu_award 0x01002a74): the 13 clip bitmaps 0x18e1..0x18ed are drawn with the points from the first frame
             # (3 ticks each, 624 ms), then the 31 frames without picture show the points on the even ones only (blink 3 ticks, shown first)
             73: {"%,02lu": {"blink_after_ms": 13 * 3 * 16, "blink_ms": 48}},
             # FUN_01020388: "%u MORE" is hidden (palette to black) while bit 1 of the frame number is set: 2 frames shown, 2 hidden (3 ticks each)
             # deffs 58, 59, 60 (End of Line jackpots): the points alternate shown / hidden every 6-tick frame, shown first (21 frames)
             **{d: {"%,02lu": {"blink_ms": 97, "blink_dark": True}} for d in (58, 59, 60)},
             # deff 144 (deff_144_portal_bonus_award): the points alternate shown / hidden every 3-tick frame, shown first (41 frames)
             144: {"%,02lu": {"blink_ms": 3 * TICK_MS, "blink_dark": True}},
             # deff 108 (FUN_01020388 ...): "%u MORE" lit on frames 0-1 of every 4 (3-tick frames, frame & 2 picks the black palette:
             # nothing drawn, the clip's picture shows where the text was), with the clip's pictures
             108: {"%u MORE": {"blink_frames": 2}},
             # deff 097 (Zuse ALL TARGETS, 0x...): one of 2 clips (table 0x040d6fd4), then ALL / TARGETS and the value over its last
             # picture dimmed, the value lit and black on alternate 3-tick frames (CLIP_END_TEXT moves the times with the clip)
             97: {"ALL": {"show_after_ms": text_ms(97, 0, 640)}, "TARGETS": {"show_after_ms": text_ms(97, 0, 640)},
                  "%,02lu": {"show_after_ms": text_ms(97, 0, 640), "blink_ms": 49, "blink_dark": True}},
             # deff 111 (Disc Multiball progress, 0x01021bac): the clip plays bare, the text comes with its last frame (PinMAME capture, 1960 ms); the count "%d" is printed
             # every 6-tick frame with color 0 on even frames and with the palette palette_fill(pal, 0, 1, 15) on odd ones (glyphs black over the dimmed picture)
             111: {"%d": {"show_after_ms": text_ms(111, 3, 1960), "blink_ms": 97, "blink_dark": True}, "MORE TO START": {"show_after_ms": text_ms(111, 3, 1960)},
                   "DISC MULTIBALL": {"show_after_ms": text_ms(111, 3, 1960)}},
             # deff 142 (Portal shot): the clip plays bare, then the picture dims and the points blink on it from 1680 ms (PinMAME
             # capture; on 48 ms, black 48 ms)
             142: {"%,02lu": {"show_after_ms": 1680, "blink_ms": 48, "blink_dark": True}},
             # deff 143 (Portal's super jackpot): the clip plays bare, the text comes over the picture at 4240 ms from the start
             # (portal_multiball reference run; the capture's 4100 ms counted from its first frame), the points lit and drawn
             # black on alternate 3-tick frames
             143: {"SUPER": {"show_after_ms": 4240}, "JACKPOT": {"show_after_ms": 4240},
                   "%,02lu": {"show_after_ms": 4240, "blink_ms": 49, "blink_dark": True}},
             # deffs 10, 15, 17 (the credits screens): the credit text on the upper row, the prompt on the lower one blinking
             # 15 ticks on, 15 off from the start (msg 0x2fe at font 10, y 0x19 in the replay; text_draw_str font 10 x 84 y 12 and 25: os_deff_calls --text, 0x28f74)
             **{d: {"%s": {"font": 10, "x": 84, "y": 12, "flags": 2, "source": "rom"},
                    "%-s": {"font": 10, "x": 84, "y": 25, "flags": 2, "source": "rom", "blink_ticks": 15}}
                for d in (10, 15, 17)},
             # deff 40 (0x0100f604): "YOU'RE UP" drawn on every other 6-tick step
             40: {"YOU'RE UP": {"blink_ticks": 6}},
             # deff 94 (0x01032510): FAST SCORING in a font from table 0x040d6f98 (font 34 in the capture)
             # on frames where frame & 2 (frames of 4 ticks) for 24 frames, then a wipe and
             # FUN_010323d0's screen: SCORE in a fitted font (17) centred on the rows, ALL TARGETS above
             # and the points below in a font of table 0x040d6f8c (10) at palette level 4. Fonts and the
             # end of the wipe (1690 ms) read off the capture.
             94: {"FAST SCORING": {"font": 34, "x": 84, "y": 30, "flags": 2, "source": "rom",
                                   "blink_ticks": 8, "show_after_ms": round(8 * TICK_MS),
                                   "hide_after_ms": round(96 * TICK_MS)},
                  "ALL TARGETS": {"font": 10, "x": 84, "y": 8, "flags": 2, "source": "rom",
                                  "show_after_ms": 1690, "level_steps": [4], "step_ms": 10 ** 6},
                  "SCORE": {"font": 17, "x": 84, "y": 21, "flags": 2, "source": "rom",
                            "show_after_ms": 1690},
                  "%,02lu POINTS": {"font": 10, "x": 84, "y": 30, "flags": 2, "source": "rom",
                                    "show_after_ms": 1690, "level_steps": [4], "step_ms": 10 ** 6}},
             # deff 96 (0x01032bd0): each hit spawns FUN_01032900, which prints "%luK" (points / 1000) in
             # font 0x27 near the middle of the effect (random x 0x31-0x76, y 13-20) for 24 ticks while
             # it rises; drawn here centred at its middle row, without the random placement
             96: {"%luK": {"font": 39, "x": 84, "y": 17, "flags": 2, "source": "rom (position approximated)",
                           "hide_after_ms": round(24 * TICK_MS)}},
             # deffs 115-124 (deff_115, FUN_01027374 / FUN_01027478): the points are printed with the
             # palette palette_fill(0, 1, 15) every other 3-tick frame: the glyphs drawn black (blink_dark)
             **{d: {"%,02lu": {"blink_frames": 1, "blink_dark": True}} for d in range(115, 125)},
             # deff 138 (0x01003c30): the combo count "%u" right-aligned at x 0x53, row 0x13, in font 0x2a on
             # frames where !(frame & 2), else in the outlined font 0x2b (frames of 3 ticks): two labels that
             # blink in turn
             138: {"%u": {"font": 42, "x": 83, "y": 19, "flags": 4, "source": "rom", "blink_ticks": 6,
                          "twin": {"font": 43, "show_after_ms": round(6 * TICK_MS)}}},
             # deff 55: the second rows picked into a variable (text_draw_msg(uVar8, ...) at y 0x20, font 0x21)
             55: {t: {"font": 33, "x": 84, "y": 32, "flags": 2, "source": "rom (message from the mode spec)"}
                  for t in ("ARE LIT", "LIGHT EX. BALL", "LIGHT M.B. + E.B.")},
             # deff 47 (0x01007f34, 4-tick frames): the phase's SHOOT line is hidden on frames where frame & 4;
             # the jackpot line's message is picked into msg_id (0x574 phase 0, 0x577 phase 1) and printed
             # in font 1 centred at row 0x1e. 0x574 "JACKPOT=%,02lu" is read off the reference capture,
             # 0x577 "RECOGNIZER=%,02lu" is the mode spec's (disc_multiball.md, media table).
             47: {"SHOOT SPINNING DISC": {"blink_ticks": 16}, "SHOOT RECOGNIZER": {"blink_ticks": 16},
                  **{t: {"font": 1, "x": 84, "y": 30, "flags": 2, "source": "rom (message picked into msg_id)"}
                     for t in ("JACKPOT=%,02lu", "RECOGNIZER=%,02lu")}},
             # deff 99 (0x010331ac, 3-tick frames): the total on even frames only; its row on the capture is 28
             # (the call says 0x1d: FUN_00028eb0 places the fitted font one row up)
             99: {"%,02lu": {"blink_ticks": 3, "y": 28, "fit_ys": [28, 28, 28], "source": "rom"}},
             # deff 57 (0x01005524, 6-tick frames): SWITCHES= hidden on frames where frame & 2
             57: {"SWITCHES=%,02lu": {"blink_ticks": 12}},
             # deff 65 (0x0101de30, 6-tick frames): without the double window (task 0x5c) the two messages of
             # table 0x040d3278 + pair (pairs 0 and 1 in turn, 40 frames = 240 ticks each) at rows 0x12 / 0x18
             # in font 1, the first hidden on frames where frame & 4; font 1, x 84, rows 0x12 / 0x18 and the 240-tick pairs are the calls of 0x58e-0x592 in the replay (os_deff_calls --text, stack arguments).
             # With the window: the seconds in both top corners, ALL JACKPOTS, DOUBLED (hidden on frame & 4).
             65: {"SHOOT LEFT INNER LOOP": {"font": 1, "x": 84, "y": 18, "flags": 2, "blink_ticks": 24,
                                            "cycle_ticks": 480, "cycle_on_ticks": 240, "source": "rom table"},
                  "FOR JACKPOT": {"font": 1, "x": 84, "y": 24, "flags": 2, "cycle_ticks": 480, "cycle_on_ticks": 240,
                                  "source": "rom table"},
                  "SHOOT RIGHT INNER LOOP": {"font": 1, "x": 84, "y": 18, "flags": 2, "blink_ticks": 24,
                                             "cycle_ticks": 480, "cycle_on_ticks": 240, "cycle_offset_ticks": 240,
                                             "source": "rom table"},
                  "FOR SUPER JACKPOT": {"font": 1, "x": 84, "y": 24, "flags": 2, "cycle_ticks": 480,
                                        "cycle_on_ticks": 240, "cycle_offset_ticks": 240,
                                        "source": "rom table"},
                  "DOUBLED": {"blink_ticks": 24, "keep": True}, "SUPER=%,02lu": {"keep": True}},
             # deff 141 (0x0102ffa0, 4-tick frames): phase 0 NEXT SHOT= and SUPER= (message 0x6bd, picked into
             # msg_id; text on the reference capture), phase 1 SUPER JACKPOT LIT (hidden on frame & 4), SHOOT
             # DISC and SUPER= (0x6c0, the mode spec's text), phase 2 ALL SHOTS=1,000,000 (hidden on frame & 4)
             141: {"SUPER=%,02lu": {"font": 0, "x": 84, "y": 28, "flags": 2, "source": "rom (message picked into msg_id)"},
                   "SUPER JACKPOT LIT": {"blink_ticks": 16}, "ALL SHOTS=%,02lu": {"blink_ticks": 16}}}
GRAPHICS_END = {38: 64}
# Effects whose picture is cleared at this time, the points staying on black (deff 73: after its 13 clip frames, see OVERRIDES; the last frame, 1740 ms in
# timing.json because it runs to the end of the capture, is on for one frame time)
CLEAR_AT_MS = {73: 13 * 3 * 16, 112: 24 * 4 * 16}
# Effects whose bitmap frames have a full-white area reaching the picture's edge that the ROM leaves undrawn (deff 108: the text shows
# through), and whose bitmap the ROM draws after its text (the clip covers the text where it is drawn)
OPEN_WHITE = {108}
TEXT_UNDER_CLIP = {108, 83, 78}
# ... and whose bitmap the ROM draws over the status panel too (deff 108: bitmap_draw_masked from x 0 after the panel; the Recognizer
# crosses the scores)
CLIP_OVER_PANEL = {108}
# Effects whose pictures use a level the ROM shows as another ({deff: {level in the picture: level shown}}), from the palette the code builds:
# 65: palette_fill(pal, 0, 1, 1) in deff_065_quorra_multiball (0x0101de30) sets slot 1 to 0; 112:
LEVEL_MAP = {65: {1: 0}, 112: {15: 1}}   # 112: the TRON outline through palette slot 15 -> 1 (deff_112_super)
# Effects whose picture goes dim when their text comes (times from the code's frame sums and replay ticks above): from this time every lit dot of the picture is level 1
# (deff 48: the last clip frame, silhouetted, under the text at 1410 ms). The jackpot effects switch at the start of their last
# graphics frame + 35 ms, a little before their last sound call (timing.json); their text and points come at the same time.
# Effects whose film clip the ROM picks (at random, or by the Light Cycle level: 87-89, table 0x040d3084) and whose text loop starts when the clip ends (deff_048 0x01008920: the clip
# function of table 0x040d2804 returns its last bitmap, drawn dimmed under the text): each clip dims and shows its text at its own end
CLIP_END_TEXT = {48, 49, 87, 88, 89, 97, 111}
DIM_AFTER_MS = {97: text_ms(97, 0, 640), 142: 0, 111: text_ms(111, 3, 1960), 48: text_ms(48, 9, 1410), 49: text_ms(49, 5, 1865), 87: snd_ms(87, 1, 1235), 88: snd_ms(88, 1, 1473), 89: snd_ms(89, 1, 983)}
# Effects that draw one of several screens on the same rows, picked by the deff's arguments (the event
# arg `screen`, tron/rom_text.gd): {deff: {line: screens it shows on}}; other lines show on every
# screen. Lines of different screens may overlap; the rules pass `screen`.
# deff 55 (0x0100461c), by its flags argument: 0 MULTIBALL + E.B. / ARE LIT, 1 EXTRA BALL / IS LIT,
#   2-4 %u MORE TO / LIGHT MULTIBALL, LIGHT EX. BALL or LIGHT M.B. + E.B., 5 MULTIBALL / IS LIT,
#   6 %u MORE TO alone
#   (messages 0x6d3, 0x6d6, 0x6d7 are picked into a variable; their text is from the mode spec)
# deff 60 (0x01005d44): 0 points / BALL ADDED (argument 0x34 = 0), 1 points higher / %u MORE FOR /
#   ADD-A-BALL
# deff 80 (0x01017230): 0 %d MORE / TO LIGHT HURRY-UP, 1 HURRY-UP / IS LIT (argument 0x38 set)
SCREENS = {55: {0: (0,), 1: (0,), 2: (1,), 3: (1,), 4: (2, 3, 4, 6), 5: (2,), 6: (3,), 7: (4,), 8: (5,), 9: (5,)},
           60: {0: (0,), 1: (0,), 2: (1,), 3: (1,), 4: (1,)},
           80: {0: (0,), 1: (0,), 2: (1,), 3: (1,)},
           # deff 47 by dmb_phase: 0 shoot the disc, 1 shoot the recognizer, 2 super at the disc
           47: {1: (0,), 2: (0,), 3: (0,), 4: (1,), 5: (1,), 6: (1,), 7: (2,), 8: (2,)},
           # deff 65: 0 normal, 1 the double window (task 0x5c)
           65: {1: (0,), 2: (0,), 3: (0,), 4: (0,), 6: (1,), 7: (1,), 8: (1,)},
           # deffs 68 / 69 by the argument at task + 0x34: 1 JACKPOT / SUPER JACKPOT, 2 DOUBLE ...
           68: {0: (2,), 1: (2,), 2: (2,), 3: (1,), 4: (1,)},
           69: {0: (2,), 1: (2,), 2: (2,), 3: (1,), 4: (1,), 5: (1,)},
           # deff 140: the Sea of Simulation bonus lines only when the bonus was given (screen 1)
           140: {0: (1,), 1: (1,), 2: (1,)},
           # deff 141 by pm_phase
           141: {1: (0,), 2: (0,), 3: (1,), 4: (1,), 5: (1,), 6: (2,)}}


# deff 19 text beyond its two lines (deff_019 0x01023a98, deff_draw_status_panel 0x010230ec), all font 0:
# name, event arg, x, baseline y, flags. The panel rows move with the player count (score_display.gd).
SCORE_PANEL = [("Credits", "credits", 127, 30, 4), ("Replay", "replay", 84, 30, 2),
               ("P1", "p1", 38, 5, 4), ("P2", "p2", 38, 13, 4), ("P3", "p3", 38, 21, 4),
               ("P4", "p4", 38, 29, 4), ("Award", "award", 38, 13, 4)]


CAPTURE_TICK_MS = 16.26    # the PinMAME capture behind timing.json ran its OS ticks at this period (16.26 ms; the ROM's are 16.000)


def graphics_frames(deff_id):
    """The graphics frames of a deff (timing.json, a PinMAME capture) with their times put on the ROM's ticks: the capture holds each
    picture a whole number of OS ticks, so duration / 16.26 ms is that number; the game shows it for that many 16.000 ms ticks
    (assets/io/bus/timing_recompute.md). Where the code run of the effect (assets/rom_data/dmd_code/deff_NNN/timing.json) has the same
    number of frames, its tick counts are used instead of the capture's."""
    import glob
    import json
    path = glob.glob(os.path.join(ROOT, "assets", "mpf_package", "media", "dmd", "deff_%03d_*" % deff_id, "timing.json"))
    frames = json.load(open(path[0], encoding="utf-8")).get("graphics_frames", []) if path else []
    code_path = os.path.join(ROOT, "assets", "rom_data", "dmd_code", "deff_%03d" % deff_id, "timing.json")
    ticks = [max(1, round(f["duration_ms"] / CAPTURE_TICK_MS)) for f in frames]
    if os.path.exists(code_path):
        code = json.load(open(code_path, encoding="utf-8"))["frames"]
        if len(code) == len(frames):
            ticks = [max(1, round(c["duration_ms"] / 16.0)) for c in code]
    out, t = [], 0.0
    for f, n in zip(frames, ticks):
        out.append(dict(f, t_ms=t, duration_ms=n * 16.0))
        t += n * 16.0
    return out


def frame_ms(deff_id, k):
    """Start of graphics frame k of a deff (timing.json; past the last frame: one more frame time)."""
    frames = graphics_frames(deff_id)
    if not frames:
        return 0
    t0 = frames[0]["t_ms"]
    if k < len(frames):
        return frames[k]["t_ms"] - t0
    step = frames[-2]["duration_ms"] if len(frames) > 1 else frames[-1]["duration_ms"]
    return frames[-1]["t_ms"] - t0 + step * (k - len(frames) + 1)
def frame_sum_ms(deff_id, k):
    """Start of graphics frame k as `gen_media.dim_after` counts it: the sum of the durations of the frames before it (not the capture's t_ms, which drift from the
    sum by a few ms: a picture switched on one side of the text's start showed the text over the wrong picture for one frame)."""
    frames = graphics_frames(deff_id)
    return sum(max(1, int(f["duration_ms"])) for f in frames[:k])


# deff 140 (0x0102faec): the animation's 67 frames (2 ticks) with the bonus lines, then PORTAL / MULTIBALL
# (font 0x27) for 21 frames of 3 ticks, then COMPLETE ALL SHOTS / FOR / SUPER JACKPOT to the end
_P140 = frame_sum_ms(140, 67)
# Past the animation its last picture stays at level 1 (palette 0x30 of the deff) and the text blinks every 3-tick frame,
# lit first (palette 0x40 on odd frames: the glyphs vanish); COMPLETE ALL SHOTS holds its first frame (FUN_00027acc(1),
# 24 ticks in the replay: the draw at tick 199, the next at 223) before it blinks.
_B140 = round(3 * TICK_MS)
OVERRIDES[140] = {**{t: {"hide_after_ms": _P140} for t in ("%,02lu", "SEA OF SIMULATION", "BONUS")},
                  **{t: {"show_after_ms": _P140, "hide_after_ms": _P140 + round(63 * TICK_MS), "blink_ms": _B140,
                         "blink_dark": True} for t in ("PORTAL", "MULTIBALL")},
                  **{t: {"show_after_ms": _P140 + round(63 * TICK_MS), "blink_ms": _B140, "blink_dark": True,
                         "blink_after_ms": _P140 + round(63 * TICK_MS) + round(24 * TICK_MS)}
                     for t in ("COMPLETE ALL SHOTS", "FOR", "SUPER JACKPOT")}}
DIM_AFTER_MS[140] = _P140
# deff 142 (0x01030504): the 35 bitmaps 0x1d56..0x1d78 (3 ticks each), then bitmap 0x1d79 held dimmed with the points from the same tick: both start at the start of graphics
# frame 35 (1717 ms in timing.json, 1715 as the durations add up), not at the 1680 ms the capture suggested (37 ms of the dimmed picture 0x1d78 with the points were shown)
_P142 = frame_sum_ms(142, 35)
OVERRIDES[142]["%,02lu"]["show_after_ms"] = _P142
DIM_AFTER_MS[142] = _P142
# deff 143 (0x010307c4): the 132 bitmaps 0x1f29..0x1fac (2 ticks each), then bitmap 0x1fad (graphics frame 132, undimmed) with SUPER / JACKPOT / the points from the same tick:
# 4312 ms as the durations add up (the capture's 4240 ms showed the text over the picture 0x1fab / 0x1fac for two frames)
_P143 = frame_sum_ms(143, 132)
for _t in ("SUPER", "JACKPOT", "%,02lu"):
    OVERRIDES[143][_t]["show_after_ms"] = _P143
SAMPLE = {"%,02lu": "1,234,560", "%luK": "100K"}


def _sample(text):
    for k, v in SAMPLE.items():
        text = text.replace(k, v)
    return re.sub(r"%(P\d/[^%]*%|[-+ #0,]*\d*l?[dus])", "0", text)


def line_layouts(deff_id, lines, fonts, calls=None):
    """Layout of each text line of a deff: dict(font, x, y, flags[, fit_fonts, fit_ys, fit_width]
    [, alt_x, alt_y, alt_when_empty], source) or None when the line overlaps an earlier one (a later
    screen of the effect: the ROM never shows both). Lines found in the code are placed first, the
    others (fallback: font 12 centred, rows spread) only where they do not overlap them."""
    import gen_fonts
    calls = deff_calls().get(deff_id, []) if calls is None else calls
    lays = []
    for i, line in enumerate(lines):
        mine = [k for k, c in enumerate(calls) if c["text"] == line]
        mine = mine[min(lines[:i].count(line), len(mine) - 1):] if mine else mine   # nth line = nth call
        if mine:
            c = calls[mine[0]]
            lay = {"x": c["x"], "y": c["y"], "flags": c["flags"], "source": "rom", "call": mine[0]}
            if c["font"] is None:
                lst = FONT_LISTS.get(c["font_list"], DEFAULT_LIST)
                lay.update(font=lst[0], fit_fonts=lst, fit_ys=[c["y"]] * len(lst), fit_width=c["max_width"])
            else:
                lay["font"] = c["font"]
            later = [k for k in mine[1:] if (calls[k]["x"], calls[k]["y"]) != (c["x"], c["y"])]
            twin = mine[0] + 1
            if later and later[0] == twin and calls[twin]["font"] == c["font"] and calls[twin]["y"] == c["y"]:
                # drawn twice in a row on the same row (deff 95's timer in both top corners): both show
                lay["twin"] = {"x": calls[twin]["x"], "flags": calls[twin]["flags"]}
                later = later[1:]
            if later:                                    # a second layout: shown when a value line is blank
                between = {calls[k]["text"] for k in range(mine[0] + 1, later[0])}
                cond = [j for j, t in enumerate(lines) if j != i and "%" in t and t in between]
                if cond:
                    lay.update(alt_x=calls[later[0]]["x"], alt_y=calls[later[0]]["y"],
                               alt_when_empty="line%d" % cond[0])
        else:
            n = len(lines)
            lay = {"font": FALLBACK_FONT, "x": 84, "flags": 2, "source": "fallback",
                   "y": round(32 * (i + 1) / n) - max(0, (32 // n - 8) // 2) - 1}
        over = OVERRIDES.get(deff_id, {}).get(line)
        if over:
            lay.update({k: v for k, v in over.items() if not k.endswith(("_frame", "_frames", "_ticks"))})
            if "blink_ticks" in over:
                lay["blink_ms"] = round(over["blink_ticks"] * TICK_MS)
            if "blink_frames" in over:               # a count of the clip's pictures (the "_frames" keys above are frame times)
                lay["blink_frames"] = over["blink_frames"]
            if "show_after_frame" in over:
                lay["show_after_ms"] = frame_ms(deff_id, over["show_after_frame"])
            if "hide_after_frame" in over:
                lay["hide_after_ms"] = frame_ms(deff_id, over["hide_after_frame"])
            if "step_frames" in over:
                lay["step_ms"] = frame_ms(deff_id, over["step_frames"])
            for key in ("cycle", "cycle_on", "cycle_offset"):
                if key + "_ticks" in over:
                    lay[key + "_ms"] = round(over[key + "_ticks"] * TICK_MS)
        if i in SCREENS.get(deff_id, {}):
            lay["screens"] = list(SCREENS[deff_id][i])
        if deff_id == 19 and "%" in line and "BALL" not in line:
            lay.update(font=SCORE_FIT["fit_fonts"][-1], x=84, flags=2, y=SCORE_FIT["fit_ys"][-1],
                       source="rom+table", **SCORE_FIT)
        lays.append(lay)
    out, boxes = [None] * len(lines), []
    order = sorted(range(len(lines)), key=lambda k: (lays[k]["source"] == "fallback", k))
    for i in order:
        lay, text = lays[i], _sample(lines[i])
        font = fonts[lay["font"]]
        left = gen_fonts.text_left(font, text, lay["x"], lay["flags"])
        box = (left, lay["y"] - font["cap"] + 1, left + gen_fonts.text_width(font, text) - 1, lay["y"],
               lay.get("show_after_ms", 0), lay.get("hide_after_ms") or 10 ** 9)
        cycle = (lay.get("cycle_ms"), lay.get("cycle_offset_ms", 0)) if lay.get("cycle_ms") else None
        call = lay.get("call")
        screens = set(lay.get("screens", ()))

        def overlaps(b):
            # an outlined font's lines drawn one after the other (LIGHT CYCLE / MULTIBALL / TOTAL:) share
            # their outline row: one dot of overlap is a stack, not a later screen of the effect
            # (also the rows of one screen of a SCREENS effect)
            e = 1 if font.get("outline") and ((call is not None and b[6] is not None and abs(call - b[6]) == 1)
                                              or (screens and b[7])) else 0
            if cycle and b[8] and cycle[0] == b[8][0] and cycle[1] != b[8][1]:
                return False                     # shown in turn (cycle_ms windows)
            return (box[0] + e <= b[2] and b[0] + e <= box[2] and box[1] + e <= b[3] and b[1] + e <= box[3]
                    and box[4] < b[5] and b[4] < box[5])
        # "keep" (OVERRIDES): rows the code draws 6 dots apart in a font whose box is 7 high (deff 65)
        if lay.get("keep") or not any(overlaps(b) for b in boxes if not (screens and b[7] and not screens & b[7])):
            boxes.append(box + (call, screens, cycle))
            out[i] = lay
    return out

# deff 25 (end of ball bonus, 0x01000e7c): screen 0 BONUS / base, 1 an item, SEA OF SIMULATION or PORTAL line (name at 84,8 font 2,
# FUN_01015f40 or msg 0x610 / 0x612), 2 a multiplier step, 3 TOTAL BONUS (0x01000d78)
SCREENS[25] = {0: (0,), 1: (0,), 2: (1,), 3: (1,), 4: (1,), 5: (2,), 6: (2,), 7: (3,), 8: (3,)}
# (the code's calls list only the total screen's: the other lines are placed from text_draws.csv)
OVERRIDES[25] = {t: {"font": f, "x": 84, "y": y, "flags": 2, "source": "rom"}
                 for t, f, y in (("BONUS", 15, 13), ("%s", 2, 8), ("+%,02lu", 2, 14), ("%dX", 12, 12))}

# deff 112 (0x0100d108) TRON timed award, by the award (task+0x30: 1 DOUBLE SCORING, 2 SUPER POPS, 4 SUPER SPINNERS; the rules pass
# screen 0, 1, 2): the TRON outline with the award's two words lit on frames 2-3 of every 4 (24 frames of 4 ticks), then the
# second screen (FUN_0100cab4 / cccc / cee8): its title at level 4 (palette slot 15 -> 4), its value held 12 + 3 ticks, then
# shown on even frames of 3 ticks (43 frames)
_P112 = 24 * 4 * round(TICK_MS)    # deff_112_super 0x0100d108: 24 frames of 4 ticks, then the score screen (replay: SUPER POPS at ticks 8-16 / 24-32 ..., ALL SCORES at 96)
SCREENS[112] = {0: (1,), 1: (1,), 2: (0,), 3: (0,), 4: (2,), 5: (2,), 6: (0,), 7: (0,), 8: (1,), 9: (1,), 10: (2,), 11: (2,)}
OVERRIDES[112] = {**{t: {"show_after_ms": 8 * round(TICK_MS), "blink_ms": 8 * round(TICK_MS), "hide_after_ms": _P112}
                     for t in ("SUPER", "POPS", "DOUBLE", "SCORING", "SPINNERS")},
                  **{t: {"show_after_ms": _P112, "level_steps": [4], "step_ms": 10 ** 6}
                     for t in ("ALL SCORES", "POPS SCORE", "SPINNERS SCORE")},
                  **{t: {"show_after_ms": _P112, "blink_ms": 3 * round(TICK_MS), "blink_after_ms": _P112 + 20 * round(TICK_MS)}
                     for t in ("DOUBLED", "3X")}}   # FUN_00027acc(0xc) holds 20 ticks before the blink (replay: "3X" drawn at 96, 116, 122 ...)
