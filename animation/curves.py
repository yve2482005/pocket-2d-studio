"""Easing curves. Input t in [0,1], output eased t in [0,1]."""
def _clamp(t): return max(0.0, min(1.0, t))
def step(t): return 0.0 if _clamp(t) < 1.0 else 1.0
def linear(t): return _clamp(t)
def ease_in(t): t = _clamp(t); return t * t
def ease_out(t): t = _clamp(t); return 1 - (1 - t) * (1 - t)
def ease_in_out(t):
    t = _clamp(t)
    return 2 * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 2) / 2
def cubic_bezier(t, x1=0.42, y1=0.0, x2=0.58, y2=1.0):
    """CSS-style cubic Bézier easing (default = ease-in-out shape).
    Solves x(u)=t by Newton iteration, returns y(u)."""
    t = _clamp(t)
    if t in (0.0, 1.0):
        return t
    def bx(u):
        return 3 * (1 - u) ** 2 * u * x1 + 3 * (1 - u) * u ** 2 * x2 + u ** 3
    def by(u):
        return 3 * (1 - u) ** 2 * u * y1 + 3 * (1 - u) * u ** 2 * y2 + u ** 3
    def dbx(u):
        return (3 * (1 - u) ** 2 * x1 + 6 * (1 - u) * u * (x2 - x1)
                + 3 * u ** 2 * (1 - x2))
    u = t
    for _ in range(8):
        err = bx(u) - t
        if abs(err) < 1e-6:
            break
        slope = dbx(u)
        if abs(slope) < 1e-6:
            break
        u = _clamp(u - err / slope)
    return by(u)
def hermite(t):
    """Smoothstep (Hermite) easing: zero slope at both ends."""
    t = _clamp(t)
    return t * t * (3 - 2 * t)
EASINGS = {"step": step, "linear": linear, "ease_in": ease_in,
           "ease_out": ease_out, "ease_in_out": ease_in_out,
           "bezier": cubic_bezier, "hermite": hermite}
def apply_easing(name, t):
    return EASINGS.get(name, linear)(t)
