# Pocket 2D Studio — User Guide

## Workflow
Create project -> draw or add characters -> animate -> add audio ->
preview -> export MP4/GIF.

## Editor
- Top bar: New / Sample / Save / Undo / Redo.
- Tools: Select (tap + drag objects), Draw (freehand stroke), Rect,
  Ellipse, Eraser, Color (cycles palette), Fill toggle.
- Asset strip: + Stickman, + Cartoon, Wave/Walk/Jump presets (applied to
  the selected character as editable keyframes), + Text, + Scene.
- Properties: Scale +/-, Rotate, Fade, Delete for the selection.
- Timeline: Play/Pause, scrub slider, frame readout, "+ Key" writes
  position/rotation/scale/opacity keyframes for the selection at the
  current frame. Keyframes interpolate with step/linear/ease curves.
- Export bar: pick a profile (480x854, 720x1280, 1080x1920; 24/30 fps),
  Export MP4 or GIF. Rendering runs in the background with status updates.

## Characters
Stickman and cartoon templates share one rig: torso, head, upper/lower
arms and legs with real joint pivots. Presets (idle, walk, run, jump,
wave, point, punch, fall, sit) generate ordinary keyframes you can edit.

## Scenes & camera
Each scene has its own objects, layers, background, duration, camera
(position/zoom, keyframeable) and transition (cut or fade). Scenes play
in order in the final export.

## Audio
Audio tracks align to the timeline by start frame, with trim, volume,
mute and fades. Desktop MP4 export mixes them to AAC at the exact frame
offset. Android AAC muxing is pending device verification (see
BUILD_APK.md) and errors explicitly rather than dropping sound.

## Projects
A project is a folder: `project.json` + `assets/`. Saves are atomic,
autosave runs on pause, and missing assets are reported by name.
