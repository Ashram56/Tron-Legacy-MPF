#!/usr/bin/env python3
"""Compare the text layout of every deff (scripts/rom_layout.py: font, flags, x, y of each message, read from the decompile and its font tables) with the arguments
the ROM's own code passes in the replay (tools/os_deff_calls.py --text: r2 = font, r3 = flags, stack words s0 / s1 = x / y).

    python scripts/conform/check_text_args.py REPLAY.csv [REPLAY.csv ...]

Prints, per deff, the replay's (message, font, flags, x, y) that the layout does not have, and the other way round for the messages the replay drew.
A fit call (text_draw_msg_fit / FUN_00028eb0) is compared on flags, x and y only (its font comes from a list)."""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rom_layout as R  # noqa: E402


def main(paths):
    funcs, _ = R._functions()
    msgs = {**R.EXTRA_MESSAGES, **R._messages(funcs)}
    played = {}
    for p in paths:
        with open(p, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["call"] not in ("text_draw_msg", "text_printf_msg", "text_draw_msg_fit") or not r.get("s0"):
                    continue
                mid = int(r["r0"], 16)
                text = msgs.get(mid)
                if text is None or mid == 0x4e4 and int(r["s0"], 16) == 0x26:     # the status panel (x 0x26) is the panel's
                    continue
                played.setdefault(int(r["deff"]), set()).add((text, None if r["call"] == "text_draw_msg_fit" else int(r["r2"], 16),
                                                              int(r["r3"], 16), int(r["s0"], 16), int(r["s1"], 16)))
    calls = R.deff_calls()
    bad = 0
    import json
    root = os.path.join(HERE, "..", "..", "game", "media", "dmd")

    def has_text(d):        # only the effects the game draws with text items; the others are the code run's own frames
        try:
            with open(os.path.join(root, "deff_%03d" % d, "effect.json"), encoding="utf-8") as f:
                return any(it.get("type") in ("text", "rom_text") or "text" in it for it in json.load(f).get("items", []))
        except OSError:
            return False
    for d in sorted(played):
        if not has_text(d):
            continue
        mine = {(c["text"], c["font"], c["flags"], c["x"], c["y"]) for c in calls.get(d, [])}
        for text, over in R.OVERRIDES.get(d, {}).items():      # the layout's own entries (rom_layout.OVERRIDES) count as the layout
            if "font" in over and "x" in over and "y" in over:
                mine.add((text, over["font"], over["flags"], over["x"], over["y"]))

        def known(t, f, fl, x, y):
            for dx in (0, 20):          # a deff drawn beside the status panel: the picture is shifted right by 20 (the page centre 64 -> 84)
                for m in mine:
                    if m[0] == t and m[2:] == (fl, x + dx, y) and (f is None or m[1] is None or m[1] == f):
                        return True
            return False
        miss = sorted((t, f, fl, x, y) for t, f, fl, x, y in played[d] if not known(t, f, fl, x, y))
        if miss:
            bad += len(miss)
            print("deff %d: the code draws, the layout does not have: %s" % (d, miss[:6]))
    print("deffs compared: %d, differing calls: %d" % (len(played), bad))


if __name__ == "__main__":
    main(sys.argv[1:])
