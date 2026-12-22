import os, shutil, tempfile, unittest
from tools.make_sample import build_sample_project, SAMPLE_DIR
from engine.renderer import Renderer
from engine.render_queue import RenderJob, RenderCancelled
from export.image_sequence import export_image_sequence
from export.gif_exporter import export_gif

class TestRendering(unittest.TestCase):
    def setUp(self):
        self.project = build_sample_project()
    def test_frame_dimensions(self):
        img = Renderer(self.project, SAMPLE_DIR).render_frame(10, 720, 1280)
        self.assertEqual(img.size, (720, 1280))
        small = Renderer(self.project, SAMPLE_DIR).render_frame(10, 180, 320)
        self.assertEqual(small.size, (180, 320))
    def test_two_scene_render_and_frame_count(self):  # TEST D
        job = RenderJob(self.project, 180, 320, SAMPLE_DIR)
        frames = [n for n, _ in job.iter_frames()]
        self.assertEqual(len(frames), self.project.total_frames)
        self.assertEqual(frames[0], 0)
        self.assertEqual(frames[-1], self.project.total_frames - 1)
    def test_export_cancellation_cleans_up(self):
        job = RenderJob(self.project, 90, 160, SAMPLE_DIR)
        seen = 0
        with self.assertRaises(RenderCancelled):
            for n, _ in job.iter_frames():
                seen += 1
                if n == 3:
                    job.cancel()
        self.assertLess(seen, self.project.total_frames)
    def test_image_sequence_and_gif(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = export_image_sequence(self.project, tmp, 90, 160, SAMPLE_DIR)
            self.assertEqual(result["frames"], self.project.total_frames)
            gif = os.path.join(tmp, "out.gif")
            info = export_gif(self.project, gif, 90, 160, SAMPLE_DIR)
            self.assertTrue(os.path.getsize(gif) > 0)
            self.assertEqual(info["frames"], self.project.total_frames)
    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not available (desktop path)")
    def test_mp4_export_desktop(self):  # TEST F (desktop encoder path)
        from export.mp4_exporter import export_mp4
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "sample.mp4")
            info = export_mp4(self.project, out, 360, 640, base_dir=SAMPLE_DIR)
            self.assertEqual(info["codec"], "h264")
            self.assertEqual((info["width"], info["height"]), (360, 640))
            self.assertAlmostEqual(info["duration_seconds"],
                                   self.project.total_frames / self.project.fps,
                                   delta=0.25)
            self.assertEqual(info["audio_codec"], "aac")  # TEST E (desktop)
if __name__ == "__main__":
    unittest.main()
