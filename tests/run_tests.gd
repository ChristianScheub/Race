extends SceneTree
## Test runner without add-ons.
##
##   godot --headless --path . --import      (once after cloning)
##   godot --headless --path . --script res://tests/run_tests.gd [-- <filter>]
##
## Exit code 0 only if at least one test ran and all tests passed.

const TEST_ROOT: String = "res://tests"
const TEST_TIMEOUT_S: float = 60.0


## Collects engine and script errors, which GDScript would otherwise only print
## while the test function silently returns.
class ErrorCollector extends Logger:
	var messages: PackedStringArray = []
	var _mutex := Mutex.new()

	func _log_error(_function: String, file: String, line: int, code: String,
			rationale: String, _editor_notify: bool, error_type: int,
			_backtraces: Array[ScriptBacktrace]) -> void:
		if error_type == ERROR_TYPE_WARNING:
			return
		_mutex.lock()
		messages.append("%s (%s:%d)" % [code if rationale.is_empty() else rationale, file, line])
		_mutex.unlock()

	func take() -> PackedStringArray:
		_mutex.lock()
		var result: PackedStringArray = messages.duplicate()
		messages.clear()
		_mutex.unlock()
		return result


var _collector := ErrorCollector.new()
var _current: String = ""
var _current_started_ms: int = 0
var _passed: int = 0
var _failed: int = 0


func _initialize() -> void:
	OS.add_logger(_collector)
	_run.call_deferred()


## Watchdog: a test that stops in an `await` must not hang the pipeline.
func _process(_delta: float) -> bool:
	if not _current.is_empty() and Time.get_ticks_msec() - _current_started_ms > TEST_TIMEOUT_S * 1000.0:
		printerr("TIMEOUT %s after %d s" % [_current, TEST_TIMEOUT_S])
		for message: String in _collector.take():
			printerr("      " + message)
		quit(1)
	return false


func _run() -> void:
	await process_frame
	var filter: String = ""
	var args: PackedStringArray = OS.get_cmdline_user_args()
	if not args.is_empty():
		filter = args[0]
	_collector.take()
	for path: String in _find_tests(TEST_ROOT):
		if filter.is_empty() or path.contains(filter):
			await _run_file(path)
	print("\n%d passed, %d failed" % [_passed, _failed])
	if _passed + _failed == 0:
		printerr("No tests found.")
	quit(0 if _failed == 0 and _passed > 0 else 1)


func _find_tests(dir: String) -> PackedStringArray:
	var result: PackedStringArray = []
	var files: PackedStringArray = DirAccess.get_files_at(dir)
	files.sort()
	for file: String in files:
		if file.begins_with("test_") and file.ends_with(".gd") and dir != TEST_ROOT:
			result.append(dir.path_join(file))
	var subdirs: PackedStringArray = DirAccess.get_directories_at(dir)
	subdirs.sort()
	for subdir: String in subdirs:
		result.append_array(_find_tests(dir.path_join(subdir)))
	return result


func _run_file(path: String) -> void:
	var script: GDScript = load(path) as GDScript
	var instance: Object = null
	if script != null and script.can_instantiate():
		instance = script.new()
	if not instance is TestCase:
		_report(path, _collector.take() + PackedStringArray(["not a loadable TestCase script"]))
		return
	var test_case: TestCase = instance
	test_case.tree = self
	for method: Dictionary in script.get_script_method_list():
		var method_name: String = method["name"]
		if not method_name.begins_with("test_"):
			continue
		_current = "%s::%s" % [path, method_name]
		_current_started_ms = Time.get_ticks_msec()
		test_case._reset()
		await test_case.before_each()
		await test_case.call(method_name)
		await test_case.after_each()
		test_case._cleanup()
		await process_frame

		var problems: PackedStringArray = test_case._failures.duplicate()
		var engine_errors: PackedStringArray = _collector.take()
		if engine_errors.size() != test_case._expected_errors:
			problems.append("expected %d engine error(s), got %d" % [test_case._expected_errors, engine_errors.size()])
			problems.append_array(engine_errors)
		if test_case._assertions == 0:
			problems.append("test made no assertion")
		_report(_current, problems)
		_current = ""


func _report(name: String, problems: PackedStringArray) -> void:
	if problems.is_empty():
		_passed += 1
		print("ok    " + name)
		return
	_failed += 1
	printerr("FAIL  " + name)
	for problem: String in problems:
		printerr("      " + problem)
