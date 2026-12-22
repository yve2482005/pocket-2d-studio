"""Procedural character animation: deterministic poses from absolute time.

pose_at(name, t_seconds, params, rig_lengths) -> {
    "joints": {joint: degrees}, "dx": root travel, "dy": root bob,
    "squash": vertical squash factor (1 = neutral)}

Same (name, t, params) always yields the same pose, at any frame rate,
whether scrubbing in the editor or exporting. No randomness, no
accumulated state. Legs are driven by foot targets + two-bone IK so feet
plant during stance instead of sliding; arms counter-swing; pelvis,
torso and head get coordinated secondary motion.
"""
import math
from .rigging import DEFAULT_LENGTHS

def _clamp(v, lo, hi): return max(lo, min(hi, v))
def _lerp(a, b, t): return a + (b - a) * t
def _smooth(t):
    # Quintic smootherstep: zero 1st/2nd derivative at ends (no pops).
    t = _clamp(t, 0.0, 1.0)
    return t * t * t * (t * (t * 6 - 15) + 10)
def _ease_out(t): return 1 - (1 - _clamp(t, 0, 1)) ** 3
def _ease_in(t): return _clamp(t, 0, 1) ** 3

def _limb_angles(origin, target, len1, len2, bend):
    """IK: return (upper_angle, lower_relative_angle) in rig convention
    (0 = down, positive toward +x). bend=+1 knee/elbow forward... knees
    bend backward (shin trails), elbows bend forward."""
    dx, dy = target[0] - origin[0], target[1] - origin[1]
    dist = _clamp(math.hypot(dx, dy), abs(len1 - len2) + 0.01,
                  (len1 + len2) * 0.999)
    base = math.atan2(dx, dy)  # angle from straight-down
    cos_a = (len1 * len1 + dist * dist - len2 * len2) / (2 * len1 * dist)
    a = math.acos(_clamp(cos_a, -1, 1))
    upper = base + bend * a
    kx = origin[0] + len1 * math.sin(upper)
    ky = origin[1] + len1 * math.cos(upper)
    # Reachable end point along base direction at clamped distance.
    ex = origin[0] + dist * math.sin(base)
    ey = origin[1] + dist * math.cos(base)
    lower_abs = math.atan2(ex - kx, ey - ky)
    return math.degrees(upper), math.degrees(lower_abs - upper)

def _leg_angles(hip, foot, lengths):
    # Knee points forward (+x): thigh rotates forward of hip->foot line.
    return _limb_angles(hip, foot, lengths["upper_leg"],
                        lengths["lower_leg"], bend=1)

def _gait(t, params, lengths, running):
    """Walk/run cycle. One cycle = two steps. Feet plant in stance:
    stance foot moves backward relative to the pelvis at exactly root
    speed, so its world position is (nearly) stationary."""
    if running:
        cadence = params.get("cadence", 2.4)        # cycles per second
        step = params.get("stride", 118.0)          # step length, px
        stance_frac = 0.34                          # flight phase exists
        clearance = params.get("clearance", 48.0)
        bob_amp, lean = 17.0, params.get("lean", 16.0)
        arm_amp, elbow_base = 58.0, -78.0
    else:
        cadence = params.get("cadence", 1.55)
        step = params.get("stride", 76.0)
        stance_frac = 0.55
        clearance = params.get("clearance", 22.0)
        bob_amp, lean = 6.5, params.get("lean", 5.0)
        arm_amp, elbow_base = 24.0, -16.0
    intensity = params.get("intensity", 1.0)
    cycle = (t * cadence) % 1.0
    speed = 2.0 * step * cadence                    # px per second
    leg_len = lengths["upper_leg"] + lengths["lower_leg"]
    # Pelvis height: legs reach ground with a slight knee bend.
    pelvis_h = leg_len * (0.87 if not running else 0.92)
    bob = -abs(math.sin(2 * math.pi * cycle)) * bob_amp * intensity
    if running:
        # Flight: pelvis rises after push-off, dips at landing.
        bob = (math.sin(2 * math.pi * cycle * 2 - 0.6) * bob_amp * 0.7
               - bob_amp * 0.3) * intensity
    joints = {}
    feet = {}
    for side, phase_off in (("l", 0.0), ("r", 0.5)):
        p = (cycle + phase_off) % 1.0
        hip = ((-1 if side == "l" else 1) * lengths["hip_w"], 0.0)
        if p < stance_frac:
            u = p / stance_frac
            # Planted: relative x travels backward at root speed.
            foot_x = step * 0.5 - speed * (u * stance_frac / cadence) \
                + (step * 0.5 - speed * stance_frac / cadence) * 0  # see below
            # Exact plant: start ahead, end behind by speed*stance_time.
            travel = speed * stance_frac / cadence
            foot_x = travel / 2 - travel * u
            foot_y = pelvis_h + (2.0 if running and u > 0.8 else 0.0)
            ankle = -12 * math.sin(math.pi * u) + (18 * u if running else 6 * u)
        else:
            u = (p - stance_frac) / (1 - stance_frac)
            travel = speed * stance_frac / cadence
            foot_x = _lerp(-travel / 2, travel / 2, _smooth(u))
            lift = math.sin(math.pi * u) ** (1.2 if running else 2.0)
            foot_y = pelvis_h - clearance * lift * intensity
            ankle = 14 * math.sin(math.pi * u)
        feet[side] = (foot_x, foot_y)
        upper, lower = _leg_angles(hip, (foot_x, foot_y - bob), lengths)
        joints[f"leg_{side}_upper"] = upper - (-4 if side == "l" else 4)
        joints[f"leg_{side}_lower"] = lower
        joints[f"ankle_{side}"] = ankle
    # Arms counter-swing against same-side leg; elbows pump when running.
    swing = math.sin(2 * math.pi * cycle)
    for side, sign in (("l", 1), ("r", -1)):
        joints[f"arm_{side}_upper"] = arm_amp * intensity * swing * sign - lean * 0.4
        joints[f"arm_{side}_lower"] = elbow_base \
            - (20 if running else 8) * intensity * (0.5 + 0.5 * swing * sign)
        joints[f"wrist_{side}"] = 8 * math.sin(2 * math.pi * cycle - 0.9) * sign
    # Pelvis roll/yaw illusion + torso counter-rotation + head stabilize.
    joints["pelvis"] = 4.5 * math.sin(2 * math.pi * cycle) * intensity
    joints["torso"] = lean + 5.0 * math.sin(2 * math.pi * cycle + math.pi) * intensity
    joints["neck"] = -lean * 0.55 + 2.0 * math.sin(4 * math.pi * cycle)
    joints["head"] = -3.0 * math.sin(2 * math.pi * cycle) * intensity
    return {"joints": joints, "dx": speed * t,
            "dy": bob + (leg_len - pelvis_h),
            "squash": 1.0, "feet": feet, "speed": speed, "cycle": cycle}

def _idle(t, params, lengths):
    period = params.get("period", 4.0)
    w = 2 * math.pi * t / period
    breath = math.sin(w)
    joints = {
        "pelvis": 1.2 * math.sin(w + 0.4),
        "torso": 1.6 * breath,
        "neck": -1.2 * breath + 2.5 * math.sin(w + 1.0),
        "head": 3.0 * math.sin(w + 0.6),
        "arm_l_upper": 3.0 + 2.2 * breath,
        "arm_r_upper": -3.0 - 2.2 * breath,
        "arm_l_lower": -7 - 2 * breath,
        "arm_r_lower": -7 - 2 * breath,
        "wrist_l": 3 * math.sin(w - 0.8), "wrist_r": -3 * math.sin(w - 0.8),
        "leg_l_upper": 1.5, "leg_r_upper": -1.5,
        "leg_l_lower": -2.0, "leg_r_lower": -2.0,
        "ankle_l": 0.0, "ankle_r": 0.0,
    }
    return {"joints": joints, "dx": 0.0, "dy": 2.2 * breath,
            "squash": 1.0 + 0.008 * breath}

def _wave(t, params, lengths):
    duration = params.get("duration", 2.4)
    waves = params.get("waves", 3)
    u = _clamp(t / duration, 0.0, 1.0) if duration > 0 else 1.0
    raise_u = _smooth(u / 0.16) if u < 0.16 else 1.0
    lower_u = _smooth((u - 0.84) / 0.16) if u > 0.84 else 0.0
    lift = raise_u * (1 - lower_u)
    wave_phase = _clamp((u - 0.16) / 0.68, 0.0, 1.0)
    osc = math.sin(wave_phase * waves * 2 * math.pi)
    osc_lag = math.sin(wave_phase * waves * 2 * math.pi - 0.85)
    joints = {
        # Shoulder raises, elbow bends, forearm+wrist do the waving.
        "arm_r_upper": 162 * lift,
        "arm_r_lower": (-26 + 30 * osc) * lift,
        "wrist_r": 24 * osc_lag * lift,
        "arm_l_upper": 5 * lift, "arm_l_lower": -10 * lift, "wrist_l": 0.0,
        "torso": -4.5 * lift + 1.5 * osc * lift,
        "neck": 5.0 * lift, "head": 6.0 * lift + 2.0 * osc_lag * lift,
        "pelvis": 1.5 * lift,
        "leg_l_upper": 2.0, "leg_r_upper": -2.0,
        "leg_l_lower": -2.5, "leg_r_lower": -2.5,
        "ankle_l": 0.0, "ankle_r": 0.0,
    }
    return {"joints": joints, "dx": 0.0, "dy": -3.0 * lift,
            "squash": 1.0}

def _jump(t, params, lengths):
    """Piecewise jump: crouch -> takeoff -> projectile flight -> landing
    absorb -> settle. Height/duration configurable; feet stay planted
    (via IK) while crouching/landing."""
    duration = params.get("duration", 1.5)
    height = params.get("height", 190.0)
    u = _clamp(t / duration, 0.0, 1.0) if duration > 0 else 1.0
    leg_len = lengths["upper_leg"] + lengths["lower_leg"]
    crouch_end, takeoff_end, land_start, absorb_end = 0.20, 0.30, 0.76, 0.90
    if u < crouch_end:                       # anticipation crouch
        k = _smooth(u / crouch_end)
        dy = 44 * k; squash = 1 - 0.10 * k
        arm = -34 * k; torso = 13 * k; tuck = 0.0
    elif u < takeoff_end:                    # explosive extension
        k = _ease_out((u - crouch_end) / (takeoff_end - crouch_end))
        dy = _lerp(44, -height * 0.16, k); squash = _lerp(0.90, 1.07, k)
        arm = _lerp(-34, 158, k); torso = _lerp(13, -4, k); tuck = 0.15 * k
    elif u < land_start:                     # projectile flight
        k = (u - takeoff_end) / (land_start - takeoff_end)
        # True parabola: fast rise, slow apex, fast fall.
        dy = -height * (1 - (2 * k - 1) ** 2) - height * 0.0
        dy = min(dy, -height * 0.16) if k < 0.1 else dy
        squash = 1.04 - 0.05 * math.sin(math.pi * k)
        arm = 150 - 58 * math.sin(math.pi * k)
        torso = -4 + 9 * k
        tuck = math.sin(math.pi * k)         # knees tuck toward apex
    elif u < absorb_end:                     # landing absorb
        k = _ease_out((u - land_start) / (absorb_end - land_start))
        dy = _lerp(0, 40, k); squash = _lerp(1.0, 0.90, k)
        arm = _lerp(92, 26, k); torso = _lerp(5, 15, k); tuck = 0.0
    else:                                    # recovery / settle
        k = (u - absorb_end) / (1 - absorb_end)
        settle = math.sin(k * math.pi * 1.6) * (1 - k)
        dy = 40 * (1 - _smooth(k)) + 5 * settle
        squash = 0.90 + 0.10 * _smooth(k) + 0.015 * settle
        arm = 26 * (1 - _smooth(k)); torso = 15 * (1 - _smooth(k)); tuck = 0.0
    joints = {"torso": torso, "pelvis": torso * 0.35,
              "neck": -torso * 0.6, "head": -torso * 0.25,
              "arm_l_upper": arm, "arm_r_upper": arm * 0.94,
              "arm_l_lower": -14 - 26 * tuck, "arm_r_lower": -14 - 26 * tuck,
              "wrist_l": 10 * tuck, "wrist_r": 10 * tuck}
    airborne = takeoff_end <= u < land_start
    for side, sign in (("l", -1), ("r", 1)):
        hip = (sign * lengths["hip_w"], 0.0)
        if airborne:
            foot = (sign * 26 + 18 * tuck, leg_len * (0.94 - 0.34 * tuck))
        else:
            # Planted feet: pelvis drops toward them during crouch/land.
            foot = (sign * 30, leg_len * 0.985 - dy)
        upper, lower = _leg_angles(hip, foot, lengths)
        joints[f"leg_{side}_upper"] = upper - sign * 4
        joints[f"leg_{side}_lower"] = lower
        joints[f"ankle_{side}"] = -18 * tuck if airborne else 6
    return {"joints": joints, "dx": 0.0, "dy": dy, "squash": squash}

def _land(t, params, lengths):
    """Landing: impact crouch with planted feet, arms counterbalance,
    then recovery to standing with a small settle."""
    duration = params.get("duration", 0.75)
    u = _clamp(t / duration, 0.0, 1.0) if duration > 0 else 1.0
    if u < 0.35:
        k = _ease_out(u / 0.35)
        dy = 46 * k; squash = 1 - 0.11 * k; arm = 64 * k; torso = 17 * k
    else:
        k = (u - 0.35) / 0.65
        settle = math.sin(k * math.pi * 1.5) * (1 - k)
        dy = 46 * (1 - _smooth(k)) + 4 * settle
        squash = 0.89 + 0.11 * _smooth(k) + 0.012 * settle
        arm = 64 * (1 - _smooth(k)); torso = 17 * (1 - _smooth(k))
    leg_len = lengths["upper_leg"] + lengths["lower_leg"]
    joints = {"torso": torso, "pelvis": torso * 0.35, "neck": -torso * 0.6,
              "head": -torso * 0.25, "arm_l_upper": arm,
              "arm_r_upper": arm * 0.9, "arm_l_lower": -22,
              "arm_r_lower": -22, "wrist_l": 8, "wrist_r": 8}
    for side, sign in (("l", -1), ("r", 1)):
        hip = (sign * lengths["hip_w"], 0.0)
        foot = (sign * 32, leg_len * 0.985 - dy)
        upper, lower = _leg_angles(hip, foot, lengths)
        joints[f"leg_{side}_upper"] = upper - sign * 4
        joints[f"leg_{side}_lower"] = lower
        joints[f"ankle_{side}"] = 6
    return {"joints": joints, "dx": 0.0, "dy": dy, "squash": squash}

def _punch(t, params, lengths):
    """Anticipation windup -> fast strike -> hold -> recover, torso twist."""
    duration = params.get("duration", 1.0)
    u = _clamp(t / duration, 0.0, 1.0) if duration > 0 else 1.0
    if u < 0.30:
        k = _smooth(u / 0.30); arm = -38 * k; elbow = -105 * k
        torso = -14 * k; dx = -14 * k
    elif u < 0.48:
        k = _ease_out((u - 0.30) / 0.18)
        arm = _lerp(-38, 68, k); elbow = _lerp(-105, -4, k)
        torso = _lerp(-14, 18, k); dx = _lerp(-14, 26, k)
    elif u < 0.62:
        arm, elbow, torso, dx = 68, -4, 18, 26
    else:
        k = _smooth((u - 0.62) / 0.38)
        arm = 68 * (1 - k); elbow = -4 - 30 * k * (1 - k)
        torso = 18 * (1 - k); dx = 26 * (1 - k)
    leg_len = lengths["upper_leg"] + lengths["lower_leg"]
    joints = {"torso": torso, "pelvis": torso * 0.4, "neck": -torso * 0.5,
              "head": -torso * 0.3, "arm_r_upper": arm,
              "arm_r_lower": elbow, "wrist_r": 0,
              "arm_l_upper": -arm * 0.45, "arm_l_lower": -70,
              "wrist_l": 0}
    for side, sign, fx in (("l", -1, -44), ("r", 1, 40)):
        hip = (sign * lengths["hip_w"], 0.0)
        upper, lower = _leg_angles(hip, (fx, leg_len * 0.97), lengths)
        joints[f"leg_{side}_upper"] = upper - sign * 4
        joints[f"leg_{side}_lower"] = lower
        joints[f"ankle_{side}"] = 4
    return {"joints": joints, "dx": dx, "dy": 4 * abs(torso) / 18,
            "squash": 1.0}

def _fall(t, params, lengths):
    """Trip -> rotate to ground -> impact bounce -> lie still."""
    duration = params.get("duration", 1.5)
    u = _clamp(t / duration, 0.0, 1.0) if duration > 0 else 1.0
    if u < 0.55:
        k = _ease_in(u / 0.55); rot = 82 * k; dy = 62 * k * k
        arm = 130 * k
    elif u < 0.75:
        k = (u - 0.55) / 0.20
        bounce = math.sin(k * math.pi) * (1 - k)
        rot = 82 - 7 * bounce; dy = 62 - 8 * bounce; arm = 130 - 24 * k
    else:
        rot, dy, arm = 82, 62, 106
    joints = {"pelvis": rot, "torso": rot * 0.12, "neck": -rot * 0.18,
              "head": -rot * 0.1, "arm_l_upper": arm, "arm_r_upper": arm * 0.85,
              "arm_l_lower": -24, "arm_r_lower": -34, "wrist_l": 0, "wrist_r": 0,
              "leg_l_upper": -6, "leg_r_upper": 10, "leg_l_lower": -14,
              "leg_r_lower": -26, "ankle_l": 20, "ankle_r": 20}
    return {"joints": joints, "dx": 30 * (rot / 82), "dy": dy,
            "squash": 1.0}

def _get_up(t, params, lengths):
    """Reverse of fall: push up, crouch, stand with settle."""
    duration = params.get("duration", 1.5)
    u = _clamp(t / duration, 0.0, 1.0) if duration > 0 else 1.0
    fall_pose = _fall((1 - _smooth(u)) * duration, params, lengths)
    joints = dict(fall_pose["joints"])
    if 0.45 < u < 0.8:  # crouch mid-rise
        k = math.sin((u - 0.45) / 0.35 * math.pi)
        joints["leg_l_lower"] -= 38 * k; joints["leg_r_lower"] -= 38 * k
        joints["torso"] += 16 * k
    return {"joints": joints, "dx": fall_pose["dx"],
            "dy": fall_pose["dy"], "squash": 1.0}

def _step_back(t, params, lengths):
    pose = _gait(t, {**params, "cadence": params.get("cadence", 1.2),
                     "stride": params.get("stride", 62.0)}, lengths,
                 running=False)
    pose = dict(pose); pose["dx"] = -abs(pose["dx"])
    return pose

_POSES = {
    "idle": _idle, "wave": _wave, "jump": _jump, "land": _land,
    "punch": _punch, "fall": _fall, "get_up": _get_up,
    "step_back": _step_back,
    "walk": lambda t, p, l: _gait(t, p, l, running=False),
    "run": lambda t, p, l: _gait(t, p, l, running=True),
}
PROCEDURAL_PRESETS = tuple(_POSES.keys())

def pose_at(name, t_seconds, params=None, rig_lengths=None):
    if name not in _POSES:
        raise ValueError(f"Unknown procedural preset: {name}")
    lengths = dict(DEFAULT_LENGTHS)
    if rig_lengths:
        lengths.update(rig_lengths)
    return _POSES[name](max(0.0, float(t_seconds)), dict(params or {}), lengths)

def default_params(name, duration_frames=48, fps=24):
    seconds = duration_frames / float(fps)
    if name == "walk":
        return {"cadence": 1.55, "stride": 76.0, "intensity": 1.0}
    if name == "run":
        return {"cadence": 2.4, "stride": 118.0, "intensity": 1.0, "lean": 16.0}
    if name == "jump":
        return {"duration": seconds, "height": 190.0}
    if name == "wave":
        return {"duration": seconds, "waves": 3}
    if name in ("land", "punch", "fall", "get_up"):
        return {"duration": seconds}
    if name == "step_back":
        return {"cadence": 1.2, "stride": 62.0, "intensity": 0.9}
    return {"period": 4.0}
