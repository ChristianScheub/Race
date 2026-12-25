#!/usr/bin/env bash
# Hole check of one track. Usage: GODOT=... PROJECT=<imported preview project> holes.sh <out dir> <track id>
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cp "$here/holes.gd" "$PROJECT/"
xvfb-run -a -s "-screen 0 640x360x24" "${GODOT:-godot}" --path "$PROJECT" --rendering-driver vulkan \
  --rendering-method forward_plus --resolution 640x360 -s res://holes.gd -- "$(realpath -m "$1")" "$2" "${3:-2}"
