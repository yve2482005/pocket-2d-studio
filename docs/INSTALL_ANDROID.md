# Install / run on Android

## Recommended: install the APK
Build it free via GitHub Actions from your phone (docs/BUILD_APK.md),
download the artifact, and install. Editing, rendering and MP4 export
then work fully offline; exported videos appear in
Movies/Pocket2DStudio in your gallery.

## Development on the phone itself (limited)
Pydroid 3-style interpreters can run the pure-Python core (project IO,
renderer, tests, GIF/PNG export) if Pillow is available. They cannot
provide the Kivy editor UI reliably or the MediaCodec MP4 path, which
needs Pyjnius + the Java helpers inside a packaged APK.

## Permissions & storage
- Projects/exports-in-progress: app-private storage.
- Finished videos: MediaStore -> Movies/Pocket2DStudio (Android 10+,
  no permission), or a folder you pick via the SAF save dialog.
- Importing images/audio asks for media permission or uses SAF picking.
- No internet permission is needed for editing/rendering/export.
