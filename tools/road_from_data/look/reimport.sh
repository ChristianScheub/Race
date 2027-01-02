#!/usr/bin/env bash
# Imports the project after kit files changed. Usage: reimport.sh [godot binary]
# A headless import also rewrites .import files of other packages: they are put back, so commit or
# stash your own changes to those folders first.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../.." && pwd)"
godot="${1:-godot}"
python3 "$here/imports.py" "$repo/assets/tracks/_open_road/tex"
"$godot" --headless --path "$repo" --import >/dev/null 2>&1
git -C "$repo" checkout -q -- src tools/spike assets/tracks/alpine_pass assets/tracks/desert_loop \
	assets/tracks/harbor_night assets/tracks/b14_sulzbach
