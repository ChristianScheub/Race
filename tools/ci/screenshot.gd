extends SceneTree
## Renders a scene and saves one frame. Start it through screenshot.sh.
##   godot --path . --script res://tools/ci/screenshot.gd -- <scene> <out.png> [frames]


func _initialize() -> void:
	_capture.call_deferred()


func _capture() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	if args.size() < 2:
		printerr("usage: -- <res://scene.tscn> <out.png> [frames]")
		quit(2)
		return
	var frames: int = int(args[2]) if args.size() > 2 else 30
	var packed: PackedScene = load(args[0]) as PackedScene
	if packed == null:
		printerr("cannot load scene " + args[0])
		quit(1)
		return
	root.add_child(packed.instantiate())
	for i in frames:
		await process_frame
	await RenderingServer.frame_post_draw
	var image: Image = root.get_texture().get_image()
	var error: Error = image.save_png(args[1])
	if error != OK:
		printerr("cannot write %s: %s" % [args[1], error_string(error)])
	else:
		print("saved %s (%dx%d, %s)" % [args[1], image.get_width(), image.get_height(),
				RenderingServer.get_current_rendering_method()])
	quit(0 if error == OK else 1)
