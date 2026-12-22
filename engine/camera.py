from dataclasses import dataclass, field
from animation.keyframes import Keyframe, evaluate

@dataclass
class Camera:
    x: float = 0.0      # world point shown at canvas center; 0,0 = canvas center convention below
    y: float = 0.0
    zoom: float = 1.0
    keyframes: dict = field(default_factory=dict)
    def evaluated(self, frame):
        return {"x": evaluate(self.keyframes.get("x", []), frame, self.x),
                "y": evaluate(self.keyframes.get("y", []), frame, self.y),
                "zoom": max(0.05, evaluate(self.keyframes.get("zoom", []), frame, self.zoom))}
    def to_dict(self):
        return {"x": self.x, "y": self.y, "zoom": self.zoom,
                "keyframes": {k: [kf.to_dict() for kf in v] for k, v in self.keyframes.items()}}
    @classmethod
    def from_dict(cls, d):
        d = d or {}
        cam = cls(float(d.get("x", 0)), float(d.get("y", 0)), float(d.get("zoom", 1)))
        cam.keyframes = {k: [Keyframe.from_dict(x) for x in v]
                         for k, v in (d.get("keyframes") or {}).items()}
        return cam

def world_to_screen(point, cam, canvas_w, canvas_h, out_w, out_h):
    """Canvas coords (origin top-left) -> output pixels, applying camera.
    Camera x/y are offsets from canvas center in canvas units."""
    cx, cy = canvas_w / 2 + cam["x"], canvas_h / 2 + cam["y"]
    x = (point[0] - cx) * cam["zoom"] + canvas_w / 2
    y = (point[1] - cy) * cam["zoom"] + canvas_h / 2
    return (x * out_w / canvas_w, y * out_h / canvas_h)
