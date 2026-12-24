extends Camera3D
## Stand-in for scenes/vehicle/chase_camera.tscn.

var target: Node3D
var shake_enabled: bool = true
var motion_blur_enabled: bool = true

var _placed: bool = false


func _ready() -> void:
	fov = 65.0
	far = 3000.0
	current = true


func _physics_process(delta: float) -> void:
	if target == null:
		return
	var back: Vector3 = target.global_transform.basis.z
	back = Vector3(back.x, 0.0, back.z).normalized()
	var wanted: Vector3 = target.global_position + back * 5.6 + Vector3.UP * 2.1
	position = wanted if not _placed else position.lerp(wanted, 1.0 - exp(-10.0 * delta))
	_placed = true
	look_at(target.global_position + Vector3.UP * 1.0 - back * 3.0)
	var speed: float = absf(float(target.get("speed_kmh")))
	fov = lerpf(fov, 65.0 + clampf((speed - 60.0) / 240.0, 0.0, 1.0) * 15.0, 1.0 - exp(-4.0 * delta))
