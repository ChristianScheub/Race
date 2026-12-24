#!/usr/bin/env bash
# Builds the photoreal harbor section and renders it in Godot (Forward+).
# Usage: GODOT=/path/to/godot PYTHON=/path/with/bpy run.sh <work dir> [output prefix]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
work="$(mkdir -p "$1" && cd "$1" && pwd)"
out="${2:-$work/shot}"
py="${PYTHON:-python3}"
"$py" -I "$here/fetch_ph.py" "$work/ph"
[ -f "$work/textures/noise.jpg" ] || "$py" "$here/materials.py" "$work/ph" "$work/textures"
"$py" "$here/geometry.py" "$work" | grep triangles
cp "$here"/*.gdshader "$here/slice.gd" "$work/"
printf 'config_version=5\n[application]\nconfig/name="slice"\n[rendering]\nrenderer/rendering_method="forward_plus"\nlights_and_shadows/positional_shadow/atlas_size=4096\n' > "$work/project.godot"
export SKY_YAW="${SKY_YAW:-0}" SKY_ENERGY="${SKY_ENERGY:-0.22}"
xvfb-run -a -s "-screen 0 1920x1080x24" "${GODOT:-godot}" --path "$work" --rendering-driver vulkan \
  --resolution 1920x1080 -s res://slice.gd -- "$work" "$work/ph/sky.hdr" "$out"
