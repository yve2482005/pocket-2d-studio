"""Playback clock: converts elapsed seconds to integer frames without drift."""
class AnimationPlayer:
    def __init__(self, total_frames, fps, loop=True):
        self.total_frames = max(1, int(total_frames)); self.fps = int(fps)
        self.loop = loop; self.playing = False; self._frame = 0; self._acc = 0.0
    @property
    def frame(self): return self._frame
    def seek(self, frame):
        self._frame = max(0, min(int(frame), self.total_frames - 1)); self._acc = 0.0
        return self._frame
    def play(self): self.playing = True
    def pause(self): self.playing = False
    def advance(self, dt_seconds):
        if not self.playing:
            return self._frame
        self._acc += max(0.0, dt_seconds) * self.fps
        steps = int(self._acc)
        if steps:
            self._acc -= steps
            nxt = self._frame + steps
            if nxt >= self.total_frames:
                if self.loop:
                    nxt %= self.total_frames
                else:
                    nxt = self.total_frames - 1; self.playing = False
            self._frame = nxt
        return self._frame
def frame_to_timecode(frame, fps):
    frame = int(frame); fps = int(fps)
    seconds, f = divmod(frame, fps)
    m, s = divmod(seconds, 60)
    return f"{m:02d}:{s:02d}:{f:02d}"
