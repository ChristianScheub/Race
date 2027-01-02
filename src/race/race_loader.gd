class_name RaceLoader
extends RefCounted
## Reads what a race needs while the loading picture is shown, and works out the racing line, both in
## the background. The app builds the race only after is_done(); a race without a loader (tests) loads
## the same things itself. One task reads the files one after the other: several models with textures
## at once have made Godot hang before (see Models), and a slow picture does not hold it up.

const Streamed := preload("res://assets/tracks/b14_sulzbach/streamed_track.gd")
const KIT_TEXTURES: String = "res://assets/tracks/_open_road/tex"

## The racing line, ready once is_done().
var line: RacingLine

var _files: PackedStringArray = []
## Sections near the start: their chunks are known once their base file has been read.
var _bases: Dictionary = {}
var _start := Vector3.ZERO
var _reach: float = 0.0
var _model: String = ""
var _read: int = 0
## Length of _files for the main thread, which must not touch the list while the worker adds to it.
var _count: int = 1
var _stop: bool = false
var _shown: float = 0.0
## Keeps everything in the cache until the race has taken it.
var _held: Array[Resource] = []
var _tasks: Array[int] = []
## Reads the files. Not a task of the WorkerThreadPool: load() there left something behind that made
## Godot crash or hang when quitting.
var _thread: Thread


func _init(config: Dictionary, track: Dictionary, quality: int) -> void:
	var path: TrackPath = TrackPath.from_track(track)
	_tasks.append(WorkerThreadPool.add_task(func() -> void: line = RacingLine.new(path), false, "racing line"))
	var model: String = str(track["model"])
	_files = ["res://scenes/race/race.tscn", Parts.VEHICLE, Parts.CAMERA, Parts.INPUT, "res://scenes/ui/hud.tscn",
			model, model.get_basename() + "_env.tscn"]
	_add_cars(config)
	if str(track.get("kit", "")) == "open_road":
		for file: String in ResourceLoader.list_directory(KIT_TEXTURES):
			_files.append(KIT_TEXTURES.path_join(file))
		_add_sections(config, track, path, quality)
	_count = maxi(_files.size(), 1)
	_thread = Thread.new()
	_thread.start(_read_files, Thread.PRIORITY_LOW)  # the picture goes first


func _add_cars(config: Dictionary) -> void:
	var own: Dictionary = Catalog.car(str(config.get("car_id", "lumo")))
	_files.append(str(own.get("model", "")))
	_files.append(FarModel.path_for(own))
	if not RaceSetup.has_opponents(str(config.get("mode", ""))):
		return
	for car: Dictionary in Catalog.cars():
		if car["class"] == own.get("class", ""):
			_files.append(str(car["model"]))
			_files.append(FarModel.path_for(car))


func _add_sections(config: Dictionary, track: Dictionary, path: TrackPath, quality: int) -> void:
	var grid: Array = track["start_grid"][0]["pos"]
	_start = Vector3(grid[0], grid[1], grid[2])
	for racer: Dictionary in (config.get("resume", {}) as Dictionary).get("racers", []):
		if racer["is_player"]:
			_start = path.sample(float(racer["s"]))
	_reach = Streamed.LEVELS[clampi(quality, 0, 3)]["load"]
	if track.has("sections"):
		_add_folders((track["sections"] as Array).map(func(s: Dictionary) -> String: return s["folder"]))
	else:
		_model = str(track["model"])  # a stage names its neighbours in its scene


func _add_folders(folders: Array) -> void:
	for folder: String in folders:
		if Streamed.Section.new(folder).distance_to(_start) < Streamed.GROUND_M + _reach:
			_bases[folder.path_join("base.scn")] = true
			_files.append(folder.path_join("base.scn"))
			_files.append(folder.path_join("horizon.scn"))


## Runs in a worker thread. The list grows while it is read.
func _read_files() -> void:
	var known: Dictionary = {}
	while _read < _files.size() and not _stop:
		var file: String = _files[_read]
		if not known.has(file) and ResourceLoader.exists(file):
			known[file] = true
			# Scenes and models through Models: load() of one with several textures can hang Godot for good
			# while the loading picture is being drawn.
			var scene: bool = file.get_extension() in ["glb", "gltf", "tscn", "scn"]
			var resource: Resource = Models.load_scene(file) if scene else load(file)
			_held.append(resource)
			if _bases.has(file) and resource is PackedScene:
				for chunk: Dictionary in _stored(resource as PackedScene, &"metadata/chunks"):
					if (chunk["origin"] as Vector3).distance_to(_start) < _reach + 250.0:
						_files.append(chunk["path"])
			if file == _model and resource is PackedScene:
				_add_folders(_stored(resource as PackedScene, &"sections"))
		_count = _files.size()
		_read += 1


## 0..1, for the loading picture. Never runs back when more files turn up on the way.
func progress() -> float:
	_shown = maxf(_shown, float(_read) / _count)
	return _shown


## True once everything is there.
func is_done() -> bool:
	for task: int in _tasks:
		if not WorkerThreadPool.is_task_completed(task):
			return false
	if _thread != null and _thread.is_alive():
		return false
	_finish()
	return true


func _finish() -> void:
	for task: int in _tasks:
		WorkerThreadPool.wait_for_task_completion(task)
	_tasks.clear()
	if _thread != null:
		_thread.wait_to_finish()
		_thread = null


## A list stored at the root node of a scene, without building it.
static func _stored(scene: PackedScene, property: StringName) -> Array:
	var state: SceneState = scene.get_state()
	for p: int in state.get_node_property_count(0):
		if state.get_node_property_name(0, p) == property:
			return state.get_node_property_value(0, p)
	return []


## Before the app lets go of it early: nothing may run on behind its back.
func cancel() -> void:
	_stop = true
	_finish()
