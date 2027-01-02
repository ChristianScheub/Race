extends TestCase
## Origin shifting: the look kit follows when the nodes its instances belong to are moved.

const Kit := preload("res://assets/tracks/_open_road/kit.gd")


func test_instances_and_lamps_move_with_a_shifted_world() -> void:
	var world := Node3D.new()
	add_node(world)
	var chunk := Node3D.new()
	world.add_child(chunk)
	Kit.add_instances(chunk, [{"kind": "lamp", "position": Vector3(100, 0, -40)}])
	await wait_frames(3)
	var manager: Node3D = tree.get_first_node_in_group("kit_manager")
	var before: Vector3 = manager.call("lamps")[0]
	chunk.position += Vector3(-96, 0, 48)
	manager.call("sync")
	var after: Vector3 = manager.call("lamps")[0]
	assert_true(after.distance_to(before + Vector3(-96, 0, 48)) < 0.01, "the lamp moved along")
	# a chunk loaded after the shift lands where it belongs
	var second := Node3D.new()
	second.position = Vector3(10, 0, 0)
	world.add_child(second)
	Kit.add_instances(second, [{"kind": "lamp", "position": Vector3.ZERO}])
	await wait_frames(2)
	var lamps: PackedVector3Array = manager.call("lamps")
	assert_eq(lamps.size(), 2)
	assert_true(Vector2(lamps[1].x - 10.0, lamps[1].z).length() < 3.0, "new lamp at its chunk")
