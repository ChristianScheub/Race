class_name VehicleVisuals
extends Node3D
## Everything you see of a car: the model (or a stand-in while it is missing),
## paint, turning wheels, lamps and the soft shadow on the ground.

const WHEEL_NAMES: PackedStringArray = ["Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"]
## Fastest visible wheel rotation; above it wheels would seem to turn backwards.
const MAX_SPIN_RAD_S: float = 42.0
## Render layer of the cars, so that reflection probes can leave them out.
const CAR_LAYER: int = 2
## Height of the contact shadow above the road.
const SHADOW_LIFT: float = 0.025
const SHADOW_DARKNESS: float = 0.8
const SHADOW_CORNER: float = 0.3
## How far the shadow fades out beyond the body, metres.
const SHADOW_FADE: float = 0.45

var paint: ShaderMaterial
## Local position of the rear end, for exhaust flames and lamps.
var rear_z: float = 2.0
var front_z: float = -2.0

var _vehicle: Vehicle
var _wheel_nodes: Array[Node3D] = []
var _wheel_rest: Array[Vector3] = []
var _tail_materials: Array[BaseMaterial3D] = []
var _shadow := Node3D.new()
var _tail_energy: Array[float] = []
var _headlights: Array[SpotLight3D] = []
var _braking: bool = false


## For the car the camera is on: automatic mesh LODs tear the reflections in
## the paint, so it is always drawn with its full meshes. Opponents keep them.
static func set_full_detail(car: Node) -> void:
	if not is_instance_valid(car):
		return
	for node: Node in car.find_children("*", "MeshInstance3D", true, false):
		(node as MeshInstance3D).lod_bias = 100.0


func build(vehicle: Vehicle) -> void:
	_vehicle = vehicle
	name = "Visuals"
	var model: Node3D
	if CarVisual.uses_model(vehicle.car_data):
		model = Models.load_scene(str(vehicle.car_data["model"])).instantiate()
	elif ResourceLoader.exists(str(vehicle.car_data.get("model", ""))):
		# Models switched off (see CarVisual.uses_model): the smooth stand-in.
		model = CarVisual.build(vehicle.car_data, vehicle.paint_color)
	else:
		model = _placeholder()
	add_child(model)
	for i in WHEEL_NAMES.size():
		var node := model.find_child(WHEEL_NAMES[i], true, false) as Node3D
		_wheel_nodes.append(node)
		_wheel_rest.append(Vector3.ZERO if node == null else node.position)
		if node != null:
			# The wheels are posed every physics tick inside an interpolated body.
			node.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_ON
	_apply_materials(model)
	_add_contact_shadow()
	for node: Node in find_children("*", "VisualInstance3D", true, false):
		if node is GeometryInstance3D:
			(node as GeometryInstance3D).layers = CAR_LAYER


func set_headlights(on: bool) -> void:
	if on and _headlights.is_empty():
		for x: float in [-0.65, 0.65]:
			var light := SpotLight3D.new()
			light.position = Vector3(x, 0.65, front_z - 0.05)
			light.rotation_degrees.x = -5.0
			light.light_color = Color("#e8f0ff")
			# Soft and wide: a tight beam left a white blot on barriers.
			light.light_energy = 3.5
			light.spot_range = 45.0
			light.spot_angle = 40.0
			light.spot_angle_attenuation = 2.0
			light.spot_attenuation = 1.4
			light.shadow_enabled = false
			add_child(light)
			_headlights.append(light)
	for light: SpotLight3D in _headlights:
		light.visible = on


func set_color(color: Color) -> void:
	CarPaint.set_color(paint, color)


func _physics_process(delta: float) -> void:
	if _vehicle == null:
		return
	_lay_shadow_on_ground()
	var sag: float = 9.81 / pow(TAU * Vehicle.SUSPENSION_HZ, 2.0)
	var speed: float = _vehicle.forward_speed()
	for i in _vehicle.wheels.size():
		var wheel: Vehicle.Wheel = _vehicle.wheels[i]
		var rate: float = clampf(speed / maxf(wheel.local_position.y, 0.1),
				-MAX_SPIN_RAD_S, MAX_SPIN_RAD_S)
		if _vehicle.handbrake_input and not wheel.is_front:
			rate = 0.0
		wheel.spin = fposmod(wheel.spin + rate * delta, TAU)
		var node: Node3D = _wheel_nodes[i]
		if node == null:
			continue
		var lift: float = clampf(wheel.compression - sag, -0.07, 0.07) if wheel.grounded else -0.07
		var steer: float = -_vehicle.steer_angle if wheel.is_front else 0.0
		node.transform = Transform3D(
				Basis(Vector3.UP, steer) * Basis(Vector3.RIGHT, -wheel.spin),
				_wheel_rest[i] + Vector3(0.0, lift, 0.0))
	var braking: bool = _vehicle.brake_input > 0.1 and speed > 0.5
	if braking != _braking:
		_braking = braking
		for i in _tail_materials.size():
			_tail_materials[i].emission_energy_multiplier = _tail_energy[i] * (3.5 if braking else 1.0)


func _apply_materials(model: Node3D) -> void:
	var bounds := AABB()
	var first: bool = true
	for node: Node in model.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		var box: AABB = _relative_transform(instance, model) * instance.mesh.get_aabb()
		bounds = box if first else bounds.merge(box)
		first = false
		for surface in instance.mesh.get_surface_count():
			var material: Material = instance.get_active_material(surface)
			if material == null:
				continue
			var material_name: String = material.resource_name
			if material_name == "paint":
				if paint == null:
					paint = CarPaint.create(_vehicle.paint_color, material)
				instance.set_surface_override_material(surface, paint)
			elif material_name == "light_rear" and material is BaseMaterial3D:
				var own := material.duplicate() as BaseMaterial3D
				if not own.emission_enabled:
					own.emission_enabled = true
					own.emission = Color("#ff1205")
					own.emission_energy_multiplier = 0.8
				instance.set_surface_override_material(surface, own)
				_tail_materials.append(own)
				_tail_energy.append(own.emission_energy_multiplier)
	if not first:
		front_z = bounds.position.z
		rear_z = bounds.end.z
	if paint == null:
		paint = CarPaint.create(_vehicle.paint_color)


func _relative_transform(node: Node3D, root: Node3D) -> Transform3D:
	var result := Transform3D.IDENTITY
	var current: Node = node
	while current != root and current is Node3D:
		result = (current as Node3D).transform * result
		current = current.get_parent()
	return result


func _add_contact_shadow() -> void:
	_shadow.name = "Shadow"
	add_child(_shadow)
	var specs: DriveSpecs = _vehicle.get_specs()
	# The footprint of the body, a little generous.
	var body := Vector2(specs.track_width + 0.45, specs.wheelbase + 1.75)
	# The cars package bakes a shadow per car: 3.2 x 6.0 m, top edge at the front.
	var baked: String = str(_vehicle.car_data.get("model", "")).get_basename() + "_shadow.png"
	if CarVisual.uses_model(_vehicle.car_data) and ResourceLoader.exists(baked):
		_add_shadow_quad(load(baked), Vector2(3.2, 6.0), SHADOW_LIFT)
	# Dark right up to the silhouette and fading beyond it: what hides under the
	# body is never seen, so the rim is what makes the car stand on the road.
	_add_shadow_quad(_body_shadow(body), body + Vector2.ONE * SHADOW_FADE * 2.0,
			SHADOW_LIFT + 0.008)


## How dark the shadow is `x`/`z` metres from the middle of a body of this size.
static func shadow_alpha(body: Vector2, x: float, z: float) -> float:
	var half: Vector2 = body * 0.5 - Vector2.ONE * SHADOW_CORNER
	var outside := Vector2(maxf(absf(x) - half.x, 0.0), maxf(absf(z) - half.y, 0.0))
	return SHADOW_DARKNESS * (1.0 - smoothstep(0.0, SHADOW_CORNER + SHADOW_FADE, outside.length()))


static func _body_shadow(body: Vector2) -> Texture2D:
	var image := Image.create_empty(48, 96, false, Image.FORMAT_RGBA8)
	var size: Vector2 = body + Vector2.ONE * SHADOW_FADE * 2.0
	for py in image.get_height():
		for px in image.get_width():
			var x: float = ((px + 0.5) / image.get_width() - 0.5) * size.x
			var z: float = ((py + 0.5) / image.get_height() - 0.5) * size.y
			image.set_pixel(px, py, Color(0, 0, 0, shadow_alpha(body, x, z)))
	return ImageTexture.create_from_image(image)


func _add_shadow_quad(texture: Texture2D, size: Vector2, height: float) -> void:
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.albedo_texture = texture
	material.render_priority = -1
	var plane := PlaneMesh.new()
	plane.size = size
	plane.material = material
	var shadow := MeshInstance3D.new()
	shadow.name = "ContactShadow"
	shadow.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_INHERIT
	shadow.mesh = plane
	shadow.position.y = height
	shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_shadow.add_child(shadow)


## The shadow belongs to the road, not to the body: a body that pitches by one
## degree would sink half of it below the asphalt. It is laid on the plane under
## the wheels and hidden in the air.
func _lay_shadow_on_ground() -> void:
	var normal := Vector3.ZERO
	var point := Vector3.ZERO
	var grounded: int = 0
	for wheel: Vehicle.Wheel in _vehicle.wheels:
		if wheel.grounded:
			normal += wheel.contact_normal
			point += wheel.contact_point
			grounded += 1
	_shadow.visible = grounded > 0
	if grounded == 0:
		return
	var car: Transform3D = _vehicle.global_transform
	_shadow.transform = car.affine_inverse() * ground_pose(car, point / grounded, normal.normalized())


## A frame on the plane through `point`, below the car's origin and turned like
## the car.
static func ground_pose(car: Transform3D, point: Vector3, normal: Vector3) -> Transform3D:
	var origin: Vector3 = car.origin - normal * normal.dot(car.origin - point)
	var back: Vector3 = car.basis.z - normal * normal.dot(car.basis.z)
	if back.length_squared() < 0.001:
		back = car.basis.y - normal * normal.dot(car.basis.y)
	back = back.normalized()
	return Transform3D(Basis(normal.cross(back), normal, back), origin)


## Used only while a car model is missing; uses the same node and material names.
func _placeholder() -> Node3D:
	var specs: DriveSpecs = _vehicle.get_specs()
	var root := Node3D.new()
	var length: float = specs.wheelbase + 1.6
	var width: float = specs.track_width + 0.2
	_box(root, "Body", Vector3(width, 0.42, length), Vector3(0, 0.55, 0), _flat("paint", Color.RED, 0.5, 0.3))
	_box(root, "Cabin", Vector3(width - 0.35, 0.4, length * 0.42), Vector3(0, 0.95, 0.2),
			_flat("glass", Color("#0b1020"), 0.8, 0.05))
	for x: float in [-0.6, 0.6]:
		_box(root, "Tail", Vector3(0.45, 0.1, 0.04), Vector3(x, 0.62, length * 0.5),
				_flat("light_rear", Color("#400000"), 0.0, 0.3))
	var tyre := CylinderMesh.new()
	tyre.top_radius = specs.wheel_radius
	tyre.bottom_radius = specs.wheel_radius
	tyre.height = 0.28
	tyre.radial_segments = 40
	tyre.material = _flat("tire", Color("#0b0b0d"), 0.0, 0.85)
	var index: int = 0
	for z: float in [-1.0, 1.0]:
		for x: float in [-1.0, 1.0]:
			var wheel := Node3D.new()
			wheel.name = WHEEL_NAMES[index]
			wheel.position = Vector3(x * specs.track_width * 0.5, specs.wheel_radius, z * specs.wheelbase * 0.5)
			var mesh := MeshInstance3D.new()
			mesh.mesh = tyre
			mesh.rotation_degrees.z = 90.0
			wheel.add_child(mesh)
			root.add_child(wheel)
			index += 1
	return root


func _box(parent: Node3D, node_name: String, size: Vector3, where: Vector3, material: Material) -> void:
	var box := BoxMesh.new()
	box.size = size
	box.material = material
	var instance := MeshInstance3D.new()
	instance.name = node_name
	instance.mesh = box
	instance.position = where
	parent.add_child(instance)


func _flat(material_name: String, color: Color, metallic: float, roughness: float) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.resource_name = material_name
	material.albedo_color = color
	material.metallic = metallic
	material.roughness = roughness
	return material
