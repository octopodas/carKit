"""Editable road-car starting point. Replace any of these functions for a bespoke model.
Coordinates in metres, nose -Y, left +X, up +Z. Road plane z=0.
"""
from collections import defaultdict
import json
import math
from pathlib import Path
import numpy as np
import carkit as ck
import details as dt
import finishes
from shapes import level, pole
from parameters import validate

D = json.loads(Path(__file__).with_name('car.json').read_text())['dimensions']
validate(D)
L, W, H = D['length'], D['width'], D['height']
AXLE_F, AXLE_R = -D['wheelbase']/2, D['wheelbase']/2
TRACK_F = TRACK_R = D['track']
WHEEL_R, TYRE_W = D['wheel_radius'], D['tyre_width']
WHEEL_TILT = .5
PILLAR_BEND = .08  # share of the cabin height rounded at the waist and at the roof
GLASS_REGIONS = ('window','wind','quarter','rear')
ORIENT = -math.pi/2

def materials():
    return finishes.materials((.09, .26, .22))

def loft():
    # Y stations are fractions of length. Breadth is a fraction of half-width.
    # Each ring runs from the centre of the nose, around the left flank, to the tail.
    a, b, c, d = [D[k] for k in ('cowl','deck','roof_front','roof_rear')]
    def ring(start, end, breadth, height, radius, exponent=4):
        return level(start*L, (start+radius)*L, (end-radius)*L, end*L,
                     breadth*W/2, height*H, nf=exponent, nr=exponent)
    waist = np.array((a, b, .931, .642, .066))
    roof = np.array((c, d, .767, .943, .055))
    crown = np.array((c+.025, d-.025, .631, .987, .05))
    # Every value changes at the same rate from waist to roof, so the pillars are
    # straight. The rings near each end keep the bends close to the waist and roof.
    low, middle, high = [waist+(roof-waist)*f for f in (PILLAR_BEND, .5, 1-PILLAR_BEND)]
    # Round the roof edge instead of passing through its sharp corner.
    edge = (high + 2*roof + (roof+crown)/2)/4
    return ck.Body([
        pole(0, .118*H),
        ring(-.455, .455, .82, .125, .085),
        ring(-.485, .488, .955, .172, .075),
        ring(-.498, .498, .994, .29, .060, 5),
        ring(-.5, .5, 1, .447, .062, 5),
        ring(-.478, .49, .99, .542, .068, 5),
        ring(-.415, .445, .964, .595, .076, 5),
        ring(*waist), ring(*low), ring(*middle), ring(*high),
        ring(*edge),
        ring(*crown),
        pole((c+d)*L/2, H)
    ])

def cabin(outline):
    """Map an outline drawn with the waist at 7, mid-window at 8 and roof edge at 9
    onto the rings in loft(). Values above the roof edge shift with it."""
    points = np.array(ck.resample_closed(outline, .02))
    rise = np.interp(points[:,1], [7,8,9], [0,.555,1])
    level = 7 + np.interp(rise, [0,PILLAR_BEND,.5,1-PILLAR_BEND,1], range(5))
    t = points[:,1]
    points[:,1] = np.where(t<7, t, np.where(t>9, t+2, level))
    return [tuple(p) for p in points]

def cut(cutter):
    for y in (AXLE_F, AXLE_R):
        points = [(y + 1.117*WHEEL_R*math.cos(t), WHEEL_R*(1+1.117*math.sin(t)))
                  for t in np.linspace(-.24, math.pi+.24, 50)]
        points += [(y-1.10*WHEEL_R, .02), (y+1.10*WHEEL_R, .02)]
        cutter.add_view('hole', points, 'side', densify=.015)
    # First matching cut wins. Windows sit inside the door outline.
    def panel(label, bounds, radius=.12):
        u, v, s, t = bounds
        cutter.add_param(label, cabin(ck.rounded_poly([(u,v),(s,v),(s,t),(u,t)], radius)))
    panel('wind', (-.25,7.15,2.77,8.78))
    panel('rear', (9.21,7.15,12.25,8.78))
    panel('window', (3.91,7.16,6.17,8.78))
    panel('quarter', (6.51,7.16,8.30,8.78))
    panel('head', (1.29,3.83,2.49,4.52))
    panel('tail', (9.46,3.99,10.93,4.62))
    panel('grille', (-.1,3.30,1.08,4.47))
    # Keep the lower portion of the door behind the front arch.
    # Trace the leading edge in physical space. A straight line in parameter
    # space would stick out over the front wheel where the cabin narrows.
    t = np.linspace(2.54, 7.0, 60)
    start = AXLE_F + 1.32*WHEEL_R
    end = cutter.b.eval([3.57],[7])[0,1]
    u = np.clip((t-5.0)/2, 0, 1)
    target = start+(end-start)*u*u*(3-2*u)
    lo, hi = np.full_like(t, 3.2), np.full_like(t, 6)
    for _ in range(20):
        mid = (lo+hi)/2
        ahead = cutter.b.eval(mid, t)[:,1] < target
        lo, hi = np.where(ahead, mid, lo), np.where(ahead, hi, mid)
    corners = [(mid[0],2.54), (6.33,2.54), (6.33,9.20), (3.57,9.20)]
    shape = ck.rounded_poly(corners + list(zip(mid[:0:-1],t[:0:-1])),
                            [.08,.12,.12,.12]+[0]*(len(t)-1))
    shape = cabin(shape)
    cutter.add_param('door', shape, grow=-.0025)
    cutter.add_param('gap', shape, grow=.0025)

def build(M):
    b = loft()
    cutter = ck.Cutter(b, grid=.006, spacing=.035, min_spacing=.012, metric='local')
    cut(cutter)
    dom, tris, labels = cutter.triangulate()
    groups, parts = defaultdict(list), defaultdict(list)
    for tri, label in zip(tris, labels):
        groups[label].append(tri)
    def skin(group, name, mat='paint', **kw):
        if not groups[group]:
            raise ValueError('empty region '+group)
        return ck.skin_piece(b, dom, groups[group], name, M[mat], **kw)
    body = parts['body']
    body.append(skin('skin','Body shell', flange=.018))
    for group, name in [('wind','Windscreen'), ('rear','Rear window'), ('quarter','Quarter light')]:
        body.append(skin(group, name, 'glass', inset=.007))
        body.extend(dt.gasket(b, dom, groups[group], name, M, centre=group!='quarter', turn=.17))
    body.append(skin('grille','Radiator intake','black', inset=.015, flange=.016))
    for group, name, lens in [('tail','Tail lamp','red'), ('head','Headlamp','lens')]:
        body.extend(dt.lamp_from_region(b, dom, groups[group], name, M[lens], M['chrome']))
        body.append(skin(group,name+' reflector','bowl', inset=.006))
    for side, part in [(1,'front_left'),(-1,'front_right')]:
        kw = dict(side=side, both_sides=False)
        parts[part].append(skin('door','Door skin', thickness=.017, inner_mat=M['black'], **kw))
        parts[part].append(skin('window','Side window','glass', inset=.007, **kw))
        parts[part].extend(dt.gasket(b, dom, groups['window'],'Window',M,sides=(side,),turn=.17))
    return b, dom, groups, parts

def dress(b, dom, groups, parts, M):
    body = parts['body']
    pivots = {}
    for y, axle in [(AXLE_F,'F'), (AXLE_R,'R')]:
        for side, letter in [(1,'L'),(-1,'R')]:
            key = 'wheel_'+axle+letter
            p = (side*TRACK_F/2,y,WHEEL_R)
            parts[key] = dt.wheel('Wheel', p, side, WHEEL_R, TYRE_W, .65*WHEEL_R,
                                  M, hubcap=.31*WHEEL_R, segments=56)
            pivots[key] = p
            body.append(ck.lathe('Wheel arch liner', [(1.112*WHEEL_R,side*x*W) for x in (.29,.48)],
                                 M['arch'], 48, (0,y,WHEEL_R), (1,0,0), arc=(math.pi-.12,2*math.pi+.12)))
    body.append(ck.rbox('Floor', (0,0,.183*H), (.65*W,.57*L,.05), M['floor']))
    body.append(ck.rbox('Dashboard', (0,-.165*L,.562*H), (.74*W,.076*L,.109*H), M['black'], bevel=.043))
    # Bright grille bars follow the underlying skin. Inset them slightly
    # so the radiator surround stands proud at all four corners.
    for t in np.linspace(3.43,4.35,6):
        theta = np.linspace(-1.025,1.025,55)
        points = b.eval(theta,np.full_like(theta,t))
        body.append(ck.tube('Grille bar', points, .0045, M['satin'], 8))
    # Narrow wraparound trim at bumper height.
    for y, view in [(0,'front'),(12,'rear')]:
        u = np.linspace(-3.1,3.1,110)+y
        points = b.eval(u, np.full_like(u,3.0))
        body.append(ck.tube('Bumper '+view, points, .013, M['chrome'], 10))
    for side in (-1,1):
        centre = b.eval([10.95],[2.79])[0]
        body.append(ck.lathe('Exhaust tip', [(.033,-.105),(.033,.035),(.028,.035),(.028,-.01)],
                             M['satin'], 32, (side*centre[0],centre[1]-.02,centre[2]), (0,1,0)))
    for side, part in [(1,'front_left'),(-1,'front_right')]:
        body.extend(dt.seat('Seat', (side*.198*W,.024*L,.314*H), .29*W, M, depth=.108*L, back_height=.366*H))
        panel = parts[part][0]
        front = min(panel.data.vertices, key=lambda v: v.co.y)
        pivots[part] = tuple(front.co)
        handle = b.eval([6.08],[5.60])[0]
        parts[part].append(ck.rbox('Handle', (side*handle[0],*handle[1:]), (.031,.135,.026), M['chrome']))
    hub = (.198*W,-.095*L,.591*H)
    pivots['steering_wheel'] = hub
    parts['steering_wheel'] = dt.steering_wheel('Steering wheel',hub,WHEEL_TILT,.119*H,M,spokes=3)
    body.append(ck.tube('Steering column', [hub, (hub[0],-.16*L,.481*H)], .022, M['black']))
    return pivots
