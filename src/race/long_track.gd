class_name LongTrack
extends RefCounted
## A race over several generated stages. Its data file only lists the stages in driving order
## ("stages": id and places for split times); road line, grid, start and finish come from them.

## Neighbouring stages overlap by some hundred metres of the same line.
const MAX_GAP_M: float = 6.0
const MIN_STEP_M: float = 2.5
## A split just before the finish would say nothing.
const LAST_SPLIT_M: float = 500.0


## Fills in what every track file has. `load_stage` returns the data of a stage by id. Returns the
## problem, or "" if all is well.
static func compose(entry: Dictionary, load_stage: Callable) -> String:
	var line: Array = []
	var sections: Array = []
	var last: Dictionary = {}
	var tunnels: Array = []
	for stage: Dictionary in entry["stages"]:
		var data: Dictionary = load_stage.call(str(stage["id"]))
		if data.is_empty():
			return "stage '%s' is missing" % stage["id"]
		var next: Array = data["centerline"]
		if line.is_empty():
			entry["start_grid"] = data["start_grid"]
			entry["road_width_m"] = data["road_width_m"]
			entry["kit"] = data.get("kit", "")
		else:
			var cut: int = _nearest(line, next[0][0], next[0][2])
			if _gap(line[cut], next[0]) > MAX_GAP_M:
				return "stage '%s' does not touch the one before" % stage["id"]
			line.resize(cut + 1 if _gap(line[cut], next[0]) >= MIN_STEP_M else cut)
		sections.append({"folder": str(data["model"]).get_base_dir(), "from": line.size()})
		# the first and last checkpoint, counted along the whole line
		if last.is_empty():
			entry["checkpoints"] = [int(data["checkpoints"][0])]
		last = {"finish": line.size() + int((data["checkpoints"] as Array).back())}
		entry["finish_gate"] = data.get("finish_gate", "")  # the last stage decides
		_add_tunnels(tunnels, data.get("tunnels", []), line.size())
		line.append_array(next)
	if line.is_empty():
		return "no stages"
	# one checkpoint about every 400 m, like the stages have
	var checkpoints: Array = entry["checkpoints"]
	while int(last["finish"]) - int(checkpoints.back()) > 120:
		checkpoints.append(int(checkpoints.back()) + 80)
	checkpoints.append(last["finish"])
	entry["centerline"] = line
	entry["sections"] = sections
	if not tunnels.is_empty():
		entry["tunnels"] = tunnels
	entry["length_m"] = roundf(_length(line, int(checkpoints[0]), int(last["finish"])))
	entry["splits"] = _splits(entry, line)
	return ""


## The tunnels of a stage, counted along the whole line. One that lies in the overlap of two stages is
## in both of them; the later stage's entry stays.
static func _add_tunnels(all: Array, of_stage: Array, offset: int) -> void:
	while not all.is_empty() and int(all.back()["to"]) >= offset:
		if int(all.back()["from"]) >= offset:
			all.pop_back()
		else:
			all.back()["to"] = offset
			break
	for tunnel: Dictionary in of_stage:
		var moved: Dictionary = tunnel.duplicate()
		moved["from"] = int(tunnel["from"]) + offset
		moved["to"] = int(tunnel["to"]) + offset
		if not all.is_empty() and int(moved["from"]) - int(all.back()["to"]) <= 1:
			all.back()["to"] = moved["to"]  # one tunnel through the joint
		else:
			all.append(moved)


## Where the line passes the places: name and index, in driving order.
static func _splits(entry: Dictionary, line: Array) -> Array:
	var result: Array = []
	var first: int = int(entry["checkpoints"][0])
	var finish: int = int((entry["checkpoints"] as Array).back())
	for stage: Dictionary in entry["stages"]:
		for place: Array in stage.get("places", []):
			var index: int = _nearest(line, place[1], place[2])
			if index > first and _length(line, index, finish) > LAST_SPLIT_M:
				result.append({"name": place[0], "index": index})
	result.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["index"] < b["index"])
	return result


static func _nearest(line: Array, x: float, z: float) -> int:
	var best: float = INF
	var index: int = 0
	for i in line.size():
		var dx: float = line[i][0] - x
		var dz: float = line[i][2] - z
		if dx * dx + dz * dz < best:
			best = dx * dx + dz * dz
			index = i
	return index


static func _gap(a: Array, b: Array) -> float:
	return Vector3(a[0] - b[0], a[1] - b[1], a[2] - b[2]).length()


static func _length(line: Array, from: int, to: int) -> float:
	var sum: float = 0.0
	for i in range(from, to):
		sum += _gap(line[i], line[i + 1])
	return sum
