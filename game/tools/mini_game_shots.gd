extends Node
## Renders mini-game states without MPF, for a look at the duels:
##   godot --path game res://tools/mini_game_shots.tscn -- --dmd=hd --states=/abs/states.json --out=/abs/dir --every=60
## states.json: a list of games, each the list of states MPF would send (tron/features/mini_games.py _show). Every
## `every`-th state is saved as out/<game>_<n>.png with the frame time printed at the end of each game.


func _ready() -> void:
	var opts := {}
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		if kv.size() == 2:
			opts[kv[0]] = kv[1]
	if not opts.has("states"):
		return
	var games = get_tree().root.get_node("MiniGames")
	var slide = load("res://slides/mini_game.tscn").instantiate()
	slide.initialize("mini_game", {"key": "mini_game"}, "shots", 0, {})
	add_child(slide)
	for run in JSON.parse_string(FileAccess.get_file_as_string(opts["states"])):
		var start := Time.get_ticks_usec()
		for n in run.size():
			games.show_state(run[n])
			await RenderingServer.frame_post_draw
			if n % int(opts.get("every", "60")) == 0 or n == run.size() - 1:
				await RenderingServer.frame_post_draw
				get_viewport().get_texture().get_image().save_png("%s/%s_%04d.png" % [opts["out"], run[n]["g"], n])
		print("%s: %.1f ms per state" % [run[0]["g"], (Time.get_ticks_usec() - start) / 1000.0 / run.size()])
		games.show_state({})
	get_tree().quit()
