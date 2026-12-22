"""Waveform peaks for display. WAV via stdlib; other formats need decoding
(Android MediaExtractor / desktop ffmpeg) and return None here."""
import wave, struct, os
def wav_peaks(path, buckets=200):
    if not path.lower().endswith(".wav") or not os.path.exists(path):
        return None
    with wave.open(path, "rb") as wf:
        frames = wf.getnframes(); channels = wf.getnchannels(); width = wf.getsampwidth()
        raw = wf.readframes(frames)
        rate = wf.getframerate()
    if width != 2:
        return None
    samples = struct.unpack("<%dh" % (len(raw) // 2), raw)
    if channels > 1:
        samples = samples[::channels]
    if not samples:
        return {"peaks": [], "duration_seconds": 0.0}
    per = max(1, len(samples) // buckets)
    peaks = []
    for i in range(0, len(samples), per):
        chunk = samples[i:i + per]
        peaks.append(max(abs(s) for s in chunk) / 32768.0)
    return {"peaks": peaks, "duration_seconds": frames / float(rate)}
def wav_duration(path):
    info = wav_peaks(path, buckets=1)
    return info["duration_seconds"] if info else None
