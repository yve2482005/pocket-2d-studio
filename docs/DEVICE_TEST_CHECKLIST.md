# Device testing package (Android phone)

Record first: device model, Android version, APK source (Actions run
number/date), tester, date. Mark PASS / FAIL / NOT RUN honestly; never
mark PASS without doing it on the phone. Open the in-app **Info**
(diagnostics) report and screenshot it before starting.

| # | Test | Expected result | P/F |
|---|------|-----------------|-----|
| 1 | Install APK, first launch | Installs without error; editor opens portrait, no crash | |
| 2 | Airplane mode ON, force-stop, relaunch | App starts fully offline; editor usable | |
| 3 | Diagnostics (Info button) | Version, Android/API, AI mode, export backend shown; no keys visible | |
| 4 | Each animation: idle/walk/run/jump/wave/punch/fall/land/get up | Smooth motion, knees bend forward, feet plant, no teleporting limbs | |
| 5 | Prompt: "run then jump and land, then wave" (Offline) | Plan applied, character runs/jumps/lands/waves in frame | |
| 6 | Prompt: "walk to the door and stop" | Door prop appears; character walks and stops | |
| 7 | Play / pause / stop / frame-step / scrub / speed / loop | Each control works; scrubbing updates canvas | |
| 8 | Save project, force-stop, reopen, load | Project intact after restart | |
| 9 | Export 720x1280 MP4 (no audio) | Progress shows; file in Movies/Pocket2DStudio; plays, correct duration | |
| 10 | Export 1080x1920 MP4 | Completes or fails with a clear message (record time + device) | |
| 11 | Cancel an export midway | Export stops; no corrupt/partial file left; app responsive | |
| 12 | Background app during playback/export, resume | No crash; state preserved or clear recovery | |
| 13 | Low storage / memory pressure (many apps open) | Graceful error, no silent data loss | |
| 14 | Gemini mode with invalid key | Clear error; falls back to Offline and says so (not labeled Gemini) | |
| 15 | Gemini mode, airplane mode | Timeout/network error shown; offline fallback labeled honestly | |
| 16 | Local model status | Clearly shows "not configured / not implemented" | |
| 17 | Touch drawing + select/drag + joint rotate | Strokes follow finger; objects move; joint keyframes apply | |
| 18 | Undo/redo after several edits | Steps revert/reapply correctly | |

Report template:
```
Device / Android:
APK run # / date:
Diagnostics screenshot attached: yes/no
Results: (paste table with P/F)
Failures (steps to reproduce + what happened):
Export 720p time: ___  1080p time: ___
```
