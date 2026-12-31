#!/usr/bin/env bash
# Run from companion/ in a disposable checkout. Signing is a separate step.
set -euo pipefail
: "${ANDROID_HOME:?Set ANDROID_HOME to the SDK directory}"
export NODE_ENV=production
node <<'JS'
const fs = require('node:fs');
const data = JSON.parse(fs.readFileSync('app.json','utf8'));
const run = Number(process.env.GITHUB_RUN_NUMBER);
const attempt = Number(process.env.GITHUB_RUN_ATTEMPT);
if (!Number.isInteger(run) || run < 1 || !Number.isInteger(attempt) || attempt < 1 || attempt >= 100)
  throw Error('Expected GitHub run and attempt numbers');
data.expo.android.versionCode += run * 100 + attempt;
fs.writeFileSync('app.json', JSON.stringify(data, null, 2));
JS
npx --no-install expo prebuild --platform android --no-install --clean
# Expo's generated release variant normally uses a debug signer. Remove it.
sed -i '/signingConfig signingConfigs.debug/d' android/app/build.gradle
(
  cd android
  ./gradlew --no-daemon --max-workers=2 :meow-media:testReleaseUnitTest :app:assembleRelease \
    -PreactNativeArchitectures=arm64-v8a,armeabi-v7a \
    -Pandroid.enableMinifyInReleaseBuilds=false
)
src=android/app/build/outputs/apk/release/app-release-unsigned.apk
tools="$ANDROID_HOME/build-tools/37.0.0"
"$tools/zipalign" -c -P 16 4 "$src"
"$tools/aapt" dump badging "$src" | grep "^package: name='com.meowpod.companion'"
unzip -Z1 "$src" | grep -Fx 'assets/index.android.bundle'
