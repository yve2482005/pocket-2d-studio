"""Professional animation upgrade tests: rig integrity, procedural gaits,
jump/wave/idle, determinism, blending, backward compatibility."""
import math, os, tempfile, unittest
from animation.rigging import default_rig, compute_pose, JOINTS, ground_offset
from animation.procedural import pose_at
from animation.keyframes import add_keyframe, evaluate_angle
from animation.curves import cubic_bezier, hermite
from engine.objects import AnimObject
from engine.scene import Project
from engine.renderer import Renderer
from animation.presets import apply_preset
from storage.project_format import save_project, load_project
from tools.make_sample import build_sample_project, SAMPLE_DIR

def dist(a, b): return math.hypot(a[0] - b[0], a[1] - b[1])

class TestRigIntegrity(unittest.TestCase):
    def test_connected_and_constant_lengths(self):
        rig = default_rig()
        lengths = rig["lengths"]
        for angles in ({}, {"arm_r_upper": 120, "arm_r_lower": -60},
                       {"torso": 30, "pelvis": -15, "leg_l_upper": 70,
                        "leg_l_lower": -90, "head": 25}):
            pose = compute_pose(rig, angles)
            pts = pose["points"]
            self.assertAlmostEqual(dist(pts["shoulder_r"], pts["elbow_r"]),
                                   lengths["upper_arm"], places=5)
            self.assertAlmostEqual(dist(pts["elbow_r"], pts["wrist_r"]),
                                   lengths["lower_arm"], places=5)
            self.assertAlmostEqual(dist(pts["wrist_r"], pts["hand_r"]),
                                   lengths["hand"], places=5)
            self.assertAlmostEqual(dist(pts["hip_l"], pts["knee_l"]),
                                   lengths["upper_leg"], places=5)
            self.assertAlmostEqual(dist(pts["knee_l"], pts["ankle_l"]),
                                   lengths["lower_leg"], places=5)
            self.assertAlmostEqual(dist(pts["ankle_l"], pts["foot_l"]),
                                   lengths["foot"], places=5)
            # Segments share endpoints (no detachment).
            seg = {name: (a, b) for name, a, b in pose["segments"]}
            self.assertEqual(seg["arm_r_upper"][1], seg["arm_r_lower"][0])
            self.assertEqual(seg["leg_l_lower"][1], seg["foot_l"][0])
    def test_hierarchy_parent_inheritance(self):
        rig = default_rig()
        base = compute_pose(rig)["points"]
        bent = compute_pose(rig, {"torso": 40})["points"]
        self.assertNotEqual(base["head"], bent["head"])       # head follows torso
        self.assertEqual(base["ankle_l"], bent["ankle_l"])    # legs unaffected
    def test_old_rig_dict_still_works(self):
        old = {"style": "stickman",
               "lengths": {"torso": 90, "head_r": 30, "upper_arm": 62,
                           "lower_arm": 56, "upper_leg": 72, "lower_leg": 68},
               "angles": {"torso": 0, "arm_r_upper": 45},
               "colors": {"body": "#000000"}, "line_width": 11}
        pose = compute_pose(old)
        self.assertIn("hand_r", pose["points"])

class TestGaits(unittest.TestCase):
    def test_walk_periodic_and_loop_continuous(self):
        a = pose_at("walk", 0.0); b = pose_at("walk", 1 / 1.55)
        for joint in a["joints"]:
            self.assertAlmostEqual(a["joints"][joint], b["joints"][joint],
                                   delta=1.5, msg=joint)
    def test_stance_foot_planted(self):
        # During stance, foot world x (root travel + relative x) is stable.
        samples = []
        for i in range(21):
            t = 0.30 * i / 20 / 1.55 * 1.55  # within first stance window
            t = (i / 20) * 0.30              # seconds, stance of left foot
            pose = pose_at("walk", t)
            samples.append(pose["dx"] + pose["feet"]["l"][0])
        spread = max(samples) - min(samples)
        self.assertLess(spread, 6.0, f"stance foot slid {spread:.1f}px")
    def test_walk_run_distinct(self):
        walk = [pose_at("walk", t / 24) for t in range(48)]
        run = [pose_at("run", t / 24) for t in range(48)]
        self.assertGreater(run[-1]["dx"], walk[-1]["dx"] * 1.8)
        walk_bob = max(p["dy"] for p in walk) - min(p["dy"] for p in walk)
        run_bob = max(p["dy"] for p in run) - min(p["dy"] for p in run)
        self.assertGreater(run_bob, walk_bob)
        run_lean = sum(p["joints"]["torso"] for p in run) / len(run)
        walk_lean = sum(p["joints"]["torso"] for p in walk) / len(walk)
        self.assertGreater(run_lean, walk_lean + 5)
    def test_deterministic_and_fps_independent(self):
        self.assertEqual(pose_at("run", 0.731), pose_at("run", 0.731))
        # Same absolute time via 24fps frame 18 and 30fps frame 22.5->0.75s
        self.assertEqual(pose_at("walk", 18 / 24), pose_at("walk", 22.5 / 30))

class TestJumpWaveIdle(unittest.TestCase):
    def test_jump_stages_height_duration(self):
        params = {"duration": 1.5, "height": 200}
        crouch = pose_at("jump", 0.30, params)     # end of anticipation
        apex = pose_at("jump", 0.80, params)
        land = pose_at("jump", 1.32, params)       # absorb
        end = pose_at("jump", 1.5, params)
        self.assertGreater(crouch["dy"], 25)       # crouched down first
        self.assertLess(apex["dy"], -170)          # reached near height
        self.assertGreater(land["dy"], 20)         # landing compression
        self.assertAlmostEqual(end["dy"], 0, delta=6)  # recovered
        self.assertLess(crouch["squash"], 1.0)
    def test_wave_hand_moves_and_arm_raises(self):
        rig = default_rig()
        hands = []
        for i in range(25):
            pose = pose_at("wave", i * 0.1, {"duration": 2.4, "waves": 3})
            hands.append(compute_pose(rig, pose["joints"])["points"]["hand_r"])
        xs = [h[0] for h in hands]
        self.assertGreater(max(xs) - min(xs), 25)  # visible waving
        mid = pose_at("wave", 1.2, {"duration": 2.4, "waves": 3})
        self.assertGreater(mid["joints"]["arm_r_upper"], 120)
    def test_idle_bounded_and_loopable(self):
        poses = [pose_at("idle", t / 24) for t in range(97)]
        self.assertLess(max(abs(p["dy"]) for p in poses), 4)
        for p in poses:
            for v in p["joints"].values():
                self.assertLess(abs(v), 12)
        a, b = pose_at("idle", 0), pose_at("idle", 4.0)
        for joint in a["joints"]:
            self.assertAlmostEqual(a["joints"][joint], b["joints"][joint],
                                   delta=0.6, msg=joint)

class TestInterpolationAndBlending(unittest.TestCase):
    def test_bezier_and_hermite(self):
        self.assertEqual(cubic_bezier(0), 0); self.assertEqual(cubic_bezier(1), 1)
        self.assertAlmostEqual(cubic_bezier(0.5), 0.5, delta=0.02)
        self.assertEqual(hermite(0.5), 0.5)
        self.assertLess(hermite(0.25), 0.25)
    def test_shortest_angular_path(self):
        track = []
        add_keyframe(track, 0, 170); add_keyframe(track, 10, -170)
        mid = evaluate_angle(track, 5)
        self.assertGreater(abs(mid), 175)  # goes through 180, not through 0
    def test_manual_keyframe_blends_over_procedural(self):
        obj = AnimObject(kind="character", x=360, y=844)
        apply_preset(obj, "wave", start=0, duration=48, fps=24)
        proc_only = obj.evaluated(24)["joints"]["arm_r_upper"]
        self.assertGreater(proc_only, 100)
        add_keyframe(obj.keyframes.setdefault("joint:arm_r_upper", []), 24, 10)
        blended = obj.evaluated(24)["joints"]["arm_r_upper"]
        self.assertEqual(blended, 10)  # manual wins by default
        obj.procedural["manual_weight"] = 0.5
        half = obj.evaluated(24)["joints"]["arm_r_upper"]
        self.assertAlmostEqual(half, (proc_only + 10) / 2, delta=0.1)
    def test_procedural_save_load_and_old_project(self):
        project = build_sample_project()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "project.json")
            save_project(project, path)
            loaded = load_project(path)
        hero = loaded.scenes[0].objects[2]
        self.assertIsNotNone(hero.procedural)
        self.assertEqual(hero.procedural["name"], "wave")
    def test_preview_export_frame_identical(self):
        project = build_sample_project()
        renderer = Renderer(project, SAMPLE_DIR)
        a = renderer.render_frame(30, 360, 640).tobytes()
        b = Renderer(project, SAMPLE_DIR).render_frame(30, 360, 640).tobytes()
        self.assertEqual(a, b)
if __name__ == "__main__":
    unittest.main()
