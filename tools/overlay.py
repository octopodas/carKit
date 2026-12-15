"""A render through a solved camera (render_cameras.py, at the photograph's size) laid over the photograph: blended at
--alpha (0 for edges only), its silhouette in magenta and its inner edges in cyan, cropped and scaled. Plain python3.

  python3 tools/overlay.py PHOTO RENDER.png OUT.jpg [x0 y0 x1 y1] [--alpha .45] [--scale 1]

A flat render beside its photograph misleads (a uniform skin reads bigger and blobbier than it is); an overlay does not.
"""
import sys, numpy as np
from PIL import Image, ImageFilter
a = sys.argv[1:]
alpha = float(a[a.index('--alpha') + 1]) if '--alpha' in a else .45
scale = float(a[a.index('--scale') + 1]) if '--scale' in a else 1.0
a = [x for i, x in enumerate(a) if not (x.startswith('--') or (i > 0 and a[i - 1].startswith('--')))]
ph = Image.open(a[0]).convert('RGB'); md = Image.open(a[1]).convert('RGBA').resize(ph.size)
P = np.asarray(ph).astype(float); M = np.asarray(md).astype(float); A = M[..., 3:] / 255 * alpha
out = P * (1 - A) + M[..., :3] * A
# edges: silhouette from alpha, inner edges from the render's luminance
al = M[..., 3] > 128
sil = al ^ np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))).astype(bool)
lum = Image.fromarray(M[..., :3].mean(-1).astype(np.uint8)).filter(ImageFilter.FIND_EDGES)
inner = (np.asarray(lum) > 40) & al
out[inner] = out[inner] * .5 + np.array([0, 200, 255]) * .5
out[sil] = (255, 0, 255)
im = Image.fromarray(out.clip(0, 255).astype(np.uint8))
if len(a) >= 7: im = im.crop(tuple(int(v) for v in a[3:7]))
if scale != 1: im = im.resize((int(im.size[0] * scale), int(im.size[1] * scale)), Image.LANCZOS)
im.save(a[2], quality=90)
