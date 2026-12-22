[app]
title = Pocket 2D Studio
package.name = pocket2dstudio
package.domain = org.pocket2d
source.dir = .
source.include_exts = py,png,jpg,wav,json,md
source.exclude_dirs = tests,docs,.github,sample_720x1280.mp4
version = 0.6.0
requirements = python3,kivy==2.3.1,pillow,pyjnius
orientation = portrait
fullscreen = 0
# Java helpers: MediaCodec encoder + MediaStore/SAF storage
android.add_src = src/android/java
# Import-only permissions; export/MediaStore needs none on Android 10+
android.permissions = INTERNET,ACCESS_NETWORK_STATE,READ_MEDIA_IMAGES,READ_MEDIA_AUDIO
android.api = 34
android.minapi = 26
android.archs = arm64-v8a
android.private_storage = True
[buildozer]
log_level = 2
