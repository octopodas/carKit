"""Bundle adjustment: solve several photographs' cameras and the 3D positions of features seen in them, together. Plain
python3 (numpy, Pillow).

  python3 tools/bundle.py SPEC.json [--out DIR]

Where photo_match.py solves one camera from points already known on the car, this also finds points nobody knows yet
(a lamp's centre, the mouth's corner, a badge) from every photograph that sees them, and lets the photographs steady one
another: a side view that cannot tell its camera's height from its pitch, a front view whose points all lie near one
plane. The spec (paths relative to it):

  {"wheels": {"axle_f": -1.70, "axle_r": .70, "track_f": 1.354, "track_r": 1.349, "tyre": .205, "radius": .332,
              "loaded": .317},     the hubs' height over the contact patch (a loaded tyre's), default the radius:
                                   the contact is then radius - loaded above the model's road, z = 0
   "features": {"lamp": {"init": [.62, -2.30, .66]},                  symmetric: seen as lampL (x) and lampR (-x)
                "badge": {"init": [0, -2.27, .66], "sym": false}},     on the middle line: seen as badge (x = 0)
   "photos": {"front": {"photo": "photos/front.jpg",
                      "camera": {"position": [0, -6.5, .8], "target": [0, -2, .6]},   build frame, a first guess
                      "focal": 3000,              pixels: a first guess, or fixed with "fix_focal": true
                      "height": 1.3,              optional: the camera's height, fixed
                      "horizon": 746,             optional: the image row of the horizon (measured, say, where lamp posts
                                                  of one height at different distances cut it at the same fraction)
                      "weight": 1,                optional: how much this photograph's residuals count
                      "free": ["cx"],             optional: solve the principal point too (a crop off the frame's
                                                  middle: 4:3 frames are often cut from 3:2 ones)
                      "obs": {"foot_F-": [530, 1213], "lampL": [1340, 860], "badge": [945, 840],
                              "door corner": {"xyz": [.79, -.72, .39], "px": [1101, 1104]},
                              "foot_R+": {"px": [541, 1210], "w": 3}}}}}     an observation's own weight ("w")

Known names (build frame, nose -Y, left +X): hub_ fore_ aft_ foot_ for F/R and + (the car's left) or - (its right), as in
photo_match.py. Prints each feature (build frame) and each camera with its residual per point, and writes, in --out
($TMPDIR/car-modelling/bundle by default), <spec>-out.json (the features and the cameras) and camera-<photo>.json per
photograph in photo_match.py's camera format, for trace.py and for rendering the model through them
(render_cameras.py). --verbose prints each observation's residual as a vector (model minus picked pixel).
"""
import sys, json, math, os
import numpy as np
from PIL import Image

argv = sys.argv[1:]
SPEC = argv[0]; spec = json.load(open(SPEC)); base = os.path.dirname(os.path.abspath(SPEC))
OUT = argv[argv.index('--out') + 1] if '--out' in argv else os.path.join(os.environ.get('TMPDIR', '/tmp'), 'car-modelling', 'bundle')
w = spec['wheels']; AXLE = {'F': w['axle_f'], 'R': w['axle_r']}; TRACK = {'F': w['track_f'], 'R': w['track_r']}; TW = w['tyre']; RW = w['radius']
LOADED = w.get('loaded', RW)   # a loaded tyre squats: its hub stands `loaded` over its contact patch, not `radius`

def known(name):
    kind, wheel = name.split('_'); ax, side = wheel[0], (1 if wheel[1] == '+' else -1); y = AXLE[ax]; x = side * TRACK[ax] / 2
    # The model's frame: its (unloaded) tyre stands on z = 0 with its hub at the radius, so the real tyre's flattened
    # contact patch is radius - loaded above the model's road, and everything is measured relative to the hubs.
    return np.array({'hub': (x + side * TW / 2, y, RW), 'fore': (x, y - RW, RW), 'aft': (x, y + RW, RW), 'foot': (x, y, RW - LOADED)}[kind])

def rod(r):
    th = np.linalg.norm(r)
    if th < 1e-12: return np.eye(3)
    k = r / th; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]]); return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K

def look(C, T):
    z = np.array(T, float) - C; z /= np.linalg.norm(z); x = np.cross(z, (0, 0, 1)); x /= np.linalg.norm(x); return np.stack([x, np.cross(z, x), z])

feats = spec['features']; fnames = list(feats); photos = spec['photos']; pnames = list(photos)
P0 = []; fidx = {}
for n in fnames:   # parameters: features (symmetric x, y, z; central y, z), then each camera (rotation 3, position 3, focal 1)
    v = feats[n]['init']; fidx[n] = len(P0); P0 += ([v[0], v[1], v[2]] if feats[n].get('sym', True) else [v[1], v[2]])
cam = {}
for pn in pnames:
    ph = photos[pn]; ph['path'] = ph['photo'] if os.path.isabs(ph['photo']) else os.path.join(base, ph['photo'])
    W, H = Image.open(ph['path']).size; ph['size'] = (W, H); ph['c'] = ph.get('centre', [W / 2, H / 2])
    C0 = np.array(ph['camera']['position'], float)
    if 'height' in ph: C0[2] = ph['height']
    ph['R0'] = look(C0, ph['camera']['target']); cam[pn] = len(P0); P0 += [0, 0, 0, *C0, ph.get('focal', 3000)]
for pn in pnames:   # a free principal point: two more parameters after every camera's own
    ph = photos[pn]
    if ph.get('free'): ph['ci'] = len(P0); P0 += list(ph['c'])
P0 = np.array(P0, float)
FIXED = [cam[pn] + 5 for pn in pnames if 'height' in photos[pn]] + [cam[pn] + 6 for pn in pnames if photos[pn].get('fix_focal')]
FIXED += [photos[pn]['ci'] + k for pn in pnames if photos[pn].get('free') for k, a in enumerate('xy') if 'c' + a not in photos[pn]['free']]

def fpoint(p, name):
    try: return known(name)
    except Exception: pass
    for n in fnames:
        i = fidx[n]
        if feats[n].get('sym', True):
            if name == n + 'L': return p[i:i + 3]
            if name == n + 'R': return p[i:i + 3] * np.array([-1, 1, 1])
        elif name == n: return np.array([0.0, p[i], p[i + 1]])
    raise KeyError(name)

def camera(p, pn):
    i = cam[pn]; return rod(p[i:i + 3]) @ photos[pn]['R0'], p[i + 3:i + 6], p[i + 6]

def centre(p, pn):
    ph = photos[pn]; return p[ph['ci']:ph['ci'] + 2] if 'ci' in ph else ph['c']

def project(p, pn, X):
    R, C, f = camera(p, pn); cx, cy = centre(p, pn); Q = R @ (X - C); return np.array([cx + f * Q[0] / Q[2], cy + f * Q[1] / Q[2]])

def observed(p, name, v):
    if not isinstance(v, dict): return fpoint(p, name), np.array(v)
    return (np.array(v['xyz']) if 'xyz' in v else fpoint(p, name)), np.array(v['px'])

def wt(v): return v.get('w', 1.0) if isinstance(v, dict) else 1.0

def horizon(p, pn):
    R, C, f = camera(p, pn); fw = R[2].copy(); fw[2] = 0; fw /= np.linalg.norm(fw); return project(p, pn, C + fw * 1000)[1]

def resid(p):
    r = []
    for pn in pnames:
        ph = photos[pn]; w = ph.get('weight', 1.0)
        for name, v in ph['obs'].items():
            X, uv = observed(p, name, v); r += list((project(p, pn, X) - uv) * w * wt(v))
        if 'horizon' in ph: r.append((horizon(p, pn) - ph['horizon']) * 2)
    return np.array(r)

p = P0.copy(); lam = 1e-3; cost = lambda p: (resid(p) ** 2).sum()
for it in range(400):   # Levenberg-Marquardt, numeric Jacobian
    r = resid(p); J = np.zeros((len(r), len(p)))
    for k in range(len(p)):
        if k in FIXED: continue
        h = 1e-6 * max(1, abs(p[k])); q = p.copy(); q[k] += h; J[:, k] = (resid(q) - r) / h
    g = J.T @ r; A = J.T @ J + np.diag([1e9 if k in FIXED else 0 for k in range(len(p))])
    while True:
        step = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-9), -g)
        if cost(p + step) < cost(p): p = p + step; lam = max(lam / 3, 1e-9); break
        lam *= 4
        if lam > 1e12: break
    if np.linalg.norm(step) < 1e-9 or lam > 1e12: break

out = {'features': {}, 'cameras': {}}
for n in fnames:
    X = fpoint(p, n + 'L') if feats[n].get('sym', True) else fpoint(p, n)
    out['features'][n] = [round(float(v), 4) for v in X]; print(f'FEATURE {n:10s} ({X[0]:+.3f}, {X[1]:+.3f}, {X[2]:+.3f})')
for pn in pnames:
    R, C, f = camera(p, pn); ph = photos[pn]
    errs = [(name, float(np.linalg.norm(project(p, pn, X) - uv))) for name, v in ph['obs'].items() for X, uv in [observed(p, name, v)]]
    rms = math.sqrt(np.mean([e * e for _, e in errs]))
    print(f'CAMERA {pn}: position {np.round(C, 3).tolist()} looking {np.round(R[2], 3).tolist()} focal {f:.0f} px, horizon row '
          f'{horizon(p, pn):.0f}, rms {rms:.1f} px' + (f', centre {np.round(centre(p, pn), 1).tolist()}' if 'ci' in ph else ''))
    print('CAMERA   ' + ' '.join(f'{n}:{e:.0f}' for n, e in errs))
    if '--verbose' in argv:
        print('CAMERA   ' + ' '.join(f'{n}:({d[0]:+.0f},{d[1]:+.0f})' for n, v in ph['obs'].items() for X, uv in [observed(p, n, v)]
                                     for d in [project(p, pn, X) - uv]))
    out['cameras'][pn] = {'photo': ph['path'], 'size': list(ph['size']), 'centre': [float(v) for v in centre(p, pn)], 'focal': float(f),
                          'position': C.tolist(), 'rotation': R.tolist()}
os.makedirs(OUT, exist_ok=True)
dest = os.path.join(OUT, os.path.splitext(os.path.basename(SPEC))[0] + '-out.json'); json.dump(out, open(dest, 'w'), indent=1)
for pn, c in out['cameras'].items(): json.dump(c, open(os.path.join(OUT, f'camera-{pn}.json'), 'w'))
print(f'SUMMARY {len(fnames)} features, {len(pnames)} cameras -> {dest} (and camera-<photo>.json beside it)')
