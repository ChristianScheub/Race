#!/usr/bin/env bash
# Tells Godot where the Android SDK and the JDK are (needs ANDROID_HOME and
# JAVA_HOME, both preset on GitHub runners).
set -euo pipefail
: "${ANDROID_HOME:?}" "${JAVA_HOME:?}"
config="${XDG_CONFIG_HOME:-$HOME/.config}/godot"
mkdir -p "$config"
cat >"$config/editor_settings-4.7.tres" <<SETTINGS
[gd_resource type="EditorSettings" format=3]

[resource]
export/android/android_sdk_path = "$ANDROID_HOME"
export/android/java_sdk_path = "$JAVA_HOME"
SETTINGS
