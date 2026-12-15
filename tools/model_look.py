"""Look at a built car as saved (build/final/<id>/<id>.blend, after pipeline): what ships, without the game.

  blender -b build/final/classic-saloon/classic-saloon.blend --python tools/model_look.py -- --car classic-saloon
      [--look zebra,matcap,ao] [--views pillar,side] [--camera name:px,py,pz:tx,ty,tz[:lens]] [--near x,y,z] [--out DIR]

  zebra   every material a sharp mirror in a striped world (Cycles CPU, 8 samples): wiggling stripes are shading normals
  matcap  Workbench matcap: the shading normals in a second, no reflections of anything else
  ao      Workbench flat texture: the baked occlusion alone (a dark smear here and not in matcap is the bake's)
  --near  lists the faces within 5 cm of a point: object, material, smallest areas and their AO weight (a smear's cause)

Cameras and --near are in the build frame (nose -Y, left +X, kit.CAMERAS); the saved file is in the export frame, so
they are turned by the car's ORIENT here."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
import bpy
from mathutils import Vector, Matrix

A = kit.args(); KIND = kit.opt(A, '--car', 'classic-saloon'); OUT = kit.out_dir(A, KIND)
car = kit.module(KIND); turn = kit.orient(KIND, car); R = Matrix.Rotation(turn, 3, 'Z')
looks = (kit.opt(A, '--look') or 'zebra,matcap,ao').split(',')
views = kit.cameras(A, 'pillar,side')
scene = bpy.context.scene; stem = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
meshes = [o for o in scene.objects if o.type == 'MESH']
if '--near' in A:
    P = R @ Vector(tuple(map(float, kit.opt(A, '--near').split(','))))
    for o in meshes:
        me = o.data; mw = o.matrix_world; w = me.attributes.get('ao_weight')
        near = [p for p in me.polygons if (mw @ p.center - P).length < .05]
        if not near: continue
        mats = sorted({me.materials[p.material_index].name for p in near if me.materials[p.material_index]})
        weights = sorted({round(w.data[p.index].value, 3) for p in near}) if w else 'none'
        areas = sorted(p.area for p in near)[:5]
        print(f'NEAR {o.name}: {len(near)} faces within 5 cm; smallest {[f"{a * 1e6:.1f} mm2" for a in areas]}; '
              f'materials {mats}; ao_weight {weights}')
files = []
if 'matcap' in looks or 'ao' in looks:
    scene.render.engine = 'BLENDER_WORKBENCH'; sh = scene.display.shading; scene.display.render_aa = '16'
    if 'matcap' in looks:
        sh.light = 'MATCAP'; sh.color_type = 'SINGLE'; sh.single_color = (.8, .25, .2)
        files += kit.shoot(scene, views, OUT, f'{stem}-matcap', turn)
    if 'ao' in looks:
        sh.light = 'FLAT'; sh.color_type = 'TEXTURE'
        files += kit.shoot(scene, views, OUT, f'{stem}-ao', turn)
if 'zebra' in looks:
    mirror = kit.zebra_world(scene)
    for o in meshes:
        for slot in o.material_slots: slot.material = mirror
    files += kit.shoot(scene, views, OUT, f'{stem}-zebra', turn)
print('LOOK ' + ' '.join(files))
