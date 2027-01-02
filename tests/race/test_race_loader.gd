extends TestCase
## Loading in the background: everything the race needs is there before the app builds it.

const CONFIG: Dictionary = {"track_id": "b14_sulzbach", "car_id": "lumo", "color": "#c8102e", "mode": "sprint", "opponents": 3}


func _load(config: Dictionary) -> RaceLoader:
	var loader := RaceLoader.new(config, Catalog.track(config["track_id"]), 2)
	var before: float = 0.0
	var steps: int = 0
	while not loader.is_done():
		assert_true(loader.progress() >= before, "runs back")
		before = loader.progress()
		steps += 1
		await wait_frames(1)
	assert_true(steps > 2, "the picture moved on %d times" % steps)
	assert_almost(loader.progress(), 1.0)
	return loader


func test_the_race_finds_everything_loaded() -> void:
	var loader: RaceLoader = await _load(CONFIG)
	var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.set("config", CONFIG.duplicate())
	race.set("prepared_line", loader.line)
	add_node(race)
	await wait_frames(2)
	assert_eq(race.get("_line"), loader.line)
	# Both sections at the start and every chunk in sight were read before.
	var held: Array = (loader.get("_held") as Array).map(func(r: Resource) -> String: return r.resource_path)
	var world: Node = race.get("_sections")
	assert_eq(held.filter(func(p: String) -> bool: return p.ends_with("base.scn")).size(), 2)
	for number: int in world.call("loaded_chunks"):
		assert_true(held.has(world.get("_chunks")[number]["path"]), "chunk %d" % number)
	# The line lies on the road of the moved world like one worked out there.
	var fresh := RacingLine.new(race.get("path"))
	for i: int in [0, 500, 1500]:
		assert_true(fresh.points[i].distance_to(loader.line.points[i]) < 0.02, "point %d" % i)


func test_letting_go_early_leaves_nothing_running() -> void:
	var loader := RaceLoader.new(CONFIG, Catalog.track("b14_sulzbach"), 2)
	for i in 5:
		loader.is_done()
		await wait_frames(1)
	loader.cancel()
	assert_true(loader.line != null)
	assert_true(loader.is_done())


func test_a_resumed_race_loads_around_the_player() -> void:
	var track: Dictionary = Catalog.track("b14_long")
	var config: Dictionary = CONFIG.duplicate()
	config["track_id"] = "b14_long"
	config["resume"] = {"racers": [{"is_player": true, "s": 18000.0}]}
	var loader: RaceLoader = await _load(config)
	var held: Array = (loader.get("_held") as Array).map(func(r: Resource) -> String: return r.resource_path)
	assert_true(held.has("res://assets/tracks/b14_sulzbach/base.scn"))
	assert_false(held.has("res://assets/tracks/b14_mainhardt/base.scn"))
	assert_true(track.has("sections"))
