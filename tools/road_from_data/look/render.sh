#!/usr/bin/env bash
# Renders the test road. Usage: render.sh <out dir> [day|night_rain] [view,view] [godot binary]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$1"
out="$(cd "$1" && pwd)"
xvfb-run -a -s "-screen 0 1600x900x24" "${4:-godot}" --path "$here/../../.." --rendering-method mobile \
	--resolution 1600x900 --script "$here/testscene.gd" -- "$out" "${2:-day}" "${3:-driver,village}" 2>&1 |
	grep -E "STAT|SCRIPT ERROR|SHADER|Parse|ERROR: [A-Z]?[a-z]* " | grep -vi alsa || true
