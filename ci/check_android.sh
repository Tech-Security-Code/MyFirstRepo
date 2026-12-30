#!/bin/bash
set -euo pipefail
export ANDROID_SDK_ROOT=/sdk ANDROID_HOME=/sdk
export ANDROID_USER_HOME=/tmp/android-test
export ANDROID_AVD_HOME=/tmp/android-test/avd
export ANDROID_I_WANT_MY_TCG=yes
export PATH=/sdk/platform-tools:/sdk/emulator:$PATH
mkdir -p "$ANDROID_AVD_HOME/Nexora.avd"
printf 'path=%s/Nexora.avd\ntarget=android-30\n' "$ANDROID_AVD_HOME" > "$ANDROID_AVD_HOME/Nexora.ini"
cat > "$ANDROID_AVD_HOME/Nexora.avd/config.ini" <<'CFG'
AvdId=Nexora
abi.type=x86_64
hw.cpu.arch=x86_64
hw.cpu.ncore=2
hw.lcd.width=480
hw.lcd.height=854
hw.lcd.density=200
hw.gpu.enabled=yes
hw.gpu.mode=swiftshader_indirect
hw.ramSize=2048
hw.audioInput=no
hw.camera.front=none
hw.camera.back=none
hw.sdCard=no
hw.keyboard=yes
image.sysdir.1=system-images/android-30/default/x86_64/
tag.id=default
tag.display=Default
vm.heapSize=256
CFG
adb start-server
emulator -dns-server "$(awk '/nameserver/ { print $2; exit }' /etc/resolv.conf)" -avd Nexora -memory 2048 -no-window -no-snapshot -no-metrics -no-boot-anim -no-audio -gpu swiftshader_indirect -accel off -feature -Vulkan -cores 2 -show-kernel >/tmp/emu-log 2>&1 &
pid=$!
cleanup(){
    tail -n 8 /tmp/emu-log
    kill "$pid" 2>/dev/null || true
}
trap cleanup EXIT
for i in $(seq 1 80); do
    sleep 10
    kill -0 "$pid" || { head -n 30 /tmp/emu-log; exit 1; }
    if [ "$(timeout 8 adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = "1" ]; then break; fi
    echo "Android boot attempt $i" && tail -n 1 /tmp/emu-log
done
adb shell getprop ro.build.version.release
timeout 90 adb install -r /out/Nexora.apk
adb shell pm path ai.nexora.mobile | grep base.apk
adb shell input keyevent 82
timeout 120 adb shell am start -W -n ai.nexora.mobile/.MainActivity
for i in $(seq 1 15); do
    sleep 8
    timeout 40 adb shell uiautomator dump /sdcard/state.xml || continue
    adb exec-out cat /sdcard/state.xml >/tmp/state.xml
    if grep -qi 'Sign in' /tmp/state.xml && grep -qi 'password' /tmp/state.xml && grep -qi 'Nexora' /tmp/state.xml; then
        echo 'APK installed and Android WebView login rendered'
        touch /verified-android
        exit 0
    fi
    grep -o 'text="[^"]*"' /tmp/state.xml | head -n 8 || true
done
adb logcat -d -s AndroidRuntime:E chromium:E | tail -n 22
exit 1
