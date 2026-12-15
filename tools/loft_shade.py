"""A car's loft as a dense mesh (no cut), matcap-shaded through solved cameras (or any camera JSON in their format): in
about 5 s it shows creases, waves and bumps that a silhouette cannot, while the levels are being reshaped.

  blender -b -t 0 --python tools/loft_shade.py -- --car classic-saloon OUT_PREFIX \
      CAM.json[@x0,y0,x1,y1] ...

Writes OUT_PREFIX-<camera>.png over transparency, cropped to the box when given.
"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
from mathutils import Matrix, Vector
import kit
argv = kit.args(); car = kit.module(kit.opt(argv, '--car', 'classic-saloon'))
OUT = [a for a in argv if not a.startswith('--') and '.json' not in a and a != kit.opt(argv, '--car', 'classic-saloon')][0]
cams = [a for a in argv if '.json' in a]
kit.clear_scene()
import carkit
b = car.loft()
TH = np.linspace(0, b.n - 1, 241); T = np.linspace(0, b.K - 1, 10 * (b.K - 1) + 1)
G, H = np.meshgrid(TH, T, indexing='ij'); P = b.eval(G.ravel(), H.ravel()).reshape(len(TH), len(T), 3)
nI, nJ = P.shape[:2]; verts = [tuple(p) for p in P.reshape(-1, 3)]; m = len(verts); verts += [(-x, y, z) for x, y, z in verts]
faces = [(i * nJ + j, (i + 1) * nJ + j, (i + 1) * nJ + j + 1, i * nJ + j + 1) for i in range(nI - 1) for j in range(nJ - 1)]
faces += [(a + m, d + m, c + m, b_ + m) for a, b_, c, d in faces]
me = bpy.data.meshes.new('loft'); me.from_pydata(verts, [], faces); me.update()
for p in me.polygons: p.use_smooth = True
o = bpy.data.objects.new('loft', me); bpy.context.scene.collection.objects.link(o)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading; sh.light = 'MATCAP'; sh.show_cavity = False
sc.render.film_transparent = True; sc.view_settings.view_transform = 'Standard'
for cf in cams:
    cf_, _, crop = cf.partition('@')
    c = json.load(open(cf_)); Rw = np.array(c['rotation']); C = c['position']; f = c['focal']; W, Hh = c['size']; cx, cy = c['centre']
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.matrix_world = Matrix.Translation(Vector(C)) @ Matrix([list(Rw[0]), list(-Rw[1]), list(-Rw[2])]).transposed().to_4x4()
    cd = cam.data; cd.sensor_fit = 'HORIZONTAL'; cd.sensor_width = 36; cd.lens = f * 36 / W; cd.shift_x = (W / 2 - cx) / W; cd.shift_y = (cy - Hh / 2) / W
    cd.clip_start = .05
    sc.render.resolution_x, sc.render.resolution_y = W, Hh
    if crop:
        x0, y0, x1, y1 = map(int, crop.split(',')); sc.render.use_border = True; sc.render.use_crop_to_border = True
        sc.render.border_min_x, sc.render.border_max_x = x0 / W, x1 / W; sc.render.border_min_y, sc.render.border_max_y = 1 - y1 / Hh, 1 - y0 / Hh
    else: sc.render.use_border = False
    sc.render.filepath = f'{OUT}-{os.path.splitext(os.path.basename(cf_))[0]}.png'; bpy.ops.render.render(write_still=True); print('SHADE', sc.render.filepath)
