class_name TrackPath
extends RefCounted
## The centerline as a measurable path: distance along it, side offset, bends.

var points := PackedVector3Array()
var closed: bool = true
var width: float = 12.0
var length: float = 0.0

## Track coordinates of the world's origin. Zero, except on long tracks, where the world is moved
## back to the player now and then (see WorldShift): `points` are always world positions.
var origin := Vector3.ZERO

var _at := PackedFloat32Array()
var _fixed := PackedVector3Array()


func _init(centerline: PackedVector3Array, is_closed: bool, road_width: float = 12.0) -> void:
	points = centerline.duplicate()
	closed = is_closed
	width = road_width
	if closed and points.size() > 2 and points[0].distance_to(points[points.size() - 1]) < 0.5:
		points.remove_at(points.size() - 1)
	_at.resize(points.size())
	for i in points.size():
		if i > 0:
			length += points[i].distance_to(points[i - 1])
		_at[i] = length
	if closed:
		length += points[0].distance_to(points[points.size() - 1])


static func from_track(track: Dictionary) -> TrackPath:
	var line := PackedVector3Array()
	for p: Array in track["centerline"]:
		line.append(Vector3(p[0], p[1], p[2]))
	return TrackPath.new(line, track["type"] != "sprint", float(track["road_width_m"]))


## Counts from the original points, so that no rounding adds up.
func move_origin(to: Vector3) -> void:
	if _fixed.is_empty():
		_fixed = points.duplicate()
	origin = to
	points = Transform3D(Basis.IDENTITY, -to) * _fixed


func size() -> int:
	return points.size()


func distance_of(index: int) -> float:
	return _at[clampi(index, 0, points.size() - 1)]


func wrap_index(index: int) -> int:
	if closed:
		return posmod(index, points.size())
	return clampi(index, 0, points.size() - 1)


## Index of the segment that contains distance `s`.
func segment_at(s: float) -> int:
	s = fposmod(s, length) if closed else clampf(s, 0.0, length)
	return maxi(0, _at.bsearch(s, false) - 1)


func sample(s: float) -> Vector3:
	s = fposmod(s, length) if closed else clampf(s, 0.0, length)
	var i: int = segment_at(s)
	var a: Vector3 = points[i]
	var b: Vector3 = points[wrap_index(i + 1)]
	var span: float = a.distance_to(b)
	return a if span <= 0.0 else a.lerp(b, clampf((s - _at[i]) / span, 0.0, 1.0))


func direction(s: float) -> Vector3:
	var ahead: Vector3 = sample(s + 3.0) - sample(s - 3.0)
	return Vector3.FORWARD if ahead.length_squared() < 0.0001 else ahead.normalized()


## Unit vector to the right of the driving direction.
func right(s: float) -> Vector3:
	return direction(s).cross(Vector3.UP).normalized()


## Nearest place on the path. With `hint` >= 0 only segments near it are
## searched, which is cheap and does not jump to a neighbouring part of the
## track. Returns s (distance), lateral (positive = right), index, distance.
func project(position: Vector3, hint: int = -1, window: int = 8) -> Dictionary:
	var best: float = INF
	var best_s: float = 0.0
	var best_i: int = 0
	var best_lateral: float = 0.0
	var first: int = 0 if hint < 0 else hint - window
	var last: int = points.size() - 1 if hint < 0 else hint + window
	for k in range(first, last + 1):
		var i: int = wrap_index(k)
		if not closed and i >= points.size() - 1:
			continue
		var a: Vector3 = points[i]
		var b: Vector3 = points[wrap_index(i + 1)]
		var ab: Vector3 = b - a
		var t: float = clampf((position - a).dot(ab) / maxf(ab.length_squared(), 0.0001), 0.0, 1.0)
		var on: Vector3 = a + ab * t
		var d: float = position.distance_squared_to(on)
		if d < best:
			best = d
			best_i = i
			best_s = _at[i] + ab.length() * t
			best_lateral = (position - on).dot(ab.cross(Vector3.UP).normalized())
	return {"s": best_s, "lateral": best_lateral, "index": best_i, "distance": sqrt(best)}
