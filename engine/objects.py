"""Editable 2D objects. Geometry is stored as data, never baked pixels."""
from dataclasses import dataclass, field
import uuid, copy
from animation.keyframes import Keyframe, evaluate, evaluate_angle
from animation.rigging import default_rig

KINDS = ("stroke", "line", "rect", "ellipse", "polygon", "text", "image", "character")
ANIMATABLE = ("x", "y", "rotation", "scale_x", "scale_y", "opacity", "visible")

@dataclass
class AnimObject:
    kind: str = "rect"
    id: str = ""
    name: str = "Object"
    x: float = 0.0
    y: float = 0.0
    rotation: float = 0.0
    scale_x: float = 1.0
    scale_y: float = 1.0
    opacity: float = 1.0
    visible: float = 1.0
    locked: bool = False
    color: str = "#1f2430"
    fill: bool = True
    stroke_width: float = 8.0
    width: float = 160.0
    height: float = 160.0
    points: list = field(default_factory=list)   # [[x,y],...] local coords
    text: str = ""
    font_size: float = 64.0
    asset: str = ""                              # relative path inside project
    layer_id: str = ""
    parent_id: str = ""
    group_id: str = ""
    rig: dict = None
    procedural: dict = None   # {name,start_frame,duration_frames,fps,params,manual_weight}
    keyframes: dict = field(default_factory=dict)

    def __post_init__(self):
        if not self.id: self.id = uuid.uuid4().hex[:10]
        if self.kind == "character" and self.rig is None:
            self.rig = default_rig("stickman")

    def evaluated(self, frame):
        """Property values at a frame. Procedural preset motion (if any) is
        the base; manual joint keyframes blend over it by manual_weight
        (default 1 = manual wins). Manual x/y set the root base and
        procedural travel/bob is added. See docs/ANIMATION_SYSTEM.md."""
        props = {}
        for prop in ANIMATABLE:
            fn = evaluate_angle if prop == "rotation" else evaluate
            props[prop] = fn(self.keyframes.get(prop, []), frame, getattr(self, prop))
        props["opacity"] = max(0.0, min(1.0, props["opacity"]))
        manual = {k[6:]: evaluate_angle(v, frame, (self.rig or {}).get("angles", {}).get(k[6:], 0.0))
                  for k, v in self.keyframes.items() if k.startswith("joint:")}
        props["joints"] = dict(manual)
        if self.kind == "character" and self.procedural:
            from animation.procedural import pose_at
            clips = self.procedural if isinstance(self.procedural, list) \
                else [self.procedural]
            for proc in clips:
                start = int(proc.get("start_frame", 0))
                duration = int(proc.get("duration_frames", 48))
                if not (start <= frame <= start + duration):
                    continue
                fps = float(proc.get("fps", 24))
                pose = pose_at(proc["name"], (frame - start) / fps,
                               proc.get("params"),
                               (self.rig or {}).get("lengths"))
                direction = -1 if proc.get("direction", 1) < 0 else 1
                weight = float(proc.get("manual_weight", 1.0))
                joints = dict(pose["joints"])
                if direction < 0:
                    joints = {k: (-v if not k.startswith(("leg", "ankle"))
                                  else v) for k, v in joints.items()}
                    # Mirror limbs left/right for facing.
                    mirrored = {}
                    for k, v in joints.items():
                        if "_l" in k:
                            mirrored[k.replace("_l", "_r")] = v
                        elif "_r" in k:
                            mirrored[k.replace("_r", "_l")] = v
                        else:
                            mirrored[k] = v
                    joints = mirrored
                for joint, value in manual.items():
                    if joint in joints:
                        delta = (value - joints[joint] + 180.0) % 360.0 - 180.0
                        joints[joint] = joints[joint] + delta * weight
                    else:
                        joints[joint] = value
                props["joints"] = joints
                props["x"] += proc.get("root_offset_x", 0.0) \
                    + direction * pose["dx"]
                props["y"] += pose["dy"]
                squash = max(0.85, min(1.12, pose.get("squash", 1.0)))
                props["scale_y"] *= squash
                props["scale_x"] *= direction / (squash ** 0.5)
                break
            else:
                # Between/after clips: hold accumulated travel of last clip.
                past = [c for c in clips
                        if frame > int(c.get("start_frame", 0))
                        + int(c.get("duration_frames", 48))]
                if past:
                    last = past[-1]
                    end_pose = pose_at(
                        last["name"],
                        int(last.get("duration_frames", 48))
                        / float(last.get("fps", 24)),
                        last.get("params"), (self.rig or {}).get("lengths"))
                    direction = -1 if last.get("direction", 1) < 0 else 1
                    props["x"] += last.get("root_offset_x", 0.0) \
                        + direction * end_pose["dx"]
        return props

    def bounds(self):
        if self.points:
            xs = [p[0] for p in self.points]; ys = [p[1] for p in self.points]
            return (self.x + min(xs), self.y + min(ys), self.x + max(xs), self.y + max(ys))
        w, h = self.width * abs(self.scale_x), self.height * abs(self.scale_y)
        if self.kind == "character":
            w, h = 220 * abs(self.scale_x), 340 * abs(self.scale_y)
            return (self.x - w / 2, self.y - h * 0.72, self.x + w / 2, self.y + h * 0.28)
        return (self.x - w / 2, self.y - h / 2, self.x + w / 2, self.y + h / 2)

    def duplicate(self):
        clone = copy.deepcopy(self)
        clone.id = uuid.uuid4().hex[:10]
        clone.name = self.name + " copy"
        clone.x += 30; clone.y += 30
        return clone

    def to_dict(self):
        d = {k: getattr(self, k) for k in
             ("kind", "id", "name", "x", "y", "rotation", "scale_x", "scale_y",
              "opacity", "visible", "locked", "color", "fill", "stroke_width",
              "width", "height", "points", "text", "font_size", "asset",
              "layer_id", "parent_id", "group_id", "rig", "procedural")}
        d["keyframes"] = {k: [kf.to_dict() for kf in v] for k, v in self.keyframes.items()}
        return d

    @classmethod
    def from_dict(cls, d):
        allowed = {f for f in cls.__dataclass_fields__} - {"keyframes"}
        obj = cls(**{k: v for k, v in d.items() if k in allowed})
        obj.keyframes = {k: [Keyframe.from_dict(x) for x in v]
                         for k, v in (d.get("keyframes") or {}).items()}
        return obj
