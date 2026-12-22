# Pocket 2D Studio

A lightweight, offline-first 2D animation studio in Python: draw, rig
stickman/cartoon characters, animate with editable keyframes, add audio,
preview, and export MP4/GIF. Designed mobile-first (Kivy UI, Pillow
renderer, Android MediaCodec encoder via Pyjnius) and fully testable
headlessly on desktop.

## Quick start (desktop dev / verification)

```bash
pip install pillow
python -m unittest discover -s tests -v     # run the test suite
python main.py --export-sample sample.mp4    # render sample 720x1280 MP4
python main.py --export-sample sample.gif
pip install kivy
python main.py                               # launch the editor GUI
```

## Android (v0.5.0: Phase 2 hardening + animation quality; device test pending)

- Run on-device during development: `docs/INSTALL_ANDROID.md`
- Build an APK with Buildozer: `docs/BUILD_APK.md`
- User guide: `docs/USER_GUIDE.md`
- Feature/verification status: `docs/FEATURE_REPORT.md`
- Device test checklist: `docs/DEVICE_TEST_CHECKLIST.md`
- Dependencies/Android audit: `docs/DEPENDENCIES.md`

## Architecture

- `engine/` — scene/object/layer/camera model, Pillow renderer, streaming render queue
- `animation/` — keyframes, easing curves, rigging (FK), two-bone IK, presets
- `audio/` — timeline audio tracks, WAV waveform, A/V sync plan
- `export/` — MP4 (Android MediaCodec / desktop FFmpeg), GIF, PNG sequence
- `storage/` — versioned JSON project format, atomic save, autosave/recovery
- `app/` — editor state, history (undo/redo), project & asset managers
- `ui/` — Kivy touch editor (canvas, toolbar, timeline, panels, export bar)
- `sample_project/` — deterministic 2-scene sample with audio
- `tests/` — automated tests (interpolation, rigging, IO, rendering, export)

Time is integer frames everywhere; animation data is separate from the UI,
so projects render identically with or without the editor open.

Animation system details: `docs/ANIMATION_SYSTEM.md`. Demo: `demo_project/` + `demo_animation.mp4`.

AI subsystem: `docs/AI_SUBSYSTEM.md`. Headless: `python main.py --prompt "run then jump" --export out.mp4`.
