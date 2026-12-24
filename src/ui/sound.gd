class_name Sound
extends RefCounted
## Audio buses for the volume sliders and a short interface click.

const BUSES: Dictionary = {"Motor": "volume_engine", "Effects": "volume_effects", "Music": "volume_music"}

static var _click: AudioStreamWAV


static func apply_volumes(profile: Node) -> void:
	for bus: String in BUSES:
		var index: int = AudioServer.get_bus_index(bus)
		if index < 0:
			AudioServer.add_bus()
			index = AudioServer.bus_count - 1
			AudioServer.set_bus_name(index, bus)
		var volume: float = float(profile.setting(BUSES[bus]))
		AudioServer.set_bus_volume_db(index, linear_to_db(maxf(volume, 0.0001)))
		AudioServer.set_bus_mute(index, volume <= 0.001)


static func click_stream() -> AudioStreamWAV:
	if _click == null:
		var rate: int = 22050
		var data := PackedByteArray()
		var samples: int = int(rate * 0.05)
		data.resize(samples * 2)
		for i in samples:
			var t: float = float(i) / rate
			var value: float = sin(TAU * 1500.0 * t) * exp(-t * 110.0) * 0.35
			data.encode_s16(i * 2, int(value * 32767.0))
		_click = AudioStreamWAV.new()
		_click.format = AudioStreamWAV.FORMAT_16_BITS
		_click.mix_rate = rate
		_click.data = data
	return _click
