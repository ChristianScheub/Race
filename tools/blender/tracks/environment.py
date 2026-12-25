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


DAY = {"energy_multiplier = 0.17": "energy_multiplier = 0.75",
       "ambient_light_source = 2": "ambient_light_source = 3", "ambient_light_energy = 0.9": "ambient_light_energy = 2.3",
       "tonemap_exposure = 1.35": "tonemap_exposure = 1.25", "tonemap_mode = 3": "tonemap_mode = 4", "glow_intensity = 0.6": "glow_intensity = 0.25",
       "adjustment_contrast = 1.12": "adjustment_contrast = 1.25",
       "fog_light_color = Color(0.07, 0.09, 0.14, 1)": "fog_light_color = Color(0.62, 0.72, 0.85, 1)",
       "fog_density = 0.0018": "fog_density = 0.00008", "adjustment_saturation = 1.22": "adjustment_saturation = 1.0",
       "Color(0.6, 0.72, 1, 1)": "Color(1, 0.9, 0.77, 1)", "light_energy = 0.45": "light_energy = 1.8",
       "directional_shadow_max_distance = 80.0": "directional_shadow_max_distance = 110.0\nshadow_opacity = 0.82",
       # where the sun stands in the sky picture
       "Transform3D(0.79828, 0.38379, -0.46416, -0.00000, 0.77068, 0.63723, 0.60228, -0.50869, 0.61522, 0, 60, 0)":
       "Transform3D(0.55198, 0.30017, -0.77796, -0.00000, 0.93296, 0.35998, 0.83386, -0.19870, 0.51497, 0, 60, 0)"}


def mountains(tscn, track_id):
    """Lays the rendered ranges of panorama.py over the sky photo."""
    a = tscn.index('[sub_resource type="PanoramaSkyMaterial" id="sky_material"]')
    b = tscn.index('[sub_resource type="Sky" id="sky"]')
    energy = tscn[a:b].split("energy_multiplier = ")[1].split()[0]
    tscn = tscn[:a] + f"""[sub_resource type="ShaderMaterial" id="sky_material"]
shader = ExtResource("3")
shader_parameter/photo = ExtResource("2")
shader_parameter/energy = {energy}
shader_parameter/range_a = ExtResource("4")
shader_parameter/range_b = ExtResource("5")

""" + tscn[b:]
    tex = f"res://assets/tracks/{track_id}/tex/mountains"
    return tscn.replace("load_steps=6", "load_steps=9").replace('id="2"]\n', f"""id="2"]
[ext_resource type="Shader" path="res://assets/tracks/_import/shaders/panorama_sky.gdshader" id="3"]
[ext_resource type="Texture2D" path="{tex}_a.webp" id="4"]
[ext_resource type="Texture2D" path="{tex}_b.webp" id="5"]
""", 1)


def day(tscn):
    for night, value in DAY.items():
        assert night in tscn, night
        tscn = tscn.replace(night, value)
    return tscn


SUNSET = {"energy_multiplier = 0.17": "energy_multiplier = 0.4",
          "ambient_light_source = 2": "ambient_light_source = 2", "ambient_light_energy = 0.9": "ambient_light_energy = 1.5",
          "ambient_light_color = Color(0.22, 0.34, 0.66, 1)": "ambient_light_color = Color(0.6, 0.52, 0.68, 1)",
          "background_mode = 2": "background_mode = 2\nsky_rotation = Vector3(0, 5.69, 0)",
          "tonemap_exposure = 1.35": "tonemap_exposure = 1.0", "glow_intensity = 0.6": "glow_intensity = 0.45",
          "fog_light_color = Color(0.07, 0.09, 0.14, 1)": "fog_light_color = Color(0.78, 0.5, 0.36, 1)",
          "fog_density = 0.0018": "fog_density = 0.0005", "Color(0.6, 0.72, 1, 1)": "Color(1, 0.62, 0.32, 1)",
          "light_energy = 0.45": "light_energy = 2.6",
          "Transform3D(0.79828, 0.38379, -0.46416, -0.00000, 0.77068, 0.63723, 0.60228, -0.50869, 0.61522, 0, 60, 0)":
          "Transform3D(0.30700, 0.20903, -0.92847, -0.00000, 0.97558, 0.21964, 0.95171, -0.06743, 0.29951, 0, 60, 0)",
          "adjustment_saturation = 1.22": "adjustment_saturation = 1.02",
          "directional_shadow_max_distance = 80.0": "directional_shadow_max_distance = 150.0"}


def recolour(tscn, table):
    for night, value in table.items():
        assert night in tscn, night
        tscn = tscn.replace(night, value)
    return tscn


def write(track_id):
    out = os.path.join(ROOT, "assets", "tracks", track_id)
    lightmap = os.path.join(out, "lightmap.png")
    settings(os.path.join(out, track_id + ".glb"), SCENE_SETTINGS)
    for name in os.listdir(os.path.join(out, "tex")):
        if not name.endswith(".import"):
            normal = 1 if "_normal" in name else 0
            text = TEXTURE_SETTINGS.format(mode=2, normal=normal, mipmaps="true")
            if name.startswith("asphalt"):  # the surface seen closest: best block format
                text += "compress/high_quality=true\n"
            if name.startswith("mountains"):  # seen 1:1 by the sky shader, best block format
                text = TEXTURE_SETTINGS.format(mode=2, normal=0, mipmaps="false") + "compress/high_quality=true\n"
            settings(os.path.join(out, "tex", name), text)
    if os.path.exists(lightmap):
        settings(lightmap, TEXTURE_SETTINGS.format(mode=0, normal=0, mipmaps="false"))
    if not os.path.exists(lightmap):
        lamps = []
    else:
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
energy_multiplier = 0.17

[sub_resource type="Sky" id="sky"]
sky_material = SubResource("sky_material")
radiance_size = 2

[sub_resource type="Environment" id="environment"]
background_mode = 2
sky = SubResource("sky")
ambient_light_source = 2
ambient_light_color = Color(0.22, 0.34, 0.66, 1)
ambient_light_energy = 0.9
reflected_light_source = 2
tonemap_mode = 3
tonemap_exposure = 1.35
glow_enabled = true
glow_intensity = 0.6
glow_bloom = 0.04
fog_enabled = true
fog_light_color = Color(0.07, 0.09, 0.14, 1)
fog_density = 0.0018
fog_sky_affect = 0.0
adjustment_enabled = true
adjustment_contrast = 1.12
adjustment_saturation = 1.22

[node name="TrackEnvironment" type="Node3D"]
script = ExtResource("1")

[node name="WorldEnvironment" type="WorldEnvironment" parent="."]
environment = SubResource("environment")

[node name="Sun" type="DirectionalLight3D" parent="."]
transform = Transform3D(0.79828, 0.38379, -0.46416, -0.00000, 0.77068, 0.63723, 0.60228, -0.50869, 0.61522, 0, 60, 0)
light_color = Color(0.6, 0.72, 1, 1)
light_energy = 0.45
directional_shadow_mode = 1
directional_shadow_max_distance = 80.0

[node name="Lamps" type="Node3D" parent="."]

""" + "\n".join(nodes)
    if track_id == "alpine_pass":
        tscn = mountains(day(tscn), track_id)
    elif track_id == "desert_loop":
        tscn = recolour(tscn, SUNSET)
    with open(os.path.join(out, track_id + "_env.tscn"), "w") as f:
        f.write(tscn)
