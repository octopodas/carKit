"""Where photograph pixels land on a car's loft (no cut): each pixel's ray through a solved camera, to its first hit on
the skin, printed in the build frame. Trace an outline on a photograph (pick_grid.py), cast it, and use the points' two
view coordinates for the car module's outline (it works for stop lamps and boot lids).

  blender -b -t 0 --python tools/cast_skin.py -- --car classic-saloon CAM.json u,v [u,v ...]

The skin must already be the right shape there: cast after reshaping. A grazing view puts a pixel several centimetres
along the skin (2.4 cm a pixel on one rear deck), so cast each part of an outline from the view that sees it most squarely.
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import kit
argv = kit.args(); kind = kit.opt(argv, '--car', 'classic-saloon'); car = kit.module(kind)
from mathutils import Vector
import carkit
b = car.loft(); b.build_lookup(nth=360, nt=600)
cam = [a for a in argv if a.endswith('.json')][0]
c = json.load(open(cam)); R = np.array(c['rotation']); C = np.array(c['position']); f = c['focal']; cx, cy = c['centre']
for a in argv:
    if ',' not in a: continue
    u, v = map(float, a.split(',')); d = R.T @ np.array([(u - cx) / f, (v - cy) / f, 1.0])
    loc, n, i, dist = b.bvh.ray_cast(Vector(C), Vector(d).normalized(), 50)
    print('HIT', a, 'miss' if loc is None else ' '.join(f'{x:.4f}' for x in loc))
