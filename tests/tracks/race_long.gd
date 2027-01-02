extends SceneTree
## The long B14 race with AI only, over all sections; every car must finish. Not part of run_tests.gd
## (it takes minutes). Run as fast as the machine allows:
##   godot --headless --fixed-fps 60 --path . --script res://tests/tracks/race_long.gd [-- <track> [<seconds>]]
## The player's car dawdles for a while, so that the field pulls away, runs without physics and is
## caught up with again. Prints what was in memory on the way: sections, collision pieces, picture chunks, static memory.

const LIMIT_S: float = 2400.0
const SLOW_FROM_S: float = 40.0
const SLOW_TO_S: float = 160.0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var track: String = args[0] if not args.is_empty() else "b14_long"
	var limit: float = float(args[1]) if args.size() > 1 else LIMIT_S
	seed(7)
	var before: int = OS.get_static_memory_usage()
	var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.set("config", {"track_id": track, "car_id": "lumo", "color": "#c8102e", "mode": "sprint",
			"opponents": 7, "difficulty": "medium", "autopilot": true})
	root.add_child(race)
	var rules: RaceRules = race.get("rules")
	var player: Racer = race.get("player")
	var world: Node = race.get("_sections")
	var shift: WorldShift = race.get("_shift")
	var path: TrackPath = race.get("path")
	var peak: Dictionary = {"memory": 0, "sections": 0, "pieces": 0, "chunks": 0, "real": 0, "distance": 0.0}
	var jumps: int = 0
	var turned: int = 0
	var last: Dictionary = {}
	var was_far: Dictionary = {}
	var put_back: Dictionary = {}
	var slow: Array = []  # [ms, race time, metres, what changed]
	var state: Array = []
	var next_report: float = 60.0
	while rules.time < limit and not rules.over:
		var began: int = Time.get_ticks_usec()
		await physics_frame
		var took: float = (Time.get_ticks_usec() - began) / 1000.0
		var now: Array = [world.call("sections_loaded"), world.call("pieces_loaded"),
				(world.call("loaded_chunks") as Array).size(), shift.count]
		if took > 12.0:
			slow.append([snappedf(took, 0.1), snappedf(rules.time, 0.1), int(player.progress), state, now])
		state = now
		player.driver.boost = 0.6 if rules.time > SLOW_FROM_S and rules.time < SLOW_TO_S else 1.0
		if player.finished:
			race.set("_end_left", 1000.0)
		var here: Vector3 = player.vehicle.global_position
		peak["distance"] = maxf(peak["distance"], Vector2(here.x, here.z).length())
		peak["memory"] = maxi(peak["memory"], OS.get_static_memory_usage() - before)
		peak["sections"] = maxi(peak["sections"], world.call("sections_loaded"))
		peak["pieces"] = maxi(peak["pieces"], world.call("pieces_loaded"))
		peak["chunks"] = maxi(peak["chunks"], (world.call("loaded_chunks") as Array).size())
		var real: int = 0
		for racer: Racer in rules.racers:
			var far: bool = racer.far != null and racer.far.on
			real += 0 if far else 1
			if was_far.get(racer, false) != far:
				turned += 1
			was_far[racer] = far
			# Nobody gains or loses ground except by driving, whatever mode the car is in.
			if last.has(racer) and absf(racer.s - float(last[racer])) > 2.5 and put_back[racer] == racer.driver.resets:
				jumps += 1
				print("JUMP %s %.1f m at s=%.0f far=%s" % [racer.name, racer.s - float(last[racer]), racer.s, far])
			last[racer] = racer.s
			put_back[racer] = racer.driver.resets
		peak["real"] = maxi(peak["real"], real)
		if rules.time > next_report:
			next_report += 60.0
			var line: String = "t=%.0f s" % rules.time
			for racer: Racer in rules.racers:
				line += "  %.0f%s" % [racer.progress, "~" if racer.far != null and racer.far.on else ""]
			print("%s | sections %d pieces %d chunks %d memory %.0f MB" % [line, world.call("sections_loaded"),
					world.call("pieces_loaded"), (world.call("loaded_chunks") as Array).size(),
					(OS.get_static_memory_usage() - before) / 1e6])
		if rules.racers.all(func(r: Racer) -> bool: return r.finished):
			break
	var finished: int = 0
	var resets: int = 0
	for racer: Racer in rules.racers:
		finished += 1 if racer.finished else 0
		resets += racer.driver.resets
		print("%-8s %-7s finished=%s time=%.1f resets=%d splits=%s" % [racer.name, racer.car_id, racer.finished,
				racer.finish_time, racer.driver.resets, Array(racer.splits).map(func(t: float) -> int: return int(t))])
	print("PEAK memory %.0f MB, sections %d, collision pieces %d, chunks %d, real cars %d, distance from origin %.0f m" % [
			peak["memory"] / 1e6, peak["sections"], peak["pieces"], peak["chunks"], peak["real"], peak["distance"]])
	print("shifts %d, mode changes %d, jumps %d, hurried loads %d" % [
			shift.count, turned, jumps, world.get("hurried")])
	slow.sort_custom(func(a: Array, b: Array) -> bool: return a[0] > b[0])
	print("frames over 12 ms: %d; longest [ms, s, m, before, after of sections/pieces/chunks/shifts]: %s" % [slow.size(), slow.slice(0, 6)])
	var ok: bool = finished == rules.racers.size() and jumps == 0 and int(world.get("hurried")) == 0
	print("RACE_LONG %s: %d of %d finished in %.0f s, %d resets, length %.0f m" % [
			"ok" if ok else "FAILED", finished, rules.racers.size(), rules.time, resets, rules.finish_distance])
	quit(0 if ok else 1)
