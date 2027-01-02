extends Node3D
## Night: feeds the road shader with the lamps nearest to the camera (their mirror images are
## computed from these positions), and moves a few real lights and soft halos to them. The lamp
## positions are those remembered by Kit.add_instances.

const MIRRORED := 24
const LIT := 6
const MAX_LIT := 8
## Lamps of the player's car: whoever switches them on puts the two lights into this group.
const HEADLIGHTS := "kit_headlights"

var road_materials: Array[ShaderMaterial] = []
var lamps := PackedVector3Array()
var _count := -1
var _origin := Vector3.ZERO

var _lights: Array[SpotLight3D] = []
var _halos: Array[MeshInstance3D] = []
var _last := Vector3(INF, INF, INF)


func _ready() -> void:
	var halo := QuadMesh.new()
	halo.size = Vector2(2.6, 2.6)
	var shader := Shader.new()
	shader.code = """shader_type spatial;
// light scattered by the drizzle around a lamp: a soft camera-facing card
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled, fog_disabled;
void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
}
void fragment() {
	float r = length(UV - 0.5) * 2.0;
	float glow = exp(-r * r * 9.0) * 0.32 + exp(-r * r * 90.0);
	ALBEDO = vec3(1.0, 0.68, 0.38) * glow * (1.0 - smoothstep(0.8, 1.0, r));
}"""
	var material := ShaderMaterial.new()
	material.shader = shader
	halo.material = material
	for i: int in MIRRORED:
		var card := MeshInstance3D.new()
		card.mesh = halo
		card.visible = false
		add_child(card)
		_halos.append(card)
	for i: int in MAX_LIT:
		var light := SpotLight3D.new()
		light.light_color = Color(1.0, 0.74, 0.46)
		light.light_energy = 30.0
		light.spot_range = 20.0
		light.spot_angle = 68.0
		light.spot_attenuation = 0.9
		light.light_specular = 0.25
		light.rotation_degrees.x = -90.0
		light.visible = false
		add_child(light)
		_lights.append(light)


func _feed_headlights() -> void:
	var at := PackedVector3Array()
	var heading := Vector3.FORWARD
	for node: Node in get_tree().get_nodes_in_group(HEADLIGHTS):
		var light := node as SpotLight3D
		if light != null and light.is_visible_in_tree() and at.size() < 2:
			var place := light.get_global_transform_interpolated()
			at.append(place.origin)
			heading = -place.basis.z
	var count := at.size()
	at.resize(2)
	for material: ShaderMaterial in road_materials:
		material.set_shader_parameter("car_lamp_count", count)
		material.set_shader_parameter("car_lamps", at)
		material.set_shader_parameter("car_heading", heading)


func _process(_delta: float) -> void:
	_feed_headlights()
	var camera := get_viewport().get_camera_3d()
	var manager := get_tree().get_first_node_in_group("kit_manager")
	if camera == null or manager == null:
		return
	# chunks come and go: collect the lamps again now and then
	_count += 1
	# ... and at once after a jump (restart, reset to the road)
	var origin: Vector3 = manager.call("origin")
	if _count % 30 == 0 or origin != _origin or camera.global_position.distance_squared_to(_last) > 2500.0:
		_origin = origin
		lamps = manager.call("lamps")
		_last = Vector3(INF, INF, INF)
	if camera.global_position.distance_squared_to(_last) < 9.0:
		return
	_last = camera.global_position
	# ahead of the camera matters more than behind it
	var focus := _last - camera.global_basis.z * 25.0
	var order: Array = []
	for lamp: Vector3 in lamps:
		var far := lamp.distance_squared_to(focus)
		if far < 40000.0:
			order.append([far, lamp])
	order.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	var near := PackedVector3Array()
	near.resize(32)
	var level: int = manager.get("level")
	var count := mini(order.size(), [8, 16, MIRRORED, MIRRORED][level])
	var lit: int = [0, 2, LIT, 8][level]
	for i: int in MIRRORED:
		_halos[i].visible = i < count
		if i < count:
			near[i] = order[i][1]
			_halos[i].global_position = order[i][1]
	var lens := get_parent().get_node_or_null("KitLens") as CanvasLayer
	if lens != null:
		(lens.get_child(0) as Control).visible = level >= 2
	for i: int in MAX_LIT:
		_lights[i].visible = i < mini(count, lit)
		if i < mini(count, lit):
			_lights[i].global_position = (order[i][1] as Vector3) + Vector3.DOWN * 0.15
	for material: ShaderMaterial in road_materials:
		material.set_shader_parameter("lamps", near)
		material.set_shader_parameter("lamp_count", count)
