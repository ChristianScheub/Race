# Photoreal harbor section (look development)

One 450 m straight of `harbor_night`, built to judge the new photoreal target before the tracks are redone.
It is not wired into the game yet: no collision nodes, no track data.

```sh
GODOT=/path/to/godot PYTHON=/path/with/bpy+numpy+pillow ./run.sh <work dir>
```

Needs network access to polyhaven.com (CC0 sources), Xvfb and a Vulkan driver.
`materials.py` composes textures, `geometry.py` builds the meshes in Blender, `slice.gd` lights and
photographs them in Godot with the Forward+ renderer.
