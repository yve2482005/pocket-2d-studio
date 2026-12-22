# Dependencies & Android compatibility audit

## Runtime dependencies
| Dependency | Where | Android status |
|---|---|---|
| Python 3.11+ (p4a recipe) | everywhere | Bundled by python-for-android |
| Pillow | renderer, export | p4a recipe exists (`pillow` in requirements) |
| Kivy 2.3.x | UI only | p4a recipe; UI code never imported by engine/tests |
| Pyjnius | Android bridge | p4a recipe; only imported inside Android-guarded code |
| NumPy | optional YUV speedup | NOT required; pure-Python fallback included |
| FFmpeg | desktop export only | **Not used on Android**; guarded by `is_android()` |

## Android integration layer (justified)
- `src/android/java/org/pocket2d/PocketEncoder.java` — MediaCodec H.264 +
  AAC encode, MediaMuxer, audio decode (MediaExtractor), MP4 probe.
  Java is used because ByteBuffer/BufferInfo handling through Pyjnius is
  fragile; Python streams frames/PCM and owns all editing logic.
- `src/android/java/org/pocket2d/PocketStorage.java` — MediaStore
  publishing (Movies/Pocket2DStudio, API 29+) and SAF URI copying.
- Packaged via `android.add_src = src/android/java` in buildozer.spec.
- `android_bridge/storage.py` — Python side: MediaStore publish, SAF
  create/open document pickers, runtime media permissions.

## Explicitly not assumed on Android
- No FFmpeg binary, no subprocess encoding, no shell tools.
- No unrestricted filesystem access: app-private storage for projects,
  MediaStore/SAF for user-visible files, no broad storage permission.
- No internet, AI API, or paid service for editing/rendering/export.

## Permissions in the APK
- READ_MEDIA_IMAGES / READ_MEDIA_AUDIO — only for importing media.
- Export and MediaStore publishing need no permission on Android 10+.
