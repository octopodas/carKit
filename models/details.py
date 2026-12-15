"""Detail builders for carKit: wheels, lamps, bumpers, trim, cabin.
All take world positions in Blender axes (Z up, nose toward -Y, left side +X)."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import carkit
from carkit import lathe, sweep, tube, new_object, view_outline, mirror

# ------------------------------------------------------------ surface queries
def surf_at(b, view, p2d):
    """Point and outward normal of the skin under a 2D point of an orthographic view."""
    o, d = view_outline([p2d], view)
    h = b.project(o[0], d)
    if h is None: raise RuntimeError(f'{p2d} misses the body in {view} view')
    th, t, left = h
    P = b.eval([th], [t]); N = b.normal([th], [t])
    if left: P = mirror(P); N = mirror(N)
    return Vector(P[0]), Vector(N[0])

def surf_curve(b, view, pts, lift=0.0):
    out = []
    for p in pts:
        P, N = surf_at(b, view, p); out.append(P + N * lift)
    return out

def section(b, z, yc=0.0, angles=None, lift=0.0):
    """Horizontal cut of the skin at height z, by rays toward the car's vertical axis at (0, yc)."""
    angles = angles if angles is not None else np.linspace(0, 2 * math.pi, 180, endpoint=False)
    pts = []
    for a in angles:
        d = Vector((math.sin(a), -math.cos(a), 0)); o = Vector((0, yc, z)) + d * 6
        h = b.project(o, -d)
        if h is None: continue
        th, t, left = h; P = b.eval([th], [t]); N = b.normal([th], [t])
        if left: P = mirror(P); N = mirror(N)
        n = Vector(N[0]); n.z = 0; n.normalize(); pts.append(Vector(P[0]) + n * lift)
    return pts

def loop_points(b, dom, loop, lift=0.0, side=1):
    uv = dom[loop]; P = b.eval(uv[:, 0], uv[:, 1]); N = b.normal(uv[:, 0], uv[:, 1])
    if side < 0: P = mirror(P); N = mirror(N)
    return [Vector(p) + Vector(n) * lift for p, n in zip(P, N)]

def smooth_loop(pts, passes=2):
    P = [Vector(p) for p in pts]
    for _ in range(passes):
        P = [(P[i - 1] + P[i] * 2 + P[(i + 1) % len(P)]) / 4 for i in range(len(P))]
    return P

def resample(pts, spacing, closed=False):
    P = [Vector(p) for p in pts]
    if closed: P = P + [P[0]]
    out = [P[0]]; acc = 0.0
    for a, c in zip(P[:-1], P[1:]):
        seg = (c - a).length; d = spacing - acc
        while d <= seg:
            out.append(a.lerp(c, d / seg)); d += spacing
        acc = seg - (d - spacing)
    if not closed and (out[-1] - P[-1]).length > spacing * .3: out.append(P[-1])
    if closed and (out[-1] - out[0]).length < spacing * .5: out.pop()
    return out

# ------------------------------------------------------------ wheels
def wheel(name, center, side, radius, width, rim_radius, M, hubcap=.105, segments=40):
    """Tyre, pressed-steel wheel and domed hubcap, axis along X; side=+1 faces +X.
    Returns list of objects; their common pivot is `center`."""
    c = Vector(center); ax = (side, 0, 0); w = width / 2; R = radius; rr = rim_radius; h = R - rr
    # Tyre section: bead -> sidewall bulge -> rounded shoulder -> grooved tread, mirrored across.
    half = [(rr + .004, .74 * w), (rr + .016, .86 * w), (rr + h * .45, 1.0 * w), (rr + h * .78, .97 * w), (R - .012, .86 * w), (R - .004, .74 * w),
            (R, .62 * w), (R, .40 * w), (R - .006, .37 * w), (R - .006, .31 * w), (R, .28 * w), (R, .05 * w), (R - .006, .025 * w)]
    prof = [(r, -a) for r, a in half] + [(r, a) for r, a in reversed(half)]
    prof = [(r, a) for r, a in prof]
    tyre = lathe(name + ' tyre', [(r, a * side) for r, a in prof], M['tyre'], segments, c, ax)
    # Steel wheel: inner barrel, flange, dished face, bolt circle; painted silver.
    rim_prof = [(rr - .012, -.80 * w), (rr + .004, -.78 * w), (rr + .006, -.70 * w), (rr - .004, -.62 * w), (rr - .006, .50 * w), (rr + .002, .62 * w),
                (rr + .007, .72 * w), (rr + .003, .80 * w), (rr - .010, .78 * w), (rr - .020, .60 * w), (hubcap + .02, .56 * w), (hubcap + .005, .60 * w),
                (hubcap - .01, .58 * w), (.02, .50 * w)]
    rim = lathe(name + ' rim', [(r, a * side) for r, a in rim_prof], M['rim'], segments, c, ax)
    # Domed chrome hubcap with a rolled edge and a centre boss.
    cap_prof = [(hubcap + .004, .60 * w), (hubcap + .006, .66 * w), (hubcap - .004, .74 * w), (hubcap * .75, .86 * w), (hubcap * .45, .95 * w), (hubcap * .22, .99 * w), (0.0, 1.0 * w)]
    cap = lathe(name + ' hubcap', [(r, a * side) for r, a in cap_prof], M['chrome'], segments, c, ax)
    drum = lathe(name + ' drum', [(rr - .03, -.5 * w), (rr - .03, .45 * w), (.03, .45 * w)], M['black'], 24, c, ax)
    return [tyre, rim, cap, drum]

# ------------------------------------------------------------ lamps
def round_lamp(name, P, forward, radius, M, lens='lens', depth=.05, bezel=True, flutes=True):
    """Chrome bezel, fluted lens over a chrome parabolic bowl and bulb, facing `forward`."""
    f = Vector(forward).normalized(); objs = []
    r = radius
    if bezel:
        objs.append(lathe(name + ' bezel', [(r + .012, -.006), (r + .014, .004), (r + .011, .014), (r + .004, .019), (r - .002, .016), (r - .004, .010)], M['chrome'], 48, P, f))
    lens_prof = [(r - .002, .012)] + [(r * (1 - k / 8), .012 + .016 * (1 - (1 - k / 8) ** 2)) for k in range(1, 9)]
    ln = lathe(name + ' lens', lens_prof, M[lens], 48, P, f)
    if flutes:
        # vertical flutes: ripple the lens along the lamp's lateral axis
        up = Vector((0, 0, 1)); s = f.cross(up).normalized(); u = s.cross(f).normalized()
        for v in ln.data.vertices:
            q = v.co - P; x = q.dot(s); rad = math.hypot(x, q.dot(u))
            v.co += f * (.0012 * math.cos(x / r * 7 * math.pi) * (rad / r) ** .5)
        ln.data.update()
    objs.append(ln)
    objs.append(lathe(name + ' bowl', [(r - .001, .012), (r * .82, -.008), (r * .55, -depth * .75), (r * .25, -depth * .95), (0, -depth)], M['bowl'], 40, P, f))
    bulb = lathe(name + ' bulb', [(0, -depth * .35), (.008, -depth * .45), (.011, -depth * .6), (.006, -depth * .78), (0, -depth * .8)], M['bulb'], 16, P, f)
    objs.append(bulb)
    return objs

def lamp_from_region(b, dom, tris, name, mat, rim_mat, lift=.012, side=0):
    """A lens that follows the skin (tail lamps): the region pushed outward, with a chrome surround."""
    objs = [carkit.skin_piece(b, dom, tris, name, mat, thickness=lift, both_sides=(side == 0), side=side or 1, inset=-lift)]
    for lp in carkit.boundary_loops(dom, tris):
        for sd in ((1, -1) if side == 0 else (side,)):
            pts = smooth_loop(loop_points(b, dom, lp, lift * .6, sd), 2)
            objs.append(tube(name + ' surround', resample(pts, .012, True), .0045, rim_mat, 6, closed=True))
    return objs

# ------------------------------------------------------------ trims
def full_loop(b, dom, lp, lift=0.0):
    """A right-half boundary loop that runs along the centre line, completed with its mirror image."""
    n1 = b.n - 1; on = [abs(dom[i, 0]) < 1e-6 or abs(dom[i, 0] - n1) < 1e-6 for i in lp]
    if not any(on) or all(on): return None
    k = next(i for i in range(len(lp)) if on[i] and not on[(i + 1) % len(lp)])
    lp = lp[k + 1:] + lp[:k + 1]; on = on[k + 1:] + on[:k + 1]
    right = [i for i, c in zip(lp, on) if not c]
    R = loop_points(b, dom, right, lift, 1); L = [Vector((-p.x, p.y, p.z)) for p in reversed(R)]
    return R + L

def resample_turns(pts, spacing, turn):
    """A closed path through `pts`, splined, its points `spacing` apart on the straights and closer in the bends, so it
    turns at most `turn` radians at any point."""
    P = carkit.spline(pts, 4, closed=True); out = [P[0]]; d = 0.0; t0 = (P[1] - P[0]).normalized()
    for i in range(1, len(P)):
        d += (P[i] - P[i - 1]).length; t = (P[(i + 1) % len(P)] - P[i]).normalized()
        if d >= spacing or t0.angle(t, 0.0) >= turn: out.append(P[i]); d = 0.0; t0 = t
    if (out[-1] - out[0]).length < spacing * .3: out.pop()
    return out

def gasket(b, dom, tris, name, M, sides=(1, -1), chrome=True, r=.0065, lift=.001, centre=False, spacing=.018, turn=None):
    """Rubber round a region's edge, and a chrome insert in it. With `turn` (radians) the tubes keep their rings `spacing`
    apart on the straights but closer in the corners, so they never bend more than that at a ring."""
    path = (lambda p: resample_turns(smooth_loop(p, 3), spacing, turn)) if turn else (lambda p: resample(smooth_loop(p, 3), spacing, True))
    objs = []
    for lp in carkit.boundary_loops(dom, tris):
        loops = []
        if centre:
            f = full_loop(b, dom, lp, lift)
            if f: loops = [(f, lambda l: full_loop(b, dom, lp, l))]
        if not loops:
            loops = [(loop_points(b, dom, lp, lift, sd), (lambda l, sd=sd: loop_points(b, dom, lp, l, sd))) for sd in sides]
        for base, at in loops:
            pts = path(base)
            objs.append(tube(name + ' rubber', pts, r, M['rubber'], 6, closed=True))
            if chrome:
                cp = path(at(lift + r * .9))
                objs.append(tube(name + ' chrome insert', cp, r * .38, M['chrome'], 4, closed=True))
    return objs

def _unused_gasket(b, dom, tris, name, M, sides=(1, -1), chrome=True, r=.0065, lift=.001):
    objs = []
    for lp in carkit.boundary_loops(dom, tris):
        for sd in sides:
            pts = resample(smooth_loop(loop_points(b, dom, lp, lift, sd), 3), .018, True)
            objs.append(tube(name + ' rubber', pts, r, M['rubber'], 6, closed=True))
            if chrome:
                cp = resample(smooth_loop(loop_points(b, dom, lp, lift + r * .9, sd), 3), .018, True)
                objs.append(tube(name + ' chrome insert', cp, r * .38, M['chrome'], 4, closed=True))
    return objs

def centre_loops(b, dom, tris):
    """Boundary loops of a region that crosses the centre line, as full closed 3D loops (right + mirrored)."""
    loops = []
    for lp in carkit.boundary_loops(dom, tris):
        R = loop_points(b, dom, lp, 0, 1)
        loops.append(R)
    return loops

def strip(name, pts, width, height, mat, up=(0, 0, 1)):
    prof = [(-width / 2, 0), (width / 2, 0), (width / 2 * .8, height), (-width / 2 * .8, height)]
    return sweep(name, pts, prof, mat, up=up)

def blade_bumper(name, pts, height, depth, M, up=(0, 0, 1)):
    """Chrome bumper blade: C section with rolled edges, swept along a plan curve (outer face +side)."""
    h = height / 2
    prof = [(-.004, -h), (.006, -h * 1.02), (depth * .75, -h * .9), (depth, -h * .45), (depth * 1.04, 0), (depth, h * .45), (depth * .75, h * .9), (.006, h * 1.02), (-.004, h)]
    return sweep(name, pts, prof, M['chrome'], up=up)

# ------------------------------------------------------------ cabin
def seat(name, center, width, M, back_angle=.28, depth=.46, back_height=.52, bench=False):
    x, y, z = center; objs = []
    cush = carkit.rbox(name + ' cushion', (x, y, z), (width, depth, .11), M['seat'], bevel=.035, segments=4)
    objs.append(cush)
    back = carkit.rbox(name + ' back', (0, 0, back_height / 2), (width, .10, back_height), M['seat'], bevel=.035, segments=4)
    back.data.transform(Matrix.Rotation(-back_angle, 4, 'X')); back.data.transform(Matrix.Translation((x, y + depth / 2 - .02, z + .02)))
    objs.append(back)
    # piping and pleats: the tuck lines that make vinyl read as upholstery
    for k in range(-2, 3):
        px = x + k * width / 5.2
        objs.append(tube(name + ' pleat', [(px, y - depth / 2 + .03, z + .057), (px, y + depth / 2 - .06, z + .057)], .004, M['piping'], 6))
        top = Matrix.Translation((x, y + depth / 2 - .02, z + .02)) @ Matrix.Rotation(-back_angle, 4, 'X')
        objs.append(tube(name + ' pleat', [top @ Vector((px - x, -.052, .08)), top @ Vector((px - x, -.052, back_height - .06))], .004, M['piping'], 6))
    return objs

def steering_wheel(name, hub, tilt, radius, M, spokes=2):
    """Thin period wheel, hub at `hub`, square to a column that rises toward the driver: its plane leans `tilt` radians
    from upright, the top of the rim toward the dashboard (-Y) and the bottom toward the driver."""
    Mx = Matrix.Translation(hub) @ Matrix.Rotation(tilt, 4, 'X')
    rim = [Mx @ Vector((radius * math.cos(a), 0, radius * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 48, endpoint=False)]
    objs = [tube(name + ' rim', rim, .011, M['wheel'], 10, closed=True)]
    for a in ([0, math.pi] if spokes == 2 else [0, math.pi, -math.pi / 2]):
        a -= .25 if spokes == 2 else 0
        objs.append(tube(name + ' spoke', [Mx @ Vector((0, 0, 0)), Mx @ Vector((radius * math.cos(a), 0, radius * math.sin(a)))], .007, M['wheel'], 8))
    objs.append(lathe(name + ' boss', [(.035, -.01), (.03, .012), (0, .016)], M['wheel'], 24, Mx @ Vector((0, 0, 0)), Mx.to_3x3() @ Vector((0, -1, 0))))
    return objs

# ------------------------------------------------------------ plates and badges
TEXTURES = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), 'textures')

def image_material(name, file, rough=.45):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; p = nt.nodes.get('Principled BSDF'); p.inputs['Roughness'].default_value = rough
    img = bpy.data.images.load(__import__('os').path.join(TEXTURES, file), check_existing=True)
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img; tex.name = 'plate image'
    uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'Decal'
    nt.links.new(uvn.outputs['UV'], tex.inputs['Vector']); nt.links.new(tex.outputs['Color'], p.inputs['Base Color'])
    return m

def plate(name, center, normal, size, mat, up=(0, 0, 1)):
    """Flat plate quad with a 'Decal' UV map spanning the texture, facing `normal`."""
    n = Vector(normal).normalized(); u = Vector(up); s = u.cross(n).normalized(); u = n.cross(s).normalized()
    c = Vector(center); w, h = size[0] / 2, size[1] / 2
    verts = [c - s * w - u * h, c + s * w - u * h, c + s * w + u * h, c - s * w + u * h]
    back = [v - n * .004 for v in verts]
    o = new_object(name, verts + back, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], mat, smooth=False)
    o.data.uv_layers.new(name='AO')  # keep the atlas as TEXCOORD_0 on every assembly
    uv = o.data.uv_layers.new(name='Decal')
    coords = [(0, 0), (1, 0), (1, 1), (0, 1)] + [(0, 0)] * 4
    for p in o.data.polygons:
        for li in p.loop_indices: uv.data[li].uv = coords[o.data.loops[li].vertex_index] if p.index == 0 else (0.02, 0.02)
    return o
