import unittest
from animation.keyframes import Keyframe, add_keyframe, evaluate, delete_keyframe
class TestInterpolation(unittest.TestCase):
    def test_linear_midpoint(self):
        track = []
        add_keyframe(track, 0, 0); add_keyframe(track, 24, 240)
        self.assertEqual(evaluate(track, 12), 120)
        self.assertEqual(evaluate(track, 0), 0)
        self.assertEqual(evaluate(track, 24), 240)
    def test_holds_outside_range(self):
        track = [Keyframe(10, 50), Keyframe(20, 100)]
        self.assertEqual(evaluate(track, 0), 50)
        self.assertEqual(evaluate(track, 99), 100)
    def test_step_and_ease(self):
        track = []
        add_keyframe(track, 0, 0, "step"); add_keyframe(track, 10, 100)
        self.assertEqual(evaluate(track, 9), 0)
        track2 = []
        add_keyframe(track2, 0, 0, "ease_in"); add_keyframe(track2, 10, 100)
        self.assertLess(evaluate(track2, 5), 50)  # ease-in starts slow
        track3 = []
        add_keyframe(track3, 0, 0, "ease_out"); add_keyframe(track3, 10, 100)
        self.assertGreater(evaluate(track3, 5), 50)
    def test_replace_and_delete(self):
        track = []
        add_keyframe(track, 5, 10); add_keyframe(track, 5, 20)
        self.assertEqual(len(track), 1); self.assertEqual(track[0].value, 20)
        delete_keyframe(track, 5); self.assertEqual(track, [])
        self.assertEqual(evaluate(track, 5, default=7), 7)
if __name__ == "__main__":
    unittest.main()
