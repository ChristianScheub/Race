#!/usr/bin/env bash
# Imports the project and runs all tests.
set -euo pipefail
cd "$(dirname "$0")/../.."
godot="${GODOT:-godot}"
"$godot" --headless --path . --import
"$godot" --headless --path . --script res://tests/run_tests.gd
