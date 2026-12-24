#!/usr/bin/env bash
# Runs a Godot export and fails if Godot reports an error or writes nothing
# (Godot can exit with 0 after a failed export).
#   tools/ci/export.sh <preset> <output> <expected file>
set -euo pipefail
cd "$(dirname "$0")/../.."
preset="$1" output="$2" expected="$3"
godot="${GODOT:-godot}"
mkdir -p build "$(dirname "$output")"
touch build/.gdignore
log="build/export.log"
"$godot" --headless --path . --export-release "$preset" "$output" 2>&1 | tee "$log"
if [ ! -s "$expected" ]; then
	echo "::error::export '$preset' did not produce $expected"
	exit 1
fi
