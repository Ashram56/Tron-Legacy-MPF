extends Node
## Renders mini-game states without MPF, for a look at the game:
##   godot --path game --fixed-fps 30 res://tools/mini_game_shots.tscn -- --dmd=hd --states=/abs/states.json --out=/abs/dir --every=60
## states.json: a list of games, each the list of states MPF would send (tron/features/mini_games.py _show). Every
## `every`-th state is saved as out/<game>_<n>.jpg (states --from to --to only) with the frame time printed at the end of each game.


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
	if not games.complete():
		await games.built
	var first := int(opts.get("from", "0"))
	for run in JSON.parse_string(FileAccess.get_file_as_string(opts["states"])):
		var start := Time.get_ticks_usec()
		for n in mini(run.size(), int(opts.get("to", "999999"))):
			RenderingServer.render_loop_enabled = n >= first       # run up to there undrawn
			games.show_state(run[n])
			if n < first:
				await get_tree().process_frame
				continue
			await RenderingServer.frame_post_draw
			if n % int(opts.get("every", "60")) == 0 or n == run.size() - 1:
				games.picture().get_image().save_jpg("%s/%s_%04d.jpg" % [opts["out"], run[n]["g"], n], 0.95)
		print("%s: %.1f ms per state" % [run[0]["g"], (Time.get_ticks_usec() - start) / 1000.0 / run.size()])
		games.show_state({})
	get_tree().quit()
