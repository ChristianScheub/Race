#!/usr/bin/env bash
# Creates the Android test signing key unless the Actions cache already
# restored one. The key never enters the repository. The password only has to
# satisfy the tools: whoever can read the file can use the key anyway.
#   tools/ci/android_keystore.sh <keystore path>
set -euo pipefail
keystore="${1:?keystore path}"
if [ -s "$keystore" ]; then
	echo "using the cached test key"
else
	mkdir -p "$(dirname "$keystore")"
	keytool -genkeypair -keystore "$keystore" -storepass android -keypass android \
		-alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 \
		-dname "CN=Race Test Build"
	echo "::notice::a new Android test key was generated; an APK signed with an older key must be uninstalled first"
fi
keytool -list -keystore "$keystore" -storepass android
