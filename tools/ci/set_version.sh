#!/usr/bin/env bash
# Stamps the build number into project and export settings (CI checkout only).
#   tools/ci/set_version.sh <build number>
set -euo pipefail
cd "$(dirname "$0")/../.."
build="${1:?build number}"
name="0.1.$build"
sed -i.bak -E \
	-e "s|^version/code=.*|version/code=$build|" \
	-e "s|^version/name=.*|version/name=\"$name\"|" \
	-e "s|^application/short_version=.*|application/short_version=\"$name\"|" \
	-e "s|^application/version=.*|application/version=\"$build\"|" \
	export_presets.cfg
sed -i.bak -E "s|^config/version=.*|config/version=\"$name\"|" project.godot
rm export_presets.cfg.bak project.godot.bak
