extends RefCounted
## The scenery of MEMORY RUN, made by code once (tron/mini_games.gd): the futuristic city on the horizon and the
## corridor's swept walls. Own designs. A tower is a stack of rounded-square floors along a curve.

const HALF := 24.0                   # mini_game_sims.HALF
const ROWS := 34
const SEGS := 20
# [height, width] from the foot to the top
const SAIL := [[0, 1.25], [0.12, 1.0], [0.5, 0.92], [0.8, 0.70], [1, 0.42]]
const FLARE := [[0, 2.3], [0.07, 1.5], [0.2, 0.95], [0.45, 0.66], [0.8, 0.52], [1, 0.48]]
const STEPS := [[0, 1.45], [0.28, 1.2], [0.30, 0.9], [0.56, 0.8], [0.58, 0.56], [0.86, 0.5], [0.88, 0.16], [1, 0.05]]
const PERCH := [[0, 1.3], [0.1, 0.72], [0.52, 0.55], [0.60, 1.0], [0.72, 1.05], [0.76, 0.62], [0.9, 0.5], [1, 0.34]]
const NEEDLE := [[0, 1.9], [0.1, 0.95], [0.42, 0.55], [0.44, 0.78], [0.52, 0.74], [0.54, 0.42], [0.8, 0.26], [0.82, 0.07], [1, 0.02]]
const MESA := [[0, 2.3], [0.4, 1.7], [0.44, 1.85], [0.56, 1.75], [0.60, 1.3], [0.9, 1.1], [1, 0.9]]
# shape, twist, depth / width, squareness (1 = round)
const SHAPES := [[SAIL, 0.35, 0.42, 0.5], [FLARE, 0.5, 0.6, 0.55], [STEPS, 0.12, 0.7, 0.42], [PERCH, 0.3, 0.6, 0.5],
		[NEEDLE, 0.4, 0.8, 0.6], [SAIL, 1.3, 0.5, 0.4], [MESA, 0.0, 0.5, 0.4]]
# distance, haze, towers, height: far to near
const LAYERS := [[1500.0, 0.42, 44, 1.0], [1080.0, 0.22, 34, 0.74], [800.0, 0.08, 24, 0.42]]

var rng := RandomNumberGenerator.new()


class Shape:
	var st := SurfaceTool.new()
	var count := 0

	func _init() -> void:
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		st.set_custom_format(0, SurfaceTool.CUSTOM_RGBA_FLOAT)

	func mesh() -> ArrayMesh:
		st.generate_normals()
		return st.commit()


static func width_at(shape: Array, h: float) -> float:
	for i in range(1, shape.size()):
		if h <= shape[i][0]:
			return lerpf(shape[i - 1][1], shape[i][1], (h - shape[i - 1][0]) / (shape[i][0] - shape[i - 1][0]))
	return shape[-1][1]


## lean = how far it bends sideways, cut = the slant of its crown.
func add_tower(to: Shape, at: Vector3, tall: float, wide: float, shape: Array, twist: float, flat: float, lean: float,
		square: float, cut: float) -> void:
	var own := Color(rng.randf(), float(rng.randi_range(4, 9)), tall, wide)
	var ring := []
	for j in SEGS + 1:
		var a := TAU * j / SEGS
		ring.append(Vector2(signf(cos(a)) * pow(absf(cos(a)), square), signf(sin(a)) * pow(absf(sin(a)), square) * flat))
	for i in ROWS + 1:
		var h := float(i) / ROWS
		var r := maxf(width_at(shape, h), 0.01) * wide * 0.5
		for j in SEGS + 1:
			var p := Vector3(ring[j].x * r, h * tall, ring[j].y * r)
			p.y += cut * p.x * smoothstep(0.5, 1.0, h)
			p = p.rotated(Vector3.UP, twist * h)
			p.x += lean * h * h * tall
			to.st.set_custom(0, own)
			to.st.set_uv(Vector2(float(j) / SEGS, h))
			to.st.add_vertex(p + at)
	for i in ROWS:
		for j in SEGS:
			var q := to.count + i * (SEGS + 1) + j
			for e in [q, q + 1, q + SEGS + 1, q + 1, q + SEGS + 2, q + SEGS + 1]:
				to.st.add_index(e)
	to.count += (ROWS + 1) * (SEGS + 1)


## The towers of one layer, as [position, height, width, shape, twist, flat, lean, square, cut] for add_tower.
func layer_towers(layer: Array) -> Array:
	var out := []
	for i in layer[2]:
		var a := lerpf(-1.12, 1.12, (i + rng.randf_range(0.1, 0.9)) / layer[2])
		if absf(a) < 0.17 and layer[0] < 1400:             # the memory's towers stand there
			continue
		var s: Array = SHAPES[rng.randi() % SHAPES.size()]
		var tall: float = rng.randf_range(80, 235) * layer[3] * (0.75 + 0.5 * absf(sin(a * 4.0 + layer[0])))
		if s[0] == MESA:
			tall *= 0.5
		out.append([Vector3(sin(a) * layer[0], 0, -cos(a) * layer[0]), tall, tall * rng.randf_range(0.22, 0.40), s[0],
				s[1] * rng.randf_range(-1, 1), s[2], rng.randf_range(-0.10, 0.10), s[3], rng.randf_range(-0.5, 0.5)])
	return out


## The memory: five towers in a loose cluster, one per level, no two alike.
func memory_towers() -> Array:
	return [[Vector3(-104, 0, -760), 78.0, 34.0, SAIL, 0.5, 0.5, 0.08, 0.5, 0.7],
			[Vector3(88, 0, -780), 92.0, 30.0, PERCH, 0.6, 0.7, 0.0, 0.5, -0.3],
			[Vector3(-52, 0, -800), 112.0, 36.0, FLARE, -0.9, 0.55, 0.06, 0.5, -0.8],
			[Vector3(42, 0, -810), 128.0, 34.0, STEPS, 0.3, 0.8, -0.03, 0.45, 0.0],
			[Vector3(-4, 0, -840), 150.0, 44.0, SAIL, 1.7, 0.6, 0.05, 0.42, 0.5]]


## One wall: a shell, hollow towards the corridor, that leans out and curls back at the lip.
static func wall(side: float) -> ArrayMesh:
	var points := []
	for i in 21:
		var h := i / 20.0
		points.append(Vector2(HALF + 5.5 + 6.0 * pow(h, 1.7) - 3.0 * pow(maxf(h - 0.72, 0) / 0.28, 2.0), 9.0 * h))
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 20:
		for q in [[i, 30.0], [i + 1, 30.0], [i + 1, -930.0], [i, 30.0], [i + 1, -930.0], [i, -930.0]]:
			var along: Vector2 = (points[mini(q[0] + 1, 20)] - points[maxi(q[0] - 1, 0)]).normalized()
			st.set_normal(Vector3(-along.y * side, along.x, 0))
			st.set_uv(Vector2(0, q[0] / 20.0))
			st.add_vertex(Vector3(points[q[0]].x * side, points[q[0]].y, q[1]))
	return st.commit()
