"""The ROM's OS tick in seconds: 16.000 ms (the IO ISR 0x12070 counts 0x40 interrupts of 250 us per tick, assets/io/bus/timing_recompute.md).

TRON_TICK_S overrides it for the comparison with the PinMAME reference traces only (tests/scenario.py sets 0.01626): the emulator's play
tick is 16.26 ms, and a mode clock counted in ticks drifts from the ROM's by 1.6 percent against those captures."""
import os

TICK = float(os.environ.get("TRON_TICK_S", "0.016"))
