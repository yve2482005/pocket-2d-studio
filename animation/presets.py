"""Animation presets. idle/walk/run/jump/wave are procedural (absolute-time,
blended with manual keyframes); point/punch/fall/sit bake keyframes.
bake=True samples any procedural preset into editable keyframes."""
from .keyframes import add_keyframe
import math

def _k(obj, prop, frame, value, easing="ease_in_out"):
    add_keyframe(obj.keyframes.setdefault(prop, []), frame, value, easing)

def _joint(obj, joint, frame, value, easing="ease_in_out"):
    _k(obj, "joint:" + joint, frame, value, easing)

def apply_preset(obj, name, start=0, duration=48, fps=24, params=None,
                 bake=False, manual_weight=1.0):
    """Apply a preset starting at `start`. Returns list of props touched."""
    from .procedural import PROCEDURAL_PRESETS, pose_at, default_params
    if name in PROCEDURAL_PRESETS and not bake:
        merged = default_params(name, duration, fps)
        if params:
            merged.update(params)
        obj.procedural = {"name": name, "start_frame": int(start),
                          "duration_frames": int(duration), "fps": int(fps),
                          "params": merged,
                          "manual_weight": float(manual_weight)}
        return ["procedural:" + name]
    if name in PROCEDURAL_PRESETS and bake:
        merged = default_params(name, duration, fps)
        if params:
            merged.update(params)
        obj.procedural = None
        step = max(1, int(duration) // 24)
        for frame in range(int(start), int(start) + int(duration) + 1, step):
            pose = pose_at(name, (frame - start) / float(fps), merged,
                           (obj.rig or {}).get("lengths"))
            for joint, value in pose["joints"].items():
                _joint(obj, joint, frame, value, "linear")
            _k(obj, "x", frame, obj.x + pose["dx"], "linear")
            _k(obj, "y", frame, obj.y + pose["dy"], "linear")
        return sorted(obj.keyframes.keys())
    d = max(8, int(duration)); s = int(start); mid = s + d // 2; end = s + d
    base_x, base_y = obj.x, obj.y
    if name == "idle":
        for f, v in ((s, 0), (mid, -4), (end, 0)): _k(obj, "y", f, base_y + v)
        for f, v in ((s, 4), (mid, -4), (end, 4)): _joint(obj, "arm_l_upper", f, v)
        for f, v in ((s, -4), (mid, 4), (end, -4)): _joint(obj, "arm_r_upper", f, v)
    elif name in ("walk", "run"):
        amp = 34 if name == "walk" else 52
        dist = 260 if name == "walk" else 460
        steps = 4
        _k(obj, "x", s, base_x, "linear"); _k(obj, "x", end, base_x + dist, "linear")
        for i in range(steps + 1):
            f = s + round(d * i / steps); ph = 1 if i % 2 == 0 else -1
            _joint(obj, "leg_l_upper", f, amp * ph, "linear")
            _joint(obj, "leg_r_upper", f, -amp * ph, "linear")
            _joint(obj, "leg_l_lower", f, -18 if ph > 0 else -42, "linear")
            _joint(obj, "leg_r_lower", f, -42 if ph > 0 else -18, "linear")
            _joint(obj, "arm_l_upper", f, -amp * 0.7 * ph, "linear")
            _joint(obj, "arm_r_upper", f, amp * 0.7 * ph, "linear")
            _k(obj, "y", f, base_y - (6 if name == "run" and i % 2 else 0), "linear")
        _joint(obj, "torso", s, 6 if name == "walk" else 14)
        _joint(obj, "torso", end, 6 if name == "walk" else 14)
    elif name == "jump":
        for f, v in ((s, 0), (s + d // 4, 26), (mid, -150), (s + 3 * d // 4, 18), (end, 0)):
            _k(obj, "y", f, base_y + v)
        for j in ("arm_l_upper", "arm_r_upper"):
            for f, v in ((s, 0), (mid, 165), (end, 0)): _joint(obj, j, f, v)
        for j in ("leg_l_lower", "leg_r_lower"):
            for f, v in ((s, 0), (s + d // 4, -55), (mid, -12), (end, 0)): _joint(obj, j, f, v)
    elif name == "wave":
        for f, v in ((s, 0), (s + d // 5, 150), (end - d // 5, 150), (end, 0)):
            _joint(obj, "arm_r_upper", f, v)
        for i in range(5):
            f = s + d // 5 + round((d * 3 // 5) * i / 4)
            _joint(obj, "arm_r_lower", f, 28 if i % 2 else -18, "linear")
    elif name == "point":
        for f, v in ((s, 0), (s + d // 4, 88), (end - d // 4, 88), (end, 0)):
            _joint(obj, "arm_r_upper", f, v)
        _joint(obj, "arm_r_lower", s, 0); _joint(obj, "arm_r_lower", end, 0)
    elif name == "punch":
        for f, v in ((s, -30), (s + d // 3, 92), (mid, 92), (end, 0)):
            _joint(obj, "arm_r_upper", f, v, "ease_out")
        for f, v in ((s, -95), (s + d // 3, 0), (end, -10)):
            _joint(obj, "arm_r_lower", f, v, "ease_out")
        _joint(obj, "torso", s, -8); _joint(obj, "torso", s + d // 3, 14); _joint(obj, "torso", end, 0)
    elif name == "fall":
        _k(obj, "rotation", s, obj.rotation); _k(obj, "rotation", end, obj.rotation - 82, "ease_in")
        _k(obj, "y", s, base_y); _k(obj, "y", end, base_y + 60, "ease_in")
        for j in ("arm_l_upper", "arm_r_upper"):
            _joint(obj, j, s, 0); _joint(obj, j, end, 140)
    elif name == "sit":
        for f, v in ((s, 0), (mid, 78), (end, 78)):
            _joint(obj, "leg_l_upper", f, v); _joint(obj, "leg_r_upper", f, v)
        for f, v in ((s, 0), (mid, -80), (end, -80)):
            _joint(obj, "leg_l_lower", f, v); _joint(obj, "leg_r_lower", f, v)
        _k(obj, "y", s, base_y); _k(obj, "y", mid, base_y + 74); _k(obj, "y", end, base_y + 74)
    else:
        raise ValueError(f"Unknown preset: {name}")
    return sorted(obj.keyframes.keys())

PRESET_NAMES = ["idle", "walk", "run", "jump", "wave", "point", "punch", "fall", "sit"]
