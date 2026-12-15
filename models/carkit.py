"""carkit: procedural coachbuilding for carKit (Blender 5.x, run headless).

Axes: Blender Z up, nose toward -Y, left side +X. Units are metres.

A body is one continuous lofted skin. Each *level* is a half plan-outline (front
centre -> left side -> rear centre) at some height; levels are stacked from the
floor pole to the roof pole and interpolated with centripetal Catmull-Rom splines
in both directions, so reflections flow across every panel. Doors, lids, windows
and wheel arches are outlines projected onto that skin, then cut by constrained
Delaunay triangulation in the (theta, t) parameter domain; each piece keeps the
analytic surface normals, so panels on either side of a gap stay optically true.
"""
import bpy, bmesh, math, random
import numpy as np
from mathutils import Vector, Matrix, geometry
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

EPS = 1e-9

# ---------------------------------------------------------------- splines
def _cr(p0, p1, p2, p3, u, alpha=.5):
    """Centripetal Catmull-Rom (Barry-Goldman), vectorised over leading axis."""
    d01 = np.maximum(np.linalg.norm(p1 - p0, axis=-1), 1e-7) ** alpha
    d12 = np.maximum(np.linalg.norm(p2 - p1, axis=-1), 1e-7) ** alpha
    d23 = np.maximum(np.linalg.norm(p3 - p2, axis=-1), 1e-7) ** alpha
    t0 = np.zeros_like(d01); t1 = t0 + d01; t2 = t1 + d12; t3 = t2 + d23
    t = (t1 + u * (t2 - t1))[..., None]
    t0, t1, t2, t3 = t0[..., None], t1[..., None], t2[..., None], t3[..., None]
    a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
    a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
    a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
    b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
    b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
    return (t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2

def spline(points, samples_per_seg=12, closed=False):
    """Dense centripetal CR through 3D points (list) -> list of Vectors."""
    P = np.array([tuple(p) for p in points], float)
    if closed:
        E = np.vstack([P[-1:], P, P[:2]]); n = len(P)
    else:
        E = np.vstack([2 * P[:1] - P[1:2], P, 2 * P[-1:] - P[-2:-1]]); n = len(P) - 1
    out = []
    for i in range(n):
        u = np.linspace(0, 1, samples_per_seg, endpoint=False)
        seg = _cr(np.repeat(E[i:i+1], len(u), 0), np.repeat(E[i+1:i+2], len(u), 0), np.repeat(E[i+2:i+3], len(u), 0), np.repeat(E[i+3:i+4], len(u), 0), u)
        out.extend(Vector(p) for p in seg)
    if not closed: out.append(Vector(P[-1]))
    return out

def mirror(p):
    return np.stack([-p[..., 0], p[..., 1], p[..., 2]], -1)

# ---------------------------------------------------------------- body skin
class Body:
    """levels: list of lists of (x, y, z) half-outline control points, all the same length n.
    levels[0] and levels[-1] are poles (every point identical)."""
    def __init__(self, levels):
        self.L = [np.array(l, float) for l in levels]
        self.n = len(self.L[0]); self.K = len(self.L)
        assert all(len(l) == self.n for l in self.L)
        # Plan ghosts: the outline continues across the centre plane as its own mirror image.
        self.E = [np.vstack([mirror(l[1:2]), l, mirror(l[-2:-1])]) for l in self.L]

    def _level(self, k, th):
        seg = np.clip(np.floor(th).astype(int), 0, self.n - 2); u = th - seg; E = self.E[k]
        return _cr(E[seg], E[seg + 1], E[seg + 2], E[seg + 3], u)

    def _eval_core(self, th, t):
        th = np.asarray(th, float); t = np.asarray(t, float)
        pts = np.stack([self._level(k, th) for k in range(self.K)])  # K,N,3
        bot, top = pts[0], pts[-1]
        gb = np.stack([2 * bot[:, 0] - pts[1][:, 0], 2 * bot[:, 1] - pts[1][:, 1], pts[1][:, 2]], -1)
        gt = np.stack([2 * top[:, 0] - pts[-2][:, 0], 2 * top[:, 1] - pts[-2][:, 1], pts[-2][:, 2]], -1)
        E = np.concatenate([gb[None], pts, gt[None]], 0)  # K+2,N,3
        seg = np.clip(np.floor(t).astype(int), 0, self.K - 2); u = t - seg; idx = np.arange(len(th))
        return _cr(E[seg, idx], E[seg + 1, idx], E[seg + 2, idx], E[seg + 3, idx], u)

    def eval(self, th, t):
        """Surface points for parameter arrays; theta outside [0, n-1] mirrors across the centre plane."""
        th = np.atleast_1d(np.asarray(th, float)); t = np.clip(np.atleast_1d(np.asarray(t, float)), 0, self.K - 1)
        lo = th < 0; hi = th > self.n - 1
        tt = np.where(lo, -th, np.where(hi, 2 * (self.n - 1) - th, th))
        p = self._eval_core(tt, t)
        return np.where((lo | hi)[:, None], mirror(p), p)

    def normal(self, th, t, h=1e-3):
        th = np.atleast_1d(np.asarray(th, float)); t = np.atleast_1d(np.asarray(t, float))
        dth = self.eval(th + h, t) - self.eval(th - h, t)
        t1 = np.clip(t + h, 0, self.K - 1); t0 = np.clip(t - h, 0, self.K - 1)
        dt = self.eval(th, t1) - self.eval(th, t0)
        n = np.cross(dth, dt); ln = np.linalg.norm(n, axis=1)
        n = n / np.maximum(ln, 1e-12)[:, None]
        # Poles: the skin is horizontal there by construction.
        n[t >= self.K - 1 - 1e-4] = (0, 0, 1); n[t <= 1e-4] = (0, 0, -1)
        return n

    # --------------------------------------------------- projection lookup
    def build_lookup(self, nth=240, nt=160):
        """Dense triangulated proxy of the half skin for ray casting outlines onto it."""
        th = np.linspace(0, self.n - 1, nth); t = np.linspace(0, self.K - 1, nt)
        TH, T = np.meshgrid(th, t, indexing='ij')
        P = self.eval(TH.ravel(), T.ravel())
        verts = [Vector(p) for p in P]; polys = []; self._uv = np.stack([TH.ravel(), T.ravel()], 1)
        for i in range(nth - 1):
            for j in range(nt - 1):
                a = i * nt + j; b = (i + 1) * nt + j
                polys += [(a, b, b + 1), (a, b + 1, a + 1)]
        m = len(verts); verts += [Vector((-v.x, v.y, v.z)) for v in verts]
        polys += [(a + m, c + m, b_ + m) for a, b_, c in polys]
        self._uv = np.vstack([self._uv, self._uv]); self._half = m
        self._polys = polys; self._verts = verts
        self.bvh = BVHTree.FromPolygons(verts, polys, epsilon=0.0)

    def project(self, point, direction, exact=False):
        """Cast from a 3D point along direction; return (theta, t) of the first hit, or None. The proxy's (theta, t) are
        interpolated linearly across its triangles, which lands up to 2 mm off the ray where the levels' spacing changes
        (the skin's speed in t jumps at a level): an outline crossing such a level at a shallow angle bends there.
        `exact` moves the hit onto the ray on the skin itself (Gauss-Newton)."""
        loc, nrm, idx, dist = self.bvh.ray_cast(Vector(point), Vector(direction).normalized(), 50)
        if loc is None: return None
        a, b, c = self._polys[idx]; va, vb, vc = self._verts[a], self._verts[b], self._verts[c]
        w = geometry.barycentric_transform(loc, va, vb, vc, Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)))
        uv = w.x * self._uv[a] + w.y * self._uv[b] + w.z * self._uv[c]
        left = a >= self._half
        if exact: uv = self._onto_ray(uv, point, direction, left)
        return float(uv[0]), float(uv[1]), left

    def _onto_ray(self, uv, point, direction, left, steps=8, h=1e-4):
        """The (theta, t) near uv whose skin point lies on the ray (a hit on the left half is solved on its mirror)."""
        o = np.array(point, float); d = np.array(direction, float); d /= np.linalg.norm(d)
        if left: o[0] = -o[0]; d[0] = -d[0]
        Q = np.eye(3) - np.outer(d, d)
        th, t = float(uv[0]), float(uv[1])
        for _ in range(steps):
            P = self.eval([th, th + h, th], [t, t, min(t + h, self.K - 1)])
            r = Q @ (P[0] - o)
            if np.linalg.norm(r) < 1e-7: break
            J = Q @ np.stack([(P[1] - P[0]) / h, (P[2] - P[0]) / h], 1)
            step, *_ = np.linalg.lstsq(J, -r, rcond=None)
            th = min(max(th + step[0], 0.0), self.n - 1); t = min(max(t + step[1], 0.0), self.K - 1)
        return th, t

class SectionBody(Body):
    """A body lofted lengthwise, for long narrow pre-war coachwork: each level is a cross-section at some y, listed
    from the top centre down the side to the bottom centre, and the poles are the nose (first) and the tail (last).
    Theta runs down the section and t from nose to tail, so the domain's CCW orientation is still outward on the right
    half and everything built on Body (the cutter, panels, details) works unchanged."""
    def _eval_core(self, th, t):
        th = np.asarray(th, float); t = np.asarray(t, float)
        pts = np.stack([self._level(k, th) for k in range(self.K)])
        bot, top = pts[0], pts[-1]
        # Beyond each pole the meridian carries on through it on the far side of the section, so the skin closes
        # round the nose and the tail square to the car's length.
        gb = np.stack([2 * bot[:, 0] - pts[1][:, 0], pts[1][:, 1], 2 * bot[:, 2] - pts[1][:, 2]], -1)
        gt = np.stack([2 * top[:, 0] - pts[-2][:, 0], pts[-2][:, 1], 2 * top[:, 2] - pts[-2][:, 2]], -1)
        E = np.concatenate([gb[None], pts, gt[None]], 0)
        seg = np.clip(np.floor(t).astype(int), 0, self.K - 2); u = t - seg; idx = np.arange(len(th))
        return _cr(E[seg, idx], E[seg + 1, idx], E[seg + 2, idx], E[seg + 3, idx], u)

    def normal(self, th, t, h=1e-3):
        n = Body.normal(self, th, t, h)
        t = np.atleast_1d(np.asarray(t, float))
        n[t >= self.K - 1 - 1e-4] = (0, 1, 0); n[t <= 1e-4] = (0, -1, 0)
        return n

    def project(self, point, direction, exact=False):
        # A ray exactly on the centre plane runs down the seam between the two halves and can slip through the top.
        p = Vector(point)
        if abs(p.x) < 1e-6 and abs(Vector(direction).x) < 1e-9: p.x = 1e-5
        return Body.project(self, p, direction, exact)

def view_outline(points2d, view, depth=5.0):
    """Turn 2D outline points in a named orthographic view into ray origins + direction.
    side: (y, z) seen from +X. front: (x, z) seen from -Y. rear: (x, z) seen from +Y. top: (x, y) seen from +Z."""
    if view == 'side': return [(depth, p[0], p[1]) for p in points2d], (-1, 0, 0)
    if view == 'front': return [(p[0], -depth, p[1]) for p in points2d], (0, 1, 0)
    if view == 'rear': return [(p[0], depth, p[1]) for p in points2d], (0, -1, 0)
    if view == 'top': return [(p[0], p[1], depth) for p in points2d], (0, 0, -1)
    raise ValueError(view)

# ---------------------------------------------------------------- 2D helpers
def rounded_poly(corners, radius=.06, steps=8):
    """Closed polygon (2D) with every corner filleted (radius may be per-corner list)."""
    out = []; n = len(corners)
    rs = radius if isinstance(radius, (list, tuple)) else [radius] * n
    for i in range(n):
        p = Vector(corners[i]); a = Vector(corners[i - 1]); b = Vector(corners[(i + 1) % n])
        da = (a - p); db = (b - p); r = min(rs[i], da.length * .45, db.length * .45)
        if r < 1e-5: out.append(p); continue
        da.normalize(); db.normalize()
        p0 = p + da * r; p1 = p + db * r
        for k in range(steps + 1):
            s = k / steps; out.append((1 - s) ** 2 * p0 + 2 * (1 - s) * s * p + s * s * p1)
    return [tuple(v) for v in out]

def offset_poly(poly, d):
    """Offset a closed 2D polygon (CCW => positive d grows it)."""
    P = [Vector(p) for p in poly]; n = len(P); area = sum(P[i].x * P[(i + 1) % n].y - P[(i + 1) % n].x * P[i].y for i in range(n))
    s = 1 if area > 0 else -1; out = []
    for i in range(n):
        a = P[i - 1]; b = P[i]; c = P[(i + 1) % n]
        e1 = (b - a); e2 = (c - b)
        if e1.length < 1e-9: e1 = e2
        if e2.length < 1e-9: e2 = e1
        e1.normalize(); e2.normalize()
        n1 = Vector((e1.y, -e1.x)) * s; n2 = Vector((e2.y, -e2.x)) * s
        m = (n1 + n2); m = m.normalized() if m.length > 1e-9 else n1
        cosh = max(.35, m.dot(n1))
        out.append(tuple(b + m * (d / cosh)))
    return out

def resample_closed(poly, spacing):
    P = [Vector(p) for p in poly]; out = []
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]; L = (b - a).length; k = max(1, int(math.ceil(L / spacing)))
        for j in range(k): out.append(a.lerp(b, j / k))
    return out

def smooth_closed(poly, sigma, step=.002, spacing=.01):
    """A closed 2D (or 3D) outline resampled every `step` and smoothed by a Gaussian `sigma` wide (both in its own units):
    corners become round (about 1.35 sigma in radius), gentle curves and straight runs stay put. Points about `spacing`
    apart, as add_view samples outlines (every point is a constraint in the cut, so a denser outline costs triangles)."""
    P = np.array(poly, float); P = np.vstack([P, P[:1]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    n = int(round(s[-1] / step)); h = s[-1] / n; u = np.arange(n) * h
    U = np.stack([np.interp(u, s, P[:, j]) for j in range(P.shape[1])], 1)
    w = int(math.ceil(4 * sigma / h)); g = np.exp(-.5 * (np.arange(-w, w + 1) * h / sigma) ** 2); g /= g.sum()
    S = np.stack([np.convolve(np.concatenate([U[-w:, j], U[:, j], U[:w, j]]), g, 'valid') for j in range(P.shape[1])], 1)
    return [tuple(p) for p in S[::max(1, int(round(spacing / h)))]]

def wheel_opening(pts, sigma, bottom):
    """A wheel opening through traced side-view points (y, z), from the foot of one leg over the top to the other's:
    splined (centripetal), its legs carried straight down past the sill to `bottom`, and faired by a Gaussian `sigma`
    wide (smooth_closed). Handed to the cut as the traced polyline, every traced point was a corner in the paint."""
    top = [(p.x, p.y) for p in spline([(y, z, 0) for y, z in pts], 10)]
    return smooth_closed([(pts[0][0], bottom)] + top + [(pts[-1][0], bottom)], sigma)

def arch_path(outline, low):
    """The part of a closed wheel opening above `low`, from one leg's foot over the top to the other's."""
    P = list(outline); k = next(i for i in range(len(P)) if P[i][1] > low and P[i - 1][1] <= low)
    P = P[k:] + P[:k]
    return P[:next(i for i in range(len(P)) if P[i][1] <= low)]

def inside(pt, poly):
    x, y = pt; c = False; n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-300) + x1: c = not c
    return c


# ---------------------------------------------------------------- outlines on the skin
def on_skin(b, pts, view, spacing=.008):
    """An open polyline drawn in one view, densified and projected onto the skin's right half: domain points."""
    dense = [pts[0]]
    for p, q in zip(pts, pts[1:]):
        k = max(1, int(math.ceil(math.dist(p, q) / spacing)))
        dense += [(p[0] + (q[0] - p[0]) * i / k, p[1] + (q[1] - p[1]) * i / k) for i in range(1, k + 1)]
    origins, dirn = view_outline(dense, view)
    hits = [b.project(o, dirn) for o in origins]
    if any(h is None or h[2] for h in hits): raise RuntimeError(f'an outline in the {view} view misses the right half')
    return [(h[0], h[1]) for h in hits]

def outline(b, pieces):
    """A closed outline from pieces drawn in different views, in order round it: its points in the parameter domain."""
    return [q for view, pts in pieces for q in on_skin(b, pts, view)]

def fair(b, dom, sigma=.02, half=False, step=.002, spacing=.006):
    """Round an outline on the skin: its domain points, resampled every `step` metres along the skin, are smoothed by a
    Gaussian `sigma` metres wide, so its corners and the joins between its views' pieces become arcs (about 1.35 sigma
    in radius) while straight runs stay put. A `half` outline runs from the centre line round to it again (the
    windscreen): it is closed with its mirror image first, so it meets the centre line square. Points `spacing` apart."""
    D = np.array(dom, float)
    if half: D = np.vstack([D, D[::-1] * (-1, 1)])
    D = np.vstack([D, D[:1]])
    P = b.eval(D[:, 0], D[:, 1]); k = np.maximum(1, np.ceil(np.linalg.norm(np.diff(P, axis=0), axis=1) / step).astype(int))
    F = np.vstack([D[i] + (D[i + 1] - D[i]) * (np.arange(k[i])[:, None] / k[i]) for i in range(len(k))] + [D[-1:]])
    P = b.eval(F[:, 0], F[:, 1]); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    keep = np.concatenate([[True], np.diff(s) > 1e-9]); F, s = F[keep], s[keep]
    n = int(round(s[-1] / step / 2)) * 2; h = s[-1] / n; u = np.arange(n) * h
    U = np.stack([np.interp(u, s, F[:, j]) for j in (0, 1)], 1)
    w = int(math.ceil(4 * sigma / h)); g = np.exp(-.5 * (np.arange(-w, w + 1) * h / sigma) ** 2); g /= g.sum()
    S = np.stack([np.convolve(np.concatenate([U[-w:, j], U[:, j], U[:w, j]]), g, 'valid') for j in (0, 1)], 1)
    m = max(1, int(round(spacing / h)))
    if not half: return [tuple(p) for p in S[::m]]
    S = S[:n // 2 + 1]; S[:, 0] = np.maximum(S[:, 0], 0.0); S[0, 0] = S[-1, 0] = 0.0
    return [tuple(S[i]) for i in list(range(0, n // 2, m)) + [n // 2]]

def clearance(b, inner, outer):
    """The least distance on the car from the points of one domain outline to those of another (both on the right)."""
    A = np.array(inner); B = np.array(outer)
    P = b.eval(A[:, 0], A[:, 1]); Q = b.eval(B[:, 0], B[:, 1])
    return float(np.sqrt(((P[:, None] - Q[None]) ** 2).sum(-1)).min())

# ---------------------------------------------------------------- panel cutter
class Cutter:
    """Collects domain polygons (theta,t) with labels; first matching label wins."""
    def __init__(self, body, spacing=.03, curvature_angle=.13, min_spacing=.009, grid=None, metric='global'):
        """grid: lay the interior points on each patch's own parameter lines (aligned_points), spaced so the shading
        normal stays within `grid` radians of the skin's, instead of scattering them by curvature. metric: the Delaunay runs in
        the parameter domain scaled to metres, by one median spacing in each direction ('global'), or interval by
        interval ('local': each level-to-level and feature-to-feature step stretched to its own median length), for a
        loft whose levels are unevenly spaced: with one scale, its widely spaced patches come out squashed, and their
        triangles bridge the seams."""
        self.b = body; self.regions = []; self.spacing = spacing; self.ang = curvature_angle; self.hmin = min_spacing; self.grid = grid
        self.metric = metric
        if not hasattr(body, 'bvh'): body.build_lookup()

    def add_domain(self, label, poly):
        self.regions.append((label, [tuple(p) for p in poly]))

    def add_view(self, label, poly2d, view, grow=0.0, densify=.01, exact=False):
        """Project a 2D outline from an orthographic view; grow>0 expands, <0 shrinks (metres). exact: onto the skin
        itself, not its proxy (Body.project), for a smooth outline that crosses a level at a shallow angle."""
        poly = offset_poly(poly2d, grow) if grow else poly2d
        pts = resample_closed(poly, densify)
        origins, d = view_outline([tuple(p) for p in pts], view)
        hits = [h for h in (self.b.project(o, d, exact) for o in origins) if h is not None]
        if len(hits) < 3: raise RuntimeError(f'outline {label} missed the body')
        n1 = self.b.n - 1
        # Left-half hits continue the parameter across whichever centre line the outline straddles.
        front = np.mean([h[0] for h in hits]) < n1 / 2
        dom = [((-u if front else 2 * n1 - u) if left else u, v) for u, v, left in hits]
        dom = [(min(max(u, 0.0), n1), v) for u, v in dom]
        # runs clamped onto the centre line collapse to their end points
        on = lambda p: p[0] == 0.0 or p[0] == n1
        dom = [p for i, p in enumerate(dom) if not (on(p) and on(dom[i - 1]) and on(dom[(i + 1) % len(dom)]))]
        self.add_domain(label, dom)
        return dom

    def add_param(self, label, poly, grow=0.0):
        """Outline given directly in (theta, t) domain coordinates, grown by a distance in metres
        measured on the skin (for panels best bounded by level lines, like a lid along a crease)."""
        dom = np.array([(float(u), float(v)) for u, v in resample_closed(poly, .02)])
        if grow:
            n = len(dom); area = sum(dom[i, 0] * dom[(i + 1) % n, 1] - dom[(i + 1) % n, 0] * dom[i, 1] for i in range(n))
            h = 1e-3; out = []
            for i in range(n):
                th, t = dom[i]; e = dom[(i + 1) % n] - dom[i - 1]
                Pu = (self.b.eval([th + h], [t]) - self.b.eval([th - h], [t]))[0] / (2 * h)
                Pv = (self.b.eval([th], [min(t + h, self.b.K - 1)]) - self.b.eval([th], [max(t - h, 0)]))[0] / (2 * h)
                J = np.stack([Pu, Pv], 1)  # 3x2
                T = J @ e; N = np.cross(Pu, Pv); w = np.cross(T, N) * (1 if area > 0 else -1)
                w = w / max(np.linalg.norm(w), 1e-12)
                d, *_ = np.linalg.lstsq(J, w * grow, rcond=None)
                out.append(dom[i] + d)
            dom = np.array(out)
        n1 = self.b.n - 1; K1 = self.b.K - 1
        dom[:, 0] = np.clip(dom[:, 0], 0, n1); dom[:, 1] = np.clip(dom[:, 1], 0, K1)
        self.add_domain(label, [tuple(p) for p in dom])
        return dom

    def add_cap(self, label, poly2d, view='top', grow=0.0, densify=.01, top=True):
        """Region around a pole (roof panel, sunroof): project the right half of a symmetric outline
        and close it along the pole edge of the domain."""
        poly = offset_poly(poly2d, grow) if grow else poly2d
        pts = [p for p in resample_closed(poly, densify)]
        # rotate so the list starts at the front centre crossing, keep x >= 0 going rearward
        right = [p for p in pts if p[0] >= 0]
        right.sort(key=lambda p: p[1])
        # order along the outline: front centre -> side -> rear centre
        right = sorted(right, key=lambda p: math.atan2(p[0], -(p[1] - sum(q[1] for q in right) / len(right))))
        origins, d = view_outline([tuple(p) for p in right], view)
        hits = [h for h in (self.b.project(o, d) for o in origins) if h is not None and not h[2]]
        n1 = self.b.n - 1; K1 = self.b.K - 1
        dom = [(min(max(u, 0.0), n1), v) for u, v, _ in hits]
        dom = [(0.0, dom[0][1])] + dom + [(n1, dom[-1][1])]
        dom += [(n1, K1), (0.0, K1)] if top else [(n1, 0.0), (0.0, 0.0)]
        self.add_domain(label, dom)
        return dom

    def classify(self, th, t):
        for label, poly in self.regions:
            if inside((th, t), poly): return label
        return 'skin'

    def classify_all(self, pts):
        """classify() for many points at once: the same crossing test, vectorised over the points."""
        x, y = pts[:, 0], pts[:, 1]; out = ['skin'] * len(pts); todo = np.ones(len(pts), bool)
        for label, poly in self.regions:
            Q = np.array(poly, float); lo, hi = Q.min(0), Q.max(0)
            idx = np.flatnonzero(todo & (x >= lo[0]) & (x <= hi[0]) & (y >= lo[1]) & (y <= hi[1])); px, py = x[idx], y[idx]; c = np.zeros(len(idx), bool)
            for (x1, y1), (x2, y2) in zip(Q, np.roll(Q, -1, 0)):
                c ^= ((y1 > py) != (y2 > py)) & (px < (x2 - x1) * (py - y1) / (y2 - y1 + 1e-300) + x1)
            for i in idx[c]: out[i] = label
            todo[idx[c]] = False
        return out

    def triangulate(self):
        b = self.b; n1 = b.n - 1; K1 = b.K - 1
        # Adaptive Steiner points: dense grid, Poisson-thinned in 3D by curvature-aware spacing.
        nth, nt = 420, 300
        th = np.linspace(0, n1, nth); t = np.linspace(0, K1, nt)
        TH, T = np.meshgrid(th, t, indexing='ij'); THf = TH.ravel(); Tf = T.ravel()
        P = b.eval(THf, Tf); N = b.normal(THf, Tf)
        Pg = P.reshape(nth, nt, 3); Ng = N.reshape(nth, nt, 3)
        dn = np.zeros((nth, nt)); ds = np.full((nth, nt), 1e-3)
        dn[:-1] = np.maximum(dn[:-1], np.linalg.norm(Ng[1:] - Ng[:-1], axis=2)); ds[:-1] = np.maximum(ds[:-1], np.linalg.norm(Pg[1:] - Pg[:-1], axis=2))
        dn2 = np.zeros((nth, nt)); ds2 = np.full((nth, nt), 1e-3)
        dn2[:, :-1] = np.linalg.norm(Ng[:, 1:] - Ng[:, :-1], axis=2); ds2[:, :-1] = np.maximum(ds2[:, :-1], np.linalg.norm(Pg[:, 1:] - Pg[:, :-1], axis=2))
        curv = np.maximum(dn / ds, dn2 / ds2).ravel()
        h = np.clip(self.ang / np.maximum(curv, 1e-6), self.hmin, self.spacing)
        self.h_at = lambda p: None
        order = np.argsort(h, kind='stable')  # place fine points first
        cell = self.hmin; grid = {}; keep = []
        def near(p, r):
            ci = np.floor(p / cell).astype(int); R = int(math.ceil(r / cell))
            for dx in range(-R, R + 1):
                for dy in range(-R, R + 1):
                    for dz in range(-R, R + 1):
                        for q in grid.get((ci[0] + dx, ci[1] + dy, ci[2] + dz), ()):
                            if np.dot(q - p, q - p) < r * r: return True
            return False
        # Constraint vertices first, so interior points keep clear of the cut lines.
        cons_pts = []; cons_edges = []
        for label, poly in self.regions:
            dom = np.array(poly); Pc = b.eval(dom[:, 0], dom[:, 1])
            # resample the loop in 3D at ~hmin spacing
            loop = []
            for i in range(len(dom)):
                j = (i + 1) % len(dom); L = np.linalg.norm(Pc[j] - Pc[i]); k = max(1, int(math.ceil(L / (self.hmin * 1.1))))
                for s in range(k): loop.append(dom[i] + (dom[j] - dom[i]) * s / k)
            loop = np.array(loop)
            # clamp to domain
            loop[:, 0] = np.clip(loop[:, 0], 0, n1); loop[:, 1] = np.clip(loop[:, 1], 0, K1)
            base = len(cons_pts); cons_pts.extend(loop.tolist())
            cons_edges += [(base + i, base + (i + 1) % len(loop)) for i in range(len(loop))]
        cons_pts = np.array(cons_pts) if cons_pts else np.zeros((0, 2))
        if len(cons_pts):
            Pc = b.eval(cons_pts[:, 0], cons_pts[:, 1])
            for p in Pc:
                ci = tuple(np.floor(p / cell).astype(int)); grid.setdefault(ci, []).append(p)
        steiner = []
        if self.grid:   # the cut lines sampled every 2 mm on the skin, so points keep clear of the lines, not just their vertices
            Pc = b.eval(cons_pts[:, 0], cons_pts[:, 1])
            fine = [cons_pts[i] + (cons_pts[j] - cons_pts[i]) * s / k for i, j in cons_edges
                    for k in [max(1, int(math.ceil(np.linalg.norm(Pc[j] - Pc[i]) / .002)))] for s in range(k)]
            steiner, sides = aligned_points(b, self.grid, self.hmin, self.spacing, np.array(fine).reshape(-1, 2))
        for idx in ([] if self.grid else order):
            p = P[idx]; r = h[idx] * .92
            if near(p, r): continue
            ci = tuple(np.floor(p / cell).astype(int)); grid.setdefault(ci, []).append(p); steiner.append((THf[idx], Tf[idx]))
        # Domain boundary: rectangle, sampled so the centre seams match between mirrored halves.
        bnd = []
        for s in np.linspace(0, 1, 400, endpoint=False):
            bnd.append((s * n1, 0.0))
        for s in np.linspace(0, 1, 400, endpoint=False):
            bnd.append((n1, s * K1))
        for s in np.linspace(1, 0, 400, endpoint=False):
            bnd.append((s * n1, K1))
        for s in np.linspace(1, 0, 400, endpoint=False):
            bnd.append((0.0, s * K1))
        bnd = np.array(bnd)
        # thin boundary samples by 3D spacing (keep endpoints of edges consistent)
        Pb = b.eval(bnd[:, 0], bnd[:, 1]); keepb = [0]
        for i in range(1, len(bnd)):
            if np.linalg.norm(Pb[i] - Pb[keepb[-1]]) >= self.hmin * 1.4 or i % 100 == 0: keepb.append(i)
        bnd = bnd[keepb]
        if self.grid:   # the centre lines take the grid's own samples; the poles stay as they are
            pole = lambda v: [tuple(q) for q in bnd if q[1] == v and 0 < q[0] < n1]
            bnd = np.array([(0.0, 0.0)] + pole(0.0) + [(n1, v) for v in sides[1] if v < K1] + [(n1, K1)] + pole(K1)
                           + [(0.0, v) for v in sides[0][::-1] if 0 < v])
        coords = [Vector((float(x), float(y))) for x, y in bnd]
        nb = len(coords); edges = [(i, (i + 1) % nb) for i in range(nb)]
        off = len(coords); coords += [Vector((float(x), float(y))) for x, y in cons_pts]
        edges += [(a + off, c + off) for a, c in cons_edges]
        coords += [Vector((float(x), float(y))) for x, y in steiner]
        # Metric-ish scaling for Delaunay quality.
        if self.metric == 'local':
            # Each unit step of theta (t) as long as the median 3D length of that step across the body.
            def steps(n, axis):
                u = np.arange(n + 1, dtype=float); other = np.linspace(0, K1 if axis == 0 else n1, 41)
                Lk = []
                for k in range(n):
                    a = np.linspace(k, k + 1, 9)
                    if axis == 0: Pk = b.eval(np.repeat(a, len(other)), np.tile(other, len(a))).reshape(len(a), len(other), 3)
                    else: Pk = b.eval(np.tile(other, len(a)), np.repeat(a, len(other))).reshape(len(a), len(other), 3)
                    Lk.append(max(1e-3, float(np.median(np.linalg.norm(np.diff(Pk, axis=0), axis=2).sum(0)))))
                return u, np.concatenate([[0], np.cumsum(Lk)])
            ux, X = steps(n1, 0); uy, Y = steps(K1, 1)
            fwd = lambda c: Vector((float(np.interp(c.x, ux, X)), float(np.interp(c.y, uy, Y))))
            back = lambda v: (float(np.interp(v.x, X, ux)), float(np.interp(v.y, Y, uy)))
        else:
            sx = max(1e-3, float(np.median(ds.ravel()))) * (nth - 1) / n1
            sy = max(1e-3, float(np.median(ds2.ravel()))) * (nt - 1) / K1
            fwd = lambda c: Vector((c.x * sx, c.y * sy)); back = lambda v: (v.x / sx, v.y / sy)
        scaled = [fwd(c) for c in coords]
        vo, eo, fo, *_ = geometry.delaunay_2d_cdt(scaled, edges, [], 0, 1e-7, False)
        dom = np.array([back(v) for v in vo])
        tris = [tuple(f) for f in fo if len(f) == 3]
        labels = self.classify_all(np.array([dom[list(f)].mean(0) for f in tris]).reshape(-1, 2))
        self.dom = dom; self.tris = tris; self.labels = labels
        return dom, tris, labels

def aligned_points(b, eps, hmin, hmax, cons=(), F=16):
    """Interior points for the cutter laid on the skin's own parameter lines, patch by patch (a patch spans one feature
    to the next and one section to the next). Scattered points shade with interpolated normals whose error changes from
    one triangle to the next, which bends reflections into zigzags; on lines the error runs smooth along a row. Each
    patch gets its own rows and columns, spread by need: a step's 3D length over the spacing that keeps linear
    interpolation of the normal within `eps` (radians) of the skin's, from the normal's second derivative inside the
    patch (the loft is only C1, so never across a seam), clipped to [hmin, hmax]. Rows and columns run on to the seam
    lines, which take the finer neighbour's samples. Points nearer a cut (`cons`, dense domain points along it) than half
    their own spacing, or than hmin / 2, are left out (a point hard by a cut leaves slivers along it), and so are
    points crowded at the poles. Returns the points and the samples along each centre line (theta = 0 and
    theta = n - 1), for the domain's boundary."""
    n1, K1 = b.n - 1, b.K - 1
    th = np.linspace(0, n1, n1 * F + 1); t = np.linspace(0, K1, K1 * F + 1)
    TH, T = np.meshgrid(th, t, indexing='ij')
    P = b.eval(TH.ravel(), T.ravel()).reshape(len(th), len(t), 3); N = b.normal(TH.ravel(), T.ravel()).reshape(len(th), len(t), 3)
    need = []
    for A, B in ((P, N), (P.transpose(1, 0, 2), N.transpose(1, 0, 2))):
        d = np.maximum(np.linalg.norm(np.diff(A, axis=0), axis=-1), 1e-9)
        dn = np.diff(B, axis=0) / d[..., None]
        dd = np.linalg.norm(np.diff(dn, axis=0), axis=-1) / ((d[:-1] + d[1:]) / 2)
        dd[(np.arange(1, len(A) - 1) % F) == 0] = 0
        di = np.zeros_like(d); di[:-1] = np.maximum(di[:-1], dd); di[1:] = np.maximum(di[1:], dd)
        need.append(d / np.clip(np.sqrt(8 * eps / np.maximum(di, 1e-12)), hmin, hmax))
    gth, gt = need[0], need[1].T
    def spread(q):
        m = max(1, int(np.ceil(q.sum() - 1e-9))); C = np.concatenate([[0], np.cumsum(q)])
        return np.interp(np.arange(1, m) * C[-1] / m, C, np.linspace(0, 1, len(q) + 1))
    rows = {(k, j): k + spread(gth[k * F:(k + 1) * F, j * F:(j + 1) * F + 1].max(1)) for k in range(n1) for j in range(K1)}
    cols = {(k, j): j + spread(gt[k * F:(k + 1) * F + 1, j * F:(j + 1) * F].max(0)) for k in range(n1) for j in range(K1)}
    finer = lambda lists: max(lists, key=len)
    pts = []; sides = {}   # the seam lines first, so that they win where the crowded are thinned
    for k in range(n1 + 1):
        line = [float(j) for j in range(K1 + 1)] + [v for j in range(K1) for v in finer([cols[kk, j] for kk in (k - 1, k) if 0 <= kk < n1])]
        if k in (0, n1): sides[k] = sorted(line)
        else: pts += [(float(k), v) for v in line if 0 < v < K1]
    for j in range(1, K1):
        pts += [(u, float(j)) for k in range(n1) for u in finer([rows[k, jj] for jj in (j - 1, j)])]
    pts += [(u, v) for (k, j), R in rows.items() for u in R for v in cols[k, j]]
    pts = np.array(pts); Q = b.eval(pts[:, 0], pts[:, 1])
    kd = KDTree(len(Q))
    for i, q in enumerate(Q): kd.insert(q, i)
    kd.balance()
    own = np.array([kd.find_n(q, 2)[1][2] for q in Q])
    keep = np.ones(len(Q), bool)
    if len(cons):
        C3 = b.eval(np.asarray(cons)[:, 0], np.asarray(cons)[:, 1]); kc = KDTree(len(C3))
        for i, q in enumerate(C3): kc.insert(q, i)
        kc.balance()
        keep &= np.array([kc.find(q)[2] >= .5 * max(s, hmin) for q, s in zip(Q, own)])
    # crowded points (where rows converge on a pole): keep the first of any pair closer than hmin / 2
    cell = hmin / 2; taken = {}
    for i in np.flatnonzero(keep):
        c = tuple(np.floor(Q[i] / cell).astype(int))
        if any(np.dot(Q[o] - Q[i], Q[o] - Q[i]) < cell * cell for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1)
               for o in taken.get((c[0] + dx, c[1] + dy, c[2] + dz), ())): keep[i] = False; continue
        taken.setdefault(c, []).append(i)
    return [tuple(p) for p in pts[keep]], (sides[0], sides[n1])

# ---------------------------------------------------------------- mesh building
def outward(me):
    """Consistent outward winding: baked occlusion and shading both depend on it."""
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free(); me.update()

def new_object(name, verts, faces, mat=None, normals=None, collection=None, smooth=True, fix_winding=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces]); me.update()
    if fix_winding if fix_winding is not None else normals is None: outward(me)
    if mat is not None:
        mats = mat if isinstance(mat, (list, tuple)) else [mat]
        for m in mats: me.materials.append(m)
    for p in me.polygons: p.use_smooth = smooth
    if normals is not None:
        loopn = [None] * len(me.loops)
        for p in me.polygons:
            for li in p.loop_indices: loopn[li] = tuple(normals[me.loops[li].vertex_index])
        me.normals_split_custom_set(loopn)
    o = bpy.data.objects.new(name, me); (collection or bpy.context.scene.collection).objects.link(o)
    return o

def set_loop_normals(me, fn):
    """fn(poly, loop_index, vertex_index) -> normal tuple."""
    loopn = [None] * len(me.loops)
    for p in me.polygons:
        for li in p.loop_indices: loopn[li] = tuple(fn(p, li, me.loops[li].vertex_index))
    me.normals_split_custom_set(loopn)

def skin_piece(body, dom, tris, name, mat, thickness=.0, inner_mat=None, both_sides=True, weld_centre=True, inset=0.0, side=1, flange=0.0):
    """Build one panel from domain triangles of the right half.
    both_sides: include the mirrored left half (and weld the centre seam); otherwise side=+1 right, -1 left.
    thickness>0 adds an inner shell and a rim, so gaps show a sheet-metal edge."""
    used = sorted({i for f in tris for i in f}); remap = {v: i for i, v in enumerate(used)}
    uv = dom[used]; P = body.eval(uv[:, 0], uv[:, 1]); N = body.normal(uv[:, 0], uv[:, 1])
    if inset: P = P - N * inset
    F = [tuple(remap[i] for i in f) for f in tris]
    # Domain CCW (theta toward the tail, t upward) is outward-facing on the right half.
    if not both_sides and side < 0:
        verts = list(mirror(P)); normals = list(mirror(N)); faces = [tuple(reversed(f)) for f in F]
    else:
        verts = list(P); normals = list(N); faces = list(F)
    if both_sides:
        m = len(verts); verts += list(mirror(P)); normals += list(mirror(N)); faces += [tuple(i + m for i in reversed(f)) for f in F]
    bm = bmesh.new()
    bv = [bm.verts.new(tuple(v)) for v in verts]; bm.verts.ensure_lookup_table()
    for f in faces:
        try: bm.faces.new([bv[i] for i in f])
        except ValueError: pass
    nlay = {v: Vector(n) for v, n in zip(bv, normals)}
    if both_sides and weld_centre:
        seam = [v for v in bm.verts if abs(v.co.x) < 1e-5]
        bmesh.ops.remove_doubles(bm, verts=seam, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-7, edges=bm.edges[:])
    for v in [v for v in bm.verts if not v.link_faces]: bm.verts.remove(v)
    outer_n = {}
    for v in bm.verts:
        n = nlay.get(v)
        if n is None:
            n = Vector((0, 0, 0))
            for f in v.link_faces: n += f.normal
            n.normalize()
        outer_n[v] = n
    rim_layer = bm.faces.layers.int.new('rim')
    if thickness > 0:
        outer_faces = list(bm.faces); outer_verts = list(bm.verts); inner = {}
        for v in outer_verts:
            iv = bm.verts.new(v.co - outer_n[v] * thickness); inner[v] = iv; outer_n[iv] = -outer_n[v]
        for f in outer_faces:
            try:
                nf = bm.faces.new([inner[v] for v in reversed(f.verts)]); nf.material_index = 1 if inner_mat else 0
            except ValueError: pass
        for e in [e for e in bm.edges if e.is_boundary and e.verts[0] in inner and e.verts[1] in inner]:
            f = e.link_faces[0]
            loop = next(l for l in f.loops if l.edge == e); a = loop.vert; c = loop.link_loop_next.vert
            try:
                rf = bm.faces.new([c, a, inner[a], inner[c]]); rf[rim_layer] = 1
            except ValueError: pass
    if flange > 0 and thickness <= 0:
        # Return flange only: the panel edge turns inward, so gaps read as folded sheet metal
        # without paying for a full inner skin (the paint is double-sided anyway).
        inner = {}
        def iv(v):
            if v not in inner: inner[v] = bm.verts.new(v.co - outer_n[v] * flange); outer_n[inner[v]] = -outer_n[v]
            return inner[v]
        for e in [e for e in bm.edges if e.is_boundary]:
            f = e.link_faces[0]; loop = next(l for l in f.loops if l.edge == e); a = loop.vert; c = loop.link_loop_next.vert
            try:
                rf = bm.faces.new([c, a, iv(a), iv(c)]); rf[rim_layer] = 1
            except ValueError: pass
    bm.verts.index_update(); bm.faces.index_update()
    idx_normal = {v.index: outer_n[v] for v in bm.verts}
    rim_faces = {f.index for f in bm.faces if f[rim_layer]}
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if 'rim' in me.attributes: me.attributes.remove(me.attributes['rim'])
    me.materials.append(mat)
    if inner_mat: me.materials.append(inner_mat)
    for p in me.polygons: p.use_smooth = True
    set_loop_normals(me, lambda p, li, vi: p.normal if p.index in rim_faces else idx_normal[vi])
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o

def boundary_loops(dom, tris):
    """Closed boundary loops (lists of domain vertex ids, CCW around the region) of a triangle set."""
    count = {}
    for f in tris:
        for i in range(3):
            a, b = f[i], f[(i + 1) % 3]; k = (min(a, b), max(a, b)); count[k] = count.get(k, 0) + 1
    nxt = {}
    for f in tris:
        for i in range(3):
            a, b = f[i], f[(i + 1) % 3]
            if count[(min(a, b), max(a, b))] == 1: nxt[a] = b
    loops = []; seen = set()
    for s in list(nxt):
        if s in seen: continue
        loop = [s]; seen.add(s); c = nxt[s]
        while c != s and c in nxt and c not in seen:
            loop.append(c); seen.add(c); c = nxt[c]
        if len(loop) > 2: loops.append(loop)
    return loops

# ---------------------------------------------------------------- primitives
def lathe(name, profile, mat, segments=48, center=(0, 0, 0), axis=(0, 1, 0), cap=False, smooth=True, arc=(0, 2 * math.pi)):
    """Revolve a (radius, height) profile around an axis through center."""
    ax = Vector(axis).normalized(); up = Vector((0, 0, 1)) if abs(ax.z) < .9 else Vector((1, 0, 0))
    e1 = ax.cross(up).normalized(); e2 = ax.cross(e1).normalized()
    full = abs(arc[1] - arc[0] - 2 * math.pi) < 1e-6; segs = segments if full else segments + 1
    verts = []
    for i in range(segs):
        a = arc[0] + (arc[1] - arc[0]) * i / segments
        d = e1 * math.cos(a) + e2 * math.sin(a)
        for r, h in profile: verts.append(Vector(center) + d * r + ax * h)
    m = len(profile); faces = []
    for i in range(segments):
        j = (i + 1) % segs if full else i + 1
        for k in range(m - 1): faces.append((i * m + k, j * m + k, j * m + k + 1, i * m + k + 1))
    o = new_object(name, verts, faces, mat, smooth=smooth)
    return o

def sweep(name, path, profile, mat, closed_path=False, up=(0, 0, 1), closed_profile=True, twist_up=None, smooth=True, caps=True):
    """Sweep a 2D profile [(u, v)] along a 3D path; u along the side vector, v along up."""
    P = [Vector(p) for p in path]; n = len(P); verts = []
    for i in range(n):
        if closed_path: tng = (P[(i + 1) % n] - P[i - 1])
        else: tng = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)])
        tng.normalize(); u = Vector(twist_up(i / (n - 1)) if twist_up else up)
        side = tng.cross(u).normalized(); u2 = side.cross(tng).normalized()
        for a, b in profile: verts.append(P[i] + side * a + u2 * b)
    m = len(profile); faces = []; segs = n if closed_path else n - 1; pm = m if closed_profile else m - 1
    for i in range(segs):
        j = (i + 1) % n
        for k in range(pm): faces.append((i * m + k, i * m + (k + 1) % m, j * m + (k + 1) % m, j * m + k))
    if caps and not closed_path and closed_profile:
        faces.append(tuple(reversed(range(m)))); faces.append(tuple((n - 1) * m + k for k in range(m)))
    return new_object(name, verts, faces, mat, smooth=smooth)

def tube(name, path, radius, mat, segments=10, closed=False):
    prof = [(radius * math.cos(a), radius * math.sin(a)) for a in np.linspace(0, 2 * math.pi, segments, endpoint=False)]
    return sweep(name, path, prof, mat, closed_path=closed)

def rbox(name, center, size, mat, bevel=.01, segments=3):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center); o = bpy.context.object; o.name = name; o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        mod = o.modifiers.new('bevel', 'BEVEL'); mod.width = bevel; mod.segments = segments; mod.limit_method = 'NONE'
        bpy.ops.object.modifier_apply(modifier=mod.name)
    o.data.materials.append(mat)
    for p in o.data.polygons: p.use_smooth = True
    return o

def orient(o, origin, forward, up=(0, 0, 1)):
    """Place an object built around the world origin (its local +Y = forward) at origin facing forward."""
    f = Vector(forward).normalized(); u = Vector(up); s = f.cross(u).normalized(); u = s.cross(f).normalized()
    M = Matrix((s, f, u)).transposed().to_4x4(); M.translation = Vector(origin)
    o.data.transform(M); o.data.update(); return o

# ---------------------------------------------------------------- materials
def material(name, color, metal=0.0, rough=.5, **extra):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF'); c = (*color, 1) if len(color) == 3 else color
    p.inputs['Base Color'].default_value = c; p.inputs['Metallic'].default_value = metal; p.inputs['Roughness'].default_value = rough
    m.diffuse_color = c
    for k, v in extra.items():
        if k in p.inputs: p.inputs[k].default_value = v
    return m

def join(objs, name):
    objs = [o for o in objs if o is not None]
    if not objs: return None
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
        if o.type != 'MESH':
            bpy.context.view_layer.objects.active = o; bpy.ops.object.convert(target='MESH')
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = name; return o

def set_origin(o, point):
    """Move an object's origin to `point` (world) without moving its geometry. A primitive (rbox) keeps its place in its
    object transform rather than its vertices, so an assembly whose first piece is one starts off the world origin."""
    M = Matrix.Translation(o.location - Vector(point)); o.data.transform(M); o.location = Vector(point)
