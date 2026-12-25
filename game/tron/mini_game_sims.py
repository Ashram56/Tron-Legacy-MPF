"""The two duels of tron/features/mini_games.py: pure simulations, one step() per 1/30 s, no MPF and no Godot.

Both are this project's own games. A simulation takes the two buttons and its own random generator, and gives:
- step(left, right) -> a list of sound names ("bounce", "crash", "win") for this step;
- state()           -> what Godot draws (game/tron/mini_games.gd);
- over, won, points.

GLACIER: two gliders on a round frozen lake, seen from behind the player's. Each raises a ridge of ice that melts after
RIDGE_STEPS; the first to hit a ridge or the shore loses the round. LEFT / RIGHT steer while held. Two rounds win.
EMBER: a glowing ember bounces between the walls of a canyon. Each side has a sliding shield and three lanterns; an ember
that passes puts out the nearest lantern. LEFT / RIGHT slide the shield while held. Put out the rival's three lanterns.
"""
import math

FPS = 30
DT = 1.0 / FPS
TIME_LIMIT = 24 * FPS             # play steps before a game ends undecided
PAUSE = 25                        # steps between two rounds or serves


class Duel:
    name = ""

    def __init__(self, rng):
        self.rng = rng
        self.steps = 0
        self.pause = PAUSE
        self.mine = self.theirs = 0     # rounds won, lanterns put out
        self.over = self.won = False

    @property
    def points(self):
        raise NotImplementedError

    def seconds_left(self):
        return max(0, math.ceil((TIME_LIMIT - self.steps) / FPS))

    def step(self, left, right):
        if self.over:
            return []
        if self.pause:
            self.pause -= 1
            return []
        self.steps += 1
        sounds = self.play(int(right) - int(left))
        if not self.over and self.steps >= TIME_LIMIT:
            self.over = True
        return sounds

    def end_point(self, player_won, target):
        """A round or a lantern is decided; True when the duel is."""
        if player_won:
            self.mine += 1
        else:
            self.theirs += 1
        self.pause = PAUSE
        if max(self.mine, self.theirs) >= target:
            self.over, self.won = True, self.mine >= target
        return self.over

    def base_state(self):
        return {"g": self.name, "t": self.seconds_left(), "m": self.mine, "r": self.theirs,
                "o": int(self.over), "w": int(self.won)}


class Glider:
    def __init__(self, x, z, heading):
        self.x, self.z, self.heading = x, z, heading
        self.ridge = []                 # (x, z), oldest first


class Glacier(Duel):
    name = "glacier"
    ROUNDS = 2
    ROUND_POINTS, WIN_POINTS = 250000, 500000
    RADIUS, SPEED, TURN = 34.0, 13.0, 2.3
    RIDGE_STEPS, OWN_SKIP, HIT = 5 * FPS, 9, 0.9    # OWN_SKIP: the newest points of its own ridge can't hit a glider

    def __init__(self, rng):
        super().__init__(rng)
        self.round = 0
        self.new_round()

    def new_round(self):
        self.round += 1
        self.player = Glider(0.0, 24.0, 0.0)               # heading 0 looks toward -z
        self.rival = Glider(0.0, -24.0, math.pi)
        self.rival_turn = 0
        self.nerve = self.rng.randrange(9, 15)               # steps between two decisions of the rival

    @property
    def points(self):
        return self.mine * self.ROUND_POINTS + (self.WIN_POINTS if self.won else 0)

    def hits(self, x, z, own, other):
        if math.hypot(x, z) > self.RADIUS:
            return True
        near = self.HIT ** 2
        return (any((x - a) ** 2 + (z - b) ** 2 < near for a, b in own.ridge[:-self.OWN_SKIP])
                or any((x - a) ** 2 + (z - b) ** 2 < near for a, b in other.ridge))

    def clear_steps(self, glider, other, turn, ahead=30):
        """How many steps the glider goes on safely when it turns `turn` for a while."""
        x, z, h = glider.x, glider.z, glider.heading
        for n in range(1, ahead):
            if n < 14:
                h += turn * self.TURN * DT
            x, z = x + math.sin(h) * self.SPEED * DT, z - math.cos(h) * self.SPEED * DT
            if n % 2 == 0 and self.hits(x, z, glider, other):
                return n
        return ahead

    def think(self):
        """The rival takes the clearest way, and cuts across the player when several are as clear."""
        r, p = self.rival, self.player
        want = math.atan2(p.x + math.sin(p.heading) * 7 - r.x, -(p.z - math.cos(p.heading) * 7 - r.z))
        side = math.sin(want - r.heading)

        def value(turn):              # it looks less far ahead than a careful player can
            return (self.clear_steps(r, p, turn, 22), turn * side + self.rng.random() * 0.5)
        self.rival_turn = max((0, -1, 1), key=value)

    def move(self, glider, turn):
        glider.heading += turn * self.TURN * DT
        glider.x += math.sin(glider.heading) * self.SPEED * DT
        glider.z -= math.cos(glider.heading) * self.SPEED * DT

    def play(self, turn):
        if self.steps % self.nerve == 0:
            self.think()
        self.move(self.player, turn)
        self.move(self.rival, self.rival_turn)
        lost = self.hits(self.player.x, self.player.z, self.player, self.rival)
        won = self.hits(self.rival.x, self.rival.z, self.rival, self.player)
        for g in (self.player, self.rival):
            g.ridge.append((g.x, g.z))
            del g.ridge[:-self.RIDGE_STEPS]
        if lost and won:                # both at once: the round is played again
            self.pause = PAUSE
            self.new_round()
            return ["crash"]
        if lost or won:
            if not self.end_point(won, self.ROUNDS):
                self.new_round()
            return ["win" if won else "crash"]
        return []

    def state(self):
        out = self.base_state()
        out.update(n=self.round, p=[round(v, 3) for g in (self.player, self.rival) for v in (g.x, g.z, g.heading)])
        return out


class Ember(Duel):
    name = "ember"
    LANTERNS = (-5.0, 0.0, 5.0)
    LANTERN_POINTS, WIN_POINTS = 100000, 700000
    WIDTH, DEPTH, SHIELD = 8.0, 15.0, 2.1           # half sizes
    SPEED, FASTER, SPEED_MAX, SIDE_MAX = 21.0, 1.08, 36.0, 15.0
    PLAYER_SPEED, RIVAL_SPEED = 15.0, 5.0

    def __init__(self, rng):
        super().__init__(rng)
        self.px = self.rx = 0.0
        self.mine_lit, self.rival_lit = [1, 1, 1], [1, 1, 1]
        self.aim = 0.0
        self.serve(to_player=True)

    def serve(self, to_player):
        self.x, self.z = 0.0, 0.0
        self.speed = self.SPEED
        self.vx = self.rng.uniform(3.0, 7.0) * self.rng.choice((-1, 1))
        self.vz = self.speed if to_player else -self.speed

    @property
    def points(self):
        return self.mine * self.LANTERN_POINTS + (self.WIN_POINTS if self.won else 0)

    def play(self, move):
        limit = self.WIDTH - self.SHIELD
        self.px = max(-limit, min(limit, self.px + move * self.PLAYER_SPEED * DT))
        goal = self.x + self.aim if self.vz < 0 else 0.0
        reach = self.RIVAL_SPEED * DT
        self.rx = max(-limit, min(limit, self.rx + max(-reach, min(reach, goal - self.rx))))
        sounds = []
        self.x += self.vx * DT
        self.z += self.vz * DT
        if abs(self.x) > self.WIDTH:
            self.x = math.copysign(2 * self.WIDTH - abs(self.x), self.x)
            self.vx = -self.vx
            sounds.append("bounce")
        if abs(self.z) < self.DEPTH:
            return sounds
        near = self.z > 0
        offset = self.x - (self.px if near else self.rx)
        if abs(offset) <= self.SHIELD + 0.4:
            self.speed = min(self.SPEED_MAX, self.speed * self.FASTER)
            self.vz = -self.speed if near else self.speed
            self.vx = max(-self.SIDE_MAX, min(self.SIDE_MAX, self.vx * 0.4 + offset * 5.0))
            self.z = math.copysign(self.DEPTH, self.z)
            self.aim = self.rng.uniform(-1.9, 1.9)
            return sounds + ["bounce"]
        lit = self.mine_lit if near else self.rival_lit
        lit[min((i for i in range(3) if lit[i]), key=lambda i: abs(self.LANTERNS[i] - self.x))] = 0
        if not self.end_point(not near, 3):
            self.serve(to_player=not near)
        return sounds + ["crash" if near else "win"]

    def state(self):
        out = self.base_state()
        out.update(p=[round(v, 3) for v in (self.px, self.rx, self.x, self.z)], l=self.mine_lit + self.rival_lit)
        return out


GAMES = (Glacier, Ember)
