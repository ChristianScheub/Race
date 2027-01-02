class_name RaceRules
extends RefCounted
## Laps, positions, finish and elimination. Pure bookkeeping: the race scene
## feeds it positions, tests feed it the same.

signal lap_completed(racer: Racer, lap_time: float)
signal racer_finished(racer: Racer)
signal racer_eliminated(racer: Racer)
signal split_passed(racer: Racer, number: int)

const FIRST_ELIMINATION_S: float = 30.0
const ELIMINATION_INTERVAL_S: float = 20.0
## Larger jumps along the path are not driving (reset, shortcut) and not counted.
const MAX_STEP_M: float = 60.0
## On long tracks a car that left the road is first looked for around its last place.
const LONG_POINTS: int = 4000
const LOST_WINDOW: int = 150

var path: TrackPath
var mode: String = "circuit"
var laps: int = 1
var start_s: float = 0.0
var finish_distance: float = 0.0
var racers: Array[Racer] = []
var time: float = 0.0
var elimination_left: float = FIRST_ELIMINATION_S
var over: bool = false
## Named places on the way: {"name", "distance"} in driving order, distance from the start line.
var splits: Array[Dictionary] = []

var _eliminations: int = 0


func _init(track: Dictionary, track_path: TrackPath, race_mode: String, lap_count: int) -> void:
	path = track_path
	mode = race_mode
	laps = lap_count
	var checkpoints: Array = track["checkpoints"]
	start_s = path.distance_of(int(checkpoints[0]))
	if path.closed:
		finish_distance = path.length * laps
		if mode == "elimination":
			finish_distance = INF
	else:
		finish_distance = path.distance_of(int(checkpoints[checkpoints.size() - 1])) - start_s
	for split: Dictionary in track.get("splits", []):
		splits.append({"name": split["name"], "distance": path.distance_of(int(split["index"])) - start_s})


func add(racer: Racer, position: Vector3) -> void:
	var at: Dictionary = path.project(position)
	racer.s = at["s"]
	racer.index = at["index"]
	racer.lateral = at["lateral"]
	racer.progress = racer.s - start_s
	if path.closed and racer.progress > path.length * 0.5:
		racer.progress -= path.length
	racers.append(racer)


## Call once per physics frame after the countdown.
func advance(delta: float, positions: Array[Vector3]) -> void:
	if over:
		return
	time += delta
	for i in racers.size():
		_track(racers[i], positions[i])
	if mode == "elimination":
		elimination_left -= delta
		if elimination_left <= 0.0:
			_eliminate_last()
			elimination_left = ELIMINATION_INTERVAL_S


func _track(racer: Racer, position: Vector3) -> void:
	if not racer.active():
		return
	var at: Dictionary = path.project(position, racer.index)
	# Lost the window (teleport): search everywhere.
	if at["distance"] > path.width * 2.0 and path.size() > LONG_POINTS:
		at = path.project(position, racer.index, LOST_WINDOW)
	if at["distance"] > path.width * (2.0 if path.size() <= LONG_POINTS else 6.0):
		at = path.project(position)
	var step: float = float(at["s"]) - racer.s
	if path.closed:
		step = fposmod(step + path.length * 0.5, path.length) - path.length * 0.5
	racer.s = at["s"]
	racer.index = at["index"]
	racer.lateral = at["lateral"]
	if absf(step) > MAX_STEP_M:
		return
	racer.progress += step
	while racer.splits.size() < splits.size() and racer.progress >= splits[racer.splits.size()]["distance"]:
		racer.splits.append(time)
		split_passed.emit(racer, racer.splits.size() - 1)
	if path.closed and racer.progress >= path.length * racer.lap:
		var lap_time: float = time - racer.lap_started
		racer.lap_started = time
		racer.lap += 1
		racer.best_lap = lap_time if racer.best_lap <= 0.0 else minf(racer.best_lap, lap_time)
		lap_completed.emit(racer, lap_time)
	if racer.progress >= finish_distance:
		racer.finished = true
		racer.finish_time = time
		if not path.closed:
			racer.best_lap = time
		racer_finished.emit(racer)


## Best first: finishers by time, then the running ones by distance, then the
## eliminated ones, last out first.
func standings() -> Array[Racer]:
	var order: Array[Racer] = racers.duplicate()
	order.sort_custom(func(a: Racer, b: Racer) -> bool:
		if a.finished != b.finished:
			return a.finished
		if a.finished:
			return a.finish_time < b.finish_time
		if (a.eliminated == 0) != (b.eliminated == 0):
			return a.eliminated == 0
		if a.eliminated > 0:
			return a.eliminated > b.eliminated
		return a.progress > b.progress)
	return order


func place_of(racer: Racer) -> int:
	return standings().find(racer) + 1


func remaining() -> int:
	var count: int = 0
	for racer: Racer in racers:
		if racer.eliminated == 0:
			count += 1
	return count


func _eliminate_last() -> void:
	if remaining() < 2:
		return
	var order: Array[Racer] = standings()
	for i in range(order.size() - 1, -1, -1):
		if order[i].eliminated == 0:
			_eliminations += 1
			order[i].eliminated = _eliminations
			racer_eliminated.emit(order[i])
			break
	if remaining() == 1:
		for racer: Racer in racers:
			if racer.eliminated == 0:
				racer.finished = true
				racer.finish_time = time
				racer_finished.emit(racer)


## Seconds behind the first car at this split, 0 for the first one itself.
func split_gap(racer: Racer, number: int) -> float:
	var first: float = racer.splits[number]
	for other: Racer in racers:
		if other.splits.size() > number:
			first = minf(first, other.splits[number])
	return racer.splits[number] - first


## Estimated finish time for a car that is still driving when the race ends.
func estimated_time(racer: Racer) -> float:
	if racer.finished:
		return racer.finish_time
	var speed: float = maxf(15.0, racer.progress / maxf(time, 1.0))
	return time + maxf(0.0, finish_distance - racer.progress) / speed
