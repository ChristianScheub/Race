#!/usr/bin/env bash
# Installs the x86_64 APK in a headless emulator, starts it, waits for the
# start scene and takes a screenshot (GitHub Linux runner with KVM). It runs
# the same Vulkan renderer as the released APK.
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
# A fresh system still handles the installation in the background and may then
# reopen a running app, which ends a Godot app. Let it finish first.
step "waiting until the system is idle"
ADB_TIMEOUT=90 adb shell am wait-for-broadcast-idle >/dev/null 2>&1 || echo "still busy, going on"
# The software-rendered emulator sometimes stalls during the first start, so
# try up to three times. A real startup bug fails all of them.
start_app() {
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
}
start_app
# The software-rendered emulator delivers frames slowly and sometimes stalls
# ("Timeout when waiting for the Qsri fence"), so one picture at a fixed time
# can be black although the app draws. Take pictures until one has content; a
# plain black 2400x1080 PNG is about 13 kB, the menu is far larger.
sleep 15
# Reopened by the system (see above) and not crashed: start once more. Without
# that message, or with a crash signal, the checks below fail as before. The log
# goes through a file: "logcat | grep -q" can report a match as an error.
reopened() {
	adb shell pidof "$package" >/dev/null && return 1
	adb logcat -d -b all >"$out/reopened.txt" || return 1
	grep -qE "FATAL EXCEPTION|Fatal signal|ANR in $package" "$out/reopened.txt" && return 1
	grep -q "wm_relaunch_resume_activity.*$package" "$out/reopened.txt"
}
if reopened; then
	echo "::warning::the system reopened the app, which ended it; starting it again"
	start_app
	sleep 15
fi
size=0
for _ in $(seq 12); do
	adb exec-out screencap -p >"$out/emulator.png"
	size="$(stat -c %s "$out/emulator.png")"
	[ "$size" -gt 30000 ] && break
	step "picture still blank ($size bytes)"
	sleep 10
done
[ "$size" -gt 30000 ] || { echo "::error::the screen stayed blank ($size bytes)"; exit 1; }

# Drive a race through the menus: "Rennen", then "Start". This APK renders
# with the cheapest settings (feature "ci_lowgfx"); the player's APK does not.
# Positions are for the 2400x1080 screen of the device profile.
seen() { adb logcat -d -s godot | grep -q "$1"; }
# Where the app stood when the system called it stuck: its own messages, the
# reason the system gives, and the stacks of the main and the drawing thread.
where_it_stands() {
	echo "messages of the app:"
	adb logcat -d -s godot | grep -E "RACE_|ERROR" | tail -30 || true
	echo "what the system says:"
	adb logcat -d -s ActivityManager | grep -A 14 "ANR in" | head -40 || true
	# The system image lets adb read the traces; a released phone would not.
	adb root >/dev/null 2>&1 || true
	ADB_TIMEOUT=60 adb wait-for-device || true
	adb shell 'cat /data/anr/anr_*' >"$out/anr.txt" 2>/dev/null || true
	echo "stacks:"
	main_threads "$out/anr.txt" | cut -c1-200 | head -160 || true
}
# Threads are blocks between empty lines that begin with the quoted name.
main_threads() { awk 'BEGIN { RS = ""; ORS = "\n\n" } /^"(main|VkThread|GLThread|Thread-)/' "$1"; }
# A crash or "app not responding" is always a failure.
healthy() {
	if adb logcat -d | grep -E "FATAL EXCEPTION|Fatal signal|ANR in $package" | head -5 | grep .; then
		where_it_stands
		echo "::error::the app crashed or stopped responding"
		exit 1
	fi
	if ! adb shell pidof "$package" >/dev/null; then
		# Without this the log does not tell a crash from a kill for lack of memory.
		echo "last messages about the app:"
		adb logcat -d -b all | grep -E "$package|lowmemorykiller|lmkd|Fatal signal|DEBUG   |RACE_" | grep -v "netd\|Finsky" | tail -60 || true
		adb shell cat /proc/meminfo | head -5 || true
		echo "::error::app is no longer running"
		exit 1
	fi
}
wait_for() { # marker, polls of 5 s
	for _ in $(seq "$2"); do
		if seen "$1"; then return 0; fi
		healthy
		sleep 5
	done
	return 1
}
fail() {
	adb exec-out screencap -p >"$out/race.png" || true
	adb logcat -d -s godot | tail -40
	echo "::error::$1"
	exit 1
}
step "quick race"
adb exec-out screencap -p >"$out/quick_race.png"
# "Rennen" on the main menu and "Start" on the next screen share the bottom right
# corner. The software emulator can stall for half a minute (first frame of the
# showroom) and swallow a tap, so tap until the app says it is loading.
asked=""
for attempt in $(seq 10); do
	step "tapping bottom right ($attempt)"
	adb shell input tap 2088 940
	for _ in $(seq 6); do
		if seen RACE_LOADING || seen RACE_LOADED; then
			asked=1
			break
		fi
		healthy
		sleep 5
	done
	[ -n "$asked" ] && break
done
[ -n "$asked" ] || fail "the menu never started a race (no RACE_LOADING)"
wait_for RACE_LOADED 60 || fail "the race did not load (RACE_LOADED)"
step "race loaded, waiting for the start"
wait_for RACE_GO 60 || fail "the race did not start (RACE_GO)"
# Throttle is manual by default: holding the throttle button moves the car and
# proves that touches arrive. Repeat until both are seen.
for round in $(seq 8); do
	step "holding the throttle ($round)"
	ADB_TIMEOUT=60 adb shell input swipe 2232 912 2232 912 20000 || true
	healthy
	if seen RACE_TOUCH_OK && seen RACE_DRIVE_OK; then break; fi
done
adb exec-out screencap -p >"$out/race.png"
adb logcat -d -s godot | grep -E "RACE_" || true
seen RACE_DRIVE_OK || fail "the car never moved (RACE_DRIVE_OK)"
seen RACE_TOUCH_OK || fail "touching a driving button had no effect (RACE_TOUCH_OK)"
healthy
adb logcat -d -s godot | tee "$out/godot.log"
if grep -E "SCRIPT ERROR|FATAL EXCEPTION" "$out/godot.log"; then
	echo "::error::errors in the app log"
	exit 1
fi
