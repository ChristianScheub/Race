extends TestCase


func _setup(mode: String, laps: int, cars: int, type: String = "circuit") -> RaceRules:
	var track: Dictionary = PlaceholderData.track("alpine_pass" if type == "sprint" else "harbor_night")
	var path: TrackPath = TrackPath.from_track(track)
	var rules := RaceRules.new(track, path, mode, laps)
	for i in cars:
		var slot: Array = track["start_grid"][i]["pos"]
		rules.add(Racer.new(), Vector3(slot[0], slot[1], slot[2]))
	return rules


## Moves every racer along the path with its own speed until time runs out.
func _simulate(rules: RaceRules, speeds: Array, seconds: float) -> void:
	var driven: Array = []
	for racer: Racer in rules.racers:
		driven.append(racer.s)
	var step: float = 0.1
	for k in int(seconds / step):
		var positions: Array[Vector3] = []
		for i in rules.racers.size():
			driven[i] += speeds[i] * step
			positions.append(rules.path.sample(driven[i]))
		rules.advance(step, positions)


func test_laps_and_finish_order() -> void:
	var rules: RaceRules = _setup("circuit", 2, 3)
	assert_true(rules.racers[0].progress < 0.0, "grid is behind the line")
	_simulate(rules, [40.0, 60.0, 50.0], rules.finish_distance / 40.0 + 5.0)
	var order: Array[Racer] = rules.standings()
	assert_true(order[0] == rules.racers[1] and order[2] == rules.racers[0])
	for racer: Racer in rules.racers:
		assert_true(racer.finished)
		assert_eq(racer.lap, 3)
		assert_true(racer.best_lap > 0.0)


func test_sprint_finishes_at_the_last_checkpoint() -> void:
	var rules: RaceRules = _setup("sprint", 1, 1, "sprint")
	_simulate(rules, [50.0], rules.finish_distance / 50.0 * 0.9)
	assert_false(rules.racers[0].finished)
	_simulate(rules, [50.0], rules.finish_distance / 50.0 * 0.2 + 3.0)
	assert_true(rules.racers[0].finished)


func test_elimination_drops_the_last_until_one_is_left() -> void:
	var rules: RaceRules = _setup("elimination", 1, 3)
	_simulate(rules, [30.0, 50.0, 40.0], 31.0)
	assert_eq(rules.racers[0].eliminated, 1)
	_simulate(rules, [30.0, 50.0, 40.0], 21.0)
	assert_eq(rules.racers[2].eliminated, 2)
	assert_true(rules.racers[1].finished)
	assert_eq(rules.standings()[0], rules.racers[1])


func test_teleport_is_not_progress() -> void:
	var rules: RaceRules = _setup("circuit", 1, 1)
	var before: float = rules.racers[0].progress
	rules.advance(0.1, [rules.path.sample(rules.racers[0].s + rules.path.length * 0.4)])
	assert_almost(rules.racers[0].progress, before, 0.01)


func test_drift_scoring() -> void:
	var drift := DriftScorer.new()
	for i in 240:
		drift.update(1.0 / 60.0, 25.0, 100.0)
	assert_true(drift.pending() > 0)
	assert_eq(drift.multiplier, 2)
	var pending: int = drift.pending()
	for i in 90:
		drift.update(1.0 / 60.0, 0.0, 100.0)
	assert_eq(drift.total, pending)
	drift.update(1.0, 25.0, 100.0)
	drift.collided()
	assert_eq(drift.pending(), 0)
	assert_eq(drift.total, pending)


func test_ghost_round_trip() -> void:
	var ghost := Ghost.new()
	ghost.record(0.0, Vector3.ZERO, 0.0)
	ghost.record(1.0, Vector3(10, 0, 0), 1.0)
	ghost.total_time = 1.0
	assert_true(ghost.save("user://test_ghost.bin"))
	var loaded: Ghost = Ghost.load_from("user://test_ghost.bin")
	assert_eq(loaded.count(), ghost.count())
	assert_almost(loaded.sample(2.0).origin.x, 10.0, 0.01)
	DirAccess.remove_absolute("user://test_ghost.bin")


func test_setup_is_normalized() -> void:
	var sprint: Dictionary = RaceSetup.normalized({"mode": "circuit", "laps": 5}, {"type": "sprint"})
	assert_eq(sprint["mode"], "sprint")
	assert_eq(sprint["laps"], 1)
	assert_eq(RaceSetup.normalized({"mode": "drift", "opponents": 5}, {"type": "circuit"})["opponents"], 0)
