#!/usr/bin/env bash
# Rebuilds the generated assets of the look kit.
# Usage: build.sh <download cache> [godot binary]
# Needs python3 with numpy, Pillow, scipy; Godot 4.8; on Linux without a display xvfb and Vulkan.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../.." && pwd)"
cache="$1"
godot="${2:-godot}"
tex="$repo/assets/tracks/_open_road/tex"
raw="$cache/raw"
mkdir -p "$raw" "$tex"

import_textures() {
	"$godot" --headless --path "$repo" --import >/dev/null 2>&1
	python3 -B "$here/imports.py" "$tex"
	"$godot" --headless --path "$repo" --import >/dev/null 2>&1
	# a headless import also rewrites the settings of other packages: put them back
	git -C "$repo" checkout -q -- src assets/tracks/alpine_pass assets/tracks/desert_loop \
		assets/tracks/harbor_night tools/spike 2>/dev/null || true
}

python3 -B "$here/leaves.py" "$cache" "$tex"
python3 -B "$here/textures.py" "$cache" "$tex"
python3 -B "$here/signs.py" "$tex"
import_textures
xvfb-run -a "$godot" --path "$repo" --rendering-method mobile \
	--script "$here/bake_impostors.gd" -- "$raw"
python3 -B "$here/finish.py" "$raw" "$tex"
import_textures
