"""Audio tracks aligned to the frame timeline."""
from dataclasses import dataclass, asdict
import uuid
@dataclass
class AudioTrack:
    id: str = ""
    name: str = "Audio"
    asset: str = ""              # relative path inside project
    start_frame: int = 0         # where the clip starts on the timeline
    trim_start_seconds: float = 0.0
    duration_seconds: float = 0.0  # 0 = until end of file / project
    volume: float = 1.0
    muted: bool = False
    fade_in_seconds: float = 0.0
    fade_out_seconds: float = 0.0
    def __post_init__(self):
        if not self.id: self.id = uuid.uuid4().hex[:10]
    def to_dict(self): return asdict(self)
    @classmethod
    def from_dict(cls, d):
        return cls(**{k: d[k] for k in cls.__dataclass_fields__ if k in d})
    def gain_at(self, frame, fps):
        """Effective gain (with fades) at a timeline frame; 0 when inactive."""
        if self.muted: return 0.0
        t = frame / float(fps); start = self.start_frame / float(fps)
        if t < start: return 0.0
        local = t - start
        if self.duration_seconds and local > self.duration_seconds: return 0.0
        gain = max(0.0, min(2.0, self.volume))
        if self.fade_in_seconds > 0 and local < self.fade_in_seconds:
            gain *= local / self.fade_in_seconds
        if self.duration_seconds and self.fade_out_seconds > 0:
            remaining = self.duration_seconds - local
            if remaining < self.fade_out_seconds:
                gain *= max(0.0, remaining / self.fade_out_seconds)
        return gain
