#!/usr/bin/env bash
# Downloads the pinned Godot build (and export templates) from the official
# godot-builds releases and verifies the checksums.
#   tools/ci/setup_godot.sh [template ...]      e.g. android_release.apk ios.zip
# Puts the binary path into $GITHUB_ENV as GODOT (or prints it).
set -euo pipefail

version="4.7.2"
base="https://github.com/godotengine/godot-builds/releases/download/${version}-stable"
templates_sha512="ca4d71c4d7b81dfc15d1a98baa07534aa95b03fdda78a0075b06672e1648d2e5f40980c9adc28d23e1b92e732ee7bf3461997aa804af74ec2fcd7a93ccb84079"

case "$(uname -s)" in
Linux)
	archive="Godot_v${version}-stable_linux.x86_64.zip"
	sha512="9aa00f7a605200940bce3027a567b782f49bd8e940dd06ae9e987bd65aee1b1467edd56ed84fcdcbdd44354bf613bdbb4e5d2913e925850368e150c59ed54c65"
	binary="Godot_v${version}-stable_linux.x86_64"
	template_dir="$HOME/.local/share/godot/export_templates/${version}.stable"
	;;
Darwin)
	archive="Godot_v${version}-stable_macos.universal.zip"
	sha512="38aa16e5bba2083941fc5b3e54be0089bd4cc35e32415f5b9fd9a8a6a7b9818255d44532ea8ef94b5aef56c4b407c2d634fa4f657e4ebe681ebbf59b7bac69ca"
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
