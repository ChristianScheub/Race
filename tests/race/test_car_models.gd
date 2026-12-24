extends TestCase
## The switch for the glb car models (race/glb_car_models).


func test_switch_decides_between_model_and_stand_in() -> void:
	var car: Dictionary = Catalog.car("lumo")
	var before: Variant = ProjectSettings.get_setting("race/glb_car_models", true)
	ProjectSettings.set_setting("race/glb_car_models", false)
	assert_true(not CarVisual.uses_model(car), "switched off")
	var stand_in: Node3D = add_node(CarVisual.build(car, Color.RED))
	CarVisual.paint(stand_in, Color.BLUE)
	var body := stand_in.find_child("Body", true, false) as MeshInstance3D
	var paint := body.get_active_material(0) as BaseMaterial3D
	assert_eq(paint.albedo_color, Color.BLUE)
	ProjectSettings.set_setting("race/glb_car_models", true)
	assert_true(CarVisual.uses_model(car, "forward_plus"), "switched on")
	assert_true(CarVisual.uses_model(car, "gl_compatibility"), "OpenGL fallback")
	assert_true(not CarVisual.uses_model(car, "mobile"), "never with the Mobile renderer")
	ProjectSettings.set_setting("race/glb_car_models", before)
