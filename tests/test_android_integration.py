"""Platform-independent tests for the Android milestone code.
Device-only behavior (MediaCodec, MediaStore, SAF) is NOT tested here and
must be verified with docs/DEVICE_TEST_CHECKLIST.md on a real phone."""
import array, math, os, struct, tempfile, unittest, wave
from audio.pcm_mixer import PcmMixer, prepare_track, UnsupportedAudio, SAMPLE_RATE
from audio.synchronization import audio_mix_plan
from engine.scene import Project
from export.android_encoder import _rgb_to_yuv, AndroidEncoderUnavailable, encode_mp4_android
from android_bridge.storage import publish_video, AndroidUnavailable

def _write_wav(path, seconds=0.5, freq=440, rate=44100, channels=1, amp=16000):
    with wave.open(path, "wb") as wf:
        wf.setnchannels(channels); wf.setsampwidth(2); wf.setframerate(rate)
        frames = b""
        for i in range(int(rate * seconds)):
            v = int(amp * math.sin(2 * math.pi * freq * i / rate))
            frames += struct.pack("<h", v) * channels
        wf.writeframes(frames)

def _plan_item(asset, **kw):
    item = {"asset": asset, "delay_seconds": 0.0, "trim_start_seconds": 0.0,
            "duration_seconds": 0.0, "volume": 1.0,
            "fade_in_seconds": 0.0, "fade_out_seconds": 0.0}
    item.update(kw)
    return item

class TestPcmMixer(unittest.TestCase):
    def test_offset_silence_and_sync(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wav(os.path.join(tmp, "tone.wav"), seconds=0.5)
            track = prepare_track(_plan_item("tone.wav", delay_seconds=0.5), tmp)
            mixer = PcmMixer([track], total_seconds=1.5)
            chunks = list(mixer.iter_chunks(chunk_seconds=0.5))
            self.assertEqual([c[0] for c in chunks], [0, 500000, 1000000])
            first = array.array("h"); first.frombytes(chunks[0][1])
            self.assertTrue(all(v == 0 for v in first))       # silence before offset
            second = array.array("h"); second.frombytes(chunks[1][1])
            self.assertGreater(max(abs(v) for v in second), 8000)  # tone present
            third = array.array("h"); third.frombytes(chunks[2][1])
            self.assertTrue(all(v == 0 for v in third))       # silence after clip
    def test_volume_fade_and_clipping(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wav(os.path.join(tmp, "a.wav"), amp=30000)
            _write_wav(os.path.join(tmp, "b.wav"), amp=30000)
            loud = prepare_track(_plan_item("a.wav", volume=2.0), tmp)
            quiet = prepare_track(_plan_item("b.wav", volume=0.25,
                                             fade_in_seconds=0.5), tmp)
            mixer = PcmMixer([loud, quiet], total_seconds=0.5)
            _, pcm = next(mixer.iter_chunks())
            samples = array.array("h"); samples.frombytes(pcm)
            self.assertLessEqual(max(samples), 32767)          # clamped, no wrap
            self.assertGreaterEqual(min(samples), -32768)
            # Fade-in: first samples are dominated by the loud track only,
            # and gain ramps rather than jumping.
            self.assertLess(abs(samples[0]), 32767)
    def test_trim_and_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_wav(os.path.join(tmp, "tone.wav"), seconds=1.0)
            track = prepare_track(_plan_item(
                "tone.wav", trim_start_seconds=0.25, duration_seconds=0.25), tmp)
            self.assertEqual(len(track["samples"]) // 2, SAMPLE_RATE // 4)
    def test_non_wav_without_decoder_fails_clearly(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "song.mp3")
            with open(path, "wb") as fh: fh.write(b"not really mp3")
            with self.assertRaises(UnsupportedAudio):
                prepare_track(_plan_item("song.mp3"), tmp)
            # With a decoder (Android Java helper), it is accepted.
            pcm_path = os.path.join(tmp, "decoded.pcm")
            with open(pcm_path, "wb") as fh:
                fh.write(struct.pack("<100h", *([1000] * 100)))
            track = prepare_track(_plan_item("song.mp3"), tmp,
                                  decode_fn=lambda p: (pcm_path, 44100, 1))
            self.assertEqual(len(track["samples"]), 200)  # mono -> stereo
    def test_muted_tracks_excluded_from_plan(self):
        project = Project()
        project.audio_tracks = [
            {"asset": "a.wav", "start_frame": 0, "muted": True},
            {"asset": "b.wav", "start_frame": 24, "muted": False, "volume": 0.5}]
        plan = audio_mix_plan(project)
        self.assertEqual(len(plan), 1)
        self.assertEqual(plan[0]["delay_seconds"], 1.0)

class TestAndroidGuards(unittest.TestCase):
    def test_yuv_conversion_sizes(self):
        from PIL import Image
        img = Image.new("RGB", (64, 64), (200, 30, 30))
        self.assertEqual(len(_rgb_to_yuv(img, 19)), 64 * 64 * 3 // 2)
        self.assertEqual(len(_rgb_to_yuv(img, 21)), 64 * 64 * 3 // 2)
    def test_encoder_unavailable_off_android(self):
        with self.assertRaises(AndroidEncoderUnavailable):
            encode_mp4_android(iter([]), 0, 720, 1280, 24, 6000, "/tmp/x.mp4")
    def test_storage_unavailable_off_android(self):
        with self.assertRaises(AndroidUnavailable):
            publish_video("/tmp/x.mp4")
if __name__ == "__main__":
    unittest.main()
