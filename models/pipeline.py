"""Headless Blender assembly, Cycles baking, glTF 2.0 export and studio renders."""
import argparse
import bpy, bmesh, sys, math, time
import numpy as np
from pathlib import Path
from mathutils import Vector, Matrix
sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog, carkit

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for c in list(bpy.data.collections): bpy.data.collections.remove(c)

def triangle_report(parts, top=14):
    tally = {}
    for objs in parts.values():
        for o in objs:
            if o is None or o.type != 'MESH': continue
            key = o.name.split('.')[0]; tally[key] = tally.get(key, 0) + sum(len(p.vertices) - 2 for p in o.data.polygons)
    for k, v in sorted(tally.items(), key=lambda kv: -kv[1])[:top]: print(f'    {v:7d}  {k}')

AO_WEIGHTS = [('Body shell|Door skin|Front lid|Engine lid|Engine cover|Rear door skin|Roof|canvas|Bonnet|Tail lid|Body side paint|Wing$|Wing\\.|nacelle|pod lid|Air box|Trough wall|Periscope|Intake lip|Exhaust ring', 1.0),
              ('Door card rail', .75),
              ('seat|bench|Floor|Dashboard|Door card|Parcel|tray|Wheel tyre|Wheel rim|Wheel hubcap|Wheel barrel|Wheel cap|louvre paint|Cockpit', .55),
              ('glass|Windscreen|Rear window|Quarter light|Side window', .3)]

def ao_weight(name):
    import re
    for pattern, w in AO_WEIGHTS:
        if re.search(pattern, name, re.I): return w
    return .22

# Small matte materials (cabin, rubber, trim) collapse into one vertex-coloured
# material: a traffic car drops from ~28 draw calls to ~12, twice over with shadows.
TRIM = 'Seat|piping|Steering|Floor|Satin black|rubber seal|arch underseal|Badge enamel|Suitcase|Exhaust|veneer|Lens frame'

def trim_material():
    m = bpy.data.materials.get('Trim vertex colour')
    if m: return m
    m = bpy.data.materials.new('Trim vertex colour'); m.use_nodes = True; nt = m.node_tree
    p = nt.nodes['Principled BSDF']; p.inputs['Roughness'].default_value = .62
    ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'Col'; nt.links.new(ca.outputs['Color'], p.inputs['Base Color'])
    return m

def fold_trim(o):
    import re
    me = o.data; mats = list(me.materials)
    minor = [i for i, m in enumerate(mats) if m and re.search(TRIM, m.name, re.I)]
    if not minor: return
    trim = trim_material()
    if trim.name not in [m.name for m in mats if m]: me.materials.append(trim)
    ti = [m.name if m else '' for m in me.materials].index(trim.name)
    col = me.color_attributes.get('Col') or me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    base = {i: tuple(mats[i].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value) for i in minor}
    for p in me.polygons:
        c = base.get(p.material_index)
        for li in p.loop_indices: col.data[li].color = c if c else (1, 1, 1, 1)
        if c: p.material_index = ti

def assemble(parts, pivots):
    """Join each assembly (merged by material for few draw calls) and put its origin on the pivot."""
    out = {}
    for name, objs in parts.items():
        objs = [o for o in objs if o is not None]
        if not objs: continue
        for o in objs:
            if o.type != 'MESH': continue
            for layer in [l for l in o.data.uv_layers if l.name not in ('AO', 'Decal')]: o.data.uv_layers.remove(layer)
            # Texel budget: panels get the atlas, small trim shares what is left.
            fold_trim(o)
            w = ao_weight(o.name); at = o.data.attributes.new('ao_weight', 'FLOAT', 'FACE')
            at.data.foreach_set('value', [w] * len(o.data.polygons))
        o = carkit.join(objs, name)
        carkit.set_origin(o, pivots.get(name, (0, 0, 0))); o['part'] = name
        out[name] = o
    return out

def ao_output_group():
    g = bpy.data.node_groups.get('glTF Material Output')
    if g: return g
    g = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    g.nodes.new('NodeGroupInput')
    return g

CLEAR_COVER = 'Headlamp cover'   # clear perspex over lamps: baked, but it occludes nothing

def split_clear(objs, clear_materials=(CLEAR_COVER,)):
    """Each assembly's clear covers split off into an object of their own that the bake's rays pass through, so the lamps
    and nacelles under them are not baked black (Cycles' AO counts every surface as opaque). Returns (cover, assembly)
    pairs for join_clear()."""
    out = []
    for o in objs:
        idx = {i for i, m in enumerate(o.data.materials) if m and any(key in m.name for key in clear_materials)}
        if not idx or not any(p.material_index not in idx for p in o.data.polygons): continue
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='DESELECT')
        bm = bmesh.from_edit_mesh(o.data)
        for f in bm.faces: f.select_set(f.material_index in idx)
        bmesh.update_edit_mesh(o.data); bpy.ops.mesh.separate(type='SELECTED'); bpy.ops.object.mode_set(mode='OBJECT')
        cover = next(x for x in bpy.context.selected_objects if x is not o)
        for flag in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_volume_scatter', 'visible_shadow'):
            setattr(cover, flag, False)
        out.append((cover, o))
    return out

def join_clear(pairs):
    for cover, o in pairs:
        bpy.ops.object.select_all(action='DESELECT'); cover.select_set(True); o.select_set(True)
        bpy.context.view_layer.objects.active = o; bpy.ops.object.join()

def pad_islands(img, pixels):
    """Grow every baked island into the free texels round it, never into another island.

    Cycles pads one assembly at a time and paints over the assemblies already baked in the shared
    atlas, which leaves dark dashes along the shut lines. Alpha marks the texels that were baked.
    """
    w, h = img.size
    px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px)
    px = np.pad(px.reshape(h, w, 4), ((1, 1), (1, 1), (0, 0)))
    value, full = px[..., :3] * (px[..., 3:] > .5), px[..., 3] > .5
    around = [(y, x) for y in (-1, 0, 1) for x in (-1, 0, 1) if y or x]
    for _ in range(pixels):
        near = sum(np.roll(full, k, (0, 1)).astype(np.float32) for k in around)
        total = sum(np.roll(value, k, (0, 1)) for k in around)
        grow = ~full & (near > 0)
        grow[[0, -1]] = False; grow[:, [0, -1]] = False
        value[grow] = total[grow] / near[grow, None]; full |= grow
    px[..., :3] = np.where(full[..., None], value, 1); px[..., 3] = 1
    img.pixels.foreach_set(px[1:-1, 1:-1].ravel()); img.update()

def bake_ao(objs, kind, car, size=2048, samples=96):
    """Shared UV atlas across every assembly, then one Cycles AO bake into it."""
    scene = bpy.context.scene
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
        if 'AO' not in o.data.uv_layers: o.data.uv_layers.new(name='AO')
        if 'Decal' not in o.data.uv_layers: o.data.uv_layers.new(name='Decal')
        assert o.data.uv_layers[0].name == 'AO', o.name
        o.data.uv_layers.active = o.data.uv_layers['AO']
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in objs:  # shrink low-priority islands before packing; packing keeps relative scale
        me = o.data; uv = me.uv_layers['AO'].data; w = me.attributes['ao_weight'].data
        for p in me.polygons:
            k = w[p.index].value
            if k < 1:
                for li in p.loop_indices: uv[li].uv = uv[li].uv * k
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(margin=.0015, rotate=True, shape_method='CONCAVE', margin_method='FRACTION')
    bpy.ops.object.mode_set(mode='OBJECT')
    img = bpy.data.images.new(f'AO {kind}', size, size, alpha=True, float_buffer=False); img.generated_color = (1, 1, 1, 1)
    group = ao_output_group(); mats = {m for o in objs for m in o.data.materials if m}
    for m in mats:
        nt = m.node_tree
        tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img; tex.name = 'AO bake'; tex.interpolation = 'Linear'
        uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'AO'; nt.links.new(uvn.outputs['UV'], tex.inputs['Vector'])
        nt.nodes.active = tex
    # Ground so undersides and tyre bottoms darken the way they do on a road.
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0)); ground = bpy.context.object; ground.name = 'bake ground'
    scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'; scene.cycles.samples = samples
    scene.world = scene.world or bpy.data.worlds.new('World'); scene.world.light_settings.distance = .55
    clear = split_clear(objs, (CLEAR_COVER, 'Headlamp lens', 'Traffic glazing'))
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs + [cover for cover, _ in clear]: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    t = time.time()
    bpy.ops.object.bake(type='AO', margin=0, use_clear=True)
    pad_islands(img, 8)
    print(f'  AO bake {time.time() - t:.0f}s' + (f' ({len(clear)} clear cover piece(s) left out as occluders)' if clear else ''))
    join_clear(clear)
    bpy.data.objects.remove(ground, do_unlink=True)
    img.filepath_raw = str(OUT / f'{kind}-ao.png'); img.file_format = 'PNG'; img.save()
    img.pack()
    for m in mats:
        # These paper-thin inlays sit directly on another surface. Their
        # back faces would bake black across the dial markings and door trim.
        if m.name in getattr(car, 'AO_SKIP', ()): continue
        nt = m.node_tree; tex = nt.nodes['AO bake']
        gn = nt.nodes.new('ShaderNodeGroup'); gn.node_tree = group
        sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(tex.outputs['Color'], sep.inputs['Color']); nt.links.new(sep.outputs['Red'], gn.inputs['Occlusion'])
    return img

def bake_contact_shadow(objs, kind, margin=(.30, .25), size=512):
    """Sky occlusion the car casts on the road, baked onto a plane slightly larger than the car."""
    lo = Vector((1e9, 1e9, 1e9)); hi = -lo
    for o in objs:
        for v in o.bound_box:
            w = o.matrix_world @ Vector(v); lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
    long_y = (hi.y - lo.y) > (hi.x - lo.x)
    L = hi.y - lo.y + 2 * (margin[0] if long_y else margin[1]); W = hi.x - lo.x + 2 * (margin[1] if long_y else margin[0])
    cx = (hi.x + lo.x) / 2 if not long_y else 0.0; cy = (hi.y + lo.y) / 2 if long_y else 0.0
    bpy.ops.mesh.primitive_plane_add(size=1, location=(cx, cy, 0.001)); pl = bpy.context.object; pl.scale = (W, L, 1)
    bpy.ops.object.transform_apply(scale=True)
    m = bpy.data.materials.new('shadow bake'); m.use_nodes = True; pl.data.materials.append(m)
    img = bpy.data.images.new(f'shadow {kind}', size, int(size * L / W), alpha=False); tex = m.node_tree.nodes.new('ShaderNodeTexImage'); tex.image = img; m.node_tree.nodes.active = tex
    bpy.context.scene.world.light_settings.distance = 1.2; bpy.context.scene.cycles.samples = 256
    bpy.ops.object.select_all(action='DESELECT'); pl.select_set(True); bpy.context.view_layer.objects.active = pl
    bpy.ops.object.bake(type='AO', margin=2, use_clear=True)
    # Store occlusion as darkness: white = full shadow, used as an alpha mask in the viewer.
    import numpy as np
    w_, h_ = img.size; px = np.array(img.pixels[:]).reshape(h_, w_, 4)[..., 0]
    a = np.clip((1 - px) * 1.25, 0, 1)
    for _ in range(3):  # separable box blur removes the path-tracing grain
        a = sum(np.roll(a, k, 0) for k in range(-3, 4)) / 7; a = sum(np.roll(a, k, 1) for k in range(-3, 4)) / 7
    edge = np.minimum(np.minimum(np.arange(w_), np.arange(w_)[::-1])[None, :] / 12, np.minimum(np.arange(h_), np.arange(h_)[::-1])[:, None] / 12)
    a = a * np.clip(edge, 0, 1)
    img.pixels = np.dstack([a, a, a, np.ones_like(a)]).ravel().tolist()
    path = str(OUT / f'{kind}-shadow.png'); img.filepath_raw = path; img.file_format = 'PNG'; img.save()
    bpy.data.objects.remove(pl, do_unlink=True)
    print(f'  contact shadow {W:.2f} x {L:.2f} m, centre {cx:.2f}, {cy:.2f}')
    return W, L, cx, cy

def preview(kind, objs):
    bpy.context.scene.render.use_stamp_filename = False  # keep host paths out of PNG metadata
    scene = bpy.context.scene; scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'; scene.cycles.samples = 64; scene.cycles.use_denoising = True
    scene.world = scene.world or bpy.data.worlds.new('Studio')
    w = scene.world; w.use_nodes = True; nt = w.node_tree; env = nt.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(str(catalog.HDRI), check_existing=True)
    nt.links.new(env.outputs['Color'], nt.nodes['Background'].inputs['Color']); nt.nodes['Background'].inputs['Strength'].default_value = 1.0
    mp = nt.nodes.new('ShaderNodeMapping'); tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Generated'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], env.inputs['Vector'])
    mp.inputs['Rotation'].default_value[2] = math.radians(200)
    scene.view_settings.view_transform = 'AgX'
    floor = carkit.material('Studio asphalt', (.10, .10, .10), 0, .8)
    bpy.ops.mesh.primitive_plane_add(size=40); fl = bpy.context.object; fl.data.materials.append(floor)
    shots = []
    lo = Vector((1e9,) * 3); hi = -lo
    for o in objs.values():
        for v in o.bound_box:
            w = o.matrix_world @ Vector(v); lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
    k = max(hi.x - lo.x, hi.y - lo.y) / 3.0  # frame longer cars from further away
    nose_x = (hi.x - lo.x) > (hi.y - lo.y)   # the Classic Saloon is exported nose -X
    for tag, loc in (('front', (-3.6, -5.2, 1.7)), ('rear', (3.8, 4.6, 1.9))):
        loc = Vector(loc) * k
        if nose_x: loc = Vector((loc.y, -loc.x, loc.z))
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scene.collection.objects.link(cam)
        cam.location = loc; cam.rotation_euler = (Vector((0, 0, .62)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 58
        scene.camera = cam; scene.render.resolution_x, scene.render.resolution_y = 1100, 760
        scene.render.filepath = str(OUT / f'{kind}-{tag}.png'); bpy.ops.render.render(write_still=True); shots.append(scene.render.filepath)
    return shots


# Default swings in glTF coordinates. A model can override them or add any part.
DEFAULT_HINGES = {
    'front_left': ([0,-1,0], 1.13), 'rear_left': ([0,-1,0], 1.13),
    'front_right': ([0,1,0], 1.13), 'rear_right': ([0,1,0], 1.13),
    'hood': ([0,0,1], 1.117), 'trunk': ([0,0,1], 1.274),
}

def export(kind, car, objs, shadow):
    hinges = {k: {'hinge_axis': axis, 'hinge_angle': angle}
              for k, (axis, angle) in DEFAULT_HINGES.items()}
    hinges.update(getattr(car, 'hinges', dict)())
    bpy.ops.object.select_all(action='DESELECT')
    for name, o in objs.items():
        # Keep the pivot on an empty. Quantization can re-centre the child mesh.
        o.name = name + ' mesh'
        e = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(e)
        e.location = o.location.copy()
        e['part'] = name
        o.parent = e
        o.location = (0, 0, 0)
        if name == 'steering_wheel':
            e['steering_axis'] = [math.cos(car.WHEEL_TILT), math.sin(car.WHEEL_TILT), 0]
        for k, v in hinges.get(name, {}).items():
            e[k] = v
        if name == 'body' and shadow:
            e['contact_shadow'] = dict(shadow_width=shadow[0], shadow_length=shadow[1],
                                       shadow_x=shadow[2], shadow_z=-shadow[3])
        e.select_set(True)
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / f'{kind}.glb'), export_format='GLB', use_selection=True,
        export_yup=True, export_extras=True, export_apply=True, export_texcoords=True,
        export_normals=True, export_vertex_color='MATERIAL', export_cameras=False,
        export_lights=False, export_animations=False, export_image_format='JPEG', export_jpeg_quality=88)

def build(args):
    kind = args.car
    start = time.monotonic()
    reset()
    car = catalog.load(kind)
    mats = catalog.palette(car, args.paint)
    b, dom, regions, parts = car.build(mats)
    pivots = car.dress(b, dom, regions, parts, mats)
    triangle_report(parts)
    objs = assemble(parts, pivots)
    if 'body' not in objs:
        raise ValueError('model needs a body assembly')
    for name in objs:
        if name != 'body' and name not in pivots:
            raise ValueError(f'no pivot supplied for {name}')
    rotation = Matrix.Rotation(-math.pi/2, 4, 'Z')
    for o in objs.values():
        o.data.transform(rotation)
        o.location = rotation @ o.location
    bpy.context.view_layer.update()
    tris = sum(len(p.vertices)-2 for o in objs.values() for p in o.data.polygons)
    print(f'{kind}  {len(objs)} assemblies, {tris:,} triangles', flush=True)
    shadow = None
    if not args.draft:
        # Keep inspection wells lit even when a closed panel covers them.
        lids = [objs[n] for n in getattr(car, 'AO_LIFT', ())]
        for lid in lids:
            lid.location.z += 2
        bake_ao(list(objs.values()), kind, car)
        for lid in lids:
            lid.location.z -= 2
        bpy.context.view_layer.update()
        shadow = bake_contact_shadow(list(objs.values()), kind)
    bpy.ops.file.pack_all()
    # Blender otherwise retains absolute paths into the temporary build folder.
    # Blender serializes entire fixed-size fields, including residual bytes
    # after the terminator. Overwrite the previous contents before shortening.
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type == 'FILE_BROWSER' and space.params:
                    space.params.directory = b'/' * 1023
                    space.params.directory = b'//'
    for image in bpy.data.images:
        if image.filepath:
            relative = '//' + Path(image.filepath).name
            image.filepath_raw = '/' * 1023
            image.filepath_raw = relative
        for packed in image.packed_files:
            relative = '//' + Path(packed.filepath).name
            packed.filepath = '/' * 1023
            packed.filepath = relative
    bpy.context.scene.render.filepath = '//renders/'
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f'{kind}.blend'))
    export(kind, car, objs, shadow)
    if args.preview:
        preview(kind, objs)
    print(f'{kind} done in {time.monotonic()-start:.1f}s')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('car')
    parser.add_argument('output', type=Path)
    parser.add_argument('--paint')
    parser.add_argument('--draft', action='store_true')
    parser.add_argument('--preview', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    OUT = args.output.resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    build(args)
