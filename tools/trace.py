"""Trace a reference photograph onto the car's frame, through the camera photo_match.py solved for it: a pixel is a ray,
and a ray meets a plane (x, y or z constant, build frame) in one point. Plain python3 (numpy, Pillow).

  python3 tools/trace.py CAMERA.json [--lines lines.json] [--auto top,ends,split]
      [--plane x=-.70] [--sheet out.png]

--lines   named polylines in pixels, each with the plane it lies on:
          {"belt": {"plane": "x=-.70", "px": [[1700, 580], [1200, 575], ...]}, ...}
          printed as build-frame points (the two coordinates the plane leaves free), ready to paste into a car module
--auto    from a photo on a plain white backdrop (photo_match's `background`):
          top    the top edge (the roof's silhouette) per column, on --plane (x=0 for a side view)
          ends   the nose's and the tail's silhouette per row, on --plane
          split  where a two-tone body's lower colour starts below the upper one, per column (the belt), on --plane
--sheet   draws the lines (and the auto traces) over the photo, with every point numbered, to check the tracing
--pair OTHER.json points.json   triangulate points seen in both photos (the closest point of the two rays):
          {"headlamp": {"a": [u, v], "b": [u, v], "mirror": true}, ...}: `a` in this camera's photo, `b` in OTHER's;
          `mirror` when OTHER sees the car's other side (the same feature mirrored across x = 0, as a side view of the
          right and a three-quarter view of the left do): the result is the point on this camera's side. Prints the point
          and how far apart the rays pass (a large gap means the two picks are not the same feature).
"""
import sys, json, math, os
import numpy as np
from PIL import Image, ImageDraw

argv = sys.argv[1:]
def opt(name, default=None): return argv[argv.index(name) + 1] if name in argv else default
cam = json.load(open(argv[0])); R = np.array(cam['rotation']); C = np.array(cam['position']); f = cam['focal']
cx, cy = cam['centre']; W, H = cam['size']
img = Image.open(cam['photo']).convert('RGB'); px = np.asarray(img).astype(float) / 255

def ray(u, v):
    d = R.T @ np.array([(u - cx) / f, (v - cy) / f, 1.0]); return d / np.linalg.norm(d)
def on(plane, u, v):
    axis, value = plane.split('='); k = 'xyz'.index(axis.strip()); value = float(value)
    d = ray(u, v); t = (value - C[k]) / d[k]; return C + d * t
def free(plane): return [i for i in range(3) if i != 'xyz'.index(plane.split('=')[0].strip())]
def fmt(plane, P): i, j = free(plane); return f'({P[i]:.3f}, {P[j]:.3f})'
def project(P):
    q = R @ (np.asarray(P) - C); return cx + f * q[0] / q[2], cy + f * q[1] / q[2]

sheet = img.copy(); dr = ImageDraw.Draw(sheet)
if '--pair' in argv:
    other = json.load(open(opt('--pair'))); pairs = json.load(open(argv[argv.index('--pair') + 2]))
    R2, C2, f2 = np.array(other['rotation']), np.array(other['position']), other['focal']; c2 = other['centre']
    for name, pr in pairs.items():
        d1 = ray(*pr['a']); d2 = R2.T @ np.array([(pr['b'][0] - c2[0]) / f2, (pr['b'][1] - c2[1]) / f2, 1.0]); d2 /= np.linalg.norm(d2)
        o2 = C2.copy()
        if pr.get('mirror'): o2[0] = -o2[0]; d2[0] = -d2[0]
        # closest points of the two rays C + s d1 and o2 + t d2
        w = C - o2; a, b, c, d, e = d1 @ d1, d1 @ d2, d2 @ d2, d1 @ w, d2 @ w; den = a * c - b * b
        s_, t_ = (b * e - c * d) / den, (a * e - b * d) / den
        P1, P2 = C + d1 * s_, o2 + d2 * t_; P = (P1 + P2) / 2
        print(f'PAIR {name}: ({P[0]:.3f}, {P[1]:.3f}, {P[2]:.3f}) rays {np.linalg.norm(P1 - P2) * 1000:.0f} mm apart')
        u, v = pr['a']; dr.ellipse([u - 4, v - 4, u + 4, v + 4], outline=(0, 120, 255)); dr.text((u + 5, v + 2), name[:10], fill=(0, 90, 200))
lines = json.load(open(opt('--lines'))) if '--lines' in argv else {}
for name, ln in lines.items():
    pts = [on(ln['plane'], u, v) for u, v in ln['px']]
    print(f'LINE {name} on {ln["plane"]} ({"".join("xyz"[i] for i in free(ln["plane"]))}): ' + ', '.join(fmt(ln['plane'], P) for P in pts))
    dr.line([tuple(p) for p in ln['px']], fill=(255, 0, 255), width=2)
    for k, (u, v) in enumerate(ln['px']): dr.ellipse([u - 3, v - 3, u + 3, v + 3], outline=(255, 0, 255)); dr.text((u + 4, v - 12), f'{name[:6]}{k}', fill=(160, 0, 160))

auto = [a for a in (opt('--auto') or '').split(',') if a]
plane = opt('--plane', 'x=0')
if auto:
    bg = np.median(np.concatenate([px[:20].reshape(-1, 3), px[:, :20].reshape(-1, 3)]), 0)
    mask = np.abs(px - bg).max(-1) > .05
    road = max(project((0, y, 0))[1] for y in np.linspace(-3, 3, 7)); mask[int(road) - 2:] = False
    cols = np.flatnonzero(mask.any(0)); rows = np.flatnonzero(mask.any(1))
if 'top' in auto:
    out = []
    for u in range(cols.min(), cols.max() + 1, 10):
        if mask[:, u].any(): v = int(np.argmax(mask[:, u])); out.append(on(plane, u, v)); dr.point((u, v), fill=(0, 200, 0))
    print(f'AUTO top on {plane}: ' + ', '.join(fmt(plane, P) for P in out))
if 'ends' in auto:
    lo, hi = [], []
    for v in range(rows.min(), rows.max() + 1, 8):
        r = np.flatnonzero(mask[v])
        if len(r): lo.append(on(plane, r[0], v)); hi.append(on(plane, r[-1], v)); dr.point((r[0], v), fill=(0, 200, 0)); dr.point((r[-1], v), fill=(0, 200, 0))
    print(f'AUTO left end on {plane}: ' + ', '.join(fmt(plane, P) for P in lo))
    print(f'AUTO right end on {plane}: ' + ', '.join(fmt(plane, P) for P in hi))
if 'split' in auto:
    # the lower colour: saturated (paint); the upper: pale. The split is the first saturated pixel below a pale run.
    sat = px.max(-1) - px.min(-1); pale = (sat < .12) & (px.mean(-1) > .6) & mask; strong = sat > .3
    out = []
    for u in range(cols.min(), cols.max() + 1, 10):
        col = np.flatnonzero(pale[:, u])
        if not len(col): continue
        top = col[0]; below = np.flatnonzero(strong[top:, u])
        if len(below): v = top + below[0]; out.append(on(plane, u, v)); dr.point((u, v), fill=(0, 0, 255))
    print(f'AUTO split on {plane}: ' + ', '.join(fmt(plane, P) for P in out))
if '--sheet' in argv: sheet.save(opt('--sheet')); print('SHEET', opt('--sheet'))
