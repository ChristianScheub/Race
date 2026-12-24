#!/usr/bin/env bash
# Imports the track into a throwaway project and photographs it.
# Usage: GODOT=/path/to/godot preview.sh <out dir> [mobile|forward_plus] [low|medium|high] [track id] [view ...]
# Needs Xvfb and a Vulkan driver (software is fine: apt-get install mesa-vulkan-drivers).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../.." && pwd)"
godot="${GODOT:-godot}"
out="$(mkdir -p "$1" && cd "$1" && pwd)"
method="${2:-mobile}"
quality="${3:-high}"
track="${4:-harbor_night}"
shift $(($# > 4 ? 4 : $#))
proj="${PROJECT:-$(mktemp -d)}"
mkdir -p "$proj/assets" "$proj/data"
cp -r "$repo/assets/tracks" "$proj/assets/"
cp -r "$repo/assets/cars" "$proj/assets/"
cp -r "$repo/data/tracks" "$proj/data/"
cp "$here/preview.gd" "$proj/"
printf 'config_version=5\n[application]\nconfig/name="preview"\n[rendering]\nrenderer/rendering_method="mobile"\ntextures/vram_compression/import_etc2_astc=true\nanti_aliasing/quality/msaa_3d=1\n' > "$proj/project.godot"
"$godot" --headless --path "$proj" --import
# keep the import settings and uids that Godot wrote, so the repo stays stable
(cd "$proj" && find assets/tracks -name '*.import' -o -name '*.uid') | while read -r f; do cp "$proj/$f" "$repo/$f"; done
res="${RES:-1920x1080}"
xvfb-run -a -s "-screen 0 ${res}x24" "$godot" --path "$proj" --rendering-driver vulkan --rendering-method "$method" \
  --resolution "$res" -s res://preview.gd -- "$out/$track-$method-$quality" "$quality" "$track" "$@"
