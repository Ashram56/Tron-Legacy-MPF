extends Control
## "VIDEO MODE READY": the player's sequence of shots is made, the next Flynn's Arcade award at the scoop is the
## mini-game (tron/features/mini_games.py). Over the mini-game's own picture; HD only.

const Hud := preload("res://tron/mini_game_hud.gd")
const BALL := preload("res://mini_games/ready.png")
const SCALE := 1920.0 / 128.0

var _t := 0.0


func _ready() -> void:
	_t = 0.0
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	var games = get_tree().root.get_node_or_null("MiniGames")
	if games:
		games.play("level")


func _process(delta: float) -> void:
	_t += delta
	queue_redraw()


func _draw() -> void:
	draw_set_transform(Vector2.ZERO, 0, Vector2.ONE / SCALE)
	var games = get_tree().root.get_node_or_null("MiniGames")
	if games:
		draw_texture_rect(games.picture(), Rect2(0, 0, Hud.W, Hud.H), false, Color(0.55, 0.55, 0.55))
	var a := smoothstep(0.0, 0.25, _t)
	draw_rect(Rect2(0, 120, Hud.W, 270), Color(0, 0.03, 0.045, 0.72 * a))
	var r := 118.0 + 6.0 * sin(_t * 6.0)
	draw_texture_rect(BALL, Rect2(270 - r, 255 - r, r * 2, r * 2), false, Color(1, 1, 1, a))
	_line("VIDEO MODE READY", 250, 136, Hud.ICE, a)
	_line("SHOOT THE SCOOP", 356, 84, Hud.AMBER, a * (0.65 + 0.35 * cos(_t * 8.0)))


func _line(s: String, y: float, letter: int, colour: Color, alpha: float) -> void:
	draw_string_outline(Hud.FONT, Vector2(440, y), s, HORIZONTAL_ALIGNMENT_LEFT, -1, letter, 14, Color(0, 0.10, 0.13, 0.75 * alpha))
	draw_string(Hud.FONT, Vector2(440, y), s, HORIZONTAL_ALIGNMENT_LEFT, -1, letter, Color(colour, alpha))
