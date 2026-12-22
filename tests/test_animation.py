import math, unittest
from engine.objects import AnimObject
from engine.scene import Project, Scene
from engine.camera import Camera, world_to_screen
from engine.animation_player import AnimationPlayer, frame_to_timecode
from animation.rigging import default_rig, compute_pose
from animation.presets import apply_preset, PRESET_NAMES
from animation.inverse_kinematics import solve_two_bone
from animation.keyframes import add_keyframe

class TestAnimation(unittest.TestCase):
    def test_manual_animation_interpolates(self):  # TEST B
        obj = AnimObject(kind="rect", x=0, y=0)
        add_keyframe(obj.keyframes.setdefault("x", []), 0, 0)
        add_keyframe(obj.keyframes.setdefault("x", []), 24, 240)
        self.assertEqual(obj.evaluated(12)["x"], 120)
    def test_limb_rotates_around_joint(self):  # TEST C
        rig = default_rig()
        base = compute_pose(rig)
        moved = compute_pose(rig, {"arm_r_upper": 90})
        # Shoulder (pivot) and unrelated parts stay put; hand moves.
        self.assertEqual(base["points"]["shoulder"], moved["points"]["shoulder"])
        self.assertEqual(base["points"]["foot_l"], moved["points"]["foot_l"])
        self.assertNotEqual(base["points"]["hand_r"], moved["points"]["hand_r"])
        # Limb length preserved (no stretching/broken joints).
        def dist(a, b): return math.hypot(a[0]-b[0], a[1]-b[1])
        self.assertAlmostEqual(
            dist(moved["points"]["shoulder_r"], moved["points"]["elbow_r"]),
            rig["lengths"]["upper_arm"], places=5)
    def test_all_presets_generate_keyframes(self):
        for name in PRESET_NAMES:
            obj = AnimObject(kind="character", x=360, y=760)
            touched = apply_preset(obj, name, start=0, duration=48)
            self.assertTrue(touched, name)
            # Procedural presets store a clip; baked presets store keyframes.
            self.assertTrue(obj.procedural or any(obj.keyframes.values()), name)
    def test_ik_reaches_target(self):
        joint, end, a1, a2 = solve_two_bone((0, 0), (80, 60), 62, 56, bend=1)
        self.assertAlmostEqual(math.hypot(end[0]-80, end[1]-60), 0, delta=2)
        self.assertAlmostEqual(math.hypot(joint[0], joint[1]), 62, places=4)
    def test_scene_order_and_timing(self):
        project = Project(fps=24)
        project.scenes = [Scene(name="A", duration_frames=24),
                          Scene(name="B", duration_frames=48)]
        self.assertEqual(project.total_frames, 72)
        self.assertEqual(project.scene_at_frame(0)[1].name, "A")
        idx, scene, local = project.scene_at_frame(24)
        self.assertEqual((idx, scene.name, local), (1, "B", 0))
        self.assertEqual(project.duration_seconds, 3.0)
    def test_camera_transform(self):
        cam = Camera(x=0, y=0, zoom=1).evaluated(0)
        center = world_to_screen((360, 640), cam, 720, 1280, 720, 1280)
        self.assertEqual(center, (360, 640))
        zoomed = Camera(x=0, y=0, zoom=2).evaluated(0)
        p = world_to_screen((460, 640), zoomed, 720, 1280, 720, 1280)
        self.assertEqual(p[0], 560)  # 100 units right of center * zoom 2
    def test_player_and_timecode(self):
        player = AnimationPlayer(48, 24, loop=True)
        player.play(); player.advance(1.0)
        self.assertEqual(player.frame, 24)
        player.advance(1.0)
        self.assertEqual(player.frame, 0)  # looped
        self.assertEqual(frame_to_timecode(24 * 65 + 12, 24), "01:05:12")
if __name__ == "__main__":
    unittest.main()
