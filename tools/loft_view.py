"""A car's loft (loft_dump.py) seen through solved cameras (bundle.py's or photo_match.py's), its silhouette drawn in
magenta over each photograph, cropped: the quick check while reshaping the levels or sections, in a second or two for
many views at once. Plain python3 (numpy, Pillow).

  python3 tools/loft_view.py LOFT.npz --out DIR --tag TAG CAM.json[@x0,y0,x1,y1] ...
      [--nowheels] [--snap R]

--nowheels draws the body alone (without it the tyres are drawn as discs, a plain cylinder: their bottom rows are not
the real tyre's). --snap R also marks the photo's strongest edge within R px along the silhouette's normal (green): noisy
against a busy background, so judge by eye. Compare the model with its own tyres as well as with the photograph: a
camera solved from features alone can be a few percent off in scale (the tyres show it), and only what differs beyond
that is the body.
"""
import sys, os, json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
argv = sys.argv[1:]
def opt(k, d=None): return argv[argv.index(k) + 1] if k in argv else d
OUT = opt('--out', '/tmp'); TAG = opt('--tag', 'lv'); R = int(opt('--snap', '0'))
cams = [a for a in argv if '.json' in a]
D = np.load(argv[0]); P = D['P']; Pm = P * np.array([-1, 1, 1]); TH = range(P.shape[0]); T = range(P.shape[1])
class car: AXLE_F, AXLE_R = D['axle']; TRACK_F, TRACK_R = D['track']; TYRE_F = float(D['tyre']); WHEEL_R = float(D['radius'])
def wheel_discs():
    out = []
    for y, tr in ((car.AXLE_F, car.TRACK_F), (car.AXLE_R, car.TRACK_R)):
        for s in (1, -1):
            for dx in (-car.TYRE_F / 2, car.TYRE_F / 2):
                a = np.linspace(0, 2 * math.pi, 48, endpoint=False)
                out.append(np.stack([np.full_like(a, s * tr / 2 + dx), y + car.WHEEL_R * np.cos(a), car.WHEEL_R + car.WHEEL_R * np.sin(a)], 1))
    return out
os.makedirs(OUT, exist_ok=True)
for spec in cams:
    cf, _, crop = spec.partition('@')
    c = json.load(open(cf)); Rw = np.array(c['rotation']); C = np.array(c['position']); f = c['focal']; cx, cy = c['centre']; W, Hh = c['size']
    def proj(X):
        Q = (X - C) @ Rw.T; return np.stack([cx + f * Q[..., 0] / Q[..., 2], cy + f * Q[..., 1] / Q[..., 2]], -1), Q[..., 2]
    mask = Image.new('L', (W, Hh), 0); d = ImageDraw.Draw(mask)
    for S in (P, Pm):
        uv, z = proj(S)
        for i in range(len(TH) - 1):
            for j in range(len(T) - 1):
                q = [tuple(uv[i, j]), tuple(uv[i + 1, j]), tuple(uv[i + 1, j + 1]), tuple(uv[i, j + 1])]
                d.polygon(q, fill=255)
    for disc in ([] if '--nowheels' in argv else wheel_discs()):
        uv, _ = proj(disc); d.polygon([tuple(p) for p in uv], fill=255)
    M = np.asarray(mask) > 128
    photo = Image.open(c['photo']).convert('RGB'); A = np.asarray(photo).astype(float)
    gray = Image.fromarray(A.mean(-1).astype(np.uint8))
    # gradient magnitude (max over colour channels) after a light blur
    g = np.zeros(M.shape)
    for ch in range(3):
        im = np.asarray(Image.fromarray(A[..., ch].astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))).astype(float)
        gx = np.zeros_like(im); gy = np.zeros_like(im); gx[:, 1:-1] = im[:, 2:] - im[:, :-2]; gy[1:-1] = im[2:] - im[:-2]
        g = np.maximum(g, np.hypot(gx, gy))
    # silhouette contour samples
    edge = M & ~np.asarray(Image.fromarray(M.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(3))).astype(bool)
    ys, xs = np.nonzero(edge)
    sel = np.arange(0, len(xs), 1)
    # normals from the smoothed mask's gradient
    sm = np.asarray(Image.fromarray(M.astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(3))).astype(float)
    nx = np.zeros_like(sm); ny = np.zeros_like(sm); nx[:, 1:-1] = sm[:, :-2] - sm[:, 2:]; ny[1:-1] = sm[:-2] - sm[2:]
    # depth per sample: the nearest projected grid vertex's depth
    uvA, zA = proj(np.concatenate([P.reshape(-1, 3), Pm.reshape(-1, 3)]))
    sub = np.arange(0, len(uvA), 3); uvS, zS = uvA[sub], zA[sub]
    rows = []
    step = 4
    order = np.lexsort((xs, ys))
    pts = list(zip(xs[order], ys[order]))[::step]
    for x, y in pts:
        n = np.array([nx[y, x], ny[y, x]]); L = np.linalg.norm(n)
        if L < 1e-6: continue
        n /= L
        best, bo = 0, None
        for o in range(-R, R + 1):
            u, v = int(round(x + n[0] * o)), int(round(y + n[1] * o))
            if 0 <= u < W and 0 <= v < Hh and g[v, u] > best: best, bo = g[v, u], o
        k = np.argmin(((uvS - (x, y)) ** 2).sum(1)); z = zS[k]
        if R > 0 and bo is not None and best > 25: rows.append((x, y, n[0], n[1], bo, bo * z / f * 1000))
    rows = np.array(rows).reshape(-1, 6)
    out = photo.copy(); dr = ImageDraw.Draw(out)
    for x, y in zip(xs, ys): out.putpixel((int(x), int(y)), (255, 0, 255))
    for x, y, a, bb, o, mm in rows:
        X, Y = x + a * o, y + bb * o; dr.ellipse([X - 2, Y - 2, X + 2, Y + 2], fill=(0, 255, 0))
    name = os.path.splitext(os.path.basename(cf))[0]
    if crop:
        x0, y0, x1, y1 = map(int, crop.split(',')); out = out.crop((x0, y0, x1, y1))
    out.save(os.path.join(OUT, f'{TAG}-{name}.png'))
    np.savetxt(os.path.join(OUT, f'{TAG}-{name}.txt'), rows, fmt='%.1f')
    print(f'LOFT {name}', flush=True)
