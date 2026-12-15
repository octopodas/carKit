"""Shared helpers for the car-modelling scripts (Blender side): which module and materials each car uses, capturing a
car's cutter without the full build, cameras, and the zebra world. Run the scripts from the repo root."""
import os, sys, math, collections

MODELS = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'models'))
sys.path.insert(0, MODELS)
import catalog

def args():
    return sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []

def opt(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default

def opts(argv, name):
    return [argv[i + 1] for i, a in enumerate(argv) if a == name]

def module(kind):
    return catalog.load(kind)

def orient(kind, car):
    return -math.pi / 2

def materials(kind):
    return catalog.palette(module(kind))

def is_glass(car, label):
    return 'glass' in label or label in getattr(car, 'GLASS_REGIONS', ())

def clear_scene():
    """Blender's factory startup has a cube, a camera and a light: the cube sits where the cabin is and hides it."""
    import bpy
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)

class _Stop(Exception): pass

def capture(kind, overrides=None, full=False):
    """Run the car's own build() up to its cutter's triangulation, with `overrides` merged into the Cutter's keyword
    arguments (e.g. {'grid': .003}), and stop there (about 20 s, against about 90 s for a full build with its bake).
    Returns (car module, cutter, seconds cutting, seconds triangulating, build's result or None). The cutter keeps
    `b`, `dom`, `tris` and `labels`. With full=True build() runs to the end with the real materials (the gaskets are
    made there)."""
    import time
    M = materials(kind) if full else collections.defaultdict(lambda: None)
    import carkit
    car = module(kind); overrides = overrides or {}; got = {}
    init, tri = carkit.Cutter.__init__, carkit.Cutter.triangulate
    def init2(self, body, *a, **kw):
        kw.update(overrides); got['t0'] = time.time(); init(self, body, *a, **kw)
    def tri2(self):
        got['t1'] = time.time(); r = tri(self); got['t2'] = time.time(); got.setdefault('c', self)
        if not full: raise _Stop()
        return r
    carkit.Cutter.__init__, carkit.Cutter.triangulate = init2, tri2
    built = None
    try:
        if full: built = car.build(M)
        else:
            try: car.build(M)
            except _Stop: pass
    finally:
        carkit.Cutter.__init__, carkit.Cutter.triangulate = init, tri
    return car, got['c'], got['t1'] - got['t0'], got['t2'] - got['t1'], built

# Cameras in the build frame (nose -Y, left +X, road at z = 0): (position, target, lens mm). Sized for a 4 m car.
CAMERAS = {'side': ((3.6, .1, 1.0), (0, .1, .6), 32), 'front3q': ((2.2, -3.4, 1.5), (.1, -.7, .6), 34),
           'rear3q': ((2.4, 3.6, 1.6), (.1, .7, .65), 34), 'pillar': ((1.35, -.95, 1.45), (.45, -.35, .85), 40),
           'top': ((.2, -.3, 3.2), (.2, -.3, .8), 30), 'nose': ((1.2, -3.0, .9), (.3, -1.5, .5), 34),
           'roof': ((1.6, .3, 2.2), (.2, -.1, .9), 36)}

def cameras(argv, default):
    """--views a,b (names in CAMERAS, or ones a --camera defines) and --camera name:px,py,pz:tx,ty,tz[:lens], both in the
    build frame. A --camera's name can be listed in --views (or the default, e.g. skin_dev's --zebra) on its own."""
    custom = {}
    for c in opts(argv, '--camera'):
        name, p, t, *lens = c.split(':')
        custom[name] = (tuple(map(float, p.split(','))), tuple(map(float, t.split(','))), float(lens[0]) if lens else 35.0)
    names = [v for v in (opt(argv, '--views') or default).split(',') if v]
    missing = [v for v in names if v not in CAMERAS and v not in custom]
    if missing: raise SystemExit(f'no camera {", ".join(missing)}: name one of {", ".join(CAMERAS)} or define it with --camera')
    out = {v: custom.get(v, CAMERAS.get(v)) for v in names}
    out.update(custom)
    return out

def shoot(scene, views, out, prefix, turn=0.0, size=(1400, 950)):
    """Render each view; `turn` turns the build-frame cameras into the scene's frame (ORIENT, for a saved .blend)."""
    import bpy
    from mathutils import Vector, Matrix
    R = Matrix.Rotation(turn, 3, 'Z')
    cam = bpy.data.objects.new('qa_cam', bpy.data.cameras.new('qa_cam')); scene.collection.objects.link(cam); scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = size; files = []
    for name, (loc, tgt, lens) in views.items():
        loc, tgt = R @ Vector(loc), R @ Vector(tgt)
        cam.location = loc; cam.rotation_euler = (tgt - loc).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens
        scene.render.filepath = os.path.join(out, f'{prefix}-{name}.png'); bpy.ops.render.render(write_still=True)
        files.append(scene.render.filepath)
    return files

def zebra_world(scene, stripes=40.0):
    """Horizontal black and white bands all round the world, a sharp mirror material for the car, and a cheap Cycles
    setup (CPU, 8 samples, one bounce). A reflected stripe that wiggles is the mesh's shading normal wandering."""
    import bpy
    w = bpy.data.worlds.new('zebra'); scene.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    m = nt.nodes.new('ShaderNodeMath'); m.operation = 'MULTIPLY'; m.inputs[1].default_value = stripes; nt.links.new(sep.outputs['Z'], m.inputs[0])
    s = nt.nodes.new('ShaderNodeMath'); s.operation = 'SINE'; nt.links.new(m.outputs[0], s.inputs[0])
    g = nt.nodes.new('ShaderNodeMath'); g.operation = 'GREATER_THAN'; g.inputs[1].default_value = 0.0; nt.links.new(s.outputs[0], g.inputs[0])
    bg = nt.nodes.new('ShaderNodeBackground'); nt.links.new(g.outputs[0], bg.inputs['Color'])
    o = nt.nodes.new('ShaderNodeOutputWorld'); nt.links.new(bg.outputs[0], o.inputs[0])
    mirror = bpy.data.materials.new('zebra mirror'); mirror.use_nodes = True; mt = mirror.node_tree; mt.nodes.clear()
    gl = mt.nodes.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = 0.0
    mo = mt.nodes.new('ShaderNodeOutputMaterial'); mt.links.new(gl.outputs[0], mo.inputs[0])
    scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'; scene.cycles.samples = 8
    scene.cycles.use_denoising = False; scene.cycles.max_bounces = 1
    return mirror

def out_dir(argv, kind):
    d = opt(argv, '--out') or os.path.join(os.environ.get('TMPDIR', '/tmp'), 'car-modelling', kind)
    os.makedirs(d, exist_ok=True); return d
