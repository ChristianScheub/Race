#!/usr/bin/env bash
# Builds the exported Xcode project without code signing and zips it as an
# unsigned IPA (macOS only).
#   tools/ci/package_ipa.sh <dir with race.xcodeproj> <output.ipa>
set -euo pipefail
project_dir="${1:?project dir}" ipa="${2:?output ipa}"
work="$(mktemp -d)"
xcodebuild -project "$project_dir/race.xcodeproj" -scheme race -configuration Release \
	-sdk iphoneos -destination "generic/platform=iOS" -derivedDataPath "$work/derived" \
	CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO CODE_SIGN_IDENTITY="" \
	-quiet build
app="$work/derived/Build/Products/Release-iphoneos/race.app"
test -d "$app"
mkdir -p "$work/Payload" "$(dirname "$ipa")"
cp -R "$app" "$work/Payload/"
ipa="$(cd "$(dirname "$ipa")" && pwd)/$(basename "$ipa")"
rm -f "$ipa"
(cd "$work" && zip -qry "$ipa" Payload)

# Check what ended up in the package.
binary="$app/$(/usr/libexec/PlistBuddy -c 'Print :CFBundleExecutable' "$app/Info.plist")"
lipo -info "$binary"
lipo -archs "$binary" | grep -qx arm64
for key in CFBundleIdentifier CFBundleShortVersionString CFBundleVersion MinimumOSVersion; do
	echo "$key: $(/usr/libexec/PlistBuddy -c "Print :$key" "$app/Info.plist")"
done
ls "$app"/*.pck
unzip -tq "$ipa"
ls -l "$ipa"
