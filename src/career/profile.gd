extends Node
## Autoload "Profile": the save game.
##
## Money, owned cars, paint, upgrades, career medals, best times and settings,
## stored as JSON in `save_path`. A broken file is kept as *.broken and reported.

signal changed

const VERSION: int = 3
const START_MONEY: int = 5000
## The car a new game starts with, and everything it owns from the start.
const START_CAR: String = "valden"
const START_CARS: Array = ["lumo", "valden"]
const DEFAULT_SETTINGS: Dictionary = {
	"scheme": "buttons",
	"auto_throttle": false,
	"steering_assist": 0.5,
	"tilt_sensitivity": 1.0,
	"controls_scale": 1.0,
	"controls_opacity": 0.8,
	"controls_mirrored": false,
	"controls_inset": 0.0,
	"controls_raise": 0.0,
	"steering_sensitivity": 1.0,
	"countersteer_assist": 0.6,
	"vibration": true,
	"camera_shake": true,
	"motion_blur": true,
	# "auto" leaves the choice to the device detection.
	"quality": "auto",
	"volume_engine": 0.8,
	"volume_effects": 0.9,
	"volume_music": 0.6,
	"hud_scale": 1.0,
	"difficulty": "medium",
}

var save_path: String = "user://profile.json"

var money: int = START_MONEY
var selected_car: String = START_CAR
var owned: Array = START_CARS.duplicate()
var colors: Dictionary = {}
var upgrades: Dictionary = {}
## Per car: the free sliders (Upgrades.SLIDERS) and the looks (CarLook).
var setups: Dictionary = {}
var looks: Dictionary = {}
var medals: Dictionary = {}
## Story progress, see Campaign.
var campaign: Dictionary = {}
var best_times: Dictionary = {}
var best_scores: Dictionary = {}
var settings: Dictionary = DEFAULT_SETTINGS.duplicate()


func _ready() -> void:
	load_save()


## Back to a new game (settings included). Does not write.
func reset() -> void:
	money = START_MONEY
	selected_car = START_CAR
	owned = START_CARS.duplicate()
	colors = {}
	upgrades = {}
	setups = {}
	looks = {}
	medals = {}
	campaign = {}
	best_times = {}
	best_scores = {}
	settings = DEFAULT_SETTINGS.duplicate()
	changed.emit()


func load_save() -> void:
	reset()
	if not FileAccess.file_exists(save_path):
		return
	var parser := JSON.new()
	if parser.parse(FileAccess.get_file_as_string(save_path)) != OK or not parser.data is Dictionary:
		push_warning("Profile: %s is damaged, starting a new game" % save_path)
		DirAccess.rename_absolute(save_path, save_path + ".broken")
		return
	var data: Dictionary = parser.data
	money = maxi(0, int(data.get("money", START_MONEY)))
	for id: Variant in data.get("owned", []):
		if not owned.has(str(id)):
			owned.append(str(id))
	selected_car = str(data.get("selected_car", START_CAR))
	if not owned.has(selected_car):
		selected_car = START_CAR
	colors = data.get("colors", {})
	upgrades = data.get("upgrades", {})
	setups = data.get("setups", {})
	looks = data.get("looks", {})
	medals = data.get("medals", {})
	campaign = data.get("campaign", {})
	best_times = data.get("best_times", {})
	best_scores = data.get("best_scores", {})
	var stored: Dictionary = data.get("settings", {})
	# Version 1 wrote automatic throttle as its default; manual is the default now.
	if int(data.get("version", 1)) < 2:
		stored.erase("auto_throttle")
	for key: String in DEFAULT_SETTINGS:
		if stored.has(key) and typeof(stored[key]) == typeof(DEFAULT_SETTINGS[key]):
			settings[key] = stored[key]
	# Version 3 made the Valden the standard car: older saves get it and switch
	# to it, once. Saved at once, so that a later choice is never overruled.
	if int(data.get("version", 1)) < 3:
		selected_car = START_CAR
		save()
	changed.emit()


## Writes through a temporary file, so that a crash cannot cut the save short.
func save() -> bool:
	var data: Dictionary = {
		"version": VERSION, "money": money, "selected_car": selected_car, "owned": owned,
		"colors": colors, "upgrades": upgrades,
		"setups": setups, "looks": looks, "medals": medals,
		"campaign": campaign,
		"best_times": best_times, "best_scores": best_scores, "settings": settings,
	}
	var file: FileAccess = FileAccess.open(save_path + ".tmp", FileAccess.WRITE)
	if file == null:
		push_error("Profile: cannot write %s (%s)" % [save_path, error_string(FileAccess.get_open_error())])
		return false
	file.store_string(JSON.stringify(data, "\t"))
	file.close()
	return DirAccess.rename_absolute(save_path + ".tmp", save_path) == OK


func setting(key: String) -> Variant:
	return settings.get(key, DEFAULT_SETTINGS.get(key))


func set_setting(key: String, value: Variant) -> void:
	settings[key] = value
	_commit()


func owns(car_id: String) -> bool:
	return owned.has(car_id)


func color_of(car: Dictionary) -> Color:
	return Color(str(colors.get(car["id"], car["default_color"])))


func set_color(car_id: String, color: Color) -> void:
	colors[car_id] = "#" + color.to_html(false)
	_commit()


func select_car(car_id: String) -> bool:
	if not owns(car_id):
		return false
	selected_car = car_id
	_commit()
	return true


func upgrades_of(car_id: String) -> Dictionary:
	return (upgrades.get(car_id, {}) as Dictionary).duplicate()


func setup_of(car_id: String) -> Dictionary:
	return (setups.get(car_id, {}) as Dictionary).duplicate()


func set_slider(car_id: String, key: String, value: float) -> void:
	var setup: Dictionary = setup_of(car_id)
	setup[key] = clampf(value, -1.0, 1.0)
	setups[car_id] = setup
	_commit()


func look_of(car_id: String) -> Dictionary:
	return (looks.get(car_id, {}) as Dictionary).duplicate()


func set_look(car_id: String, key: String, value: String) -> void:
	var look: Dictionary = look_of(car_id)
	look[key] = value
	looks[car_id] = look
	_commit()


## The car as it is raced: parts and sliders applied.
func tuned(car: Dictionary) -> Dictionary:
	return Upgrades.apply(car, upgrades_of(car["id"]), setup_of(car["id"]))


func buy_car(car: Dictionary) -> bool:
	var price: int = int(car["price"])
	if owns(car["id"]) or money < price:
		return false
	money -= price
	owned.append(car["id"])
	selected_car = car["id"]
	_commit()
	return true


func buy_upgrade(car: Dictionary, part: String) -> bool:
	var id: String = car["id"]
	if not owns(id) or not Upgrades.PARTS.has(part):
		return false
	var levels: Dictionary = upgrades_of(id)
	var current: int = Upgrades.level(levels, part)
	var price: int = Upgrades.price(car, part, current)
	if current >= Upgrades.MAX_LEVEL or money < price:
		return false
	money -= price
	levels[part] = current + 1
	upgrades[id] = levels
	_commit()
	return true


func set_campaign(progress: Dictionary) -> void:
	campaign = progress
	_commit()


## A present from the story. False if the car is owned already.
func give_car(car_id: String) -> bool:
	if owns(car_id):
		return false
	owned.append(car_id)
	_commit()
	return true


func add_money(amount: int) -> void:
	money = maxi(0, money + amount)
	_commit()


func medal(event_id: String) -> int:
	return int(medals.get(event_id, 0))


func record_medal(event_id: String, value: int) -> void:
	if value > medal(event_id):
		medals[event_id] = value
		_commit()


## Returns true if `seconds` is a new best for `key`.
func record_time(key: String, seconds: float) -> bool:
	if best_times.has(key) and float(best_times[key]) <= seconds:
		return false
	best_times[key] = seconds
	_commit()
	return true


func record_score(key: String, points: int) -> bool:
	if int(best_scores.get(key, 0)) >= points:
		return false
	best_scores[key] = points
	_commit()
	return true


func _commit() -> void:
	save()
	changed.emit()
