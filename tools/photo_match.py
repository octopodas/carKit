"""Put the model over a reference photograph, through a camera solved from points known on the car, and measure how far
the two silhouettes disagree.

  blender -b -t 0 --python tools/photo_match.py -- --car classic-saloon \
      --match refs/side.json [--source full|skin] [--tag base] [--out DIR] [--alpha .5]
  blender -b build/final/<id>/<id>.blend --python tools/photo_match.py -- --car <kind> \
      --match refs/side.json --source blend

The match file (JSON) names the photo and the points seen in it:

  {"photo": "path/to/side.png",                       relative to the match file
   "points": {"hub_F-": [1389.3, 915], "hub_R-": [461.5, 919], "foot_F-": [1389, 1037], ...,
              "my point": {"xyz": [0, -1.2, 1.58], "px": [800, 340]}},
   "camera": {"position": [-14, 0, 1.1], "target": [0, 0, .7]},   build frame (nose -Y, left +X), a first guess
   "focal": 6680,                                     pixels; fixed when given, else solved (needs depth in the points)
   "centre": [960, 540],                              the principal point, default the image's middle
   "free": ["cy"],                                    solve its height too (a photo cropped from a taller frame)
   "height": 1.0,                                     fix the camera's height (m), when the points cannot tell it from its pitch
   "background": "white"}                             a plain backdrop: the photo's own silhouette is measured

Known names (build frame, from the car module's AXLE_F/AXLE_R, TRACK_F/TRACK_R and WHEEL_R; `+` is the side at +X):
  hub_F+ hub_F- hub_R+ hub_R-        the hubcap's middle, on the wheel's outer face
  fore_F+ aft_F+ ... (each wheel)    the tyre's foremost and rearmost points at hub height (its middle plane)
  foot_F+ ... (each wheel)           the tyre's lowest point (the road)
A side view sees only coplanar points, which cannot tell the focal length from the distance: give `focal` (from a
distance judged by how much the car's far parts shrink against its near ones) and the solve finds the pose. A
three-quarter view with all four wheels can solve the focal length too.

Sources: `full` runs the car's build() and dress() without the bake (about the time of a skin_dev trim run), `skin`
only cuts the skin (fast, no details), `blend` uses the open saved file (the export frame, turned back by ORIENT).

--render also renders the car through the solved camera in Cycles, lit by the studio HDRI, over white, and writes
<tag>-<name>-pair.png: the photo and the render side by side, to judge the details by eye.

Writes <out>/<name>-camera.json (the solved camera, for tracing the photo onto planes: trace.py), <out>/<tag>-<name>-overlay.png (the photo, the model at --alpha over it, the model's outline in magenta, the
photo's in green where it has a plain backdrop) and -diff.png (green: photo only, magenta: model only), and prints:
  CAMERA  the solved camera (position, target, focal, lens) and the reprojection error per point
  TOP     along the car, how far the model's top edge is above (+) or below (-) the photo's, in mm at the car's middle
  ENDS    by height, how far the model's nose and tail stand out past the photo's (+) or short of it (-)
  SUMMARY mean and worst of both
"""
import os, sys, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import kit

A = kit.args(); KIND = kit.opt(A, '--car', 'classic-saloon'); TAG = kit.opt(A, '--tag', 'base'); OUT = kit.out_dir(A, KIND)
SOURCE = kit.opt(A, '--source', 'full'); ALPHA = float(kit.opt(A, '--alpha', '.5'))
MATCH = kit.opt(A, '--match'); assert MATCH, '--match file.json'
spec = json.load(open(MATCH)); NAME = os.path.splitext(os.path.basename(MATCH))[0]
PHOTO = os.path.join(os.path.dirname(os.path.abspath(MATCH)), spec['photo'])

import bpy
from mathutils import Vector, Matrix
car = kit.module(KIND)

# ------------------------------------------------------------------ known points
def known(name):
    kind, wheel = name.split('_'); axle, side = wheel[0], (1 if wheel[1] == '+' else -1)
    y = car.AXLE_F if axle == 'F' else car.AXLE_R
    track = getattr(car, 'TRACK_F' if axle == 'F' else 'TRACK_R', getattr(car, 'TRACK', None))
    width = getattr(car, 'TYRE_F' if axle == 'F' else 'TYRE_R', getattr(car, 'TYRE_W', .135)); R = car.WHEEL_R
    x = side * track / 2
    if kind == 'hub': return (x + side * width / 2, y, R)
    if kind == 'fore': return (x, y - R, R)
    if kind == 'aft': return (x, y + R, R)
    if kind == 'foot': return (x, y, 0.0)
    raise KeyError(name)
pts = []
for name, v in spec['points'].items():
    xyz, px = (v['xyz'], v['px']) if isinstance(v, dict) else (known(name), v)
    pts.append((name, np.array(xyz, float), np.array(px, float)))
X = np.array([p[1] for p in pts]); U = np.array([p[2] for p in pts])

# ------------------------------------------------------------------ camera solve (pinhole, OpenCV axes: x right, y down, z ahead)
photo = bpy.data.images.load(PHOTO); W, H = photo.size
cx, cy = spec.get('centre', [W / 2, H / 2])
def rodrigues(r):
    th = np.linalg.norm(r)
    if th < 1e-12: return np.eye(3)
    k = r / th; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K
def look(position, target):
    """World-to-camera rotation for a camera at `position` looking at `target`, the world's +Z up in the picture."""
    z = np.array(target, float) - position; z /= np.linalg.norm(z)
    x = np.cross(z, (0, 0, 1)); x /= np.linalg.norm(x); y = np.cross(z, x)
    return np.stack([x, y, z])
cam0 = spec['camera']; C0 = np.array(cam0['position'], float); R0 = look(C0, cam0['target'])
f_fixed = spec.get('focal'); f0 = f_fixed or spec.get('focal_guess', max(W, H) * 1.5)
FREE_CY = 'cy' in spec.get('free', [])   # a crop of a taller frame: the principal point's height is unknown
def project(p, X):
    R = rodrigues(p[:3]) @ R0; C = p[3:6]; f = f_fixed or p[6]; v0 = p[-1] if FREE_CY else cy
    Q = (X - C) @ R.T
    return np.stack([cx + f * Q[:, 0] / Q[:, 2], v0 + f * Q[:, 1] / Q[:, 2]], 1), Q
p = np.concatenate([np.zeros(3), C0] + ([] if f_fixed else [[f0]]) + ([[cy]] if FREE_CY else []))
HEIGHT = spec.get('height')   # the camera's height, when the points cannot tell it from its pitch (a side view's all lie near hub height)
if HEIGHT is not None: p[5] = HEIGHT
lam = 1e-3
def cost(p): return ((project(p, X)[0] - U) ** 2).sum()
for it in range(200):   # Levenberg-Marquardt, numeric Jacobian
    r = (project(p, X)[0] - U).ravel(); J = np.zeros((len(r), len(p)))
    for k in range(len(p)):
        h = 1e-6 * max(1, abs(p[k])); q = p.copy(); q[k] += h
        J[:, k] = ((project(q, X)[0] - U).ravel() - r) / h
    if HEIGHT is not None: J[:, 5] = 0
    g = J.T @ r; A_ = J.T @ J
    while True:
        step = np.linalg.solve(A_ + lam * np.diag(np.diag(A_) + 1e-9), -g)
        if cost(p + step) < cost(p): p = p + step; lam = max(lam / 3, 1e-9); break
        lam *= 4
        if lam > 1e12: break
    if np.linalg.norm(step) < 1e-10 or lam > 1e12: break
Rw = rodrigues(p[:3]) @ R0; C = p[3:6]; f = f_fixed or p[6]
if FREE_CY: cy = float(p[-1])
proj, Q = project(p, X); err = np.linalg.norm(proj - U, axis=1)
ahead = Rw[2]; centre_depth = float(np.dot(np.array([0, (car.AXLE_F + car.AXLE_R) / 2, .7]) - C, ahead))
scale = f / centre_depth   # px per metre at the car's middle
print(f'CAMERA {NAME}: position {tuple(round(float(v), 3) for v in C)} looking {tuple(round(float(v), 3) for v in ahead)} '
      f'focal {f:.0f} px ({f * 36 / W:.1f} mm on 36 mm) centre ({cx:.0f}, {cy:.0f}) distance {centre_depth:.2f} m, {scale:.1f} px/m at the middle; '
      f'reprojection rms {math.sqrt((err ** 2).mean()):.2f} px')
for (name, _, px), q, e in zip(pts, proj, err): print(f'CAMERA   {name:10s} photo ({px[0]:.1f}, {px[1]:.1f}) model ({q[0]:.1f}, {q[1]:.1f}) off {e:.1f} px')
json.dump({'photo': PHOTO, 'size': [W, H], 'centre': [cx, cy], 'focal': float(f), 'position': [float(v) for v in C],
           'rotation': Rw.tolist()}, open(os.path.join(OUT, f'{NAME}-camera.json'), 'w'))   # world-to-camera rows (x right, y down, z ahead)

# ------------------------------------------------------------------ the model
turn = 0.0
if SOURCE == 'blend':
    turn = kit.orient(KIND, car)
    for o in bpy.context.scene.objects:
        if o.type != 'MESH': o.hide_render = o.type in ('LIGHT',)
else:
    kit.clear_scene()
    if SOURCE == 'skin':
        import carkit
        _, c, *_ = kit.capture(KIND)
        T = np.array(c.tris); L = np.array(c.labels); paint = carkit.material('photo paint', (.8, .7, .1))
        glass = carkit.material('photo glass', (.05, .06, .08))
        for lab in dict.fromkeys(L):
            if lab in ('hole', 'gap', 'cockpit'): continue
            carkit.skin_piece(c.b, c.dom, [tuple(t) for t in T[L == lab]], f'skin {lab}', glass if kit.is_glass(car, lab) else paint)
    else:
        car_, c, _, _, built = kit.capture(KIND, full=True)
        b, dom, G, P = built; M = kit.materials(KIND)
        car_.dress(b, dom, G, P, M)
scene = bpy.context.scene
cam = bpy.data.objects.new('photo cam', bpy.data.cameras.new('photo cam')); scene.collection.objects.link(cam); scene.camera = cam
T3 = Matrix.Rotation(turn, 3, 'Z')
Mcam = Matrix([list(Rw[0]), list(-Rw[1]), list(-Rw[2])]).transposed()   # Blender camera axes: x right, y up, looks down -z
cam.matrix_world = Matrix.Translation(T3 @ Vector(C)) @ (T3 @ Mcam).to_4x4()
cd = cam.data; cd.sensor_fit = 'HORIZONTAL'; cd.sensor_width = 36; cd.lens = f * 36 / W
cd.shift_x = (W / 2 - cx) / W; cd.shift_y = (cy - H / 2) / W
cd.clip_start = .05; cd.clip_end = 200
scene.render.resolution_x, scene.render.resolution_y = W, H; scene.render.resolution_percentage = 100
scene.render.engine = 'BLENDER_WORKBENCH'; scene.render.film_transparent = True; scene.display.render_aa = '8'
scene.view_settings.view_transform = 'Standard'
sh = scene.display.shading; sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_object_outline = True
sh.object_outline_color = (0, 0, 0); sh.show_cavity = False; sh.show_shadows = False
render = os.path.join(OUT, f'{TAG}-{NAME}-model.png'); scene.render.filepath = render
bpy.ops.render.render(write_still=True)

# ------------------------------------------------------------------ compare
def pixels(img):
    a = np.array(img.pixels[:], np.float32).reshape(img.size[1], img.size[0], 4)[::-1]
    return a
ph = pixels(photo)[..., :3]
mod = pixels(bpy.data.images.load(render))
ma = mod[..., 3] > .5
def edge(mask):
    e = np.zeros_like(mask)
    e[1:-1, 1:-1] = mask[1:-1, 1:-1] & ~(mask[:-2, 1:-1] & mask[2:, 1:-1] & mask[1:-1, :-2] & mask[1:-1, 2:])
    return e
def grow(m, k=1):
    for _ in range(k):
        m = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
    return m
out = ph * (1 - ALPHA * mod[..., 3:4]) + mod[..., :3] * ALPHA * mod[..., 3:4]
pm = None
if spec.get('background') == 'white':
    bg = np.median(np.concatenate([ph[:20].reshape(-1, 3), ph[:, :20].reshape(-1, 3)]), 0)
    pm = np.abs(ph - bg).max(-1) > .05
    # The backdrop's shadow under the car is grey: below the road line nothing counts.
    ground = project(p, np.array([[0, y, 0] for y in np.linspace(-3, 3, 7)]))[0]
    road = int(min(ground[:, 1].max(), H - 1)); pm[road - 2:] = False; ma = ma.copy(); ma[road - 2:] = False
    out[grow(edge(pm), 1)] = (0, .9, 0)
out[grow(edge(ma), 1)] = (1, 0, 1)
def save(a, path):
    img = bpy.data.images.new(os.path.basename(path), W, H); img.pixels = np.concatenate([a[::-1], np.ones((H, W, 1), np.float32)], -1).ravel()
    img.filepath_raw = path; img.file_format = 'PNG'; img.save()
save(np.clip(out, 0, 1), os.path.join(OUT, f'{TAG}-{NAME}-overlay.png'))
if pm is not None:
    d = ph * .35 + .65; d[pm & ~ma] = (0, .75, 0); d[ma & ~pm] = (.9, 0, .9)
    save(d, os.path.join(OUT, f'{TAG}-{NAME}-diff.png'))
    mm = 1000 / scale
    cols = np.flatnonzero(pm.any(0) & ma.any(0))
    top = {x: (np.argmax(ma[:, x]) - np.argmax(pm[:, x])) * -mm for x in cols}
    stations = np.linspace(cols.min(), cols.max(), 13)[1:-1].astype(int)
    print('TOP ' + ' '.join(f'x{x}:{top[x]:+.0f}' for x in stations if x in top) + '  (mm, + model higher)')
    rows = np.flatnonzero(pm.any(1) & ma.any(1)); rows = rows[rows < road - 10]
    lo = {y: (np.argmax(pm[y]) - np.argmax(ma[y])) * mm for y in rows}
    hi = {y: ((W - 1 - np.argmax(ma[y][::-1])) - (W - 1 - np.argmax(pm[y][::-1]))) * mm for y in rows}
    srows = np.linspace(rows.min(), rows.max(), 10)[1:-1].astype(int)
    print('ENDS left  ' + ' '.join(f'y{y}:{lo[y]:+.0f}' for y in srows) + '  (mm, + model sticks out)')
    print('ENDS right ' + ' '.join(f'y{y}:{hi[y]:+.0f}' for y in srows))
    t = np.array(list(top.values())); e = np.array(list(lo.values()) + list(hi.values()))
    print(f'SUMMARY {NAME} {TAG}: top mean {np.abs(t).mean():.0f} mm worst {np.abs(t).max():.0f}; ends mean {np.abs(e).mean():.0f} '
          f'mm worst {np.abs(e).max():.0f}; area photo-only {int((pm & ~ma).sum())} px model-only {int((ma & ~pm).sum())} px -> {OUT}')
else:
    print(f'SUMMARY {NAME} {TAG}: overlay -> {OUT}')

# ------------------------------------------------------------------ --cycles: the car lit by the studio HDRI, beside the photo
if '--render' in A:   # not --cycles: Blender's Cycles add-on parses that from the command line itself
    import catalog
    scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'; scene.cycles.samples = int(kit.opt(A, '--samples', '48'))
    scene.cycles.use_denoising = True; scene.view_settings.view_transform = 'AgX'; scene.render.film_transparent = True
    w = bpy.data.worlds.new('photo sky'); scene.world = w; w.use_nodes = True; nt = w.node_tree
    env = nt.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(str(catalog.HDRI), check_existing=True)
    mp = nt.nodes.new('ShaderNodeMapping'); tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
    nt.links.new(mp.outputs['Vector'], env.inputs['Vector']); mp.inputs['Rotation'].default_value[2] = math.radians(200)
    nt.links.new(env.outputs['Color'], nt.nodes['Background'].inputs['Color'])
    k = min(1.0, 1600 / W); scene.render.resolution_percentage = int(round(k * 100))
    shot = os.path.join(OUT, f'{TAG}-{NAME}-cycles.png'); scene.render.filepath = shot; bpy.ops.render.render(write_still=True)
    r = pixels(bpy.data.images.load(shot)); h, w_ = r.shape[:2]
    rgb = r[..., :3] * r[..., 3:4] + (1 - r[..., 3:4])                     # over white, as the studio photographs are
    small = bpy.data.images.load(PHOTO); small.scale(w_, h); ph2 = pixels(small)[..., :3]
    pair = np.concatenate([ph2, np.ones((h, 8, 3), np.float32), rgb], 1)
    img = bpy.data.images.new('pair', pair.shape[1], h); img.pixels = np.concatenate([pair[::-1], np.ones((h, pair.shape[1], 1), np.float32)], -1).ravel()
    img.filepath_raw = os.path.join(OUT, f'{TAG}-{NAME}-pair.png'); img.file_format = 'PNG'; img.save()
    print(f'CYCLES {NAME}: {shot}, beside the photo: {img.filepath_raw}')
