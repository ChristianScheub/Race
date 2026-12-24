"""Sky panorama, lighting scene and Godot import settings for each track."""
import os

import numpy as np
from PIL import Image

import textures as tx
from common import ROOT

SETUPS = {
    "harbor_night": dict(
        sky=dict(top="#030512", horizon="#2a1c47", ground="#07080d", sun_dir=(-0.5, 0.45, -0.75),
                 sun_col="#dfe8ff", halo="#1c2748", stars=900, clouds=0.35, cloud_col="#32264f", sun_size=0.022),
        sun_dir=(-0.5, 0.65, -0.6), sun="#9db4ff", sun_energy=0.45, shadows=False, specular=0.12,
        ambient="#56679c", ambient_energy=1.0, ambient_from_sky=False,
        fog="#1b1836", fog_density=0.0016, glow=0.9, exposure=1.1),
    "alpine_pass": dict(
        sky=dict(top="#2f6fc4", horizon="#c4dcf2", ground="#55604a", sun_dir=(0.55, 0.6, -0.35),
                 sun_col="#fffbe8", halo="#554f38", clouds=0.85, cloud_col="#ffffff"),
        sun_dir=(0.55, 0.6, -0.35), sun="#fff1d6", sun_energy=1.25, shadows=True,
        ambient="#a9c4e8", ambient_energy=0.65, ambient_from_sky=False,
        fog="#b9d2ea", fog_density=0.00045, glow=0.3, exposure=1.0),
    "desert_loop": dict(
        sky=dict(top="#2b2f6e", horizon="#ff9a4d", ground="#6b4030", sun_dir=(-0.35, 0.16, -0.92),
                 sun_col="#fff0b8", halo="#c25a20", clouds=0.6, cloud_col="#c9507a", sun_size=0.04),
        sun_dir=(-0.55, 0.32, -0.7), sun="#ffb072", sun_energy=1.45, shadows=True,
        ambient="#a878a0", ambient_energy=0.75, ambient_from_sky=False,
        fog="#e8946a", fog_density=0.0006, glow=0.5, exposure=1.0),
}


def colour(h, alpha=1.0):
    r, g, b = tx.rgb(h)
    return f"Color({r:.4f}, {g:.4f}, {b:.4f}, {alpha})"


def sun_transform(direction):
    z = np.array(direction, float)
    z /= np.linalg.norm(z)
    x = np.cross([0, 1, 0], z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    rows = [x[0], y[0], z[0], x[1], y[1], z[1], x[2], y[2], z[2]]
    return "Transform3D(" + ", ".join(f"{v:.5f}" for v in rows) + ", 0, 60, 0)"


def write(track_id):
    cfg = SETUPS[track_id]
    out = os.path.join(ROOT, "assets", "tracks", track_id)
    Image.fromarray((tx.sky(**cfg["sky"]) * 255).astype(np.uint8)).save(os.path.join(out, "sky.png"), optimize=True)
    tscn = f"""[gd_scene load_steps=5 format=3]

[ext_resource type="Texture2D" path="res://assets/tracks/{track_id}/sky.png" id="1"]

[sub_resource type="PanoramaSkyMaterial" id="sky_material"]
panorama = ExtResource("1")

[sub_resource type="Sky" id="sky"]
sky_material = SubResource("sky_material")
radiance_size = 2

[sub_resource type="Environment" id="environment"]
background_mode = 2
sky = SubResource("sky")
ambient_light_source = {3 if cfg['ambient_from_sky'] else 2}
ambient_light_color = {colour(cfg['ambient'])}
ambient_light_energy = {cfg['ambient_energy']}
reflected_light_source = 2
tonemap_mode = 2
tonemap_exposure = {cfg['exposure']}
glow_enabled = true
glow_intensity = {cfg['glow']}
glow_bloom = 0.05
fog_enabled = true
fog_light_color = {colour(cfg['fog'])}
fog_density = {cfg['fog_density']}
fog_sky_affect = 0.0

[node name="TrackEnvironment" type="Node3D"]

[node name="WorldEnvironment" type="WorldEnvironment" parent="."]
environment = SubResource("environment")

[node name="Sun" type="DirectionalLight3D" parent="."]
transform = {sun_transform(cfg['sun_dir'])}
light_color = {colour(cfg['sun'])}
light_energy = {cfg['sun_energy']}
light_specular = {cfg.get('specular', 0.5)}
shadow_enabled = {'true' if cfg['shadows'] else 'false'}
directional_shadow_mode = 1
directional_shadow_max_distance = 90.0
"""
    with open(os.path.join(out, track_id + "_env.tscn"), "w") as f:
        f.write(tscn)
    settings = os.path.join(out, track_id + ".glb.import")
    if not os.path.exists(settings):
        with open(settings, "w") as f:
            f.write("""[remap]

importer="scene"
importer_version=1
type="PackedScene"

[params]

import_script/path="res://assets/tracks/_import/track_post_import.gd"
gltf/embedded_image_handling=2
""")
