class_name RacingLine
extends RefCounted
## Ideal line and target speed per centerline point.
##
## The line is found by relaxing side offsets so that the bends get wider; the
## speeds follow from the radius, then a backward pass adds braking distances.

const EDGE_MARGIN_M: float = 2.0
const RELAX_PASSES: int = 220
## Longer lines are relaxed in blocks of so many points at the same time, each with a margin in which
## its loose ends settle.
const BLOCK: int = 1500
const MARGIN: int = 300
const LONG_POINTS: int = 4000

var path: TrackPath
var offsets := PackedFloat32Array()
var points := PackedVector3Array()
var radii := PackedFloat32Array()


func _init(track_path: TrackPath) -> void:
	path = track_path
	var n: int = path.size()
	offsets.resize(n)
	points = path.points.duplicate()
	var sides := PackedVector3Array()
	sides.resize(n)
	for i in n:
		sides[i] = path.right(path.distance_of(i))
	var limit: float = maxf(0.0, path.width * 0.5 - EDGE_MARGIN_M)
	if n > LONG_POINTS and not path.closed:
		_relax_in_blocks(sides, limit)
	else:
		_relax(sides, limit)
	radii.resize(n)
	for i in n:
		radii[i] = _radius(points[path.wrap_index(i - 3)], points[i], points[path.wrap_index(i + 3)])
		if not path.closed and (i < 3 or i >= n - 3):
			radii[i] = 10000.0


func _relax_in_blocks(sides: PackedVector3Array, limit: float) -> void:
	var n: int = path.size()
	var results: Array[PackedFloat32Array] = []
	results.resize(ceili(float(n) / BLOCK))
	var work := func(number: int) -> void:
		var from: int = maxi(0, number * BLOCK - MARGIN)
		var to: int = mini(n, (number + 1) * BLOCK + MARGIN)
		results[number] = _relaxed(path.points.slice(from, to), sides.slice(from, to), limit).slice(
				number * BLOCK - from, mini(n, (number + 1) * BLOCK) - from)
	var group: int = WorkerThreadPool.add_group_task(work, results.size(), -1, true, "racing line")
	WorkerThreadPool.wait_for_group_task_completion(group)
	offsets.clear()
	for part: PackedFloat32Array in results:
		offsets.append_array(part)
	for i in n:
		points[i] = path.points[i] + sides[i] * offsets[i]


## The same as _relax() for an open piece of line, without touching this object.
static func _relaxed(middle_line: PackedVector3Array, sides: PackedVector3Array, limit: float) -> PackedFloat32Array:
	var n: int = middle_line.size()
	var line: PackedVector3Array = middle_line.duplicate()
	var result := PackedFloat32Array()
	result.resize(n)
	for pass_index in RELAX_PASSES:
		var stride: int = 6 if pass_index < 120 else (3 if pass_index < 180 else 1)
		for i in range(stride, n - stride):
			var wanted: float = ((line[i - stride] + line[i + stride]) * 0.5 - middle_line[i]).dot(sides[i])
			result[i] = clampf(lerpf(result[i], wanted, 0.7), -limit, limit)
			line[i] = middle_line[i] + sides[i] * result[i]
	return result


func _relax(sides: PackedVector3Array, limit: float) -> void:
	var n: int = path.size()
	for pass_index in RELAX_PASSES:
		# Coarse strides first, so that long bends converge.
		var stride: int = 6 if pass_index < 120 else (3 if pass_index < 180 else 1)
		for i in n:
			if not path.closed and (i < stride or i >= n - stride):
				continue
			var middle: Vector3 = (points[path.wrap_index(i - stride)] + points[path.wrap_index(i + stride)]) * 0.5
			var wanted: float = (middle - path.points[i]).dot(sides[i])
			offsets[i] = clampf(lerpf(offsets[i], wanted, 0.7), -limit, limit)
			points[i] = path.points[i] + sides[i] * offsets[i]


## The same line for a path whose world has been moved (see WorldShift).
func belongs_to(other: TrackPath) -> void:
	points = Transform3D(Basis.IDENTITY, path.origin - other.origin) * points
	path = other


## Radius of the circle through three points, seen from above.
static func _radius(a: Vector3, b: Vector3, c: Vector3) -> float:
	var ab := Vector2(b.x - a.x, b.z - a.z)
	var bc := Vector2(c.x - b.x, c.z - b.z)
	var ca := Vector2(a.x - c.x, a.z - c.z)
	var area: float = absf(ab.cross(bc))
	if area < 0.001:
		return 10000.0
	return minf(10000.0, ab.length() * bc.length() * ca.length() / (2.0 * area))


## Target speed (m/s) per point for a car with this grip and braking.
func speeds(top_speed: float, lateral_accel: float, braking: float) -> PackedFloat32Array:
	var n: int = points.size()
	var result := PackedFloat32Array()
	result.resize(n)
	for i in n:
		result[i] = minf(top_speed, sqrt(lateral_accel * radii[i]))
	for pass_index in 2:
		for k in n:
			var i: int = n - 1 - k
			if not path.closed and i == n - 1:
				continue
			var j: int = path.wrap_index(i + 1)
			var gap: float = points[i].distance_to(points[j])
			result[i] = minf(result[i], sqrt(result[j] * result[j] + 2.0 * braking * gap))
	return result


## Seconds a car needs along the line at these speeds, from a standing start.
func time_over(target: PackedFloat32Array, specs: DriveSpecs, start_s: float, metres: float) -> float:
	var s: float = start_s
	var speed: float = 0.0
	var time: float = 0.0
	while s < start_s + metres:
		speed = minf(speed + specs.drive_accel(speed) * 0.1, target[path.segment_at(s + speed * 0.2)])
		s += maxf(speed, 1.0) * 0.1
		time += 0.1
	return time
