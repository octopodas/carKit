"""Level generators shared by the body definitions."""
import math

def pchip(points):
    """Monotone cubic through (y, z) points; flat beyond the ends."""
    xs = [p[0] for p in points]; ys = [p[1] for p in points]; n = len(xs)
    d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [d[0]] + [0.0] * (n - 2) + [d[-1]]
    # Fritsch-Carlson weighted harmonic slopes; zero at local extrema keeps it monotone.
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            w1 = 2 * (xs[i + 1] - xs[i]) + (xs[i] - xs[i - 1]); w2 = (xs[i + 1] - xs[i]) + 2 * (xs[i] - xs[i - 1])
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    def f(x):
        if x <= xs[0]: return ys[0]
        if x >= xs[-1]: return ys[-1]
        i = max(k for k in range(n - 1) if xs[k] <= x); h = xs[i + 1] - xs[i]; t = (x - xs[i]) / h
        h00 = 2 * t ** 3 - 3 * t ** 2 + 1; h10 = t ** 3 - 2 * t ** 2 + t; h01 = -2 * t ** 3 + 3 * t ** 2; h11 = t ** 3 - t ** 2
        return h00 * ys[i] + h10 * h * m[i] + h01 * ys[i + 1] + h11 * h * m[i + 1]
    return f

def zline(points, crown=0.0, w=1.0):
    """Height as a function of y (through points), plus a lateral crown that peaks on the centreline."""
    f = pchip(points)
    return lambda x, y: f(y) + crown * (1 - min(1.0, abs(x) / w) ** 2)

def level(yf, y0f, y0r, yr, w, z, nf=2.4, nr=2.4, pz=1.6, sides=3):
    """Half plan outline: front superellipse quarter, straight side, rear quarter (13 points).
    yf/yr: nose/tail tip y, y0f/y0r: where the side reaches full half-width w.
    z: constant, (front, side, rear) blended over the corner arcs, or f(x, y)."""
    if callable(z): zf_ = z
    else:
        zf, zs, zr = (z, z, z) if isinstance(z, (int, float)) else z
        zf_ = None
    pts = []
    def put(x, y, blend_target, c):
        if zf_: pts.append((x, y, zf_(x, y)))
        else: pts.append((x, y, zs + (blend_target - zs) * c ** pz))
    for phi in (0, 24, 48, 70, 90):
        a = math.radians(phi); s = math.sin(a); c = math.cos(a)
        put(w * s ** (2 / nf), y0f - (y0f - yf) * c ** (2 / nf), None if zf_ else zf, c)
    for k in range(1, sides + 1):
        y = y0f + (y0r - y0f) * k / (sides + 1); put(w, y, None if zf_ else zs, 0)
    for phi in (90, 70, 48, 24, 0):
        a = math.radians(phi); s = math.sin(a); c = math.cos(a)
        put(w * s ** (2 / nr), y0r + (yr - y0r) * c ** (2 / nr), None if zf_ else zr, c)
    return pts

def pole(y, z, n=13):
    return [(0.0, y, z)] * n
