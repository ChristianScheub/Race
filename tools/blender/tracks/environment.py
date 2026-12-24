"""Writes <id>_env.tscn (sky, lighting, quality tiers) and the import settings."""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

SCENE_SETTINGS = """[remap]

importer="scene"
importer_version=1
type="PackedScene"

[params]

import_script/path="res://assets/tracks/_import/track_post_import.gd"
gltf/embedded_image_handling=0
"""
TEXTURE_SETTINGS = """[remap]

importer="texture"
type="CompressedTexture2D"

[params]

compress/mode={mode}
compress/normal_map={normal}
mipmaps/generate={mipmaps}
detect_3d/compress_to=0
"""


def settings(path, text):
    if not os.path.exists(path + ".import"):
        with open(path + ".import", "w") as f:
            f.write(text)


def write(track_id):
    out = os.path.join(ROOT, "assets", "tracks", track_id)
    settings(os.path.join(out, track_id + ".glb"), SCENE_SETTINGS)
    for name in os.listdir(os.path.join(out, "tex")):
        if not name.endswith(".import"):
            normal = 1 if "_normal" in name else 0
            settings(os.path.join(out, "tex", name), TEXTURE_SETTINGS.format(mode=2, normal=normal, mipmaps="true"))
    settings(os.path.join(out, "lightmap.png"), TEXTURE_SETTINGS.format(mode=0, normal=0, mipmaps="false"))
    with open(os.path.join(out, "lights.json")) as f:
        lamps = json.load(f)["lamps"]
    nodes = []
    for k, (x, y, z, r, g, b) in enumerate(lamps):
        nodes.append(f"""[node name="Lamp{k:03d}" type="SpotLight3D" parent="Lamps"]
transform = Transform3D(1, 0, 0, 0, 0, 1, 0, -1, 0, {x}, {y}, {z})
light_color = Color({r}, {g}, {b}, 1)
light_energy = 2.5
spot_range = 18.0
spot_angle = 62.0
distance_fade_enabled = true
distance_fade_begin = 55.0
distance_fade_length = 20.0
""")
    tscn = f"""[gd_scene load_steps=6 format=3]

[ext_resource type="Script" path="res://assets/tracks/_import/track_environment.gd" id="1"]
[ext_resource type="Texture2D" path="res://assets/tracks/{track_id}/sky.hdr" id="2"]

[sub_resource type="PanoramaSkyMaterial" id="sky_material"]
panorama = ExtResource("2")
energy_multiplier = 0.26

[sub_resource type="Sky" id="sky"]
sky_material = SubResource("sky_material")
radiance_size = 2

[sub_resource type="Environment" id="environment"]
background_mode = 2
sky = SubResource("sky")
ambient_light_source = 2
ambient_light_color = Color(0.3, 0.4, 0.62, 1)
ambient_light_energy = 0.9
reflected_light_source = 2
tonemap_mode = 3
tonemap_exposure = 1.45
glow_enabled = true
glow_intensity = 0.6
glow_bloom = 0.04
fog_enabled = true
fog_light_color = Color(0.07, 0.09, 0.14, 1)
fog_density = 0.0018
fog_sky_affect = 0.0
adjustment_enabled = true
adjustment_contrast = 1.06
adjustment_saturation = 1.08

[node name="TrackEnvironment" type="Node3D"]
script = ExtResource("1")

[node name="WorldEnvironment" type="WorldEnvironment" parent="."]
environment = SubResource("environment")

[node name="Sun" type="DirectionalLight3D" parent="."]
transform = Transform3D(0.57358, -0.50508, -0.64503, 0, 0.7874, -0.61646, 0.81915, 0.35359, 0.45156, 0, 60, 0)
light_color = Color(0.6, 0.72, 1, 1)
light_energy = 0.45
directional_shadow_mode = 1
directional_shadow_max_distance = 80.0

[node name="Lamps" type="Node3D" parent="."]

""" + "\n".join(nodes)
    with open(os.path.join(out, track_id + "_env.tscn"), "w") as f:
        f.write(tscn)
