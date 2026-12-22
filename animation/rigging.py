"""Hierarchical 2D character rig (v2) + forward kinematics.

Hierarchy:
    root (pelvis) ─ torso ─ neck ─ head
                  │       ├ shoulder_l ─ upper arm ─ forearm ─ hand
                  │       └ shoulder_r ─ upper arm ─ forearm ─ hand
                  ├ hip_l ─ thigh ─ shin ─ foot
                  └ hip_r ─ thigh ─ shin ─ foot

Coordinate convention: character local space, origin at pelvis center,
+y DOWN (screen), limb angle 0 = straight down, positive swings toward +x.
Torso/pelvis angle 0 = upright. Every child inherits its parent's
transform; each part rotates around its own joint pivot, so limbs can
never detach and lengths never stretch.

Rig data (JSON-serializable, backward compatible with v0.1 rigs — missing
keys fall back to defaults):
    style, lengths{torso,neck,head_r,shoulder_w,hip_w,upper_arm,lower_arm,
    hand,upper_leg,lower_leg,foot}, angles{joint: degrees}, colors,
    line_width, expression, shadow
"""
import math, copy

JOINTS = ["pelvis", "torso", "neck", "head",
          "arm_l_upper", "arm_l_lower", "wrist_l",
          "arm_r_upper", "arm_r_lower", "wrist_r",
          "leg_l_upper", "leg_l_lower", "ankle_l",
          "leg_r_upper", "leg_r_lower", "ankle_r"]

DEFAULT_LENGTHS = {"torso": 84, "neck": 14, "head_r": 30,
                   "shoulder_w": 20, "hip_w": 10,
                   "upper_arm": 60, "lower_arm": 54, "hand": 20,
                   "upper_leg": 70, "lower_leg": 66, "foot": 26}

def default_rig(style="stickman", proportions=None):
    cartoon = style == "cartoon"
    lengths = dict(DEFAULT_LENGTHS)
    if cartoon:
        lengths["head_r"] = 34
    if proportions:
        lengths.update({k: float(v) for k, v in proportions.items()
                        if k in lengths})
    return {
        "style": style,
        "lengths": lengths,
        "angles": {j: 0.0 for j in JOINTS},
        "colors": {"body": "#1f2430", "head": "#f2c79b" if cartoon else "#1f2430",
                   "shirt": "#2e86ab" if cartoon else "#1f2430",
                   "pants": "#3b3f8f" if cartoon else "#1f2430",
                   "accent": "#e4572e"},
        "line_width": 16 if cartoon else 11,
        "expression": "happy" if cartoon else "neutral",
        "shadow": True,
    }

def _lengths(rig):
    lengths = dict(DEFAULT_LENGTHS)
    lengths.update(rig.get("lengths") or {})
    return lengths

def _dir(angle_deg):
    """Unit vector for a limb angle: 0 = down, positive toward +x."""
    r = math.radians(angle_deg)
    return (math.sin(r), math.cos(r))

def _add(p, v, length):
    return (p[0] + v[0] * length, p[1] + v[1] * length)

def _perp(v):
    return (v[1], -v[0])  # rotate direction 90 degrees

def compute_pose(rig, angle_overrides=None):
    """Return {'points', 'segments', 'head_r', 'angles'} in local space.
    Segments are (name, p1, p2) with shared endpoints — connected by
    construction."""
    lengths = _lengths(rig)
    angles = {j: 0.0 for j in JOINTS}
    angles.update(rig.get("angles") or {})
    if angle_overrides:
        angles.update(angle_overrides)

    pelvis = (0.0, 0.0)
    pelvis_dir = _dir(angles["pelvis"] + 180)          # up when upright
    pelvis_side = _perp(_dir(angles["pelvis"]))
    torso_angle = angles["pelvis"] + angles["torso"]
    torso_dir = _dir(torso_angle + 180)
    torso_side = _perp(_dir(torso_angle))
    chest = _add(pelvis, torso_dir, lengths["torso"])
    neck_angle = torso_angle + angles["neck"]
    neck_top = _add(chest, _dir(neck_angle + 180), lengths["neck"])
    head_angle = neck_angle + angles["head"]
    head_center = _add(neck_top, _dir(head_angle + 180), lengths["head_r"] * 0.92)

    pts = {"hip": pelvis, "pelvis": pelvis, "chest": chest,
           "shoulder": chest, "neck": neck_top, "head": head_center}
    segments = [("pelvis", _add(pelvis, pelvis_side, -lengths["hip_w"]),
                 _add(pelvis, pelvis_side, lengths["hip_w"])),
                ("torso", pelvis, chest),
                ("neck", chest, neck_top)]
    for side, sign in (("l", -1), ("r", 1)):
        shoulder = _add(chest, torso_side, sign * lengths["shoulder_w"])
        ua = torso_angle + angles[f"arm_{side}_upper"] + sign * 8
        elbow = _add(shoulder, _dir(ua), lengths["upper_arm"])
        fa = ua + angles[f"arm_{side}_lower"]
        wrist = _add(elbow, _dir(fa), lengths["lower_arm"])
        hand_dir = _dir(fa + angles[f"wrist_{side}"])
        hand = _add(wrist, hand_dir, lengths["hand"])
        pts[f"shoulder_{side}"] = shoulder
        pts[f"elbow_{side}"] = elbow
        pts[f"wrist_{side}"] = wrist
        pts[f"hand_{side}"] = hand
        segments.append((f"arm_{side}_upper", shoulder, elbow))
        segments.append((f"arm_{side}_lower", elbow, wrist))
        segments.append((f"hand_{side}", wrist, hand))

        hip = _add(pelvis, pelvis_side, sign * lengths["hip_w"])
        ul = angles["pelvis"] + angles[f"leg_{side}_upper"] + sign * 4
        knee = _add(hip, _dir(ul), lengths["upper_leg"])
        ll = ul + angles[f"leg_{side}_lower"]
        ankle = _add(knee, _dir(ll), lengths["lower_leg"])
        # Foot points forward (+x) when ankle angle is 0, rotating with shin.
        foot_angle = ll + 90 + angles[f"ankle_{side}"]
        foot = _add(ankle, _dir(foot_angle), lengths["foot"])
        pts[f"hip_{side}"] = hip
        pts[f"knee_{side}"] = knee
        pts[f"ankle_{side}"] = ankle
        pts[f"foot_{side}"] = foot
        segments.append((f"leg_{side}_upper", hip, knee))
        segments.append((f"leg_{side}_lower", knee, ankle))
        segments.append((f"foot_{side}", ankle, foot))
    return {"points": pts, "segments": segments,
            "head_r": lengths["head_r"], "angles": angles,
            "lengths": lengths}

def ground_offset(rig):
    """Distance from pelvis origin to the soles in rest pose."""
    lengths = _lengths(rig)
    return lengths["upper_leg"] + lengths["lower_leg"]

def duplicate_rig(rig):
    return copy.deepcopy(rig)
