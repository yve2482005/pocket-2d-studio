"""Two-bone IK solver (law of cosines). Angles in degrees, 0 = +x axis, CCW positive in math coords."""
import math

def solve_two_bone(origin, target, len1, len2, bend=1):
    """Return (joint_xy, end_xy, angle1_deg, angle2_deg_relative).
    bend=+1 bends the elbow/knee one way, -1 the other. Target is clamped to reach."""
    ox, oy = origin; tx, ty = target
    dx, dy = tx - ox, ty - oy
    dist = math.hypot(dx, dy)
    max_reach = (len1 + len2) * 0.999
    min_reach = abs(len1 - len2) * 1.001 + 1e-6
    dist = max(min_reach, min(dist, max_reach))
    base = math.atan2(dy, dx)
    cos_a = (len1 * len1 + dist * dist - len2 * len2) / (2 * len1 * dist)
    a = math.acos(max(-1.0, min(1.0, cos_a)))
    ang1 = base + bend * a
    jx, jy = ox + len1 * math.cos(ang1), oy + len1 * math.sin(ang1)
    ex, ey = ox + dist * math.cos(base), oy + dist * math.sin(base)
    ang2_abs = math.atan2(ey - jy, ex - jx)
    return (jx, jy), (ex, ey), math.degrees(ang1), math.degrees(ang2_abs - ang1)
