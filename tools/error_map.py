"""Where on the skin the shading error sits: skin_dev.py's saved triangulation drawn in the parameter domain (t along
the car across, theta down the section), each triangle coloured by its error, with the loft's seams (the sections and
the feature lines) drawn in. Scattered hot triangles in a smooth region are the triangulation's; a hot band along a
seam is the loft's own kink. System python3 with matplotlib.

  python3 tools/error_map.py $TMPDIR/car-modelling/classic-saloon/base.npz [--box th0,th1,t0,t1]
      [--max 60] [--labels glass_door,door]"""
import sys, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection

a = sys.argv[1:]; f = a[0]; opt = lambda n, d=None: a[a.index(n) + 1] if n in a else d
z = np.load(f, allow_pickle=True); dom, T, L, e = z['dom'], z['T'], z['L'], z['e']; n, K = int(z['n']), int(z['K'])
box = tuple(map(float, opt('--box').split(','))) if opt('--box') else (0, n - 1, 0, K - 1)
labels = set(opt('--labels').split(',')) if opt('--labels') else None
C = dom[T].mean(1)
m = (C[:, 0] >= box[0]) & (C[:, 0] <= box[1]) & (C[:, 1] >= box[2]) & (C[:, 1] <= box[3])
if labels: m &= np.isin(L, list(labels))
fig, ax = plt.subplots(figsize=(22, 11))
pc = PolyCollection(dom[T[m]][:, :, ::-1], array=np.clip(e[m], 0, float(opt('--max', 60))), cmap='inferno', edgecolors='#777', linewidths=.15)
ax.add_collection(pc); ax.set_xlim(box[2], box[3]); ax.set_ylim(box[1], box[0]); fig.colorbar(pc, ax=ax, label='normal error (mrad)')
for k in range(K): ax.axvline(k, color='c', lw=.5)
for k in range(n): ax.axhline(k, color='c', lw=.5)
ax.set_xlabel('t (section index, nose -> tail on a SectionBody; floor -> roof on a Body)'); ax.set_ylabel('theta (feature index)')
out = f.replace('.npz', '-map.png'); plt.tight_layout(); plt.savefig(out, dpi=80); print('MAP', out)
