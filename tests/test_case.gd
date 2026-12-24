class_name TestCase
extends RefCounted
## Base class for tests. Put files in tests/<area>/test_*.gd, extend TestCase
## and add methods named test_*. Test methods may `await`.
##
## A test fails on a failed assertion, on any engine or script error it did not
## announce with expect_errors(), and if it asserts nothing at all.

## The running SceneTree, for tests that need nodes or physics frames.
var tree: SceneTree

var _failures: PackedStringArray = []
var _assertions: int = 0
var _expected_errors: int = 0
var _nodes: Array[Node] = []


## Runs before each test method.
func before_each() -> void:
	pass


## Runs after each test method.
func after_each() -> void:
	pass


## Adds a node to the tree and frees it automatically after the test.
func add_node(node: Node) -> Node:
	_nodes.append(node)
	tree.root.add_child(node)
	return node


func wait_frames(count: int = 1) -> void:
	for i in count:
		await tree.process_frame


func wait_physics_frames(count: int = 1) -> void:
	for i in count:
		await tree.physics_frame


## Announces that the current test provokes exactly `count` engine errors.
func expect_errors(count: int) -> void:
	_expected_errors += count


func fail(message: String) -> void:
	_assertions += 1
	_failures.append(message)


func assert_true(condition: bool, message: String = "") -> void:
	_check(condition, "expected true", message)


func assert_false(condition: bool, message: String = "") -> void:
	_check(not condition, "expected false", message)


func assert_eq(actual: Variant, expected: Variant, message: String = "") -> void:
	_check(typeof(actual) == typeof(expected) and actual == expected,
			"expected %s, got %s" % [var_to_str(expected), var_to_str(actual)], message)


func assert_ne(actual: Variant, unexpected: Variant, message: String = "") -> void:
	_check(actual != unexpected, "did not expect %s" % var_to_str(unexpected), message)


func assert_almost(actual: float, expected: float, tolerance: float = 0.0001,
		message: String = "") -> void:
	_check(absf(actual - expected) <= tolerance,
			"expected %f ± %f, got %f" % [expected, tolerance, actual], message)


func _check(ok: bool, what: String, message: String) -> void:
	_assertions += 1
	if ok:
		return
	var text: String = what if message.is_empty() else "%s: %s" % [message, what]
	for frame: ScriptBacktrace in Engine.capture_script_backtraces():
		for i in frame.get_frame_count():
			if frame.get_frame_file(i) != "res://tests/test_case.gd":
				text += " (%s:%d)" % [frame.get_frame_file(i), frame.get_frame_line(i)]
				break
		break
	_failures.append(text)


func _reset() -> void:
	_failures.clear()
	_assertions = 0
	_expected_errors = 0


func _cleanup() -> void:
	for node: Node in _nodes:
		if is_instance_valid(node):
			node.queue_free()
	_nodes.clear()
