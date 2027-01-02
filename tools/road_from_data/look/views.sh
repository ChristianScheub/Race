#!/usr/bin/env bash
# Fixed views of a generated track, with triangle and draw call numbers.
# Usage: views.sh <out dir> <day|day_overcast|night_rain> <levels, e.g. 2 or 0,2> <spot>...
# A spot is "s" (metres along the route) or "s:side:ahead:up:turn" (see track_views.gd).
# Environment: GODOT (default "godot"), TRACK (default b14_sulzbach). Needs xvfb and Vulkan.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$1"
out="$(cd "$1" && pwd)"
shift
xvfb-run -a -s "-screen 0 1600x900x24" "${GODOT:-godot}" --path "$here/../../.." --rendering-method mobile \
	--resolution 1600x900 --script res://tools/road_from_data/look/track_views.gd -- \
	"${TRACK:-b14_sulzbach}" "$out" "$@" 2>&1 | grep -E "STAT|SCRIPT|SHADER|Parse" || true
