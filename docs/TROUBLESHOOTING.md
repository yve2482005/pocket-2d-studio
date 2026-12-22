# Troubleshooting
- "Kivy is not installed": `pip install kivy pillow` for desktop GUI, or
  build the APK for Android (docs/BUILD_APK.md).
- "FFmpeg not found" on desktop export: install ffmpeg, or export GIF/PNG.
  On Android this message should not appear; the MediaCodec path is used.
- "Missing asset: assets/...": the file was moved/deleted; re-import it
  into the project folder or remove the object/track referencing it.
- "Project schema newer than this app": update the app; do not hand-edit.
- Export too slow / out of memory on a weak phone: use 480x854@24 first,
  shorten scenes, avoid 1080x1920 until the edit is final.
- MP4 width/height error: H.264 needs even dimensions; use the presets.
