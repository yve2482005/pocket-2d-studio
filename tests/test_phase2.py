"""Phase 2 tests: motion continuity, mirroring, planner phrases, props,
canvas boundaries, Android guards, export integrity."""
import math, os, shutil, tempfile, unittest
from animation.procedural import pose_at, PROCEDURAL_PRESETS
from animation.rigging import default_rig, compute_pose
from ai.offline_planner import OfflinePlanner
from ai.plan_validator import validate_plan
from ai.plan_adapter import plan_to_project
from engine.objects import AnimObject
from animation.presets import apply_preset

class TestMotionContinuity(unittest.TestCase):
    def test_no_limb_teleportation(self):
        limits = {"idle": 28, "walk": 28, "wave": 42, "land": 36,
                  "fall": 28, "get_up": 28,
                  "run": 65, "jump": 85, "punch": 40}  # ballistic actions
        for name in limits:
            prev = None
            for frame in range(0, 97):
                pose = pose_at(name, frame / 24,
                               {"duration": 2.0, "height": 190, "waves": 3})
                if prev is not None:
                    for joint, value in pose["joints"].items():
                        delta = abs(value - prev["joints"].get(joint, value))
                        self.assertLess(delta, limits[name],
                                        f"{name}.{joint} jumped {delta:.0f}deg")
                    self.assertLess(abs(pose["dy"] - prev["dy"]), 42, name)
                prev = pose
    def test_punch_has_anticipation_and_strike(self):
        windup = pose_at("punch", 0.22, {"duration": 1.0})
        strike = pose_at("punch", 0.48, {"duration": 1.0})
        recover = pose_at("punch", 1.0, {"duration": 1.0})
        self.assertLess(windup["joints"]["arm_r_upper"], 10)   # pulled back
        self.assertGreater(strike["joints"]["arm_r_upper"], 55)  # extended
        self.assertLess(abs(recover["joints"]["arm_r_upper"]), 15)
    def test_fall_and_get_up_are_inverses(self):
        fallen = pose_at("fall", 1.5, {"duration": 1.5})
        risen = pose_at("get_up", 1.5, {"duration": 1.5})
        self.assertGreater(fallen["joints"]["pelvis"], 60)
        self.assertLess(abs(risen["joints"]["pelvis"]), 8)
    def test_mirroring_left_direction(self):
        obj = AnimObject(kind="character", x=500, y=844)
        apply_preset(obj, "walk", start=0, duration=48, fps=24)
        obj.procedural["direction"] = -1
        x0 = obj.evaluated(0)["x"]; x1 = obj.evaluated(47)["x"]
        self.assertLess(x1, x0)                       # travels left
        self.assertLess(obj.evaluated(10)["scale_x"], 0)  # facing flipped
    def test_step_back_moves_backward(self):
        pose = pose_at("step_back", 1.0)
        self.assertLess(pose["dx"], 0)

class TestPlannerPhrases(unittest.TestCase):
    def types(self, prompt):
        return [a["type"] for a in OfflinePlanner().plan(prompt)["actions"]]
    def test_walk_to_door_and_stop(self):
        plan = OfflinePlanner().plan("Walk to the door and stop.")
        self.assertEqual([a["type"] for a in plan["actions"]],
                         ["walk", "idle"])
        self.assertIn("door", [p["kind"] for p in plan.get("props", [])])
    def test_run_jump_obstacle_land(self):
        plan = OfflinePlanner().plan("Run, jump over an obstacle, and land.")
        self.assertEqual([a["type"] for a in plan["actions"]],
                         ["run", "jump", "land"])
        self.assertIn("obstacle", [p["kind"] for p in plan.get("props", [])])
    def test_fall_get_up_wave(self):
        self.assertEqual(self.types("Fall down, get up, and wave."),
                         ["fall", "get_up", "wave"])
    def test_punch_twice_step_backward(self):
        self.assertEqual(self.types("Punch twice, then step backward."),
                         ["punch", "punch", "step_back"])
    def test_sit_chair_stand_up(self):
        plan = OfflinePlanner().plan("Sit on a chair and stand up.")
        self.assertEqual([a["type"] for a in plan["actions"]],
                         ["sit", "get_up"])
        self.assertIn("chair", [p["kind"] for p in plan.get("props", [])])
    def test_no_overlapping_actions(self):
        plan = OfflinePlanner().plan("run jump land wave punch fall")
        actions = sorted(plan["actions"], key=lambda a: a["start_frame"])
        for a, b in zip(actions, actions[1:]):
            self.assertLessEqual(a["start_frame"] + a["duration_frames"],
                                 b["start_frame"])
    def test_props_validation(self):
        plan = OfflinePlanner().plan("walk to the door")
        self.assertEqual(validate_plan(plan)[1], [])
        bad = dict(plan); bad["props"] = [{"kind": "rocket", "x": 0.5}]
        self.assertIsNone(validate_plan(bad)[0])

class TestBoundariesAndExport(unittest.TestCase):
    def test_character_stays_in_canvas(self):
        for prompt in ("run then jump and land, then wave",
                       "walk left then wave", "run run run"):
            project = plan_to_project(OfflinePlanner().plan(prompt))
            hero = [o for o in project.scenes[0].objects
                    if o.kind == "character"][0]
            for frame in range(project.total_frames):
                x = hero.evaluated(frame)["x"]
                self.assertTrue(-40 <= x <= 760, f"{prompt} frame {frame} x={x}")
    @unittest.skipUnless(shutil.which("ffmpeg"), "desktop encoder only")
    def test_export_frame_count_duration(self):
        from export.mp4_exporter import export_mp4
        project = plan_to_project(OfflinePlanner().plan("wave"))
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "w.mp4")
            info = export_mp4(project, out, 360, 640)
            self.assertAlmostEqual(info["duration_seconds"],
                                   project.total_frames / project.fps,
                                   delta=0.25)
    def test_failed_export_cleans_partial(self):
        from export.mp4_exporter import export_mp4, ExportError
        from engine.scene import Project
        project = Project()
        project.audio_tracks = [{"asset": "missing.wav", "start_frame": 0}]
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "x.mp4")
            with self.assertRaises(ExportError):
                export_mp4(project, out, 360, 640, base_dir=tmp)
            self.assertFalse(os.path.exists(out))

class TestAndroidGuards(unittest.TestCase):
    def test_internet_permission_declared(self):
        spec = open(os.path.join(os.path.dirname(__file__), "..",
                                 "buildozer.spec")).read()
        self.assertIn("INTERNET", spec)
        self.assertIn("android.add_src", spec)
    def test_android_modules_import_on_desktop(self):
        import android_bridge.storage  # noqa
        import export.android_encoder as enc
        status = enc.encoder_status()
        self.assertFalse(status["available"])  # desktop: honestly unavailable
        self.assertIn("reason", status)
    def test_core_has_no_kivy_dependency(self):
        import subprocess, sys
        root = os.path.join(os.path.dirname(__file__), "..")
        code = ("import engine.renderer, animation.procedural, ai.ai_router;"
                "import sys; assert 'kivy' not in sys.modules; print('ok')")
        out = subprocess.run([sys.executable, "-c", code], cwd=root,
                             capture_output=True, text=True)
        self.assertEqual(out.stdout.strip(), "ok", out.stderr)
if __name__ == "__main__":
    unittest.main()
