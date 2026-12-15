"""Render a car through solved photo cameras (bundle.py's or photo_match.py's camera JSON), each at its photograph's size.

  blender -b -t 0 --python tools/render_cameras.py -- --car classic-saloon --out DIR --tag TAG \
      CAMERA.json [CAMERA.json ...] [--source skin|full|blend] [--render [--samples 48]] [--percent 60]
  blender -b build/final/<id>/<id>.blend --python tools/render_cameras.py -- --car <kind> \
      --source blend ...

Writes DIR/TAG-<camera file name>-model.png over transparency: Workbench (flat, quick; for overlaying edges on the photo)
or, with --render, Cycles lit by the studio HDRI with the glass and the headlamp covers clear (to judge details). Sources
as photo_match.py's: `skin` the cut skin only, `full` build() and dress() without the bake, `blend` the saved build
(turned back from the export frame by the car's ORIENT). Blend a render over its photograph with any image tool; the
renders line up with the photographs pixel for pixel.
"""
import os, sys, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import kit

A = kit.args(); KIND = kit.opt(A, '--car', 'classic-saloon'); OUT = kit.out_dir(A, KIND); TAG = kit.opt(A, '--tag', 'cam')
SOURCE = kit.opt(A, '--source', 'full'); PERCENT = int(kit.opt(A, '--percent', '100'))
CAMS = [a for a in A if a.endswith('.json')]
import bpy
from mathutils import Matrix, Vector
car = kit.module(KIND); turn = 0.0
if SOURCE == 'blend':
    turn = kit.orient(KIND, car)
else:
    kit.clear_scene()
    if SOURCE == 'skin':
        import carkit
        _, c, *_ = kit.capture(KIND); T = np.array(c.tris); L = np.array(c.labels)
        paint = carkit.material('photo paint', (.8, .7, .1)); glass = carkit.material('photo glass', (.05, .06, .08))
        for lab in dict.fromkeys(L):
            if lab in ('hole', 'gap', 'cockpit'): continue
            carkit.skin_piece(c.b, c.dom, [tuple(t) for t in T[L == lab]], f'skin {lab}', glass if kit.is_glass(car, lab) or 'cover' in lab else paint)
    else:
        car_, c, _, _, built = kit.capture(KIND, full=True); b, dom, G, P = built; M = kit.materials(KIND)
        car_.dress(b, dom, G, P, M)
sc = bpy.context.scene
for o in sc.objects:
    if o.type == 'MESH' and o.name.startswith(('bake', 'Studio')): o.hide_render = True
sc.render.engine = 'BLENDER_WORKBENCH'; sc.render.film_transparent = True; sc.display.render_aa = '8'; sc.view_settings.view_transform = 'Standard'
sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_cavity = True; sh.show_object_outline = False
if '--render' in A:   # not --cycles: Blender's Cycles add-on takes that from the command line
    import catalog
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(kit.opt(A, '--samples', '48'))
    sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'AgX'
    w = bpy.data.worlds.new('sky'); sc.world = w; w.use_nodes = True; nt = w.node_tree
    env = nt.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(str(catalog.HDRI), check_existing=True)
    mp = nt.nodes.new('ShaderNodeMapping'); tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
    nt.links.new(mp.outputs['Vector'], env.inputs['Vector']); mp.inputs['Rotation'].default_value[2] = math.radians(200)
    nt.links.new(env.outputs['Color'], nt.nodes['Background'].inputs['Color'])
    for m in bpy.data.materials:   # glass and the clear covers as glass, so what is behind them shows as in the game
        if m.use_nodes and any(k in m.name.lower() for k in ('headlamp cover', 'glazing', 'glass')):
            pb = m.node_tree.nodes.get('Principled BSDF')
            if pb: pb.inputs['Transmission Weight'].default_value = 1.0; pb.inputs['Roughness'].default_value = .02; pb.inputs['IOR'].default_value = 1.49
T3 = Matrix.Rotation(turn, 3, 'Z')
for cf in CAMS:
    c = json.load(open(cf)); Rw = np.array(c['rotation']); C = c['position']; f = c['focal']; W, H = c['size']; cx, cy = c['centre']
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    Mcam = Matrix([list(Rw[0]), list(-Rw[1]), list(-Rw[2])]).transposed()   # Blender camera axes: x right, y up, looks down -z
    cam.matrix_world = Matrix.Translation(T3 @ Vector(C)) @ (T3 @ Mcam).to_4x4()
    cd = cam.data; cd.sensor_fit = 'HORIZONTAL'; cd.sensor_width = 36; cd.lens = f * 36 / W
    cd.shift_x = (W / 2 - cx) / W; cd.shift_y = (cy - H / 2) / W; cd.clip_start = .05; cd.clip_end = 200
    sc.render.resolution_x, sc.render.resolution_y = W, H; sc.render.resolution_percentage = PERCENT
    name = os.path.splitext(os.path.basename(cf))[0]
    sc.render.filepath = os.path.join(OUT, f'{TAG}-{name}-model.png'); bpy.ops.render.render(write_still=True)
    print('RENDER', sc.render.filepath)
