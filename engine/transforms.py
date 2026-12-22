import math
def rotate_point(p, center, angle_deg):
    r = math.radians(angle_deg); c, s = math.cos(r), math.sin(r)
    x, y = p[0] - center[0], p[1] - center[1]
    return (center[0] + x * c - y * s, center[1] + x * s + y * c)
def hex_to_rgba(value, alpha=255):
    if isinstance(value, (list, tuple)):
        v = list(value) + [255]
        return tuple(int(x) for x in v[:3]) + (int(alpha),)
    h = str(value).lstrip("#")
    if len(h) == 3: h = "".join(ch * 2 for ch in h)
    if len(h) == 8: alpha = int(h[6:8], 16); h = h[:6]
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(alpha))
def lerp_color(a, b, t):
    ca, cb = hex_to_rgba(a), hex_to_rgba(b)
    return tuple(round(ca[i] + (cb[i] - ca[i]) * t) for i in range(4))
