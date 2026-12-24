class_name CarAudio
extends Node3D
## Engine, tyre, nitro and crash sounds, all synthesised at start-up (no
## recordings). The engine loop is pitched by a simulated rev counter.

const RATE: int = 22050
const GEARS: int = 6
## Firing frequency the engine loop is synthesised at.
const BASE_HZ: float = 70.0

## Read only, 0..1 rev counter, also useful for a HUD.
var rpm: float = 0.2
var gear: int = 1

static var _streams: Dictionary = {}

var _vehicle: Vehicle
var _engine := AudioStreamPlayer3D.new()
var _load := AudioStreamPlayer3D.new()
var _tyres := AudioStreamPlayer3D.new()
var _nitro := AudioStreamPlayer3D.new()
var _crash := AudioStreamPlayer3D.new()


func build(vehicle: Vehicle) -> void:
	_vehicle = vehicle
	name = "Audio"
	if _streams.is_empty():
		_streams = {
			"engine": _engine_loop(0.35), "load": _engine_loop(1.0),
			"tyres": _noise_loop(1.0, 1400.0, 2600.0, 0.5),
			"nitro": _noise_loop(1.0, 500.0, 3500.0, 0.6),
			"crash": _crash_hit(),
		}
	for pair: Array in [[_engine, "engine"], [_load, "load"], [_tyres, "tyres"],
			[_nitro, "nitro"], [_crash, "crash"]]:
		var player: AudioStreamPlayer3D = pair[0]
		player.stream = _streams[pair[1]]
		player.unit_size = 9.0
		player.max_distance = 120.0
		player.volume_db = -80.0
		# The settings screen creates these buses for its volume sliders.
		var bus: String = "Motor" if pair[1] in ["engine", "load"] else "Effects"
		if AudioServer.get_bus_index(bus) >= 0:
			player.bus = bus
		add_child(player)
	_engine.play()
	_load.play()
	_tyres.play()
	_nitro.play()
	vehicle.collided.connect(_on_collided)


func _process(delta: float) -> void:
	if _vehicle == null:
		return
	var speed: float = absf(_vehicle.forward_speed())
	var top: float = maxf(_vehicle.get_specs().top_speed, 1.0)
	var span: float = top / GEARS
	gear = clampi(int(speed / span) + 1, 1, GEARS)
	var within: float = clampf(speed / span - float(gear - 1), 0.0, 1.0)
	var wanted: float = 0.22 + 0.73 * within if gear > 1 else 0.18 + 0.77 * within
	if speed < 2.0:
		# Revving on the spot.
		wanted = 0.18 + 0.5 * _vehicle.throttle_input
	rpm = lerpf(rpm, wanted, 1.0 - exp(-12.0 * delta))
	var pitch: float = 0.55 + rpm * 1.9
	var pull: float = _vehicle.throttle_input if _vehicle.controls_enabled else 0.0
	_engine.pitch_scale = pitch
	_load.pitch_scale = pitch
	_engine.volume_db = linear_to_db(0.45 + 0.25 * rpm)
	_load.volume_db = linear_to_db(maxf(pull * (0.35 + 0.45 * rpm), 0.001))
	var skid: float = 0.0
	for wheel: Vehicle.Wheel in _vehicle.wheels:
		if wheel.skidding and wheel.grounded:
			skid = maxf(skid, clampf(absf(wheel.lateral_speed) / 9.0, 0.25, 1.0))
	_tyres.volume_db = linear_to_db(maxf(skid * 0.5 * clampf(speed / 12.0, 0.0, 1.0), 0.0001))
	_tyres.pitch_scale = 0.85 + 0.3 * skid
	_nitro.volume_db = linear_to_db(0.8 if _vehicle.nitro_active else 0.0001)


func _on_collided(impact: float) -> void:
	_crash.volume_db = linear_to_db(clampf(impact / 10.0, 0.15, 1.0))
	_crash.pitch_scale = randf_range(0.85, 1.15)
	_crash.play()


static func _wav(samples: PackedFloat32Array, looped: bool) -> AudioStreamWAV:
	var bytes := PackedByteArray()
	bytes.resize(samples.size() * 2)
	for i in samples.size():
		bytes.encode_s16(i * 2, int(clampf(samples[i], -1.0, 1.0) * 30000.0))
	var stream := AudioStreamWAV.new()
	stream.format = AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate = RATE
	stream.data = bytes
	if looped:
		stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
		stream.loop_end = samples.size()
	return stream


## Harmonics of the firing frequency plus uneven cylinder pulses. The length is
## a whole number of periods, so the loop has no click.
static func _engine_loop(brightness: float) -> AudioStreamWAV:
	var periods: int = 35
	var count: int = int(round(RATE * periods / BASE_HZ))
	var random := RandomNumberGenerator.new()
	random.seed = 7
	var samples := PackedFloat32Array()
	samples.resize(count)
	var noise: float = 0.0
	for i in count:
		var phase: float = float(i) / count * periods * TAU
		var value: float = 0.55 * sin(phase) + 0.35 * sin(phase * 2.0 + 0.6) \
				+ 0.22 * sin(phase * 0.5) + 0.12 * sin(phase * 0.25 + 1.1)
		for harmonic in range(3, 9):
			value += brightness * 0.5 / harmonic * sin(phase * harmonic + harmonic * 1.7)
		noise = lerpf(noise, random.randf_range(-1.0, 1.0), 0.18)
		value += noise * (0.15 + 0.25 * brightness) * maxf(sin(phase), 0.0)
		samples[i] = tanh(value * (1.0 + brightness)) * 0.5
	return _wav(samples, true)


static func _noise_loop(seconds: float, low_hz: float, high_hz: float, gain: float) -> AudioStreamWAV:
	var count: int = int(RATE * seconds)
	var random := RandomNumberGenerator.new()
	random.seed = 11
	var samples := PackedFloat32Array()
	samples.resize(count)
	var low: float = 0.0
	var high: float = 0.0
	var a_low: float = 1.0 - exp(-TAU * low_hz / RATE)
	var a_high: float = 1.0 - exp(-TAU * high_hz / RATE)
	for i in count:
		var white: float = random.randf_range(-1.0, 1.0)
		high = lerpf(high, white, a_high)
		low = lerpf(low, white, a_low)
		samples[i] = (high - low) * gain
	return _wav(samples, true)


static func _crash_hit() -> AudioStreamWAV:
	var count: int = int(RATE * 0.45)
	var random := RandomNumberGenerator.new()
	random.seed = 3
	var samples := PackedFloat32Array()
	samples.resize(count)
	var low: float = 0.0
	for i in count:
		var t: float = float(i) / RATE
		low = lerpf(low, random.randf_range(-1.0, 1.0), 0.35)
		samples[i] = low * exp(-t * 11.0) + sin(t * TAU * 62.0) * exp(-t * 16.0) * 0.8
	return _wav(samples, false)
