#!/usr/bin/env bash
# Run by CI on an emulator: the released app and the beta on one phone (see .github/workflows/app.yml).
set -euo pipefail
OLD=io.github.saqlainap.nammatechevents; NEW=$OLD.beta; mkdir -p shots
ver() { adb shell dumpsys package "$1" | grep -m1 versionName | tr -d ' \r'; }
look() {  # open an app, make sure it is still in front and hasn't crashed, take a picture
  adb logcat -c; adb shell am start -W -n "$1/$OLD.MainActivity" >/dev/null; sleep "$3"
  adb exec-out screencap -p > "shots/$2.png"
  adb shell pidof "$1" >/dev/null || { echo "::error::$1 is not running"; exit 1; }
  adb shell dumpsys activity activities | grep -m1 -E 'ResumedActivity' | tee /dev/stderr | grep -q "$1/" || { echo "::error::$1 is not in front"; exit 1; }
  if adb logcat -d | grep -E "FATAL EXCEPTION|ANR in $1"; then echo "::error::$1 crashed"; exit 1; fi
}
adb install released.apk; V1=$(ver $OLD); look $OLD 1-released-before 25
adb install app-beta.apk; look $NEW 2-beta 25
[ "$(ver $OLD)" = "$V1" ] || { echo "::error::installing the beta changed the released app"; exit 1; }
look $OLD 3-released-after 12; look $NEW 4-beta-again 12
adb shell pm list packages | grep nammatechevents | tee shots/packages.txt
[ "$(wc -l < shots/packages.txt)" -eq 2 ]
echo "released: $V1  beta: $(ver $NEW)" | tee -a shots/packages.txt
adb shell input keyevent HOME; sleep 2; adb shell input swipe 540 1900 540 500 200; sleep 3; adb exec-out screencap -p > shots/5-app-drawer.png
adb shell cmd appwidget 2>/dev/null | head -2 || true
adb uninstall $NEW; look $OLD 6-released-after-removing-beta 10
