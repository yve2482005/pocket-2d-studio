# Build the Android APK

## Why the APK cannot be compiled on the phone itself
Buildozer/python-for-android cross-compiles CPython, Kivy, Pillow and
Pyjnius with the Android NDK and Gradle. That toolchain needs a Linux
host with several GB of SDK/NDK; it does not run inside Android. The
finished APK, however, runs fully offline on the phone.

## Free route: GitHub Actions (phone-only friendly)
This repo includes `.github/workflows/build-apk.yml` using the official
`kivy/buildozer` Docker image on a free GitHub-hosted Linux runner.

1. Create a free GitHub account (mobile browser/app is fine).
2. Create a repository and upload this project (GitHub web upload or
   `git push` from any computer; the ZIP contents are the repo root).
3. Open the repo -> Actions tab -> "Build Android APK" -> Run workflow.
4. Wait for the run to finish (first build is the slowest; caching is on).
5. Open the finished run -> Artifacts -> download
   `pocket-2d-studio-debug-apk` to the phone.
6. Unzip, tap the APK, allow "install unknown apps" for your browser/
   file manager, install, and run docs/DEVICE_TEST_CHECKLIST.md.

Notes:
- Public repos get free Actions minutes; private repos have a free
  monthly allowance. No paid service is required.
- A debug APK is for your own device testing. A Play Store release
  needs a signed release build (`buildozer android release`) and a
  developer account — out of scope for device integration.

## Local route (any Linux machine/VM)
```bash
pip install buildozer
buildozer android debug
adb install bin/*.apk
```

## What gets packaged
- Python app + Kivy + Pillow + Pyjnius (buildozer.spec requirements)
- Java helpers from `src/android/java` via `android.add_src`:
  PocketEncoder (MediaCodec H.264/AAC + muxer + decode + probe) and
  PocketStorage (MediaStore/SAF)
- Permissions: READ_MEDIA_IMAGES/AUDIO only (import); export needs none
  on Android 10+ (MediaStore), SAF covers user-chosen locations.
