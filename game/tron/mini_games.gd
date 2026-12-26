extends Node
## Draws the mini-game at the scoop in 3D (autoload MiniGames): MEMORY RUN, this project's own game.
## The rules and the simulation are MPF's (tron/features/mini_games.py, tron/mini_game_sims.py); each BCP "mini_game"
## message holds the state to draw, and the new pieces of the course. HD only: in the classic mode "mini_game_hello" is
## not answered and MPF starts none.
## The picture is a SubViewport at the DMD area's pixel size, shown by slides/mini_game.tscn. It is built at the first
## ball start with the option on, a little per frame, and renders only while a game runs. Everything is drawn by code:
## shaders in mini_games/, scenery in tron/mini_game_city.gd, words in tron/mini_game_hud.gd.
## Between two states the ball goes on at its last speed, so the picture is smooth and not late.

const City := preload("res://tron/mini_game_city.gd")
const Hud := preload("res://tron/mini_game_hud.gd")
const SOUNDS := ["start", "count", "light", "level", "crash", "full"]
const AMBER := Color(1.0, 0.62, 0.16)
const SLIDE_RATE := 1.5              # mini_game_sims.SLIDE_RATE
const FAR := 165.0                   # the data comes in there (mini_game_sims.AHEAD)
const CATCH_UP := 14.0               # how fast the picture joins the states
# layers of light, drawn in this order
const PRIORITY := {"sky": -10, "reflection": 0, "floor": 1, "mark": 2, "data": 2, "trail": 3, "glow": 4}
enum {Z, X, Y, SIZE, SLIDE, HIGH, ROUND, SEED}       # a block of data, as mini_game_sims.Block.wire sends it

signal built

var state := {}
var news := ["", ""]
var news_age := 99.0
var level_age := 99.0
var shown_points := 0

var _vp: SubViewport
var _scene: Node3D
var _cam: Camera3D
var _done := false                   # the scenery is complete
var _hud: Control
var _sky: MeshInstance3D
var _floor: MeshInstance3D
var _skyline: Node3D
var _walls: Array[Node3D] = []
var _ball: MeshInstance3D
var _ball_mirror: MeshInstance3D
var _trail_mesh := ImmediateMesh.new()
var _sky_map: Texture2D
var _materials := {}                 # name -> ShaderMaterial
var _memory: Array[ShaderMaterial] = []
var _cubes: Array[MultiMesh] = []    # the data, and its reflection
var _spheres: Array[MultiMesh] = []
var _marks: MultiMesh
var _glows: MultiMesh
var _shard_mesh: MultiMesh
var _players := {}
var _rng := RandomNumberGenerator.new()

var _since := 0.0                    # seconds since the last state
var _z := 0.0
var _x := 0.0
var _cam_x := 0.0
var _roll := 0.0
var _wave := -1.0
var _blocks: Array = []
var _lights: Array = []
var _trail: Array[Vector2] = []
var _pops: Array[float] = []         # ages of the lights just caught
var _shards: Array = []


func _ready() -> void:
	MPF.server.registered_handlers["mini_game_hello"] = [Callable(self, "_on_hello")]
	MPF.server.registered_handlers["mini_game"] = [Callable(self, "_on_state")]
	set_process(false)


func _hd() -> bool:
	var dmd = get_tree().root.get_node_or_null("DmdMode")
	return dmd != null and dmd.hd


func _on_hello(_message: Dictionary) -> void:
	if not _hd():
		return
	_build()                         # at a ball start, not at the scoop: the game then starts at once
	if not _done:
		await built
	MPF.server.send_event_with_args("mini_games_ready", {}, false)


func _on_state(message: Dictionary) -> void:
	var parsed = JSON.parse_string(str(message.get("state", "")))
	if parsed is Dictionary:
		show_state(parsed)


func picture() -> Texture2D:
	_build()
	return _vp.get_texture()


## One of the game's sounds, outside a game (tron/mini_game_ready.gd).
func play(sound: String) -> void:
	if _players.has(sound):
		_players[sound].play()


## True once the scenery is made; before that a game may be drawn, with less of its city.
func complete() -> bool:
	return _done


func phase_time() -> float:
	return float(state["pt"]) + _since


## The state to draw; {} = no game.
func show_state(s: Dictionary) -> void:
	_build()
	if s.is_empty():
		state = {}
		set_process(false)
		if _done:
			_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		return
	var fresh := state.is_empty()
	state = s
	_since = 0.0
	if fresh:
		_reset()
		_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		set_process(true)
	_blocks.append_array(s.get("c", []))
	_lights.append_array(s.get("o", []))
	for e in s.get("e", []):
		_event(e)
	for n in s.get("s", []):
		if _players.has(n):
			if n == "light":
				_players[n].pitch_scale = 1.0 + float(s["k"]) * 0.5
			_players[n].play()


func _reset() -> void:
	_blocks.clear()
	_lights.clear()
	_trail.clear()
	_pops.clear()
	_shards.clear()
	_z = state["p"][0]
	_x = state["p"][1]
	_cam_x = _x
	_roll = 0.0
	_wave = -1.0
	shown_points = 0
	news_age = 99.0
	level_age = 99.0


func _event(e: Array) -> void:
	match e[0]:
		"go":
			_news("GO !", "")
		"light":
			_pops.append(0.0)
			_lights = _lights.filter(func(l): return l[0] != e[1])
		"level":
			_news("LEVEL %d" % int(e[1]) if int(e[1]) < 5 else "MEMORY FULL", "+ " + Hud.points(int(e[2])))
			level_age = 0.0
			_wave = 0.0
		"lost":
			_news("BALL LOST", "JACKPOTS x %d" % int(state["n"]) if int(state["n"]) else "")
			for i in 60:
				_shards.append([Vector3(_x, 1, -_z), Vector3(_rng.randfn(0, 7), _rng.randf_range(2, 13), _rng.randfn(-10, 7)),
						_rng.randf() * TAU, _rng.randf_range(0.12, 0.5)])
		"ball":
			_x = state["p"][1]
			_trail.clear()
			_blocks = _blocks.filter(func(b): return not (b[SEED] in e[1] and b[Z] in e[2]))


func _news(what: String, how_much: String) -> void:
	news = [what, how_much]
	news_age = 0.0


# ------------------------------------------------------------------ each frame

func _process(delta: float) -> void:
	if state.is_empty():
		return
	_since += delta
	news_age += delta
	level_age += delta
	if _wave >= 0.0:
		_wave = _wave + delta * 90.0 if _wave < 260.0 else -1.0
	var ahead := minf(_since, 0.1)                         # a late state: wait for it, don't run on
	var p: Array = state["p"]
	var k := 1.0 - exp(-CATCH_UP * delta)
	_z = lerpf(_z + float(p[2]) * delta, float(p[0]) + float(p[2]) * ahead, k)
	_x = lerpf(_x + float(p[3]) * delta, float(p[1]) + float(p[3]) * ahead, k)
	var pts := int(state["pts"])
	shown_points = pts if absi(pts - shown_points) < 9000 else shown_points + int((pts - shown_points) * minf(delta * 5.0, 1.0))
	var t := float(state["t"]) + ahead
	var at := Vector3(_x, 1.0, -_z)
	for m in _materials.values():
		m.set_shader_parameter("t", t)
	for i in _memory.size():                               # a level loaded lights its tower
		var on := 1.0 if i < int(state["l"]) else (float(state["k"]) * 0.25 if i == int(state["l"]) else 0.0)
		if i == int(state["l"]) - 1:
			on += maxf(0.0, 1.0 - level_age) * 1.5
		_memory[i].set_shader_parameter("on", on)
		_memory[i].set_shader_parameter("t", t)
	for i in City.LAYERS.size():
		if _materials.has("city%d" % i):
			_materials["city%d" % i].set_shader_parameter("life", 0.55 + int(state["l"]) * 0.13)
	for n in ["floor", "wall"]:
		_materials[n].set_shader_parameter("ball", at)
		_materials[n].set_shader_parameter("wave", _wave)
	_materials["wall"].set_shader_parameter("level", float(state["l"]))
	var safe := float(state["sf"])
	var whole := float(state["ls"]) <= 0.0 and int(state["n"]) > 0
	_ball.visible = whole and (safe <= 0.0 or fmod(safe, 0.2) < 0.13)
	_ball_mirror.visible = _ball.visible
	_ball.position = at
	_ball_mirror.position = Vector3(_x, -1.0, -_z)
	_floor.position.z = -_z
	for w in _walls:
		w.position.z = -_z
	_move_camera(at, delta)
	_draw_data(t)
	_draw_trail(whole)
	_draw_shards(delta)
	_hud.queue_redraw()


func _move_camera(at: Vector3, delta: float) -> void:
	var pt := phase_time()
	_cam_x = lerpf(_cam_x, _x * 0.86, 1.0 - exp(-5.2 * delta))
	_roll = lerpf(_roll, -float(state["p"][3]) * 0.0042, 1.0 - exp(-3.8 * delta))
	var pos := Vector3(_cam_x + 3.6, 5.6, at.z + 14.5)
	var look := Vector3(lerpf(_cam_x, _x, 0.25) - 1.0, 2.9, at.z - 14.0)
	if state["ph"] == "dive":                              # the player goes into the ball
		var k := clampf(pt / 2.75, 0, 1)
		var a := lerpf(0.95, 0.0, smoothstep(0, 1, k))
		pos = at + Vector3(sin(a), 0.16 * (1 - k), cos(a)) * lerpf(4.6, 1.03, k * k * k)
		look = at + Vector3(0, 0.15 * (1 - k), 0)
	elif state["ph"] == "show" and pt < 1.3:               # and comes out behind it
		var k := smoothstep(0, 1.3, pt)
		pos = (at + Vector3(0, 0.2, 1.1)).lerp(pos, k)
		look = (at + Vector3(0, 0.5, -14)).lerp(look, k)
	elif state["ph"] == "end":
		var k := smoothstep(0, 3.0, pt)
		pos.y += k * 3.0
		look.y += k * 5.0
	_cam.position = pos
	_cam.look_at(look)
	_cam.rotate_object_local(Vector3.FORWARD, -_roll)
	_sky.position = pos
	_skyline.position = Vector3(pos.x * 0.94, 0, at.z)


func _place(mm: MultiMesh, i: int, at: Vector3, size: float, custom: Color) -> void:
	mm.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * size), at))
	mm.set_instance_custom_data(i, custom)


func _draw_data(t: float) -> void:
	while not _blocks.is_empty() and _blocks[0][Z] < _z - 20:
		_blocks.pop_front()
	while not _lights.is_empty() and _lights[0][0] < _z - 14:
		_lights.pop_front()
	var cubes := 0
	var spheres := 0
	var marks := 0
	for i in range(_blocks.size() - 1, -1, -1):            # far to near: the glass is drawn in order
		var b: Array = _blocks[i]
		if b[Z] > _z + FAR or b[Z] < _z - 14:
			continue
		var at := Vector3(b[X] + b[SLIDE] * sin(t * SLIDE_RATE + b[SEED] * TAU), b[Y] + 0.18 * sin(t * 1.3 + b[SEED] * TAU), -b[Z])
		var custom := Color(b[SIZE], b[SIZE], b[SIZE], b[SEED])
		if b[ROUND]:
			if spheres < _spheres[0].instance_count:
				for mm in _spheres:
					_place(mm, spheres, at, b[SIZE], custom)
				spheres += 1
		elif cubes < _cubes[0].instance_count:
			for mm in _cubes:
				_place(mm, cubes, at, b[SIZE], custom)
			cubes += 1
		if not b[HIGH] and b[Z] < _z + 120 and marks < _marks.instance_count:      # what it bars, on the floor
			_place(_marks, marks, Vector3(at.x, 0.03, at.z), b[SIZE] * 1.25, Color(0, 0, 0, clampf((_z + 120 - b[Z]) / 50, 0, 1)))
			marks += 1
	for mm in _cubes:
		mm.visible_instance_count = cubes
	for mm in _spheres:
		mm.visible_instance_count = spheres
	_marks.visible_instance_count = marks
	var n := 0
	for l in _lights:
		if n > _glows.instance_count - 20:
			break
		var beat := 0.5 + 0.5 * sin(t * 7.0 - l[0] * 0.16)
		var near := clampf((_z + 220 - l[0]) / 60, 0, 1)
		n = _glow(n, Vector3(l[1], 0.95, -l[0]), 1.35 + 0.75 * beat, AMBER, (0.75 + 0.6 * beat) * near)
		n = _glow(n, Vector3(l[1], -0.95, -l[0]), 1.5, AMBER, 0.35 * near)
	for i in range(_pops.size() - 1, -1, -1):
		_pops[i] += get_process_delta_time()
		if _pops[i] > 0.35:
			_pops.remove_at(i)
		elif n < _glows.instance_count - 2:
			n = _glow(n, Vector3(_x, 1.0, -_z), 1.5 + _pops[i] * 14, AMBER.lerp(Color.WHITE, 0.3), 1.0 - _pops[i] / 0.35)
	var lost := float(state["ls"])
	if lost > 0.9:
		n = _glow(n, Vector3(_x, 1.6, -_z + 3.2), 4 + (1.5 - lost) * 16, Color(0.5, 0.95, 1), (lost - 0.9) * 2.2)
	_glows.visible_instance_count = n


func _glow(i: int, at: Vector3, size: float, colour: Color, strength: float) -> int:
	_place(_glows, i, at, size, Color(colour.r, colour.g, colour.b, strength))
	return i + 1


func _draw_trail(whole: bool) -> void:
	_trail_mesh.clear_surfaces()
	if not whole or state["ph"] == "dive":
		return
	if _trail.is_empty() or _z - _trail[-1].y > 0.4:
		_trail.append(Vector2(_x, _z))
	while _trail[0].y < _z - 34:
		_trail.pop_front()
	if _trail.size() < 2:
		return
	for flat in [false, true]:                             # the standing ribbon, and its line on the floor
		_trail_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
		for i in _trail.size() + 1:
			var q := _trail[i] if i < _trail.size() else Vector2(_x, _z)
			var a := pow(clampf(1.0 - (_z - q.y) / 30.0, 0, 1), 0.7) * (0.5 if flat else 1.0)
			for h in [0.0, 1.0]:
				_trail_mesh.surface_set_color(Color(1, 1, 1, a))
				_trail_mesh.surface_set_uv(Vector2(0, 0.55 if flat else h))
				_trail_mesh.surface_add_vertex(Vector3(q.x + (h * 0.44 - 0.22 if flat else 0.0), 0.02 if flat else 0.03 + h * 1.45, -q.y))
		_trail_mesh.surface_end()


func _draw_shards(delta: float) -> void:
	if float(state["ls"]) <= 0.05:
		_shards.clear()
	for i in _shards.size():
		var s: Array = _shards[i]
		s[1].y -= 26 * delta
		s[0] += s[1] * delta
		s[2] += 9 * delta
		if s[0].y < 0.1:
			s[0].y = 0.1
			s[1].y *= -0.45
		_shard_mesh.set_instance_transform(i, Transform3D(Basis(Vector3(1, 1, 0).normalized(), s[2]).scaled(Vector3.ONE * s[3]), s[0]))
	_shard_mesh.visible_instance_count = _shards.size()


# ------------------------------------------------------------------ building

func _layout() -> void:
	var win := Vector2(get_tree().root.size)
	var k := maxf(minf(win.x / 128.0, win.y / 32.0), 1.0)
	_vp.size = Vector2i(roundi(128.0 * k), roundi(32.0 * k))
	_hud.size = _vp.size


func _build() -> void:
	if _vp:
		return
	_vp = SubViewport.new()
	_vp.name = "MiniGamePicture"
	_vp.own_world_3d = true
	_vp.gui_disable_input = true
	_vp.msaa_3d = Viewport.MSAA_2X
	_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_vp)
	_scene = Node3D.new()
	_vp.add_child(_scene)
	_cam = Camera3D.new()
	_cam.fov = 29.0
	_cam.near = 0.05
	_cam.far = 5000.0
	_vp.add_child(_cam)
	_hud = Hud.new()
	_hud.games = self
	_vp.add_child(_hud)
	var mirror := Node3D.new()                             # what the floor reflects: the same things upside down, under it
	mirror.scale = Vector3(1, -1, 1)
	_scene.add_child(mirror)
	_sky = _mesh(_scene, _ball_mesh(3000.0, 32, 24), _material("sky"))
	var plane := PlaneMesh.new()
	plane.size = Vector2(6000, 6000)
	_floor = _mesh(_scene, plane, _material("floor"))
	_ball = _mesh(_scene, _ball_mesh(1.0, 64, 40), _material("ball"))
	_ball_mirror = _mesh(_scene, _ball.mesh, _ball.material_override)
	_ball_mirror.scale = Vector3(1, -1, 1)
	for side in [-1.0, 1.0]:
		var wall := City.wall(side)
		for parent in [_scene, mirror]:
			_walls.append(_mesh(parent, wall, _material("wall")))
	var cube := BoxMesh.new()
	var sphere := _ball_mesh(0.5, 32, 18)
	for spec in [[_scene, "data", "data"], [mirror, "data", "reflection"]]:
		_cubes.append(_many(spec[0], cube, _material("data", spec[2]), 260))
		var round_glass := _material("data", spec[2], spec[2] + "_round")
		round_glass.set_shader_parameter("round_", true)
		_spheres.append(_many(spec[0], sphere, round_glass, 200))
	var tile := PlaneMesh.new()
	tile.size = Vector2.ONE
	_marks = _many(_scene, tile, _material("mark"), 200)
	_mesh(_scene, _trail_mesh, _material("trail"))
	var quad := QuadMesh.new()
	quad.size = Vector2(2, 2)
	_glows = _many(_scene, quad, _material("glow"), 200)
	_shard_mesh = _many(_scene, PrismMesh.new(), _ball.material_override, 60)
	_skyline = Node3D.new()
	_scene.add_child(_skyline)
	for n in SOUNDS:
		var p := AudioStreamPlayer.new()
		p.stream = load("res://mini_games/%s.wav" % n)
		p.bus = "sfx"
		add_child(p)
		_players[n] = p
	_layout()
	get_tree().root.size_changed.connect(_layout)
	_build_rest()


## The sky and the city, a few towers per frame: the display keeps running at a ball start.
func _build_rest() -> void:
	await _bake_sky()
	var city := City.new()
	city.rng.seed = 77
	for i in City.LAYERS.size():
		var shape := City.Shape.new()
		var towers: Array = city.layer_towers(City.LAYERS[i])
		for n in towers.size():
			city.callv("add_tower", [shape] + towers[n])
			if n % 2:
				await get_tree().process_frame
		var m := _material("city", "", "city%d" % i)
		m.set_shader_parameter("haze", City.LAYERS[i][1])
		_mesh(_skyline, shape.mesh(), m)
		await get_tree().process_frame
	for tower in city.memory_towers():
		var shape := City.Shape.new()
		city.callv("add_tower", [shape] + tower)
		var m := _material("city", "", "memory%d" % _memory.size())
		m.set_shader_parameter("haze", 0.03)
		_memory.append(m)
		_mesh(_skyline, shape.mesh(), m)
		await get_tree().process_frame
	if state.is_empty():                                   # one picture now: the shaders are compiled before the first game
		_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		await RenderingServer.frame_post_draw
	_done = true
	built.emit()


func _bake_sky() -> void:
	var vp := SubViewport.new()
	vp.size = Vector2i(2048, 512)
	vp.disable_3d = true
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	var rect := ColorRect.new()
	rect.size = vp.size
	rect.material = ShaderMaterial.new()
	rect.material.shader = load("res://mini_games/bake_sky.gdshader")
	vp.add_child(rect)
	add_child(vp)
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	_sky_map = ImageTexture.create_from_image(vp.get_texture().get_image())
	vp.queue_free()
	for m in _materials.values():
		m.set_shader_parameter("sky_map", _sky_map)

## The material of mini_games/<shader>.gdshader, one per name.
func _material(shader: String, layer := "", name_ := "") -> ShaderMaterial:
	var key := name_ if name_ else (layer if layer else shader)
	if not _materials.has(key):
		var m := ShaderMaterial.new()
		m.shader = load("res://mini_games/%s.gdshader" % shader)
		m.render_priority = PRIORITY.get(layer if layer else shader, 0)
		m.set_shader_parameter("sky_map", _sky_map)
		_materials[key] = m
	return _materials[key]


func _ball_mesh(radius: float, segments: int, rings: int) -> SphereMesh:
	var m := SphereMesh.new()
	m.radius = radius
	m.height = radius * 2
	m.radial_segments = segments
	m.rings = rings
	return m


func _mesh(parent: Node3D, mesh: Mesh, material: Material) -> MeshInstance3D:
	var i := MeshInstance3D.new()
	i.mesh = mesh
	i.material_override = material
	i.extra_cull_margin = 16000.0
	parent.add_child(i)
	return i


func _many(parent: Node3D, mesh: Mesh, material: Material, count: int) -> MultiMesh:
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_custom_data = true
	m.mesh = mesh
	m.instance_count = count
	m.visible_instance_count = 0
	m.custom_aabb = AABB(Vector3(-9000, -500, -9000), Vector3(18000, 1000, 18000))
	var i := MultiMeshInstance3D.new()
	i.multimesh = m
	i.material_override = material
	parent.add_child(i)
	return m
