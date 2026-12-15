"""How finely the baked occlusion atlas covers each panel of a built car: texels per mm² of its 'AO' UV layer, per
object, material and AO weight (pipeline.AO_WEIGHTS, stored per face as the `ao_weight` attribute).

  blender -b build/final/classic-saloon/classic-saloon.blend --python tools/ao_density.py [-- --all]

A panel's islands are shrunk by its weight before packing, so a panel whose piece name AO_WEIGHTS misses gets the
default .22 and about a twentieth of the texels: its occlusion bakes coarse, and the bilinear lookup bleeds dark texels
from the gap beside it as a smear along its edge (it happened to an `Engine cover`). Flagged here:
  - paint (paint names) at a weight under .5: its piece name fell through to the default;
  - any group weighted .5 or more whose median is under a quarter of the paint's.
--all lists every object, material and weight; otherwise one line per weight and the flags."""
import re, sys, bpy
import numpy as np

PAINT = re.compile(r'paint|enamel|coachwork', re.I)
img = next((i for i in bpy.data.images if i.name.startswith('AO ')), None); size = img.size[0] if img else 2048
rows = []
for o in sorted((o for o in bpy.data.objects if o.type == 'MESH' and 'AO' in o.data.uv_layers), key=lambda o: o.name):
    me = o.data; uv = me.uv_layers['AO'].data; w = me.attributes.get('ao_weight'); groups = {}
    for p in me.polygons:
        if p.area < 1e-8: continue
        u = [uv[li].uv for li in p.loop_indices]
        a2 = sum(abs((u[k].x - u[0].x) * (u[k + 1].y - u[0].y) - (u[k + 1].x - u[0].x) * (u[k].y - u[0].y)) / 2 for k in range(1, len(u) - 1))
        mat = me.materials[p.material_index].name if me.materials[p.material_index] else '-'
        key = (mat, round(w.data[p.index].value, 2) if w else None)
        groups.setdefault(key, []).append(a2 * size * size / (p.area * 1e6))
    for (mat, wt), d in groups.items(): rows.append((o.name, mat, wt, len(d), float(np.median(d))))
paint = [r[4] for r in rows if PAINT.search(r[1]) and r[2] == 1.0]
ref = float(np.median(paint)) if paint else float(np.median([r[4] for r in rows]))
print(f'AO atlas {size} px; paint at weight 1 has a median {ref:.3f} texels/mm2')
for wt in sorted({r[2] for r in rows}, key=lambda w: -1 if w is None else w):
    meds = [r[4] for r in rows if r[2] == wt]
    print(f'AO weight {wt}: {sum(r[3] for r in rows if r[2] == wt)} faces in {len(meds)} groups, median texels/mm2 '
          f'{min(meds):.4f} to {max(meds):.4f}')
flags = 0
for obj, mat, wt, n, med in sorted(rows, key=lambda r: (r[2] or 0, r[4])):
    flag = []
    if PAINT.search(mat) and wt is not None and wt < .5: flag.append('PAINT AT THE DEFAULT WEIGHT: add its piece name to AO_WEIGHTS')
    if med < ref / 4 and (wt is None or wt >= .5): flag.append('COARSE')
    flags += bool(flag)
    if flag or '--all' in sys.argv:
        print(f'{"FLAG" if flag else "AO  "} {obj:16s} {mat:34s} weight {wt}  faces {n:6d}  texels/mm2 {med:.4f}  {" ".join(flag)}')
print(f'SUMMARY {flags} flagged')
