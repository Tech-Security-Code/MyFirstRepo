#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk="${ANDROID_HOME:?Android SDK required}"
tools="$sdk/build-tools/35.0.0"
platform="$sdk/platforms/android-35/android.jar"
mkdir -p build/classes build/dex
cp MainActivity.java build/MainActivity.java
if test -s server.txt; then
    origin="$(cat server.txt)"
    [[ "$origin" =~ ^https://[A-Za-z0-9.-]+$ ]] || exit 1
    curl --fail --max-time 120 --silent --show-error "$origin/health/ready" | grep -q '"ready":true'
    sed -i "s|private static final String SERVER = \"\";|private static final String SERVER = \"$origin\";|" build/MainActivity.java
    grep -F "SERVER = \"$origin\"" build/MainActivity.java
fi
javac --release 8 -classpath "$platform" -d build/classes build/MainActivity.java
jar cf build/mobile.jar -C build/classes .
"$tools/d8" --min-api 26 --lib "$platform" --output build/dex build/mobile.jar
"$tools/aapt2" link -I "$platform" --manifest AndroidManifest.xml -o build/base.apk
zip -j build/base.apk build/dex/classes.dex
"$tools/zipalign" -f 4 build/base.apk build/aligned.apk
export STOREPASS="$(openssl rand -hex 24)"
keytool -genkeypair -alias nexora -keyalg RSA -keysize 3072 -keystore build/test.jks \
 -storepass:env STOREPASS -keypass:env STOREPASS -validity 365 -dname 'CN=Nexora Test'
"$tools/apksigner" sign --ks build/test.jks --ks-pass env:STOREPASS \
 --out build/Nexora-test.apk build/aligned.apk
"$tools/apksigner" verify build/Nexora-test.apk
