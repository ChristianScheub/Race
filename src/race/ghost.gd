class_name Ghost
extends RefCounted
## The best run of a track as positions over time, for time trials.

const RATE: float = 20.0

var samples := PackedFloat32Array()  # x, y, z, yaw per 1/RATE s
var total_time: float = 0.0


static func path_for(key: String) -> String:
	return "user://ghost_%s.bin" % key.replace(":", "_")


func record(time: float, position: Vector3, yaw: float) -> void:
	while samples.size() / 4 <= int(time * RATE):
		samples.append_array(PackedFloat32Array([position.x, position.y, position.z, yaw]))


func count() -> int:
	return samples.size() / 4


## Interpolated pose; holds the last one after the end.
func sample(time: float) -> Transform3D:
	if count() == 0:
		return Transform3D.IDENTITY
	var f: float = clampf(time * RATE, 0.0, count() - 1.0)
	var i: int = int(f)
	var j: int = mini(i + 1, count() - 1)
	var t: float = f - i
	var a := Vector3(samples[i * 4], samples[i * 4 + 1], samples[i * 4 + 2])
	var b := Vector3(samples[j * 4], samples[j * 4 + 1], samples[j * 4 + 2])
	var yaw: float = lerp_angle(samples[i * 4 + 3], samples[j * 4 + 3], t)
	return Transform3D(Basis(Vector3.UP, yaw), a.lerp(b, t))


func save(path: String) -> bool:
	var file: FileAccess = FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		push_error("Ghost: cannot write " + path)
		return false
	file.store_var({"time": total_time, "samples": samples})
	return true


static func load_from(path: String) -> Ghost:
	if not FileAccess.file_exists(path):
		return null
	var data: Variant = FileAccess.open(path, FileAccess.READ).get_var()
	if not data is Dictionary or not data.has("samples"):
		push_warning("Ghost: %s is damaged" % path)
		return null
	var ghost := Ghost.new()
	ghost.total_time = data["time"]
	ghost.samples = data["samples"]
	return ghost
