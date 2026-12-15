"""The car-skin dev loop: run a car's own build() as far as its cutter's triangulation (no details, bake or export) and
measure what the eye sees in the game's reflections, per region:

  normals   how far the mesh's interpolated shading normals stray from the skin's true normals (mrad). Scattered,
            changing error is what zigzags reflected lines; a smooth one runs with them.
  outlines  each region's boundary on the skin: its tightest radius and where (a jog or kink in an outline shows here
            before any gasket is built on it).
  trim      (full build, slower) every gasket tube's path: ring spacing and the largest bend at one ring.

  blender -b -t 0 --python tools/skin_dev.py -- --car classic-saloon [--tag base]
      [--checks normals,outlines] [--set grid=.003 --set spacing=.035 ...] [--vs TAG] [--labels a,b]
      [--zebra side,pillar] [--dense [F]] [--box th0,th1,t0,t1] [--camera name:px,py,pz:tx,ty,tz[:lens]]
      [--trim REGEX] [--out DIR]

--set overrides the car's Cutter arguments (`none` for None), so a mesher setting is tried without editing the car.
--vs TAG prints the change from an earlier run's saved results. --zebra renders the cut skin with every piece a sharp
mirror in a striped world (build frame cameras, kit.CAMERAS); --dense also renders a dense isoparametric mesh of the
same skin (F samples per patch side, default 24): what the surface itself does, so a kink seen in both is the loft's,
one seen only in the cut mesh is the triangulation's. --box limits the zebra to a (theta, t) box.
Lines are tagged CUT, NORMALS, OUTLINE, TRIM, ZEBRA, SUMMARY; results go to <out>/<tag>.json and .npz
(default $TMPDIR/car-modelling/<car>/)."""
import os, sys, json, re, time, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import kit

A = kit.args(); KIND = kit.opt(A, '--car', 'classic-saloon'); TAG = kit.opt(A, '--tag', 'base'); OUT = kit.out_dir(A, KIND)
CHECKS = set((kit.opt(A, '--checks') or 'normals,outlines').split(','))
SETS = {}
for s in kit.opts(A, '--set'):
    k, v = s.split('='); SETS[k] = None if v.lower() == 'none' else v if v.isalpha() else float(v)
ZEBRA = kit.opt(A, '--zebra'); DENSE = '--dense' in A
DENSE_F = int(A[A.index('--dense') + 1]) if DENSE and A.index('--dense') + 1 < len(A) and A[A.index('--dense') + 1].isdigit() else 24
BOX = tuple(map(float, kit.opt(A, '--box').split(','))) if '--box' in A else None
ONLY = set(kit.opt(A, '--labels').split(',')) if '--labels' in A else None
TRIM = re.compile(kit.opt(A, '--trim', 'rubber'), re.I)

import bpy
import carkit, details
kit.clear_scene()

# ------------------------------------------------------------------ cut (and, for trim, the full build with hooks)
paths = {}
if 'trim' in CHECKS:
    tube = carkit.tube
    def rec(name, path, radius, mat, segments=10, closed=False):
        if TRIM.search(name): paths.setdefault(name, []).append(np.array([tuple(p) for p in path], float))
        return tube(name, path, radius, mat, segments, closed)
    carkit.tube = rec; details.tube = rec
t0 = time.time()
car, c, t_cut, t_tri, built = kit.capture(KIND, SETS, full='trim' in CHECKS)
if 'trim' in CHECKS: carkit.tube = tube; details.tube = tube
b = c.b; dom = np.asarray(c.dom); T = np.array(c.tris); L = np.array(c.labels)
print(f'CUT {KIND} {type(b).__name__} n={b.n} K={b.K} cutter {dict(spacing=c.spacing, curvature_angle=c.ang, min_spacing=c.hmin, grid=c.grid)}'
      f' -> {len(T)} triangles; cut {t_cut:.1f}s triangulate {t_tri:.1f}s')
labels = [l for l in dict.fromkeys(L) if (ONLY is None or l in ONLY) and (l != 'hole' or (ONLY and 'hole' in ONLY))]
res = {'car': KIND, 'tag': TAG, 'sets': SETS, 'triangles': int(len(T)), 'labels': {}}

# ------------------------------------------------------------------ normals
if 'normals' in CHECKS:
    N = b.normal(dom[:, 0], dom[:, 1]); P0 = b.eval(dom[:, 0], dom[:, 1])
    W = np.array([(1/3, 1/3, 1/3), (.5, .5, 0), (0, .5, .5), (.5, 0, .5), (2/3, 1/6, 1/6), (1/6, 2/3, 1/6), (1/6, 1/6, 2/3)])
    err = np.zeros((len(T), len(W)))
    for k, w in enumerate(W):
        d = w[0] * dom[T[:, 0]] + w[1] * dom[T[:, 1]] + w[2] * dom[T[:, 2]]
        n = w[0] * N[T[:, 0]] + w[1] * N[T[:, 1]] + w[2] * N[T[:, 2]]; n /= np.linalg.norm(n, axis=1)[:, None]
        Q = w[0] * P0[T[:, 0]] + w[1] * P0[T[:, 1]] + w[2] * P0[T[:, 2]]   # the shaded point, on the flat triangle
        for _ in range(4):                                                  # Gauss-Newton: the skin's point nearest it
            h = 1e-4; E = b.eval(d[:, 0], d[:, 1])
            Pu = (b.eval(d[:, 0] + h, d[:, 1]) - b.eval(d[:, 0] - h, d[:, 1])) / (2 * h)
            Pv = (b.eval(d[:, 0], np.clip(d[:, 1] + h, 0, b.K - 1)) - b.eval(d[:, 0], np.clip(d[:, 1] - h, 0, b.K - 1))) / (2 * h)
            J = np.stack([Pu, Pv], 2); r = Q - E
            JTJ = np.einsum('nki,nkj->nij', J, J) + np.eye(2) * 1e-12; JTr = np.einsum('nki,nk->ni', J, r)
            d = d + np.linalg.solve(JTJ, JTr[..., None])[..., 0]
            d[:, 0] = np.clip(d[:, 0], 0, b.n - 1); d[:, 1] = np.clip(d[:, 1], 0, b.K - 1)
        err[:, k] = np.arccos(np.clip((n * b.normal(d[:, 0], d[:, 1])).sum(1), -1, 1)) * 1000
    e = err.max(1)
    th, tt = dom[T][:, :, 0], dom[T][:, :, 1]
    seam = (np.floor(th.min(1) + 1e-9) != np.floor(th.max(1) - 1e-9)) | (np.floor(tt.min(1) + 1e-9) != np.floor(tt.max(1) - 1e-9))
    P = P0
    def ang(i, j, k):
        u = P[T[:, j]] - P[T[:, i]]; v = P[T[:, k]] - P[T[:, i]]
        return np.degrees(np.arctan2(np.linalg.norm(np.cross(u, v), axis=1), (u * v).sum(1)))
    minang = np.min([ang(0, 1, 2), ang(1, 2, 0), ang(2, 0, 1)], 0)
    edge = np.max([np.linalg.norm(P[T[:, i]] - P[T[:, (i + 1) % 3]], axis=1) for i in range(3)], 0)
    vs = json.load(open(os.path.join(OUT, f'{kit.opt(A, "--vs")}.json')))['labels'] if '--vs' in A else {}
    pc = lambda x, q: float(np.percentile(x, q)) if len(x) else 0.0
    for lab in labels:
        m = L == lab
        if m.sum() < 20: continue
        r = dict(n=int(m.sum()), p50=pc(e[m], 50), p95=pc(e[m], 95), max=float(e[m].max()), seam_p95=pc(e[m & seam], 95),
                 inside_p95=pc(e[m & ~seam], 95), edge_mm=float(np.median(edge[m]) * 1000), sliver=float((minang[m] < 15).mean()))
        res['labels'][lab] = r
        was = vs.get(lab)
        delta = f' | was p95 {was["p95"]:.1f} ({was["n"]} tris)' if was else ''
        print(f'NORMALS {lab:12s} n={r["n"]:6d} mrad p50 {r["p50"]:5.1f} p95 {r["p95"]:5.1f} max {r["max"]:7.1f} | seam p95 '
              f'{r["seam_p95"]:5.1f} inside {r["inside_p95"]:5.1f} | edge {r["edge_mm"]:.0f} mm slivers {r["sliver"] * 100:.0f}%{delta}')
    np.savez(os.path.join(OUT, f'{TAG}.npz'), dom=dom, T=T, L=L, e=e, n=b.n, K=b.K)

# ------------------------------------------------------------------ outlines
if 'outlines' in CHECKS:
    n1, K1 = b.n - 1, b.K - 1
    res['outlines'] = {}
    for lab in labels:
        if lab in ('skin',): continue
        tris = [tuple(f) for f in T[L == lab]]
        if not tris: continue
        worst = []
        for loop in carkit.boundary_loops(dom, tris):
            D = dom[loop]
            # the centre line and the poles are not edges on the car: split the loop there
            off = (D[:, 0] < 1e-6) | (D[:, 0] > n1 - 1e-6) | (D[:, 1] < 1e-6) | (D[:, 1] > K1 - 1e-6)
            if off.all(): continue
            start = int(np.argmax(off)) if off.any() else 0
            order = np.roll(np.arange(len(D)), -start); runs, cur = [], []
            for i in order:
                if off[i]:
                    if len(cur) > 3: runs.append(cur)
                    cur = []
                else: cur.append(i)
            if len(cur) > 3: runs.append(cur if off.any() else cur + cur[:1])
            for run in runs:
                Q = b.eval(D[run, 0], D[run, 1]); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))])
                if s[-1] < .03: continue
                ds = .002; u = np.arange(0, s[-1], ds); R = np.stack([np.interp(u, s, Q[:, j]) for j in range(3)], 1)
                k = 5                                                  # tangents over 1 cm either side
                if len(R) < 2 * k + 2: continue
                a = R[k:-k] - R[:-2 * k]; c2 = R[2 * k:] - R[k:-k]
                cosang = (a * c2).sum(1) / np.linalg.norm(a, axis=1) / np.linalg.norm(c2, axis=1)
                turn = np.arccos(np.clip(cosang, -1, 1)); radius = (k * ds) / np.maximum(turn, 1e-9)
                for i in np.argsort(radius)[:50]:
                    p = R[k + i]
                    if all(np.linalg.norm(p - q) > .03 for _, q in worst): worst.append((float(radius[i]), p))
        if not worst: continue
        worst.sort(key=lambda w: w[0]); tight = sum(1 for r, _ in worst if r < .01)
        res['outlines'][lab] = dict(min_radius_mm=worst[0][0] * 1000, under_10mm=tight, at=[w[1].round(3).tolist() for w in worst[:3]])
        spots = ', '.join(f'{r * 1000:.0f} mm at ({p[0]:.3f}, {p[1]:.3f}, {p[2]:.3f})' for r, p in worst[:3])
        print(f'OUTLINE {lab:12s} tightest {spots}; spots under 10 mm: {tight}')

# ------------------------------------------------------------------ trim
if 'trim' in CHECKS:
    res['trim'] = {}
    for name, plist in paths.items():
        worst = []
        for P in plist:
            Q = np.vstack([P[-1:], P, P[:1]])
            a = Q[1:-1] - Q[:-2]; c2 = Q[2:] - Q[1:-1]
            turn = np.degrees(np.arccos(np.clip((a * c2).sum(1) / np.linalg.norm(a, axis=1) / np.linalg.norm(c2, axis=1), -1, 1)))
            sp = np.linalg.norm(np.diff(P, axis=0), axis=1)
            i = int(np.argmax(turn)); worst.append((float(turn[i]), P[i], len(P), float(sp.mean())))
        worst.sort(key=lambda w: -w[0]); t, p, rings, sp = worst[0]
        res['trim'][name] = dict(max_turn_deg=t, at=p.round(3).tolist(), rings=rings, spacing_mm=sp * 1000, paths=len(plist))
        print(f'TRIM {name:28s} {len(plist)} path(s), {rings} rings ~{sp * 1000:.0f} mm apart; largest bend {t:.1f} deg at ({p[0]:.3f}, {p[1]:.3f}, {p[2]:.3f})')

# ------------------------------------------------------------------ zebra
if ZEBRA:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)   # the full build's pieces, if any
    scene = bpy.context.scene; mirror = kit.zebra_world(scene)
    inbox = (lambda D: (D[..., 0] >= BOX[0]) & (D[..., 0] <= BOX[1]) & (D[..., 1] >= BOX[2]) & (D[..., 1] <= BOX[3])) if BOX else (lambda D: np.ones(D.shape[:-1], bool))
    cut = []
    for lab in labels:
        if lab == 'gap': continue
        m = (L == lab) & inbox(dom[T].mean(1))
        if m.any(): cut.append(carkit.skin_piece(b, dom, [tuple(f) for f in T[m]], f'zebra {lab}', mirror))
    views = kit.cameras(A, ZEBRA)
    files = kit.shoot(scene, views, OUT, f'zebra-{TAG}')
    if DENSE:
        for o in cut: o.hide_render = True
        n1, K1 = b.n - 1, b.K - 1
        th = np.linspace(BOX[0] if BOX else 0, BOX[1] if BOX else n1, int(((BOX[1] - BOX[0]) if BOX else n1) * DENSE_F) + 1)
        t = np.linspace(BOX[2] if BOX else 0, BOX[3] if BOX else K1, int(((BOX[3] - BOX[2]) if BOX else K1) * DENSE_F) + 1)
        TH, TT = np.meshgrid(th, t, indexing='ij'); P = b.eval(TH.ravel(), TT.ravel()); N = b.normal(TH.ravel(), TT.ravel())
        nu, nv = len(th), len(t); faces = []
        for i in range(nu - 1):
            a = i * nv + np.arange(nv - 1); faces += list(zip(a, a + nv, a + nv + 1)) + list(zip(a, a + nv + 1, a + 1))
        m = len(P); verts = np.vstack([P, P * (-1, 1, 1)]); normals = np.vstack([N, N * (-1, 1, 1)])
        faces = [tuple(map(int, f)) for f in faces] + [(int(f[0]) + m, int(f[2]) + m, int(f[1]) + m) for f in faces]
        o = carkit.new_object('zebra dense', [tuple(p) for p in verts], faces, mat=mirror, normals=[tuple(n) for n in normals])
        files += kit.shoot(scene, views, OUT, f'zebra-{TAG}-dense')
    print('ZEBRA ' + ' '.join(files))

json.dump(res, open(os.path.join(OUT, f'{TAG}.json'), 'w'), indent=1, default=float)
glass = [r for k, r in res['labels'].items() if kit.is_glass(car, k)]
paint = [r for k, r in res['labels'].items() if k in ('skin', 'door', 'rdoor', 'rear_door', 'hood', 'lid', 'bonnet', 'boot', 'trunk', 'roof')]
worst = lambda rs: max((r['p95'] for r in rs), default=0)
print(f'SUMMARY {KIND} {TAG}: {len(T)} triangles'
      + (f'; worst p95 panels {worst(paint):.1f} mrad, glass {worst(glass):.1f} mrad' if res['labels'] else '')
      + (f'; tightest outline {min(r["min_radius_mm"] for r in res["outlines"].values()):.0f} mm' if res.get('outlines') else '')
      + (f'; largest trim bend {max(r["max_turn_deg"] for r in res["trim"].values()):.1f} deg' if res.get('trim') else '')
      + f'; {time.time() - t0:.0f}s -> {OUT}')
