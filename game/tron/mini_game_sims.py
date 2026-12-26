"""MEMORY RUN, the mini-game of tron/features/mini_games.py: a pure simulation, one step() per 1/30 s, no MPF, no Godot.

This project's own game. The player steers a silver ball down a wide corridor of floating data. LEFT / RIGHT push the ball
while held. Catching the pulsing lights loads a memory of five levels; each level pays a jackpot, multiplied by the balls
still there (the one in play included). A low block of data breaks the ball; the high ones are passed underneath. The game
ends when the memory is full, the third ball is lost, or at PLAY_LIMIT.

Phases: "dive" (the player goes into the ball), "show" (the ball plays by itself and shows what to do), "count" (3, 2, 1),
"play", "end" (the total). Both buttons together skip the dive and the show.

- step(left, right) -> the names of the sounds of this step;
- state()           -> what Godot draws (game/tron/mini_games.gd): each piece of the course is sent once, when it is made;
- over, won, points.

Lengths are in ball radii; z is the way down the corridor, x across it.
"""
import math

FPS = 30
DT = 1.0 / FPS
DIVE, SHOW, COUNT, END = 3.0, 5.4, 3.0, 4.0      # seconds
PLAY_LIMIT = 45.0
LOST_SECONDS, SAFE_SECONDS, FULL_SECONDS = 1.5, 1.6, 1.6
BALLS = 3
HALF = 24.0                          # half width the ball can use
PRIZE = (50000, 100000, 150000, 200000, 250000)
# How hard each level is, a grade per level, for each value of the option MINI GAME DIFFICULTY (settings.py).
# EASY is the first version; Vincent found its first two levels too easy (2026-12-26): MEDIUM starts near EASY's third.
EASY, MEDIUM, HARD = range(3)
NEEDS = ((6, 8, 10, 12, 14), (8, 10, 11, 12, 14), (8, 10, 11, 12, 14))     # lights to load each level
GRADES = ((0, 1, 2, 3, 4), (1.8, 2.3, 2.8, 3.4, 4), (3, 3.5, 4, 4.5, 5))
# at grades 0 to 5, interpolated between them: speed, low blocks tried in a row, chance that the next file of lights
# starts on the other side, share of the blocks that slide sideways, free room beside the lights
SPEED = (26.0, 30.5, 35.0, 39.5, 44.0, 48.5)
ROW = (3, 4, 5, 7, 8, 9)
SWAP = (0.25, 0.40, 0.55, 0.70, 0.85, 0.95)
SLIDE = (0.0, 0.0, 0.20, 0.35, 0.50, 0.60)
CLEAR = (3.2, 2.9, 2.6, 2.4, 2.2, 2.0)
AHEAD = 170.0                        # how far the course is made: a new level is met about 5 s later
ROW_STEP = 6.0
SIDE_SPEED, PUSH, BRAKE = 21.0, 105.0, 75.0
SLIDE_RATE = 1.5                     # rad/s of a sliding block (mini_games.gd draws the same sine)


def smooth(a, b, v):
    k = min(1.0, max(0.0, (v - a) / (b - a)))
    return k * k * (3 - 2 * k)


def at_grade(table, grade):
    i = min(int(grade), len(table) - 2)
    return table[i] + (table[i + 1] - table[i]) * (grade - i)


def levels(difficulty):
    """For the service screen: each level's speed, lights to catch and jackpot with every ball left."""
    return [{"speed": round(at_grade(SPEED, grade), 1), "lights": need, "jackpot": prize * BALLS}
            for grade, need, prize in zip(GRADES[difficulty], NEEDS[difficulty], PRIZE)]


class Block:
    """A cube or a sphere of data. high = the ball passes underneath."""
    __slots__ = ("z", "x", "y", "size", "slide", "high", "round", "seed")

    def __init__(self, z, x, y, size, slide, high, round_, seed):
        self.z, self.x, self.y, self.size = round(z, 1), round(x, 1), round(y, 1), round(size, 1)
        self.slide, self.high, self.round, self.seed = round(slide, 1), high, round_, round(seed, 2)

    def at(self, t):
        return self.x + self.slide * math.sin(t * SLIDE_RATE + self.seed * math.tau) if self.slide else self.x

    def wire(self):
        return [self.z, self.x, self.y, self.size, self.slide, int(self.high), int(self.round), self.seed]


class MemoryRun:
    name = "memory_run"

    def __init__(self, rng, difficulty=MEDIUM):
        self.rng = rng
        self.grades, self.need = GRADES[difficulty], NEEDS[difficulty]
        self.t = self.pt = 0.0                   # seconds since the start, and in this phase
        self.phase = "dive"
        self.z = self.x = self.vx = 0.0
        self.button = 0
        self.balls, self.level, self.got, self.points = BALLS, 0, 0, 0
        self.v = self.speed()
        self.lost = self.safe = self.full = 0.0  # seconds left: broken ball, no collision, last level just loaded
        self.over = self.won = False
        self.lights, self.blocks, self.way = [], [], [(0.0, 0.0), (55.0, 0.0)]     # way: where the free path goes
        self.new_lights, self.new_blocks, self.events = [], [], []
        self.file_x, self.file_z, self.row_z = 0.0, 74.0, 60.0
        self.make()

    # ------------------------------------------------------------------ the course

    def grade(self):
        return self.grades[min(self.level, len(self.grades) - 1)]

    def speed(self):
        return at_grade(SPEED, self.grade())

    def path(self, z):
        """x of the free path at z: from light to light, eased between them."""
        way = self.way
        for (z0, x0), (z1, x1) in zip(way, way[1:]):
            if z <= z1:
                return x0 + (x1 - x0) * smooth(z0, z1, z)
        return way[-1][1]

    def make(self):
        """Lights and blocks up to AHEAD, for the level the player is at now."""
        while self.way[-1][0] < self.z + AHEAD + 15:         # the free path must be known where blocks are made
            self.make_file()
        while self.row_z < self.z + AHEAD:
            self.make_row()

    def make_file(self):
        rng, lv, speed = self.rng, self.grade(), self.speed()
        edge = HALF - 3
        swing = rng.uniform(-1, 1) * (2.0 + lv)
        for i in range(rng.randint(4, 7)):
            light = (round(self.file_z, 1), round(min(edge, max(-edge, self.file_x + swing * math.sin(i * 0.7))), 1))
            self.lights.append(light)
            self.new_lights.append(light)
            self.way.append(light)
            self.file_z += speed * 0.25
        last = self.way[-1][1]
        if rng.random() < at_grade(SWAP, lv):
            side = -1 if (last if abs(last) > 1 else rng.random() - 0.5) > 0 else 1
            self.file_x = side * rng.uniform(5 + lv * 2.5, 10 + lv * 2.5)
        else:
            self.file_x = min(HALF - 4, max(4 - HALF, last + rng.choice((-1, 1)) * rng.uniform(4, 9)))
        # room to cross at the ball's own side speed, whatever the level
        self.file_z += speed * (0.42 + abs(self.file_x - last) / SIDE_SPEED * (1.35 - lv * 0.05))

    def make_row(self):
        rng, lv, z = self.rng, self.grade(), self.row_z
        slides, clear = at_grade(SLIDE, lv), at_grade(CLEAR, lv)
        for k in range(round(at_grade(ROW, lv)) + 1):
            high = k == 0
            if high and rng.random() < 0.45 - lv * 0.05:
                continue
            size = 1.4 + 3.6 * rng.random() ** 1.5 if high else 1.0 + 3.0 * rng.random() ** 1.6
            x = rng.uniform(-HALF - 3, HALF + 3)
            if high and rng.random() < 0.22:
                x = self.path(z) + rng.uniform(-1.5, 1.5)              # over the lights: pass below
            slide = rng.uniform(2, 4) if rng.random() < slides else 0.0
            y = size / 2 + (rng.uniform(3.1, 7.0) if high else rng.uniform(0.35, 1.2))
            at = z + rng.uniform(-1.5, 1.5)
            room = size * 0.55 + clear + slide
            if not high and any(abs(x - self.path(at + dz)) < room for dz in (-5, -2.5, 0, 2.5, 5)):
                continue
            if any(abs(b.z - at) < 4.5 and abs(b.y - y) < (size + b.size) * 0.6
                   and abs(b.x - x) < (size + b.size) * 0.6 + 0.6 + slide + b.slide for b in self.blocks[-16:]):
                continue
            block = Block(at, x, y, size, slide, high, rng.random() < 0.36, rng.random())
            self.blocks.append(block)
            self.new_blocks.append(block)
        self.row_z += ROW_STEP

    # ------------------------------------------------------------------ one step

    def go(self, phase):
        self.phase, self.pt = phase, 0.0

    def step(self, left, right):
        if self.over:
            return []
        self.t += DT
        self.pt += DT
        sounds = []
        self.button = 0
        if self.phase in ("dive", "show") and left and right:
            self.go("count")
        if self.phase == "dive":
            self.z += 9.0 * DT
            if self.pt >= DIVE:
                self.go("show")
            return sounds
        if self.phase == "show" and self.pt >= SHOW:
            self.go("count")
        if self.phase == "count":
            if self.pt % 1.0 < DT:
                sounds.append("count")
            if self.pt >= COUNT:
                self.go("play")
                self.got = 0
                self.events.append(["go"])
        if self.phase == "end":
            if self.pt >= END:
                self.over = True
            left = right = False
        elif self.phase == "play":
            if self.full or self.pt >= PLAY_LIMIT:
                self.full -= DT
                if self.full <= 0:
                    self.go("end")
        else:
            left, right = self.pilot()
        self.roll(int(right) - int(left), sounds)
        self.make()
        return sounds

    def roll(self, button, sounds):
        if self.lost > 0:
            self.lost -= DT
            self.v = max(3.0, self.v - 220 * DT)
            self.z += self.v * DT
            if self.lost <= 0:
                self.lost = 0.0
                if self.balls:
                    self.respawn()
                else:
                    self.go("end")
            return
        self.button = button
        want = 14.0 if self.phase == "end" else self.speed()
        self.v += max(-14 * DT, min(14 * DT, want - self.v))
        push = (PUSH if button else BRAKE) * DT
        self.vx += max(-push, min(push, button * SIDE_SPEED - self.vx))
        self.x += self.vx * DT
        if abs(self.x) > HALF:
            self.x, self.vx = math.copysign(HALF, self.x), 0.0
        self.z += self.v * DT
        self.safe = max(0.0, self.safe - DT)
        if self.phase != "end":
            self.catch(sounds)
            if self.phase == "play" and not self.safe and not self.full:
                self.collide(sounds)
        while self.way[1][0] < self.z - 10:
            self.way.pop(0)
        while self.blocks and self.blocks[0].z < self.z - 20:
            self.blocks.pop(0)

    def catch(self, sounds):
        while self.lights and self.lights[0][0] < self.z - 1.5:
            self.lights.pop(0)
        if not self.lights or abs(self.lights[0][0] - self.z) > 1.4 or abs(self.lights[0][1] - self.x) > 1.9:
            return
        light = self.lights.pop(0)
        self.events.append(["light", light[0]])
        sounds.append("light")
        if self.phase != "play" or self.full:
            return
        self.got += 1
        if self.got < self.need[self.level]:
            return
        prize = PRIZE[self.level] * self.balls
        self.points += prize
        self.level += 1
        self.got = 0
        self.events.append(["level", self.level, prize])
        if self.level == len(self.need):
            self.won, self.full = True, FULL_SECONDS
            sounds.append("full")
        else:
            sounds.append("level")

    def hits(self, block):
        reach = block.size * 0.5 + 0.6
        return not block.high and abs(block.z - self.z) < reach and abs(block.at(self.t) - self.x) < reach

    def collide(self, sounds):
        if any(self.hits(b) for b in self.blocks):
            self.balls -= 1
            self.lost, self.vx = LOST_SECONDS, 0.0
            self.events.append(["lost"])
            sounds.append("crash")

    def respawn(self):
        """The next ball, on the free path, with nothing low near it and SAFE_SECONDS without collision."""
        self.x, self.vx, self.safe = round(self.path(self.z + 12), 1), 0.0, SAFE_SECONDS
        near = [b for b in self.blocks if not b.high and abs(b.z - self.z) < 14 and abs(b.x - self.x) < 7]
        self.blocks = [b for b in self.blocks if b not in near]
        self.events.append(["ball", [b.seed for b in near], [b.z for b in near]])

    # ------------------------------------------------------------------ the demonstration's player

    def pilot(self):
        """The buttons a good player would hold: follows the free path. Also the tests' player."""
        off = self.path(self.z + self.v * 0.30) - (self.x + self.vx * 0.16)
        return off < -0.35, off > 0.35

    # ------------------------------------------------------------------ to Godot

    def state(self):
        """Call it once per step: the new pieces and events are given once."""
        out = {"g": self.name, "ph": self.phase, "pt": round(self.pt, 3), "t": round(self.t, 3),
               "p": [round(v, 3) for v in (self.z, self.x, self.v, self.vx)], "b": self.button, "n": self.balls,
               "l": self.level, "k": round(self.got / self.need[self.level], 3) if self.level < len(self.need) else 0,
               "pts": self.points, "sf": round(self.safe, 2), "ls": round(self.lost, 2), "w": int(self.won),
               "tl": max(0, math.ceil(PLAY_LIMIT - self.pt)) if self.phase == "play" else 0}
        for key, new in (("c", [b.wire() for b in self.new_blocks]), ("o", self.new_lights), ("e", self.events)):
            if new:
                out[key] = new
        self.new_blocks, self.new_lights, self.events = [], [], []
        return out


GAMES = (MemoryRun,)
