"""Keyframe data model and deterministic evaluation (frame-based time)."""
from dataclasses import dataclass, asdict
from .curves import apply_easing

@dataclass
class Keyframe:
    frame: int
    value: float
    easing: str = "linear"   # easing used arriving at NEXT keyframe segment start
    def to_dict(self): return asdict(self)
    @classmethod
    def from_dict(cls, d): return cls(int(d["frame"]), float(d["value"]), d.get("easing", "linear"))

def add_keyframe(track, frame, value, easing="linear"):
    """Insert/replace a keyframe in a sorted track list; returns the track."""
    frame = int(frame)
    for kf in track:
        if kf.frame == frame:
            kf.value = float(value); kf.easing = easing; return track
    track.append(Keyframe(frame, float(value), easing))
    track.sort(key=lambda k: k.frame)
    return track

def delete_keyframe(track, frame):
    track[:] = [k for k in track if k.frame != int(frame)]
    return track

def move_keyframe(track, old_frame, new_frame):
    for kf in track:
        if kf.frame == int(old_frame):
            kf.frame = int(new_frame)
    track.sort(key=lambda k: k.frame)
    return track

def evaluate(track, frame, default=0.0):
    """Value of a keyframe track at an integer frame. Holds outside the range."""
    if not track:
        return float(default)
    frame = int(frame)
    if frame <= track[0].frame:
        return float(track[0].value)
    if frame >= track[-1].frame:
        return float(track[-1].value)
    for a, b in zip(track, track[1:]):
        if a.frame <= frame <= b.frame:
            span = b.frame - a.frame
            if span == 0:
                return float(b.value)
            t = apply_easing(a.easing, (frame - a.frame) / span)
            return float(a.value + (b.value - a.value) * t)
    return float(track[-1].value)


def evaluate_angle(track, frame, default=0.0):
    """Like evaluate(), but interpolates along the shortest angular path
    (170 -> -170 passes through 180, not through 0)."""
    if not track:
        return float(default)
    frame = int(frame)
    if frame <= track[0].frame:
        return float(track[0].value)
    if frame >= track[-1].frame:
        return float(track[-1].value)
    for a, b in zip(track, track[1:]):
        if a.frame <= frame <= b.frame:
            span = b.frame - a.frame
            if span == 0:
                return float(b.value)
            delta = (b.value - a.value + 180.0) % 360.0 - 180.0
            t = apply_easing(a.easing, (frame - a.frame) / span)
            return float(a.value + delta * t)
    return float(track[-1].value)
