#!/usr/bin/env bash
# Installs the x86_64 APK in a headless emulator, starts it, waits for the
# start scene and takes a screenshot (GitHub Linux runner with KVM). The
# emulator cannot present Vulkan frames, so this APK uses the OpenGL renderer
# (feature tag "emulator"); the released APK uses Vulkan.
#   tools/ci/emulator_smoke.sh <apk> <output dir>
set -euo pipefail
apk="${1:?apk}" out="${2:?output dir}"
package="io.github.christianscheub.race"
image="system-images;android-34;google_apis;x86_64"
mkdir -p "$out"

sdk_tools="$ANDROID_HOME/cmdline-tools/latest/bin"
echo "downloading the system image"
yes | "$sdk_tools/sdkmanager" --licenses >/dev/null || true
"$sdk_tools/sdkmanager" "platform-tools" "emulator" "$image" >/dev/null
# avdmanager and emulator disagree about the default location on the runners.
export ANDROID_AVD_HOME="$HOME/.android/avd"
mkdir -p "$ANDROID_AVD_HOME"
echo no | "$sdk_tools/avdmanager" create avd --force -n smoke -k "$image" -d pixel_6

step() { echo "[$(date -u +%H:%M:%S)] $*"; }
# Every adb call gets a time limit, so a stuck device cannot hang the job.
adb_bin="$ANDROID_HOME/platform-tools/adb"
adb() { timeout "${ADB_TIMEOUT:-30}" "$adb_bin" "$@"; }
"$ANDROID_HOME/emulator/emulator" -avd smoke -no-window -no-audio -no-boot-anim \
	-no-snapshot -camera-back none -camera-front none -gpu swangle_indirect \
	-memory 3072 >"$out/emulator.log" 2>&1 &
emulator_pid=$!
finish() {
	adb logcat -d >"$out/logcat.txt" 2>/dev/null || true
	adb emu kill >/dev/null 2>&1 || true
	sleep 5
	kill -9 "$emulator_pid" 2>/dev/null || true
	adb kill-server >/dev/null 2>&1 || true
	tail -40 "$out/emulator.log" || true
}
trap finish EXIT

step "waiting for the emulator"
sleep 10
kill -0 "$emulator_pid" 2>/dev/null || { echo "::error::emulator exited right away"; exit 1; }
ADB_TIMEOUT=180 adb wait-for-device
step "waiting for boot"
booted=""
for _ in $(seq 120); do
	booted="$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)"
	[ "$booted" = "1" ] && break
	sleep 3
done
[ "$booted" = "1" ] || { echo "::error::emulator did not boot"; exit 1; }
# Keep system dialogs about immersive mode out of the screenshot.
adb shell settings put secure immersive_mode_confirmations confirmed
step "installing"
ADB_TIMEOUT=240 adb install "$apk"
# The software-rendered emulator sometimes stalls during the first start, so
# try up to three times. A real startup bug fails all of them.
started=""
for attempt in 1 2 3; do
	step "starting the app (attempt $attempt)"
	adb shell am force-stop "$package"
	adb logcat -c
	adb shell monkey -p "$package" -c android.intent.category.LAUNCHER 1
	for _ in $(seq 30); do
		if adb logcat -d -s godot | grep -q "RACE_BOOT_OK"; then
			started=1
			break
		fi
		sleep 3
	done
	[ -n "$started" ] && break
	echo "::warning::no start scene after attempt $attempt"
	adb logcat -d | grep -E "godot|AndroidRuntime|DEBUG   |ActivityManager|ActivityTaskManager|lowmemory|$package" | tail -80 || true
	echo "process: $(adb shell pidof "$package" || echo none)"
	adb shell dumpsys activity activities | grep -E "ResumedActivity" || true
done
[ -n "$started" ] || { echo "::error::start scene did not report RACE_BOOT_OK"; exit 1; }
sleep 15
adb exec-out screencap -p >"$out/emulator.png"
adb logcat -d -s godot | tee "$out/godot.log"
# A plain black 2400x1080 PNG is about 13 kB; the start scene is far larger.
size="$(stat -c %s "$out/emulator.png")"
[ "$size" -gt 30000 ] || { echo "::error::screenshot looks blank ($size bytes)"; exit 1; }
if [ -z "$started" ]; then
	adb logcat -d | grep -iE "godot|AndroidRuntime|DEBUG   |EGL|OpenGL" | tail -80 || true
	echo "::error::start scene did not report RACE_BOOT_OK"
	exit 1
fi
adb shell pidof "$package" >/dev/null || { echo "::error::app is no longer running"; exit 1; }
if grep -E "SCRIPT ERROR|FATAL EXCEPTION" "$out/godot.log"; then
	echo "::error::errors in the app log"
	exit 1
fi
