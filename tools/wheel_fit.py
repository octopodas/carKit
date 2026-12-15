"""A wheel's hub in a photograph, for bundle.py and photo_match.py: the bright rim inside the dark tyre, flood-filled
from a rough guess and its outer edge fitted with an ellipse (refit twice without the outliers). Plain python3 (numpy,
Pillow). Silver or light wheels only; a dark wheel or a rim lost in a highlight fits the wrong edge, so check --out.

  python3 tools/wheel_fit.py PHOTO cx,cy,r [cx,cy,r ...] [--out check.jpg] [--thr 120]

cx, cy: a rough hub; r: a rough rim radius (px). Prints the ellipse's centre (the hub, where the wheel is seen at a slant:
the rim's centre, not the tyre's), axes, angle and extreme points. Check each result against the image.
A wheel seen edge-on may expose too little of the rim to fit an ellipse."""
import sys, math
import numpy as np
from PIL import Image, ImageDraw

a = sys.argv[1:]
photo = a[0]; out = a[a.index('--out') + 1] if '--out' in a else None
thr = float(a[a.index('--thr') + 1]) if '--thr' in a else 120
specs = [tuple(map(float, s.split(','))) for s in a[1:] if s.count(',') == 2]
im = Image.open(photo).convert('RGB'); A = np.asarray(im).astype(float)
dr = ImageDraw.Draw(im) if out else None

def dilate(m):
    d = m.copy(); d[1:] |= m[:-1]; d[:-1] |= m[1:]; d[:, 1:] |= m[:, :-1]; d[:, :-1] |= m[:, 1:]; return d

def flood(seed, allowed):
    cur = seed & allowed
    while True:
        nxt = dilate(cur) & allowed
        if nxt.sum() == cur.sum(): return nxt
        cur = nxt

def fit_ellipse(x, y):
    D = np.stack([x * x, x * y, y * y, x, y, np.ones_like(x)], 1)
    _, _, V = np.linalg.svd(D, full_matrices=False); c = V[-1]
    A_, B, C, Dd, E, F = c
    M = np.array([[2 * A_, B], [B, 2 * C]]); x0, y0 = np.linalg.solve(M, [-Dd, -E])
    Q = np.array([[A_, B / 2], [B / 2, C]]); k = -(A_ * x0 * x0 + B * x0 * y0 + C * y0 * y0 + Dd * x0 + E * y0 + F)
    w, U = np.linalg.eigh(Q / k); ax = 1 / np.sqrt(w)
    return x0, y0, ax, U

for cx, cy, r in specs:
    R = int(r * 1.5); x0, y0 = int(cx - R), int(cy - R)
    C = A[y0:y0 + 2 * R, x0:x0 + 2 * R]
    g = C.mean(2); s = C.max(2) - C.min(2)
    bright = (g > thr) & (s < 60)
    yy, xx = np.mgrid[0:2 * R, 0:2 * R]; d = np.hypot(xx - R, yy - R)
    allowed = bright & (d < 1.25 * r)
    comp = flood(allowed & (d < .35 * r), allowed)
    # fill holes (the dial's dark slots): everything not reachable from the crop's border through non-component pixels
    outside = flood(np.zeros_like(comp) | ((d >= 1.3 * r) & ~comp), ~comp)
    filled = ~outside
    edge = filled & ~(np.roll(filled, 1, 0) & np.roll(filled, -1, 0) & np.roll(filled, 1, 1) & np.roll(filled, -1, 1))
    ey, ex = np.nonzero(edge)
    ok = d[ey, ex] > .55 * r
    ex, ey = ex[ok], ey[ok]
    for it in range(3):
        xc, yc, ax, U = fit_ellipse(ex.astype(float), ey.astype(float))
        # residual: distance in the ellipse's own normalised coordinates
        P = np.stack([ex - xc, ey - yc], 1) @ U; rho = np.sqrt((P[:, 0] / ax[0]) ** 2 + (P[:, 1] / ax[1]) ** 2)
        keep = np.abs(rho - 1) < .04 if it else np.abs(rho - 1) < .10
        ex, ey = ex[keep], ey[keep]
    xc, yc, ax, U = fit_ellipse(ex.astype(float), ey.astype(float))
    X, Y = xc + x0, yc + y0
    ang = math.degrees(math.atan2(U[1, 0], U[0, 0]))
    t = np.linspace(0, 2 * math.pi, 720)
    E = np.stack([np.cos(t) * ax[0], np.sin(t) * ax[1]], 1) @ U.T + (X, Y)
    l, rr, tp, bt = E[E[:, 0].argmin()], E[E[:, 0].argmax()], E[E[:, 1].argmin()], E[E[:, 1].argmax()]
    print(f'centre {X:.1f} {Y:.1f}  axes {ax[0]:.1f} {ax[1]:.1f}  angle {ang:.1f}  edge pts {len(ex)}  '
          f'left {l[0]:.1f},{l[1]:.1f} right {rr[0]:.1f},{rr[1]:.1f} top {tp[0]:.1f},{tp[1]:.1f} bottom {bt[0]:.1f},{bt[1]:.1f}')
    if dr:
        dr.line([tuple(p) for p in E] + [tuple(E[0])], fill=(0, 255, 0), width=2)
        dr.ellipse([X - 3, Y - 3, X + 3, Y + 3], fill=(255, 0, 255))
if out: im.save(out, quality=90)
