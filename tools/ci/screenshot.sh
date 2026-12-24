#!/usr/bin/env bash
# Software-rendered screenshot of a scene under Xvfb.
#   tools/ci/screenshot.sh [scene] [out.png] [frames]
# Needs xvfb-run and a software Vulkan driver (Ubuntu: xvfb mesa-vulkan-drivers).
# Without Vulkan, Godot falls back to OpenGL (compatibility renderer).
set -euo pipefail
cd "$(dirname "$0")/../.."
scene="${1:-res://scenes/ui/main.tscn}"
out="$(realpath -m "${2:-build/screenshot.png}")"
frames="${3:-30}"
mkdir -p "$(dirname "$out")" build
touch build/.gdignore
godot="${GODOT:-godot}"
[ -d .godot/imported ] || "$godot" --headless --path . --import >/dev/null
rm -f "$out"
xvfb-run -a -s "-screen 0 1280x720x24" "$godot" --path . --audio-driver Dummy \
	--resolution 1280x720 --script res://tools/ci/screenshot.gd -- "$scene" "$out" "$frames"
test -s "$out"
