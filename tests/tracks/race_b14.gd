extends SceneTree
## A whole race on a B14 track with AI only (`-- b14_mainhardt` for the other stage); it must finish. Not part of run_tests.gd
## (it takes minutes). Run as fast as the machine allows:
##   godot --headless --fixed-fps 60 --path . --script res://tests/tracks/race_b14.gd

const LIMIT_S: float = 900.0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var track: String = args[0] if not args.is_empty() else "b14_sulzbach"
	var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.set("config", {"track_id": track, "car_id": "lumo", "color": "#c8102e", "mode": "sprint",
			"opponents": 7, "difficulty": "medium", "autopilot": true})
	root.add_child(race)
	var next_report: float = 60.0
	var rules: RaceRules = race.get("rules")
	var player: Racer = race.get("player")
	while rules.time < LIMIT_S and not rules.over:
		await physics_frame
		# The game ends a race shortly after the player; here everyone has to arrive.
		if player.finished:
			race.set("_end_left", 1000.0)
		if rules.time > next_report:
			next_report += 60.0
			var line: String = "t=%.0f s" % rules.time
			for racer: Racer in rules.racers:
				line += "  %.0f" % racer.progress
			print(line)
		if rules.racers.all(func(r: Racer) -> bool: return r.finished):
			break
	var finished: int = 0
	var resets: int = 0
	var fallen: int = 0
	for racer: Racer in rules.racers:
		finished += 1 if racer.finished else 0
		resets += racer.driver.resets
		if racer.vehicle.global_position.y < -50.0:
			fallen += 1
		print("%-8s finished=%s time=%.1f resets=%d" % [racer.name, racer.finished, racer.finish_time,
				racer.driver.resets])
	var ok: bool = finished == rules.racers.size() and fallen == 0
	print("RACE_B14 %s: %d of %d finished in %.0f s, %d resets, length %.0f m" % [
			"ok" if ok else "FAILED", finished, rules.racers.size(), rules.time, resets, rules.finish_distance])
	quit(0 if ok and player.finished else 1)
