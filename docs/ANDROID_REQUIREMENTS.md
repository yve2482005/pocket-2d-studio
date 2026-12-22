# Android build requirements (exact)

## Toolchain (provided by the kivy/buildozer CI image, or install locally)
- Buildozer (stable) + python-for-android (master, via Buildozer)
- Android SDK: platform android-34 (android.api), build-tools from SDK
- Android NDK: version selected by python-for-android for the pinned
  recipes (downloaded automatically by Buildozer on first build)
- JDK 17 (required by current Android Gradle plugin)
- Python 3.11+ on the build host; app Python from p4a recipe
- Target: API 34, min API 26 (Android 8.0), arm64-v8a

## App dependencies (buildozer.spec requirements)
python3, kivy==2.3.1, pillow, pyjnius — all have p4a recipes.
No FFmpeg on Android: MP4 export uses MediaCodec (Java helper).
Gemini uses stdlib urllib over HTTPS; INTERNET + ACCESS_NETWORK_STATE
permissions are declared. Core editing/rendering needs no network.

## Permissions
INTERNET, ACCESS_NETWORK_STATE (optional Gemini only),
READ_MEDIA_IMAGES, READ_MEDIA_AUDIO (import). Export via MediaStore
needs no permission on Android 10+.

## Build
Free CI route (phone-triggerable): docs/BUILD_APK.md.
Local: `buildozer android debug` on Linux with the toolchain above.
This development environment has no JDK/Buildozer/adb, so no APK has
been built here — that remains an explicit unverified item.
