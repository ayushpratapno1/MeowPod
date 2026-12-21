#!/usr/bin/env bash
# Run from companion/ in a disposable checkout. Never use a production key.
set -euo pipefail
: "${ANDROID_HOME:?Set ANDROID_HOME to the SDK directory}"
export NODE_ENV=production
npx --no-install expo prebuild --platform android --no-install --clean
keydir="$(mktemp -d)"
trap 'rm -rf "$keydir"' EXIT
password="$(openssl rand -hex 24)"
keytool -genkeypair -keystore "$keydir/test.jks" -storepass "$password" \
  -keypass "$password" -alias beta -keyalg RSA -keysize 3072 -validity 365 \
  -dname 'CN=MeowPod Disposable Test Build' -noprompt
(
  cd android
  ./gradlew --no-daemon --max-workers=2 :app:assembleRelease \
    -PreactNativeArchitectures=arm64-v8a,armeabi-v7a \
    -Pandroid.enableMinifyInReleaseBuilds=false \
    -Pandroid.injected.signing.store.file="$keydir/test.jks" \
    -Pandroid.injected.signing.store.password="$password" \
    -Pandroid.injected.signing.key.alias=beta \
    -Pandroid.injected.signing.key.password="$password"
)
tools="$ANDROID_HOME/build-tools/37.0.0"
version="$(node -p 'require("./app.json").expo.version')"
name="MeowPod-$version-beta.apk"
mkdir -p dist-apk
cp android/app/build/outputs/apk/release/app-release.apk "dist-apk/$name"
cd dist-apk
"$tools/apksigner" verify --print-certs "$name"
"$tools/aapt" dump badging "$name" | grep "^package: name='com.meowpod.companion'"
unzip -Z1 "$name" | grep -Fx 'assets/index.android.bundle'
sha256sum "$name" | tee "$name.sha256"
