"""Platform-independent PCM16 audio mixing for the Android AAC stage.

The mix plan (audio.synchronization.audio_mix_plan) describes each track's
delay/trim/volume/fades. This module turns that plan into interleaved
stereo PCM16 at a fixed sample rate, in bounded chunks, so the Android
encoder can stream it into MediaCodec AAC. The same code is unit-tested
on desktop; only the final AAC encode is Android-specific.
"""
import array, os, struct, wave

SAMPLE_RATE = 44100
CHANNELS = 2

class UnsupportedAudio(Exception):
    pass

def _wav_to_stereo(path):
    """Read a WAV file -> (array('h') interleaved stereo, sample_rate)."""
    with wave.open(path, "rb") as wf:
        channels, width, rate, frames = (wf.getnchannels(), wf.getsampwidth(),
                                         wf.getframerate(), wf.getnframes())
        raw = wf.readframes(frames)
    if width == 2:
        samples = array.array("h"); samples.frombytes(raw)
    elif width == 1:
        samples = array.array("h", [(b - 128) << 8 for b in raw])
    elif width == 4:
        ints = array.array("i"); ints.frombytes(raw)
        samples = array.array("h", [max(-32768, min(32767, v >> 16)) for v in ints])
    elif width == 3:
        out = array.array("h")
        for i in range(0, len(raw) - 2, 3):
            v = raw[i] | (raw[i + 1] << 8) | (raw[i + 2] << 16)
            if v & 0x800000: v -= 0x1000000
            out.append(max(-32768, min(32767, v >> 8)))
        samples = out
    else:
        raise UnsupportedAudio(f"Unsupported WAV sample width: {width}")
    if channels == 1:
        stereo = array.array("h", bytes(4 * len(samples)))
        stereo[0::2] = samples; stereo[1::2] = samples
        return stereo, rate
    if channels == 2:
        return samples, rate
    # Downmix extra channels by taking the first two.
    stereo = array.array("h")
    for i in range(0, len(samples) - channels + 1, channels):
        stereo.append(samples[i]); stereo.append(samples[i + 1])
    return stereo, rate

def _resample_stereo(samples, src_rate, dst_rate=SAMPLE_RATE):
    if src_rate == dst_rate:
        return samples
    src_frames = len(samples) // 2
    dst_frames = int(src_frames * dst_rate / src_rate)
    out = array.array("h", bytes(4 * dst_frames))
    ratio = src_rate / float(dst_rate)
    for i in range(dst_frames):
        pos = i * ratio
        j = int(pos); frac = pos - j
        j2 = min(j + 1, src_frames - 1)
        for ch in (0, 1):
            a = samples[2 * j + ch]; b = samples[2 * j2 + ch]
            out[2 * i + ch] = int(a + (b - a) * frac)
    return out

def prepare_track(item, base_dir="", decode_fn=None):
    """Resolve one mix-plan item to stereo PCM at SAMPLE_RATE.

    decode_fn(path) -> (pcm_path, sample_rate, channels) is supplied on
    Android (Java MediaExtractor/MediaCodec) for non-WAV files. Without it,
    non-WAV input fails clearly instead of being silently skipped.
    """
    asset = item["asset"]
    path = asset if os.path.isabs(asset) else os.path.join(base_dir, asset)
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing audio asset: {asset}")
    if path.lower().endswith(".wav"):
        samples, rate = _wav_to_stereo(path)
    elif decode_fn is not None:
        pcm_path, rate, channels = decode_fn(path)
        with open(pcm_path, "rb") as fh:
            raw = fh.read()
        samples = array.array("h"); samples.frombytes(raw[:len(raw) - len(raw) % 2])
        if channels == 1:
            stereo = array.array("h", bytes(4 * len(samples)))
            stereo[0::2] = samples; stereo[1::2] = samples
            samples = stereo
        elif channels != 2:
            raise UnsupportedAudio(f"Unsupported channel count: {channels}")
    else:
        raise UnsupportedAudio(
            f"{os.path.basename(path)}: non-WAV audio needs the Android "
            "decoder (or desktop FFmpeg); it was not skipped silently.")
    samples = _resample_stereo(samples, rate)
    trim = int(item.get("trim_start_seconds", 0) * SAMPLE_RATE)
    if trim:
        samples = samples[2 * trim:]
    duration = item.get("duration_seconds", 0)
    if duration:
        samples = samples[:2 * int(duration * SAMPLE_RATE)]
    return {"samples": samples, "item": item,
            "start_sample": int(round(item.get("delay_seconds", 0) * SAMPLE_RATE))}

class PcmMixer:
    def __init__(self, prepared_tracks, total_seconds, sample_rate=SAMPLE_RATE):
        self.tracks = prepared_tracks
        self.sample_rate = sample_rate
        self.total_samples = int(round(total_seconds * sample_rate))
    def _gain(self, item, local_sample):
        gain = max(0.0, min(2.0, float(item.get("volume", 1.0))))
        fade_in = item.get("fade_in_seconds", 0)
        if fade_in and local_sample < fade_in * self.sample_rate:
            gain *= local_sample / (fade_in * self.sample_rate)
        duration = item.get("duration_seconds", 0)
        fade_out = item.get("fade_out_seconds", 0)
        if duration and fade_out:
            remaining = duration * self.sample_rate - local_sample
            if remaining < fade_out * self.sample_rate:
                gain *= max(0.0, remaining / (fade_out * self.sample_rate))
        return gain
    def iter_chunks(self, chunk_seconds=0.5):
        """Yield (pts_us, pcm16_stereo_bytes) covering the whole timeline,
        including silence before/between tracks (keeps A/V sync exact)."""
        chunk = int(chunk_seconds * self.sample_rate)
        pos = 0
        while pos < self.total_samples:
            count = min(chunk, self.total_samples - pos)
            mix = array.array("i", bytes(8 * count))  # int32 accumulator, stereo
            for track in self.tracks:
                samples = track["samples"]; item = track["item"]
                start = track["start_sample"]
                lo = max(pos, start)
                hi = min(pos + count, start + len(samples) // 2)
                for frame in range(lo, hi):
                    local = frame - start
                    gain = self._gain(item, local)
                    if gain == 0:
                        continue
                    out_i = 2 * (frame - pos)
                    mix[out_i] += int(samples[2 * local] * gain)
                    mix[out_i + 1] += int(samples[2 * local + 1] * gain)
            pcm = struct.pack("<%dh" % len(mix),
                              *[max(-32768, min(32767, v)) for v in mix])
            yield int(pos * 1000000 / self.sample_rate), pcm
            pos += count
