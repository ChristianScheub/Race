#!/usr/bin/env bash
# Imports the tracks into a throwaway Godot project and renders the preview pictures.
# Usage: GODOT=/path/to/godot preview.sh [track_id ...]
# Needs Xvfb and a Vulkan driver (software is fine: apt-get install mesa-vulkan-drivers).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../.." && pwd)"
godot="${GODOT:-godot}"
proj="$(mktemp -d)"
trap 'rm -rf "$proj"' EXIT
mkdir -p "$proj/assets" "$proj/data" "$repo/docs/previews/tracks"
cp -r "$repo/assets/tracks" "$proj/assets/"
cp -r "$repo/data/tracks" "$proj/data/"
cp "$here/preview.gd" "$proj/"
printf 'config_version=5\n[application]\nconfig/name="track preview"\n[rendering]\nrenderer/rendering_method="mobile"\ntextures/vram_compression/import_etc2_astc=true\nanti_aliasing/quality/msaa_3d=1\n' > "$proj/project.godot"
"$godot" --headless --path "$proj" --import
# keep the import settings (and uids) that Godot wrote, so the repo stays stable
for f in "$proj"/assets/tracks/*/*.import; do cp "$f" "$repo/${f#"$proj"/}"; done
tracks=("$@")
[ ${#tracks[@]} -gt 0 ] || tracks=(harbor_night alpine_pass desert_loop)
xvfb-run -a -s "-screen 0 1280x720x24" "$godot" --path "$proj" --rendering-driver vulkan --rendering-method mobile \
  --resolution 1280x720 -s res://preview.gd -- "$repo/docs/previews/tracks" "${tracks[@]}"
