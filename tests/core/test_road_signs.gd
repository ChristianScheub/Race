extends TestCase
## Road signs of the look kit: one post carries the values of item.text, top to bottom.

const Props := preload("res://assets/tracks/_open_road/props.gd")

const PRIORITY := "regulatory--priority-road--g4"
const LIMIT := "regulatory--maximum-speed-limit-50--g1"
const CROSSING := "warning--crossroads--g1"


func _plates(text: String) -> Array:
	return Props.plates_of({"kind": "sign", "position": Vector3.ZERO, "text": text})


## Cells from the top of the post to its foot.
func _order(plates: Array) -> Array:
	var sorted := plates.duplicate()
	sorted.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["position"].y > b["position"].y)
	return sorted.map(func(p: Dictionary) -> int: return p["variant"])


func test_one_two_and_three_values_stack_in_the_given_order() -> void:
	for values: Array in [[LIMIT], [PRIORITY, LIMIT], [CROSSING, PRIORITY, LIMIT]]:
		var plates := _plates("\n".join(values))
		assert_eq(plates.size(), values.size(), "plates for %d values" % values.size())
		assert_eq(_order(plates), values.map(func(v: String) -> int: return Props.face_of(v)), "top to bottom")
		assert_eq(plates.filter(func(p: Dictionary) -> bool: return p["kind"] == "sign").size(), 1, "one post")
		for plate: Dictionary in plates:
			var centre: float = Props.PLATE_AT + plate["position"].y
			var half: float = Props.size_of(plate["variant"]) * 0.5
			assert_true(centre - half >= Props.LOW_EDGE - 0.001, "not down to the ground")
			assert_true(centre + half <= Props.TOP_EDGE + 0.001, "top at a usual height")


func test_unknown_values_are_skipped() -> void:
	var plates := _plates("complementary--distance--g1\n" + LIMIT)
	assert_eq(plates.size(), 1, "only the known one")
	assert_eq(plates[0]["variant"], Props.face_of(LIMIT))
	assert_eq(_plates("complementary--distance--g1").size(), 0, "nothing known, no sign")
	assert_eq(_plates("").size(), 0, "no text, no sign")


func test_direction_plates_need_a_direction() -> void:
	var item := {"kind": "sign_way", "position": Vector3.ZERO, "text": "left|Backnang 6\nOppenweiler\nright|Murrhardt 11"}
	var plates := Props.plates_of(item)
	assert_eq(plates.size(), 2, "the line without a direction gives no plate")
	assert_eq(plates[0]["text"], "Murrhardt 11", "the last line is lowest")
	assert_true(plates[1]["position"].y > plates[0]["position"].y, "the first line is on top")
	item["text"] = "Backnang"
	assert_eq(Props.plates_of(item).size(), 0, "no direction, no plate")


func test_station_triangles() -> void:
	var mesh: Mesh = Props.mesh("petrol_station", 0, 0)
	var far: Mesh = Props.mesh("petrol_station", 1, 0)
	var count := func(m: Mesh) -> int:
		var total := 0
		for s: int in m.get_surface_count():
			total += (m.surface_get_arrays(s)[Mesh.ARRAY_VERTEX] as PackedVector3Array).size() / 3
		return total
	print("      petrol station triangles: near %d, far %d" % [count.call(mesh), count.call(far)])
	assert_true(count.call(mesh) < 12000, "near station within budget")
