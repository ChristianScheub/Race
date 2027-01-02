#!/usr/bin/env bash
# Runs the content of a finished APK on this machine and checks that every track is really in it:
# tests in the project cannot see what the export drops.
#   tools/ci/check_export.sh <apk> [track id ...]
set -euo pipefail
apk="$1"
shift
here="$(cd "$(dirname "$0")" && pwd)"
godot="${GODOT:-godot}"
unpacked="$(mktemp -d)"
trap 'rm -rf "$unpacked"' EXIT
unzip -q "$apk" 'assets/*' -d "$unpacked"
log="$unpacked/check.log"
timeout 600 "$godot" --headless --path "$unpacked/assets" -s "$here/check_export.gd" -- "$@" 2>&1 | tee "$log"
if grep -qE "SCRIPT ERROR|FAIL" "$log" || ! grep -q "^ok " "$log"; then
	echo "::error::the exported game lacks parts of a track"
	exit 1
fi
