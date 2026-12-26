extends Control
## The words and gauges of MEMORY RUN over the 3D picture (autoload MiniGames), drawn in a 1920 x 480 space.
## News stays on one line at the top edge: nothing covers the course while the player steers.

const FONT := preload("res://fonts_ttf/Rajdhani-Bold.ttf")
const W := 1920.0
const H := 480.0
const ICE := Color(0.80, 0.97, 1.0)
const TEAL := Color(0.16, 0.80, 0.90)
const AMBER := Color(1.0, 0.72, 0.28)
const FLASH := Color(0.75, 0.98, 1.0)
const PRIZE := [50000, 100000, 150000, 200000, 250000]       # mini_game_sims.PRIZE

var games                            # the MiniGames node


static func points(n: int) -> String:
	var s := str(n)
	var i := s.length() - 3
	while i > 0:
		s = s.insert(i, ",")
		i -= 3
	return s


func _width(s: String, letter: int) -> float:
	return FONT.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, letter).x


## align: 0 = x is the left end, 1 = the middle, 2 = the right end
func _text(s: String, x: float, y: float, letter: int, colour: Color, align := 0, alpha := 1.0) -> void:
	var at := Vector2(x - _width(s, letter) * align * 0.5, y)
	draw_string_outline(FONT, at, s, HORIZONTAL_ALIGNMENT_LEFT, -1, letter, 14, Color(0.0, 0.10, 0.13, 0.75 * alpha))
	draw_string(FONT, at, s, HORIZONTAL_ALIGNMENT_LEFT, -1, letter, Color(colour, alpha))


func _arrow(x: float, side: float, on: bool) -> void:
	var p := PackedVector2Array([Vector2(x - side * 30, 346), Vector2(x + side * 30, 380), Vector2(x - side * 30, 414)])
	if on:
		draw_colored_polygon(p, AMBER)
	p.append(p[0])
	draw_polyline(p, AMBER if on else Color(TEAL, 0.55), 5, true)


func _flash(alpha: float) -> void:
	draw_rect(Rect2(0, 0, W, H), Color(FLASH, alpha))


func _draw() -> void:
	if games == null or games.state.is_empty():
		return
	draw_set_transform(Vector2.ZERO, 0, Vector2.ONE * (size.x / W))
	var pt: float = games.phase_time()
	match games.state["ph"]:
		"dive":
			var a := smoothstep(0.2, 0.6, pt) * (1 - smoothstep(1.9, 2.3, pt))
			_text("MEMORY RUN", 70, 200, 124, ICE, 0, a)
			_text("YOU ARE THE BALL", 74, 268, 54, AMBER, 0, a)
			_flash(smoothstep(2.45, 3.0, pt))
		"show":
			if pt < 0.6:
				_flash(1 - pt / 0.6)
			_buttons("DEMO")
			if pt > 0.9 and pt < 2.5:
				_text("STEER WITH THE BUTTONS", W / 2, 88, 70, ICE, 1)
			elif pt >= 2.5 and pt < 4.0:
				_text("CATCH THE LIGHTS", W / 2, 88, 70, AMBER, 1)
			elif pt >= 4.0:
				_text("AVOID THE DATA", W / 2, 88, 70, ICE, 1)
		"count":
			_buttons("GET READY")
			var k := fmod(pt, 1.0)
			_text(str(maxi(3 - int(pt), 1)), W / 2, 200, int(230 - 70 * smoothstep(0, 0.35, k)), AMBER, 1,
					1 - smoothstep(0.75, 1.0, k))
		"play":
			_play()
		"end":
			var a := smoothstep(0.2, 0.7, pt)
			draw_rect(Rect2(0, 230, W, 220), Color(0, 0.03, 0.045, 0.55 * a))
			_text("MEMORY FULL" if int(games.state["w"]) else "MEMORY %d / 5" % int(games.state["l"]), W / 2, 318, 92, ICE, 1, a)
			_text(points(int(int(games.state["pts"]) * smoothstep(0.5, 1.8, pt))), W / 2, 432, 116, AMBER, 1, a)


func _buttons(word: String) -> void:
	_arrow(150, -1, int(games.state["b"]) < 0)
	_arrow(W - 150, 1, int(games.state["b"]) > 0)
	_text(word, W - 40, 62, 44, TEAL, 2)


func _play() -> void:
	var level := int(games.state["l"])
	var balls := int(games.state["n"])
	for i in 14:                                           # the corners darken behind the figures
		draw_rect(Rect2(0, 0, 430 - i * 28, 118 - i * 4), Color(0, 0.02, 0.03, 0.05))
		draw_rect(Rect2(W - 430 + i * 28, 0, 430 - i * 28, 124 - i * 4), Color(0, 0.02, 0.03, 0.05))
	_text("MEMORY", 40, 58, 44, TEAL)
	for k in 5:
		var r := Rect2(40 + k * 74, 74, 64, 22)
		draw_rect(r, Color(0, 0.08, 0.1, 0.7))
		var fill := 1.0 if k < level else (float(games.state["k"]) if k == level else 0.0)
		draw_rect(Rect2(r.position, Vector2(r.size.x * fill, r.size.y)), AMBER)
		draw_rect(r, TEAL, false, 3)
	if level > 0 and games.level_age < 0.9:
		draw_rect(Rect2(40 + (level - 1) * 74, 74, 64, 22).grow(3 + games.level_age * 26),
				Color(AMBER, 1 - games.level_age / 0.9), false, 4)
	for k in 3:
		var c := Vector2(62 + k * 58, 432)
		if k < balls:
			draw_circle(c, 22, Color(0.45, 0.56, 0.60), true, -1, true)
			draw_circle(c + Vector2(-3, -3), 17, Color(0.72, 0.82, 0.85), true, -1, true)
			draw_circle(c + Vector2(-7, -8), 7, Color.WHITE, true, -1, true)
		else:
			draw_circle(c, 21, Color(TEAL, 0.5), false, 3, true)
	var times := int(games.state.get("x", 1))               # 2 = DOUBLE SCORING
	_text(points(games.shown_points), W - 40, 62, 60, ICE, 2)
	if level < 5 and balls > 0:
		_text("NEXT  %s  x %d" % [points(PRIZE[level] * times), balls], W - 40, 106, 40, AMBER, 2)
	if times > 1:
		_text("DOUBLE SCORING", W - 40, 146, 36, ICE, 2)
	if int(games.state["tl"]) <= 10 and level < 5:
		_text("TIME  %d" % int(games.state["tl"]), 40, 140, 40, AMBER)
	if games.news_age < 1.6 and games.news[0] != "":
		var a := smoothstep(0, 0.12, games.news_age) * (1 - smoothstep(1.2, 1.6, games.news_age))
		var gap := 24.0 if games.news[1] != "" else 0.0
		var x := W / 2 - (_width(games.news[0], 44) + gap + _width(games.news[1], 44)) / 2
		_text(games.news[0], x, 46, 44, ICE, 0, a)
		_text(games.news[1], x + _width(games.news[0], 44) + gap, 46, 44, AMBER, 0, a)
