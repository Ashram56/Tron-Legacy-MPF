extends Node
## Draws the mini-games at the scoop in 3D (autoload MiniGames): GLACIER and EMBER, this project's own duels.
## The rules and the simulation are MPF's (tron/features/mini_games.py, tron/mini_game_sims.py); each BCP "mini_game"
## message holds the state to draw. HD only: in the classic mode "mini_game_hello" is not answered and MPF starts none.
## The picture is a SubViewport at the DMD area's pixel size, shown by slides/mini_game.tscn. It is built at the first
## game, renders only while one runs, and each scene is made once and then moved: nothing is allocated per frame.

const FONT := "res://fonts_ttf/Rajdhani-Bold.ttf"
const SOUNDS := ["start", "bounce", "crash", "win"]
const RIDGE_POINTS := 150            # Glacier.RIDGE_STEPS
const SMOOTH := 18.0                 # how fast the picture catches up with the 30 Hz states
const COURT := Vector2(8.0, 15.0)    # Ember.WIDTH, DEPTH
const LANTERN_X := [-5.0, 0.0, 5.0]
const PLAYER := Color("#ffb454")
const RIVAL := Color("#b06cff")
const TITLES := {"glacier": "GLACIER", "ember": "EMBER"}
const HELP := {"glacier": "HOLD LEFT / RIGHT TO STEER", "ember": "HOLD LEFT / RIGHT TO SLIDE"}
const GOAL := {"glacier": "TRAP YOUR RIVAL IN THE ICE", "ember": "PUT OUT 3 LANTERNS"}

var state := {}
var _vp: SubViewport
var _cam: Camera3D
var _env: Environment
var _worlds := {}                    # game -> its Node3D
var _gliders: Array[Node3D] = []
var _ridges: Array[MultiMesh] = []
var _ridge_at := [0, 0]
var _round := -1
var _shields: Array[Node3D] = []
var _ember: Node3D
var _lanterns: Array[MeshInstance3D] = []
var _target: Array = []              # the last state's positions, and the ones drawn
var _shown: Array = []
var _labels := {}
var _players := {}


func _ready() -> void:
	MPF.server.registered_handlers["mini_game_hello"] = [Callable(self, "_on_hello")]
	MPF.server.registered_handlers["mini_game"] = [Callable(self, "_on_state")]
	set_process(false)


func _hd() -> bool:
	var dmd = get_tree().root.get_node_or_null("DmdMode")
	return dmd != null and dmd.hd


func _on_hello(_message: Dictionary) -> void:
	if _hd():
		_build()                     # at a ball start, not at the scoop: the first game then starts at once
		MPF.server.send_event_with_args("mini_games_ready", {}, false)


func _on_state(message: Dictionary) -> void:
	var parsed = JSON.parse_string(str(message.get("state", "")))
	if parsed is Dictionary:
		show_state(parsed)


func picture() -> Texture2D:
	_build()
	return _vp.get_texture()


## The state to draw; {} = no game.
func show_state(s: Dictionary) -> void:
	_build()
	if s.is_empty():
		state = {}
		_round = -1
		set_process(false)
		_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		return
	var fresh: bool = state.is_empty() or state["g"] != s["g"]
	state = s
	_target = s["p"]
	if fresh:
		for g in _worlds:
			_worlds[g].visible = g == s["g"]
		_env.background_color = Color("#0b2030") if s["g"] == "glacier" else Color("#2a1210")
		_env.fog_light_color = _env.background_color
		_shown = _target.duplicate()
		_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		set_process(true)
	if s["g"] == "glacier":
		if int(s["n"]) != _round:
			_round = int(s["n"])
			_clear_ridges()
			_shown = _target.duplicate()
		elif s["ph"] == "play":
			for k in 2:
				_add_ridge(k)
	else:
		if absf(float(_target[3]) - float(_shown[3])) > 6.0:       # a new serve
			_shown[2] = _target[2]
			_shown[3] = _target[3]
		for i in 6:
			_lanterns[i].material_override.emission_energy_multiplier = 2.2 if int(s["l"][i]) else 0.0
			_lanterns[i].scale = Vector3.ONE * (1.0 if int(s["l"][i]) else 0.6)
	for name in s.get("s", []):
		if _players.has(name):
			_players[name].play()
	_hud()


func _process(delta: float) -> void:
	if state.is_empty():
		return
	var k := 1.0 - exp(-SMOOTH * delta)
	for i in _shown.size():
		_shown[i] = lerpf(float(_shown[i]), float(_target[i]), k)
	if state["g"] == "glacier":
		_draw_glacier(k)
	else:
		_draw_ember(delta)


# ------------------------------------------------------------------ GLACIER

func _draw_glacier(k: float) -> void:
	for i in 2:
		var g := _gliders[i]
		var turn := clampf(float(_target[i * 3 + 2]) - float(_shown[i * 3 + 2]), -0.3, 0.3)
		g.position = Vector3(_shown[i * 3], 0.75, _shown[i * 3 + 1])
		g.rotation = Vector3(0, -float(_shown[i * 3 + 2]), -turn * 2.5)
	var h := float(_shown[2])
	var ahead := Vector3(sin(h), 0, -cos(h))
	var at := _gliders[0].position
	_cam.fov = 38.0
	_cam.position = at - ahead * 11.0 + Vector3(0, 5.6, 0)
	_cam.look_at(at + ahead * 9.0 + Vector3(0, 0.6, 0))


func _add_ridge(k: int) -> void:
	var i: int = _ridge_at[k]
	_ridge_at[k] = (i + 1) % RIDGE_POINTS
	var h := float(_target[k * 3 + 2])
	var lean := sin(i * 2.4) * 0.35                        # crystals, not a wall
	var tall := 1.1 + 0.55 * absf(sin(i * 1.7))
	var b := Basis(Vector3.UP, -h + lean) * Basis(Vector3.FORWARD, lean * 0.7)
	_ridges[k].set_instance_transform(i, Transform3D(b.scaled_local(Vector3(0.5, tall, 0.62)),
			Vector3(_target[k * 3], tall * 0.5, _target[k * 3 + 1])))


func _clear_ridges() -> void:
	for m in _ridges:
		for i in RIDGE_POINTS:
			m.set_instance_transform(i, Transform3D(Basis().scaled(Vector3.ONE * 0.001), Vector3(0, -20, 0)))
	_ridge_at = [0, 0]


func _build_glacier() -> Node3D:
	var world := Node3D.new()
	var ice := CylinderMesh.new()
	ice.top_radius = 34.0
	ice.bottom_radius = 34.0
	ice.height = 0.4
	ice.radial_segments = 48
	_mesh(world, ice, _mat(Color("#2f7f92"), 0.12), Vector3(0, -0.2, 0))
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	var crack := BoxMesh.new()
	crack.size = Vector3(1, 0.02, 0.09)
	var cracks := _many(world, crack, _mat(Color("#a8ecf0"), 0.5), 90)
	for i in 90:                                           # cracks in every direction give the speed
		var a := rng.randf() * TAU
		var r := sqrt(rng.randf()) * 31.0
		cracks.set_instance_transform(i, Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled_local(
				Vector3(rng.randf_range(1.5, 5.0), 1, 1)), Vector3(cos(a) * r, 0.02, sin(a) * r)))
	var rock := PrismMesh.new()
	rock.size = Vector3(5.5, 5.0, 3.0)
	var rocks := _many(world, rock, _mat(Color("#d7f3f5"), 0.18), 44)
	for i in 44:
		var a := TAU * i / 44.0
		rocks.set_instance_transform(i, Transform3D(Basis(Vector3.UP, -a + PI / 2).scaled_local(
				Vector3(1, rng.randf_range(0.5, 1.5), 1)), Vector3(cos(a) * 36.5, 1.6, sin(a) * 36.5)))
	for k in 2:
		var colour := PLAYER if k == 0 else RIVAL
		var shard := PrismMesh.new()
		shard.size = Vector3.ONE
		_ridges.append(_many(world, shard, _mat(colour, 0.75), RIDGE_POINTS))
		_gliders.append(_glider(colour))
		world.add_child(_gliders[k])
	return world


## A ray-shaped wing with a tail, flying nose first toward -z.
func _glider(colour: Color) -> Node3D:
	var g := Node3D.new()
	var wing := SurfaceTool.new()
	wing.begin(Mesh.PRIMITIVE_TRIANGLES)
	var nose := Vector3(0, 0, -1.9)
	var back := Vector3(0, 0.1, 1.0)
	var top := Vector3(0, 0.65, -0.1)
	var tips := [Vector3(-2.0, 0.25, 0.7), Vector3(2.0, 0.25, 0.7)]
	for t in [[nose, top, tips[0]], [nose, tips[1], top], [top, back, tips[0]], [top, tips[1], back],
			[nose, tips[0], back], [nose, back, tips[1]]]:
		for v in t:
			wing.add_vertex(v)
	wing.generate_normals()
	var m := _mat(colour, 0.35)
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	_mesh(g, wing.commit(), m, Vector3.ZERO)
	var tail := BoxMesh.new()
	tail.size = Vector3(0.12, 0.12, 1.8)
	_mesh(g, tail, _mat(Color.WHITE, 0.9), Vector3(0, 0.15, 1.7))
	return g


# ------------------------------------------------------------------ EMBER

func _draw_ember(delta: float) -> void:
	_shields[0].position.x = _shown[0]
	_shields[1].position.x = _shown[1]
	_ember.position = Vector3(_shown[2], 0.9, _shown[3])
	_ember.rotate_x(delta * 7.0)
	_ember.rotate_y(delta * 4.0)
	_cam.fov = 30.0
	_cam.position = Vector3(float(_shown[0]) * 0.25, 9.0, 31.0)
	_cam.look_at(Vector3(float(_shown[0]) * 0.12, 0.4, 1.5))


func _build_ember() -> Node3D:
	var world := Node3D.new()
	var rng := RandomNumberGenerator.new()
	rng.seed = 11
	var floor_mesh := BoxMesh.new()
	floor_mesh.size = Vector3(COURT.x * 2 + 1, 0.4, COURT.y * 2 + 10)
	_mesh(world, floor_mesh, _mat(Color("#8a4a34"), 0.1), Vector3(0, -0.2, 0))
	var stripe := BoxMesh.new()
	stripe.size = Vector3(COURT.x * 2, 0.02, 0.12)
	for i in 7:                                            # strata across the floor, for the depth
		_mesh(world, stripe, _mat(Color("#d98a5a"), 0.25), Vector3(0, 0.02, (i - 3) * 4.6))
	var block := BoxMesh.new()
	block.size = Vector3(3.0, 1.0, 3.2)
	var cliffs := _many(world, block, _mat(Color("#c2603c"), 0.12), 40)
	for i in 40:
		var side := -1.0 if i % 2 else 1.0
		var tall := rng.randf_range(1.6, 4.2)
		cliffs.set_instance_transform(i, Transform3D(Basis(Vector3.UP, rng.randf_range(-0.2, 0.2)).scaled_local(
				Vector3(1, tall, 1)), Vector3(side * (COURT.x + 2.2), tall * 0.5 - 0.3, (i / 2 - 10) * 2.1)))
	for k in 2:
		var colour := PLAYER if k == 0 else Color("#4fe0c0")
		var z := COURT.y if k == 0 else -COURT.y
		var shield := Node3D.new()
		shield.position = Vector3(0, 0, z)
		for i in 5:                                        # five standing stones in a shallow arc
			var stone := BoxMesh.new()
			stone.size = Vector3(0.7, 1.5 - absf(i - 2) * 0.22, 0.5)
			_mesh(shield, stone, _mat(colour, 0.6),
					Vector3((i - 2) * 0.86, 0.8, absf(i - 2) * 0.2 * (1.0 if k == 0 else -1.0)))
		world.add_child(shield)
		_shields.append(shield)
		for x in LANTERN_X:
			var lamp := SphereMesh.new()
			lamp.radius = 0.75
			lamp.height = 1.9
			lamp.radial_segments = 6
			lamp.rings = 3
			_lanterns.append(_mesh(world, lamp, _mat(colour, 2.2), Vector3(x, 1.0, z + (2.2 if k == 0 else -2.2))))
	var core := BoxMesh.new()
	core.size = Vector3.ONE * 1.0
	_ember = Node3D.new()
	_mesh(_ember, core, _mat(Color("#fff0a0"), 2.0), Vector3.ZERO)
	_mesh(_ember, core, _mat(Color("#ff7a30"), 2.0), Vector3.ZERO).rotation = Vector3(0.8, 0.8, 0)
	world.add_child(_ember)
	return world


# ------------------------------------------------------------------ words over the picture

func _hud() -> void:
	var g: String = state["g"]
	var intro: bool = state["ph"] == "intro"
	var result: bool = state["ph"] == "result"
	_labels["left"].text = "" if intro else "%d - %d" % [int(state["m"]), int(state["r"])]
	_labels["right"].text = "" if intro or result else str(int(state["t"]))
	_labels["title"].text = TITLES[g] if intro else ("" if not result else _points(int(state["pts"])))
	_labels["line"].text = HELP[g] if intro else (("YOU WIN" if int(state["w"]) else "DUEL OVER") if result else "")
	_labels["top"].text = GOAL[g] if intro else ""


static func _points(n: int) -> String:
	var s := str(n)
	var i := s.length() - 3
	while i > 0:
		s = s.insert(i, ",")
		i -= 3
	return s


func _layout() -> void:
	var win := Vector2(get_tree().root.size)
	var k := maxf(minf(win.x / 128.0, win.y / 32.0), 1.0)
	var size := Vector2i(roundi(128.0 * k), roundi(32.0 * k))
	if _vp.size == size and _labels["title"].has_theme_font_size_override("font_size"):
		return
	_vp.size = size
	# name: [x, y, width, letter size, alignment] in DMD dots
	var boxes := {"left": [2, -1, 40, 9, 0], "right": [86, -1, 40, 9, 2], "top": [0, 0, 128, 7, 1],
			"title": [0, 5, 128, 15, 1], "line": [0, 21, 128, 8, 1]}
	for n in boxes:
		var b: Array = boxes[n]
		var l: Label = _labels[n]
		l.position = Vector2(b[0], b[1]) * k
		l.size = Vector2(b[2] * k, 0)
		l.horizontal_alignment = b[4]
		l.add_theme_font_size_override("font_size", roundi(b[3] * k))
		l.add_theme_constant_override("outline_size", roundi(1.6 * k))


# ------------------------------------------------------------------ building

func _build() -> void:
	if _vp:
		return
	_vp = SubViewport.new()
	_vp.name = "MiniGamePicture"
	_vp.own_world_3d = true
	_vp.gui_disable_input = true
	_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_vp)
	_env = Environment.new()
	_env.background_mode = Environment.BG_COLOR
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	_env.ambient_light_color = Color("#9db4d8")
	_env.ambient_light_energy = 0.55
	_env.fog_enabled = true
	_env.fog_density = 0.009
	var we := WorldEnvironment.new()
	we.environment = _env
	_vp.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation = Vector3(-0.9, 0.6, 0)
	sun.light_energy = 1.1
	_vp.add_child(sun)
	_cam = Camera3D.new()
	_cam.keep_aspect = Camera3D.KEEP_HEIGHT
	_vp.add_child(_cam)
	_worlds = {"glacier": _build_glacier(), "ember": _build_ember()}
	for g in _worlds:
		_worlds[g].visible = false
		_vp.add_child(_worlds[g])
	_clear_ridges()
	for n in ["left", "right", "top", "title", "line"]:
		var l := Label.new()
		l.set_meta("dmd_text_hd", true)                   # its own colours, not the DMD text's (tools/dmd_mode.gd)
		l.add_theme_font_override("font", load(FONT))
		l.add_theme_color_override("font_color", Color("#fff4dc"))
		l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
		_vp.add_child(l)
		_labels[n] = l
	for n in SOUNDS:
		var p := AudioStreamPlayer.new()
		p.stream = load("res://mini_games/%s.wav" % n)
		p.bus = "sfx"
		add_child(p)
		_players[n] = p
	_layout()
	get_tree().root.size_changed.connect(_layout)


func _mat(colour: Color, glow: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = colour
	m.roughness = 0.6
	m.emission_enabled = true
	m.emission = colour
	m.emission_energy_multiplier = glow
	return m


func _mesh(parent: Node3D, mesh: Mesh, mat: Material, at: Vector3) -> MeshInstance3D:
	var i := MeshInstance3D.new()
	i.mesh = mesh
	i.material_override = mat
	i.position = at
	parent.add_child(i)
	return i


func _many(parent: Node3D, mesh: Mesh, mat: Material, count: int) -> MultiMesh:
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.mesh = mesh
	m.instance_count = count
	m.custom_aabb = AABB(Vector3(-50, -5, -50), Vector3(100, 20, 100))
	var i := MultiMeshInstance3D.new()
	i.multimesh = m
	i.material_override = mat
	parent.add_child(i)
	return m
