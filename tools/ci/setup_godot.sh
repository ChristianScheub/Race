#!/usr/bin/env bash
# Downloads the pinned Godot build (and export templates) from the official
# godot-builds releases and verifies the checksums.
#   tools/ci/setup_godot.sh [template ...]      e.g. android_release.apk ios.zip
# Puts the binary path into $GITHUB_ENV as GODOT (or prints it).
set -euo pipefail

version="4.8"
base="https://github.com/godotengine/godot-builds/releases/download/${version}-stable"
templates_sha512="1a9f118018565249d83751c9278940b08c1c00bf5c02951a55741a122cefed497fe7178832ec3818b3887f7adab03b0e4f07b0526080325292d2a08679f7e307"

case "$(uname -s)" in
Linux)
	archive="Godot_v${version}-stable_linux.x86_64.zip"
	sha512="3b56f9fe8f0ea24c9af9ed820d6f7897664aef4aa0fba5fa8cfc2ed6022782bba1a7a1ca69b940e680b0e942b3e154c651db1609c9eb9c96f31f2fad8352193b"
	binary="Godot_v${version}-stable_linux.x86_64"
	template_dir="$HOME/.local/share/godot/export_templates/${version}.stable"
	;;
Darwin)
	archive="Godot_v${version}-stable_macos.arm64.zip"
	sha512="3df1db4f3b3ecfaf9d759166e3129881a3cf88e3c2ad9190cbd6d7831c42826aa13aa468e71d83c27368c6fabd0f5689b6902ce3ce350e60a04ac081ae8991b5"
	binary="Godot.app/Contents/MacOS/Godot"
	template_dir="$HOME/Library/Application Support/Godot/export_templates/${version}.stable"
	;;
*)
	echo "unsupported system" >&2
	exit 1
	;;
esac

verify() { # file sha512
	local actual
	actual="$(shasum -a 512 "$1" | cut -d' ' -f1)"
	[ "$actual" = "$2" ] || { echo "checksum mismatch for $1" >&2; exit 1; }
}

fetch() { # url file sha512
	curl --fail --silent --show-error --location --retry 4 --retry-all-errors -o "$2" "$1"
	verify "$2" "$3"
}

work="${GODOT_HOME:-$HOME/godot-ci}"
mkdir -p "$work"
fetch "$base/$archive" "$work/$archive" "$sha512"
unzip -oq "$work/$archive" -d "$work"
rm "$work/$archive"

if [ "$#" -gt 0 ]; then
	tpz="$work/templates.tpz"
	fetch "$base/Godot_v${version}-stable_export_templates.tpz" "$tpz" "$templates_sha512"
	members=("templates/version.txt")
	for name in "$@"; do members+=("templates/$name"); done
	rm -rf "$work/templates"
	unzip -oq "$tpz" "${members[@]}" -d "$work"
	mkdir -p "$template_dir"
	mv "$work"/templates/* "$template_dir/"
	rm "$tpz"
fi

if [ -n "${GITHUB_ENV:-}" ]; then
	echo "GODOT=$work/$binary" >>"$GITHUB_ENV"
else
	echo "$work/$binary"
fi
