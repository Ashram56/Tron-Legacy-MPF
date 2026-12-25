#!/usr/bin/env python3
"""Synthesises the mini-games' own sounds into game/mini_games/*.wav (committed; run again only to change them)."""
import math
import random
import struct
import wave
from pathlib import Path

RATE = 22050
OUT = Path(__file__).resolve().parent.parent / "game" / "mini_games"


def tone(notes, decay, noise=0.0, slide=0.0):
    """Notes (start s, Hz) as decaying bells, with an optional noise burst and pitch slide (Hz per s)."""
    rng = random.Random(1)
    n = int(RATE * (notes[-1][0] + 4.0 / decay))
    out = []
    for i in range(n):
        v = 0.0
        for start, hz in notes:
            t = i / RATE - start
            if t >= 0:
                phase = 2 * math.pi * (hz * t + slide * t * t / 2)
                v += math.exp(-decay * t) * (math.sin(phase) + 0.35 * math.sin(2.01 * phase))
        out.append(v + noise * math.exp(-decay * i / RATE) * rng.uniform(-1, 1))
    top = max(map(abs, out))
    return [v / top * 0.7 for v in out]


SOUNDS = {
    "start": tone([(0, 220), (0.12, 330), (0.24, 495)], 9),
    "bounce": tone([(0, 620)], 28),
    "crash": tone([(0, 190)], 8, noise=1.2, slide=-260),
    "win": tone([(0, 392), (0.09, 494), (0.18, 587), (0.27, 784)], 8),
}

if __name__ == "__main__":
    for name, samples in SOUNDS.items():
        with wave.open(str(OUT / (name + ".wav")), "wb") as f:
            f.setparams((1, 2, RATE, 0, "NONE", ""))
            f.writeframes(b"".join(struct.pack("<h", int(v * 32767)) for v in samples))
