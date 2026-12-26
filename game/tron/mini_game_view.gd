extends TextureRect
## The mini-game's 3D picture (autoload MiniGames, tron/mini_games.gd) on its slide.


func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	var games = get_tree().root.get_node_or_null("MiniGames")
	if games:
		texture = games.picture()
