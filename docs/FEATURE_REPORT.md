# Feature completion & verification report

## v0.6.0 — Phase 3: APK build & device validation prep
- Audit: not a git repo locally; 79/79 tests reran OK before changes.
  Desktop FFmpeg is guarded behind is_android(); MediaCodec helper is
  packaged via android.add_src and callable via Pyjnius (static review:
  H.264/AAC MIME types, input buffers, PTS, format-change track add,
  EOS drain, release/cancel paths present). Static review is NOT a
  device export test.
- Fix from review: encoder input-buffer waits were unbounded loops;
  now stall-limited (300 retries) with cancellation checks.
- CI workflow hardened: ubuntu-22.04, 90-min timeout, concurrency,
  environment diagnostics, build.log capture + failure artifact,
  30-day APK artifact retention, no secrets.
- Diagnostics: app/diagnostics.py + Info button popup (version,
  platform/API/ABI, AI mode, offline/Gemini/local status without
  credentials, export backend + profiles, free storage), secret-free
  test included.
- Device testing package: docs/DEVICE_TEST_CHECKLIST.md rewritten as
  18 tests with expected results and Pass/Fail column + report template.
- Verified: 80/80 tests. NOT verified: APK build (not yet run),
  on-device launch/export, live Gemini, local inference.

## v0.5.0 — Phase 2: Android hardening & animation quality
Defects found by audit/inspection and fixed:
1. INTERNET permission missing -> Gemini would fail on Android. Added
   INTERNET + ACCESS_NETWORK_STATE.
2. Knee IK bend direction was backward (knees pointed behind the leg);
   flipped to forward. Gait geometry retuned (stride/clearance/pelvis
   height) after continuity tests showed 42-50deg/frame knee pops;
   walk worst joint delta now ~22deg/frame at 24fps.
3. Fall pose sank below the ground line; punch arm struck up-diagonal
   instead of horizontal. Both corrected after contact-sheet inspection.
4. Planner variable shadowing broke character kind when props added;
   oversized prompts overflowed plan notes; both fixed with tests.
5. Failed desktop exports could leave partial MP4s; now cleaned up.
6. Renderer image cache was unbounded; capped at 24 entries.
Added: procedural punch/fall/get_up/step_back; planner phrases
('walk to the door and stop', 'jump over an obstacle', 'fall down, get
up', 'punch twice, step backward', 'sit on a chair and stand up') with
door/obstacle/chair props; timeline stop/step/speed/loop/keyframe
markers + prev/next keyframe; encoder_status() UI warning;
docs/ANDROID_REQUIREMENTS.md; contact sheet tool + sheet.
Verified: 79/79 tests; contact sheet inspected (idle..land).
APK build attempted check: no buildozer/java/adb in this environment,
so no APK was built — CI route remains the path. Android device,
live Gemini, local inference still unverified/not implemented.

## v0.4.0 — AI subsystem
- Audit: Python/Kivy app, Pillow renderer, procedural rig; no prior AI
  code, no network dependency in core. Plan: offline-first hybrid.
- ai/ package: plan schema+validator, deterministic offline planner
  (default), AIRouter with honest fallback, optional Gemini adapter
  (gemini-2.5-flash REST, key in header, timeouts/quota/invalid-JSON
  handling, proxy support), local-model adapter interface reporting
  'not configured' (Qwen2.5-0.5B GGUF/llama.cpp candidate, NOT built).
- Plan -> real animation: sequential procedural clips (multi-clip
  support added) + baked presets, travel fitted to canvas, direction
  mirroring; AI panel in editor (background thread); CLI --prompt.
- Security: no hardcoded keys, .env.example placeholders, .gitignore
  covers .env/ai_config.json, proxy-first production guidance.
- Verified: 61/61 tests (18 new AI tests, mocked network); end-to-end
  prompt 'run then jump and land, then wave' exported ai_animation.mp4
  720x1280/24fps/5.75s H.264 offline, frames visually inspected.
- NOT verified: live Gemini call (no key used), Android device/APK,
  local inference (not implemented).

## v0.3.0 — Professional stickman animation upgrade
- Hierarchical rig v2 (pelvis/torso/neck/head, shoulders, hands, hips,
  feet), configurable proportions, backward compatible with v0.1 rigs.
- Procedural idle/walk/run/jump/wave from absolute time (deterministic,
  fps-independent): planted stance feet via IK, distinct run gait with
  flight phase, piecewise jump (crouch/takeoff/parabola/land/settle),
  articulated wave with follow-through, bounded loopable idle.
- Manual joint keyframes blend over procedural motion (manual_weight);
  joint editor panel in the UI; bake-to-keyframes option.
- Bezier/Hermite easing; shortest-path angular interpolation.
- Renderer: AA supersampling (preview), rounded joints, hands/feet,
  ground shadow, facial expressions.
- Demo project (idle/walk/run/jump/wave) + before/after contact sheet:
  docs/before_after_contact_sheet.png; demo_animation.mp4 exported
  720x1280/24fps/10s on desktop.
- 43/43 automated tests pass (15 new animation tests).
- Android device verification still pending (unchanged from v0.2).

## v0.2.0 — Android device integration milestone

### Implemented in this milestone
- Java helper `org.pocket2d.PocketEncoder`: MediaCodec H.264 encode
  (device color-format detection: I420 or NV12), AAC encode, MediaMuxer
  interleaving with pending-sample queue, EOS draining, cancellation with
  partial-file deletion, audio decoding via MediaExtractor/MediaCodec,
  and MP4 probing (duration/size/rotation/audio presence) for validation.
- Python streaming bridge (`export/android_encoder.py`): rendered frames
  + mixed PCM interleaved by timestamp into the Java encoder; Pyjnius
  video-only fallback if the helper is missing from the APK (audio then
  fails clearly, never silently dropped).
- PCM mixer (`audio/pcm_mixer.py`): delay/trim/volume/fades/mute,
  resampling to 44.1kHz stereo, clipping protection, bounded chunks.
  Non-WAV audio is decoded on-device by the Java helper.
- Android storage (`android_bridge/storage.py` + `PocketStorage.java`):
  MediaStore publishing to Movies/Pocket2DStudio (no permission, API 29+),
  SAF create/open document pickers, runtime media-import permissions.
- Export UI: cancel button; finished MP4 auto-published to MediaStore.
- Packaging: `android.add_src` for Java helpers, pinned Kivy, API 34
  target / 26 min, GitHub Actions workflows for tests and APK build
  (free, phone-triggerable route — see BUILD_APK.md).
- Device test checklist: docs/DEVICE_TEST_CHECKLIST.md.

### Verified by automated tests (desktop, this repo)
- All v0.1 tests (20) still pass — no regressions.
- New: PCM mixer offset/silence sync, volume/fade/clipping, trim/duration,
  non-WAV clear failure + decoder path, muted-track exclusion,
  YUV conversion sizes, Android guards raising off-device.
- Desktop sample MP4 re-exported and probed (720x1280, 24fps, 4.0s,
  H.264 + AAC).

### NOT yet verified (requires the real device / an actual APK build)
- APK has NOT been built yet. No APK exists until the CI workflow (or a
  local Buildozer) runs successfully.
- MediaCodec encode, AAC muxing, MediaStore publish, SAF pickers, and
  the Kivy touch UI have NOT run on a real Android device yet.
- Java helper was code-reviewed but not compiled here (no JDK/Android SDK
  in this environment); first CI build is its first compile.
- Use docs/DEVICE_TEST_CHECKLIST.md and record results here with the
  device model + Android version.

### Known limitations (explicit)
- Waveform peaks: WAV only in pure Python (export decoding is broader).
- GIF export collects frames in memory; MP4 streaming is for long work.
- Audio tracks are loaded into RAM for mixing (~10MB/min/track stereo).
- MediaStore publishing needs Android 10+; older devices use SAF save.

## Acceptance tests
- TEST A persistence: PASS (automated) / device: NOT RUN
- TEST B manual animation: PASS (automated)
- TEST C rigging pivot: PASS (automated)
- TEST D two-scene render/order: PASS (automated)
- TEST E audio timing: PASS desktop + mixer unit tests / Android: NOT RUN
- TEST F MP4 720x1280: PASS desktop / Android device: NOT RUN
- TEST G low-memory streaming: PASS by design + cancellation tests
