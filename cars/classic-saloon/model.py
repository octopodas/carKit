"""Classic four-door saloon. See models/references/classic-saloon for drawing coordinates."""
import math
from math import cos, sin, pi
from pathlib import Path

import numpy as np
from mathutils import Vector, Matrix
import carkit as ck
from carkit import rounded_poly as rp, lathe, tube, rbox
import details as D
from finishes import materials as palette
from shapes import level, pole, zline

AXLE_F, AXLE_R = -1.410, 1.010
TRACK_F, TRACK_R = 1.330, 1.300
WHEEL_R, TYRE_W = .290, .160
HUB, WHEEL_TILT = (.325, -.518, .890), .50
AO_LIFT = ('hood', 'trunk')
GAP = .004
TURN = math.radians(6)

def materials():
    m = ck.material
    M = palette((.08, .23, .40))
    M.update(
        seat=m('Seat dark marine vinyl', (.046, .069, .084), 0, .49),
        piping=m('Seat piping', (.129, .165, .177), 0, .48),
        wheel=m('Steering wheel black', (.009, .011, .013), 0, .25),
        disc=m('Brake disc steel', (.38,.38,.36), .89, .35),
        steel=m('Wheel silver steel', (.57,.61,.65), .65, .25),
        ivory=m('Seat warm grey trim', (.58,.56,.47)),
        dark=m('Satin black recess', (.004,.006,.009)),
        hose=m('Satin black hose', (.031,.034,.037)),
        redline=m('Badge enamel crimson', (.46,.018,.015), 0, .19),
        brass=m('Brass fittings', (.58,.36,.115), .8, .27),
    )
    M['glass'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.26,.38,.44,1)
    M['print'] = D.image_material('Instrument faces',str(Path(__file__).with_name('markings.png')),rough=.32)
    return M

# The shoulder, scuttle and roof edge have independent crowns. The bottom of
# the luggage compartment rises behind the rear axle, as in the side elevation.
def belt(z):
    return zline([(-1.96,z-.089),(-1.75,z-.051),(-1.32,z-.021),
                  (-.81,z-.005),(.20,z), (1.24,z-.003),(1.72,z-.018),(1.96,z-.046)])

LEVELS = [
    pole(0, .217),
    level(-1.76,-1.34,1.35,1.77,.694,(.266,.226,.275),nf=5,nr=5),
    level(-1.847,-1.58,1.65,1.863,.766,(.282,.249,.318),nf=6,nr=6),
    level(-1.902,-1.68,1.73,1.899,.787,(.37,.337,.398),nf=7,nr=7),
    level(-1.925,-1.72,1.74,1.923,.796,(.525,.525,.535),nf=8,nr=8),
    level(-1.939,-1.74,1.77,1.933,.797,(.702,.787,.752),nf=8,nr=8),
    level(-1.94,-1.72,1.77,1.933,.793,belt(.855),nf=8,nr=8),
    level(-1.91,-1.68,1.74,1.91,.775,belt(.884),nf=7,nr=7),
    level(-1.049,-.846,.974,1.32,.734,
          zline([(-1.049,.921),(-.83,.918),(.90,.918),(1.32,.922)],.029,.734),nf=4.8,nr=4.2),
    level(-.972,-.789,.939,1.242,.718, zline([(-.972,.993),(0,.998),(1.242,.992)],.025,.718),nf=4.4,nr=4),
    level(-.621,-.487,.717,.959,.62,zline([(-.621,1.321),(.13,1.345),(.959,1.313)],.027,.62),nf=4,nr=4),
    level(-.548,-.397,.66,.879,.563,zline([(-.548,1.376),(.13,1.394),(.879,1.373)],.012,.56),nf=3.8,nr=3.8),
    pole(.157,1.418),
]

def loft():
    return ck.Body(LEVELS)

# Work directly in the side drawing's 2336 x 1752 pixel frame. The two
# printed scales differ, so use the hub spacing for y and the roof for z.
def side(points):
    return [(AXLE_F+(x-364)*2.42/657, (853-z)*1.42/395) for x,z in points]

ARCH_F = ck.wheel_opening(side([(260,790),(275,756),(294,706),(320,684),(364,678),
                                (407,684),(433,706),(454,758),(470,800)]),.024,.04)
ARCH_R = ck.wheel_opening(side([(919,800),(933,762),(949,715),(975,697),(1021,692),
                                (1064,697),(1091,716),(1111,761),(1123,786)]),.025,.04)
FRONT_DOOR = rp(side([(512,762),(760,760),(759,482),(605,484),(525,602),(514,616),(510,685)]),
                [.06,.012,.013,.11,.015,.025,.048])
REAR_DOOR = rp(side([(763,760),(913,758),(927,715),(943,689),(961,678),(991,669),
                     (998,601),(931,484),(764,482)]),
               [.012,.05,.034,.032,.03,.031,.019,.14,.012])
FRONT_GLASS = rp(side([(539,597),(749,596),(750,492),(612,493)]),[.012,.009,.009,.08])
REAR_GLASS = rp(side([(774,596),(985,597),(923,494),(773,492)]),[.009,.012,.109,.009])
WINDSCREEN = rp([(-.676,.962),(.676,.962),(.58,1.306),(0,1.334),(-.58,1.306)],
                [.036,.036,.083,.21,.083])
REAR_WINDOW = rp([(-.661,.961),(.661,.961),(.551,1.300),(0,1.325),(-.551,1.300)],
                 [.039,.039,.081,.21,.081])
GRILLE = rp([(-.514,.516),(.514,.516),(.475,.596),(.475,.671),(.515,.733),(-.515,.733),
             (-.475,.671),(-.475,.596)],[.034,.034,.032,.031,.01,.01,.031,.032])
HEADLAMP = (.612,.632)
HOOD = rp([(-.637,-1.905),(.637,-1.905),(.652,-1.064),(-.652,-1.064)],.033)
BOOT_Y = 1.337

def trunk_line(b):
    # The lid wraps down onto the rear face. Intersect both sides of the
    # shoulder along the same vertical plane to keep the shuts continuous.
    def intersect(low,high,fn):
        for _ in range(22):
            mid = (low+high)*.5
            if fn(mid)>0: high=mid
            else: low=mid
        return (low+high)*.5
    def point(u,v):
        return b.eval([u],[v])[0]
    def lateral(v):
        return intersect(8,12,lambda u: .651-point(u,v)[0])
    def bottom(u):
        return intersect(4,7,lambda v: point(u,v)[2]-.754)
    def back(u):
        return intersect(7,9,lambda v: BOOT_Y-point(u,v)[1])
    u0,u1 = lateral(5.5),lateral(8)
    for _ in range(2):
        u0,u1 = lateral(bottom(u0)),lateral(back(u1))
    return ([(u,bottom(u)) for u in np.linspace(12,u0,12)] +
            [(lateral(v),v) for v in np.linspace(bottom(u0),back(u1),25)[1:-1]] +
            [(u,back(u)) for u in np.linspace(u1,12,12)])

def cut(c):
    # Close the floor separately between the inner wings. Otherwise a strip
    # of the loft underneath the car cuts across the tyres.
    c.add_domain('hole',[(0,0),(12,0),(12,1.52),(0,1.52)])
    for outline in (ARCH_F,ARCH_R):
        # Close the two arch legs in parameter space below the sill.
        path = ck.arch_path(outline,.288)
        hits = [c.b.project((4,y,z),(-1,0,0)) for y,z in path]
        edge = [(u,t) for u,t,_ in hits]
        # Follow constant y through the rolled-under rocker. A straight
        # line in (u,t) leaves a projecting spur across each tyre.
        def foot(index):
            t = np.linspace(edge[index][1],1.50,13)[1:]
            lo,hi = np.zeros_like(t),np.full_like(t,c.b.n-1)
            for _ in range(20):
                mid = (lo+hi)*.5
                before = c.b.eval(mid,t)[:,1] < path[index][0]
                lo,hi = np.where(before,mid,lo),np.where(before,hi,mid)
            return list(zip(mid,t))
        c.add_domain('hole',edge+foot(-1)+foot(0)[::-1])
    for key,outline,view in [('glass_front_door',FRONT_GLASS,'side'),('glass_rear_door',REAR_GLASS,'side'),
                             ('glass_front',WINDSCREEN,'front'),('glass_rear',REAR_WINDOW,'rear'),
                             ('grille',GRILLE,'front')]:
        c.add_view(key,outline,view)
    c.add_view('hole',[(HEADLAMP[0]+.094*cos(a),HEADLAMP[1]+.094*sin(a))
                       for a in np.linspace(0,2*pi,64,endpoint=False)],'front')
    for name,outline,view in [('hood',HOOD,'top'),('door',FRONT_DOOR,'side'),('rdoor',REAR_DOOR,'side')]:
        c.add_view(name,outline,view,grow=-GAP/2)
        c.add_view('gap',outline,view,grow=GAP/2)
    lid = trunk_line(c.b)
    c.add_param('lid',lid,grow=-GAP/2)
    key,poly = c.regions[-1]
    c.regions[-1] = (key,[(12 if u>11.98 else u,v) for u,v in poly])
    c.add_param('gap',lid,grow=GAP/2)

def build(M):
    b = loft()
    c = ck.Cutter(b,spacing=.048,min_spacing=.009,grid=.005,metric='local')
    cut(c)
    dom,tris,labels = c.triangulate()
    G = {}
    for f,l in zip(tris, labels):
        G.setdefault(l,[]).append(f)
    parts = {k: [] for k in ('body','front_left','front_right','rear_left','rear_right',
                             'hood','trunk','steering_wheel','wheel_FL','wheel_FR','wheel_RL','wheel_RR')}
    def skin(region,name,mat='paint',**kw):
        return ck.skin_piece(b,dom,G[region],name,M[mat],**kw)
    body = parts['body']
    body.append(skin('skin','Body shell',flange=.014))
    for label,glass,end in [('door','glass_front_door','front'),('rdoor','glass_rear_door','rear')]:
        for s,sd in ((1,'left'),(-1,'right')):
            door = parts[end+'_'+sd]
            kw = dict(both_sides=False,side=s)
            door.append(skin(label,'Door skin',flange=.031,**kw))
            door.append(skin(glass,'Side window glass','glass',inset=.006,**kw))
            door.extend(D.gasket(b,dom,G[glass],'Door window',M,sides=(s,),r=.006,turn=TURN))
            card = [f for f in G[label] if dom[list(f),1].mean()<7.0]
            door.append(ck.skin_piece(b,dom,card,'Door card vinyl',M['seat'],inset=.022,thickness=.012,**kw))
    parts['hood'].append(skin('hood','Bonnet',flange=.015))
    parts['trunk'].append(skin('lid','Tail lid',flange=.015))
    for g,name in [('glass_front','Windscreen'),('glass_rear','Rear window')]:
        body.append(skin(g,name,'glass',inset=.006))
        body.extend(D.gasket(b,dom,G[g],name,M,r=.010,centre=True,turn=TURN))
    body.append(skin('grille','Grille recess','dark',inset=.031,flange=.031))
    body.append(skin('gap','Shut line backing','dark',inset=.011))
    return b,dom,G,parts

def rod(name,points,r,mat,n=8):
    # Choose a section frame perpendicular to the dominant run, including
    # for vertical fasteners, grille supports and upright window dividers.
    span = Vector(points[-1])-Vector(points[0])
    up = min([(1,0,0),(0,1,0),(0,0,1)],key=lambda axis:abs(span.dot(axis)))
    profile = [(r*cos(2*pi*i/n),r*sin(2*pi*i/n)) for i in range(n)]
    return ck.sweep(name,points,profile,mat,up=up)

def band(name,rows,mat,closed=False):
    m = len(rows[0])
    faces = []
    for i in range(len(rows)-1+int(closed)):
        a,b = i*m,(i+1)%len(rows)*m
        faces.extend((a+j,b+j,b+j+1,a+j+1) for j in range(m-1))
    return ck.new_object(name,[pt for row in rows for pt in row],faces,mat)

def wheel(parts,centre,s,M,spare=False):
    c = Vector(centre)
    axis = Vector((s,0,0))
    def point(a,r,d):
        return c+Vector((s*d,r*cos(a),r*sin(a)))
    def turn(name,profile,key,n=64):
        parts.append(lathe('Wheel '+name,profile,M[key],n,c,axis))
    half = [(.176,.061),(.19,.071),(.218,.079),(.23,.080),(.25,.079),
            (.27,.073),(.284,.065),(.289,.054),(.290,.041),(.284,.039),
            (.284,.035),(.290,.033),(.290,.019),(.284,.017),(.284,.013),(.29,.011)]
    turn('tyre',[(r,-h) for r,h in half]+half[::-1],'tyre')
    turn('sidewall bead',[(.195,.073),(.198,.076),(.201,.075),(.204,.074)],'tyre_dark')
    turn('sidewall ring',[(.249,.079),(.252,.080),(.254,.079),(.256,.078)],'tyre_dark')
    # Alternating cuts over each shoulder.
    if not spare:
        verts,faces=[],[]
        for sign in (-1,1):
            for a in np.linspace(0,2*pi,88,endpoint=False):
                start=len(verts)
                for r,d,k in [(.272,.073,0),(.285,.065,.016),(.290,.054,.021),(.2901,.042,.026)]:
                    verts.extend(point(a+k+delta,r,sign*d) for delta in (-.006,.006))
                faces.extend((i,i+1,i+3,i+2) for i in range(start,start+6,2))
        parts.append(ck.new_object('Shoulder sipes',verts,faces,M['tyre_dark']))
    turn('barrel',[(.16,.031),(.164,-.066),(.179,-.069),(.18,-.060),(.181,.060),
                   (.184,.065),(.182,.072),(.177,.073),(.172,.069),(.169,.047),
                   (.164,.043),(.157,.048),(.152,.054)],'steel')
    turn('rim bead',[(.17,.063),(.173,.072),(.179,.074),(.181,.071)],'chrome')
    turn('rim shadow',[(.157,.049),(.161,.048),(.165,.049)],'dark')
    turn('rim dish',[(.155,.054),(.151,.055),(.148,.055),(.134,.055),(.128,.055),
                 (.121,.06),(.115,.061),(.103,.051),(.057,.03),(.01,.03)],'rim')
    for i in range(8):
        # Curved oblong ventilation slots, pressed rims and recessed centres.
        a = i*pi/4
        loop = rp([(-.027,-.008),(.027,-.008),(.027,.008),(-.027,.008)],.008,steps=4)
        rows = [[point(a+u*k/.141,.141+v*k,h) for k,h in
                 [(1.2,.054),(1.05,.057),(1,.0575),(.94,.056)]] for u,v in loop]
        parts.append(band('Wheel vent lip',rows,M['steel'],True))
        parts.append(ck.new_object('Wheel vent recess',[row[-1] for row in rows],
                                   [tuple(range(len(loop)))],M['dark'],smooth=False))
    turn('hubcap',[(.108,.061),(.117,.065),(.118,.07),(.114,.077),(.106,.079),
                    (.103,.076),(.097,.081),(.080,.087),(.061,.091),(.037,.094),
                    (.033,.092),(.031,.091),(0,.091)],'chrome')
    turn('cap medallion',[(.031,.091),(.028,.095),(.025,.096),(0,.097)],'steel',32)
    turn('cap reveal',[(.118,.06),(.121,.063),(.118,.066)],'dark')
    parts.append(rod('Valve stem',[point(.32,.163,.044),point(.32,.166,.071)],.004,M['black']))
    if spare:
        return
    turn('rotor',[(.052,-.023),(.112,-.023),(.114,-.021),(.114,-.012),
                  (.112,-.01),(.052,-.01)],'disc',48)
    turn('hub',[(.02,-.081),(.042,-.067),(.05,-.03),(.058,-.025),(.058,.027)],'engine',32)

def arches(b,body,s,M):
    for y,outline in [(AXLE_F,ARCH_F),(AXLE_R,ARCH_R)]:
        path = ck.arch_path(outline,.298)[::2]
        rows,liner=[],[]
        for i,(u,v) in enumerate(path):
            du,dv = np.subtract(path[min(i+1,len(path)-1)],path[max(i-1,0)])
            n = np.array([-dv,du])/math.hypot(du,dv)
            p = D.surf_at(b,'side',(u,v))[0]
            p.x *= s
            fade = min(1,(v-.298)/.104)
            rows.append([p+Vector((s*(h*fade-.001),n[0]*w,n[1]*w))
                         for w,h in [(-.002,0),(.001,.010),(.009,.0127),(.021,.007),(.034,0)]])
            liner.append([p-Vector((s*.009,0,0)),(s*.49,u,v)])
        body.append(band('Wing',rows,M['paint']))
        for i in (0,-1):
            p = liner[i][0]
            liner.insert(0 if i==0 else len(liner),
                         [(s*.718,p.y,.243),(s*.49,p.y,.243)])
        body.append(band('Arch lining',liner,M['arch']))
        body.append(ck.new_object('Inner wing',[row[1] for row in liner],
                                   [tuple(range(len(liner)))],M['arch'],smooth=False))
        body.append(rbox('Brake caliper',(s*(.65 if y>0 else .665)-s*.019,y+.098,.319),
                         (.068,.054,.109),M['engine'],.013,2))
        body.append(rod('Half shaft',[(s*.42,y,.29),(s*.64,y,.29)],.033,M['bay'],12))

def flank(b,P,s,sd,M):
    body = P['body']
    def locate(y,z,lift=0):
        p,n = D.surf_at(b,'side',(y,z))
        p += n*lift
        p.x *= s
        return p
    def line(obj,y0,y1,z,r,key,lift=.002):
        pts = [locate(y,z,lift) for y in np.linspace(y0,y1,14)]
        obj.append(tube('Body side paint crease' if key=='paint' else 'Waist moulding',pts,r,M[key],8))
    arches(b,body,s,M)
    line(body,-.985,.606,.296,.012,'dark')
    line(body,-.985,.606,.299,.010,'chrome',.008)
    for end,bar,h,y0,y1 in [('front',-.462,-.064,-.805,.048),('rear',.611,.790,.063,.916)]:
        door = P[end+'_'+sd]
        line(door,y0,y1,.917,.006,'chrome')
        line(door,-.866 if end=='front' else .063,.692 if end=='rear' else y1,.526,.003,'paint',.001)
        pts = [locate(bar,z,-.002) for z in np.linspace(.92,1.291 if end=='front' else 1.287,16)]
        door.append(D.strip('Quarter light seal',pts,.027,.005,M['rubber'],up=(s,0,0)))
        door.append(D.strip('Quarter light divider',pts,.018,.009,M['chrome'],up=(s,0,0)))
        # Handle cup, bridge, push button and keyhole.
        p = locate(h,.801,-.010)
        door.append(rbox('Handle recess',p,(.012,.151,.049),M['dark'],.006))
        door.append(rbox('Chrome lift handle',p+Vector((s*.012,0,0)),(.021,.167,.031),M['chrome'],.010))
        lock = p+Vector((s*.02,.062,0))
        door.append(lathe('Push button',[(.017,0),(.017,.004),(.012,.009),(0,.009)],M['steel'],20,lock,(s,0,0)))
        if end=='front':
            door.append(rbox('Lock',lock+Vector((s*.009,0,0)),(.002,.003,.012),M['dark'],.0008,1))
        inside = (y0+y1)/2
        for z in (.455,.736,.838):
            line(door,y0+.073,y1-(.34 if end=='rear' and z<.6 else .08),z,.004,'steel',-.036)
        door.append(rbox('Door card rail',(s*.739,inside,.632),(.07,.34,.058),M['seat'],.024))
        door.append(rod('Interior latch',[(s*.74,inside-.09,.785),(s*.715,inside+.025,.785)],.009,M['chrome']))
        door.append(rod('Window crank',[(s*.77,y0+.16,.69),(s*.715,y0+.16,.69),(s*.71,y0+.216,.641)],.009,M['chrome']))
        door.append(rod('Window knob',[(s*.714,y0+.216,.641),(s*.684,y0+.216,.641)],.014,M['wheel']))
    for lo,hi in [(-1.875,-1.69),(-1.13,-.87),(1.285,1.835)]:
        line(body,lo,hi,.526,.003,'paint',.001)
    # Continuous roof gutter and the trapezoidal louvres on the rear pillar.
    path = ck.spline([(y,z,0) for y,z in side([(526,600),(577,526),(609,492),(658,484),
                                              (770,482),(894,485),(930,495),(966,546),(999,599)])],8)
    body.append(tube('Rain gutter',[locate(v.x,v.y,.007) for v in path],.007,M['chrome'],8))
    vent = side([(997,569),(1031,569),(1042,587),(1007,587)])
    rim = [locate(y,z,.006) for y,z in rp(vent,.009,4)]
    body.append(tube('Vent rim',rim,.004,M['chrome'],6,closed=True))
    body.append(ck.new_object('Cabin extractor',rim,[tuple(range(len(rim)))],M['dark']))
    for k in range(4):
        yy,zz=side([(1001+2*k,572+4*k)])[0]
        body.append(tube('Venetian vane',[locate(yy,zz,.009),locate(yy+.109,zz,.009)],.003,M['satin'],6))
    p = locate(-1.794,.72,-.003)
    body.append(lathe('Side repeater ring',[(.026,-.008),(.026,.004),(.019,.009)],M['chrome'],24,p,(s,0,0)))
    body.append(lathe('Side repeater',[(.020,0),(.020,.009),(.014,.014),(0,.016)],M['amber'],24,p,(s,0,0)))
    if s>0:
        door = P['front_left']
        base = locate(-.739,.88)
        door.append(rbox('Mirror base',base,(.047,.093,.019),M['chrome'],.009))
        door.append(rod('Mirror stem',[base,(.78,-.732,.937),(.789,-.691,.977)],.011,M['chrome']))
        door.append(rbox('Mirror housing',(.776,-.685,.98),(.114,.042,.084),M['chrome'],.020,5))
        door.append(rbox('Mirror glass',(.776,-.662,.98),(.105,.006,.071),M['mirror'],.003))

AO_SKIP = ('Instrument faces',)

def decal(parts,M,centre,normal,size,rect,roundel=False):
    n = Vector(normal).normalized()
    right = (Vector((0,0,1)) if abs(n.z)<.95 else Vector((0,-1,0))).cross(n).normalized()
    up = n.cross(right)
    xy = [(cos(a),sin(a)) for a in np.linspace(0,2*pi,48,endpoint=False)] if roundel else [
        (-1,-1),(1,-1),(1,1),(-1,1)]
    verts = [Vector(centre)+right*(x*size[0]/2)+up*(y*size[1]/2) for x,y in xy]
    ob = ck.new_object('Instrument inlay',verts,[tuple(range(len(xy)))],M['print'],smooth=False,fix_winding=False)
    ob.data.uv_layers.new(name='AO')
    uv = ob.data.uv_layers.new(name='Decal')
    x0,y0,x1,y1=rect
    for i,(x,y) in enumerate(xy):
        uv.data[i].uv = ((x0+(x+1)*(x1-x0)/2)/1024,1-(y0+(1-y)*(y1-y0)/2)/512)
    parts.append(ob)

def crest(parts,centre,n,r,M):
    parts.append(lathe('Grille medallion',[(r*.91,-.017),(r,0),(r,.005),
                 (r*.91,.009),(r*.82,.008),(r*.78,.006)],M['chrome'],48,centre,n))
    decal(parts,M,Vector(centre)+Vector(n)*.007,n,(r*1.72,r*1.72),(3,263,253,501),True)

def bumpers(body,M):
    for sign,x0,z in [(-1,.404,.385),(1,.532,.435)]:
        path = [(-.788,1.772),(-.794,1.874),(-.764,1.926),(-.68,1.947),
                (0,1.966),(.68,1.947),(.764,1.926),(.794,1.874),(.788,1.772)]
        curve = ck.spline([(x,sign*y,z) for x,y in path[:: -sign]],7)
        body.append(D.blade_bumper('Blade bumper',curve,.082,.017,M))
        for s in (-1,1):
            x=s*x0
            body.append(rbox('Bumper iron',(x,sign*1.921,z),(.047,.096,.044),M['bay'],.009))
            body.append(rbox('Overrider shell',(x,sign*1.967,z),(.074,.073,.19),M['chrome'],.030,5))
            body.append(rbox('Overrider insert',(x,sign*1.997,z),(.047,.036,.16),M['rubber'],.017,4))
            body.append(lathe('Bumper bolt',[(.009,0),(.008,.003),(0,.005)],M['steel'],12,
                              (s*.701,sign*1.962,z),(0,sign,0)))

def face(b,dom,G,P,M):
    body = P['body']
    bumpers(body,M)
    for loop in ck.boundary_loops(dom,G['grille']):
        surround = D.smooth_loop(D.full_loop(b,dom,loop,.003),2)
        body.append(tube('Grille frame',D.resample(surround,.013,True),.007,M['chrome'],8,closed=True))
    for z in np.linspace(.528,.722,7):
        x0=.471+3.1*(z-.623)**2
        pts=D.surf_curve(b,'front',[(x,z) for x in np.linspace(-x0,x0,14)],-.006)
        body.append(D.strip('Grille slat',pts,.008,.013,M['chrome'],up=(0,-1,0)))
    for x in np.linspace(-.412,.412,9):
        pts=D.surf_curve(b,'front',[(x,z) for z in np.linspace(.517,.732,6)],-.015)
        body.append(D.strip('Grille upright',pts,.005,.009,M['steel'],up=(0,-1,0)))
    crest(body,(0,-1.948,.651),(0,-1,0),.046,M)
    for s in (-1,1):
        p,n=D.surf_at(b,'front',(s*HEADLAMP[0],HEADLAMP[1]))
        f=(0,-1,0)
        p.y=-1.935
        body.append(lathe('Headlight rubber',[(.092,-.041),(.123,-.034),(.123,.003),(.112,.007)],
                          M['rubber'],56,p,f))
        body.extend(D.round_lamp('Headlight',p,f,.099,M,depth=.068))
        body.append(lathe('Light outer rim',[(.12,-.012),(.119,.006),(.115,.012),(.109,.011)],
                          M['chrome'],56,p,f))
        for i in range(-8,9):
            x=i*.010
            height=math.sqrt(.091**2-x*x)
            pts=[p+Vector((x,-.029+.016*(x*x+z*z)/.0098,z)) for z in np.linspace(-height,height,7)]
            body.append(rod('Lens prism',pts,.0012,M['lens'],5))
        x=s*.611
        for y,w,h,key in [(-1.921,.134,.069,'rubber'),(-1.934,.126,.063,'chrome'),(-1.945,.109,.049,'amber')]:
            body.append(rbox('Parking light',(x,y,.466),(w,.023,h),M[key],.009))
        for xx in np.linspace(x-.047,x+.047,10):
            body.append(rod('Turn lens rib',[(xx,-1.956,.449),(xx,-1.956,.483)],.0016,M['amber'],5))
        # Two-colour lamp on a common raised plinth, amber lens outboard.
        for y,w,h,key in [(1.924,.315,.113,'rubber'),(1.935,.306,.105,'chrome')]:
            body.append(rbox('Tail lamp frame',(s*.548,y,.661),(w,.038,h),M[key],.016))
        for u,w,key in [(.492,.173,'red'),(.636,.109,'amber')]:
            body.append(rbox('Rear light',(s*u,1.954,.661),(w,.027,.085),M[key],.012,4))
            for z in np.linspace(.632,.69,6):
                body.append(tube('Tail lens flute',[(s*u-w*.45,1.967,z),(s*u+w*.45,1.967,z)],.0016,M[key],5))
        body.append(rbox('Lens divider',(s*.517,1.967,.661),(.004,.004,.081),M['redline'],.001))
    body.append(rbox('Retro bezel',(-.545,1.935,.551),(.119,.021,.054),M['chrome'],.008))
    body.append(rbox('Retro glass',(-.545,1.947,.551),(.101,.009,.038),M['red'],.004))
    body.append(rbox('Model trim',(-.351,1.936,.551),(.175,.013,.03),M['chrome'],.005))
    decal(body,M,(-.351,1.943,.551),(0,1,0),(.166,.024),(260,258,763,338))
    body.append(rbox('Plate lamp',(0,1.951,.477),(.157,.074,.032),M['chrome'],.014))
    for sg,z,w,h in [(-1,.28,.355,.093),(1,.623,.314,.215)]:
        y = -1.905 if sg<0 else 1.94
        body.append(rbox('Plate mount',(0,y,z),(w,.022,h),M['steel' if sg<0 else 'dark'],.01))
        body.append(rbox('Body shell blank plate',(0,y+sg*.012,z),(w-.012,.009,h-.012),M['black' if sg<0 else 'paint'],.004))
        for i in (-1,1):
            for j in (-1,1):
                body.append(lathe('Plate screw',[(.005,0),(.004,.003),(0,.0035)],M['chrome'],12,
                                  (i*(w/2-.022),y+sg*.016,z+j*(h/2-.019)),(0,sg,0)))
    p,n=D.surf_at(b,'rear',(0,.8))
    P['trunk'].append(lathe('Boot lock',[(.017,-.004),(.017,.006),(.013,.01),(0,.011)],M['chrome'],24,p,n))
    P['trunk'].append(rbox('Key slot',p+n*.011,(.003,.003,.014),M['black'],.001))

def decks(b,P,M):
    for x in (-.144,.358):
        # Radial wiper arms and curved blades following the windscreen.
        q = D.surf_at(b,'top',(x,-1.031))[0]
        P['body'].append(lathe('Wiper pivot',[(.016,0),(.014,.017),(0,.019)],M['chrome'],16,q,(0,0,1)))
        blade = D.surf_curve(b,'front',[(u,1.015-.011*((u-x+.258)/.178)**2)
                                        for u in np.linspace(x-.436,x-.08,14)],.003)
        P['body'].append(rod('Wiper blade',blade,.006,M['rubber']))
        bridge = [blade[1],blade[6]+Vector((0,-.015,.014)),blade[12]]
        P['body'].append(rod('Blade bridge',bridge,.004,M['steel']))
        P['body'].append(rod('Wiper arm',[q+Vector((0,0,.014)),bridge[1]],.006,M['chrome']))
    for s in (-1,1):
        for x in np.linspace(.048,.268,15):
            pts=D.surf_curve(b,'top',[(s*x,y) for y in np.linspace(-1.209,-1.131,4)],.001)
            P['hood'].append(D.strip('Scuttle slot',pts,.008,.001,M['dark']))
        for key,start,end in [('hood',-1.804,-1.102),('trunk',1.814,1.399)]:
            # Tapered pressings flatten into the panel at the far end.
            seq = [(s*.303,y) for y in np.linspace(start,end,18)]
            seq += [(s*x,end) for x in np.linspace(.286,0,9)]
            rows=[]
            for i,(x,y) in enumerate(seq):
                p,n = D.surf_at(b,'top',(x,y))
                across=Vector((s,0,0)) if i<18 else Vector((0,1 if key=='hood' else -1,0))
                rows.append([p+across*u+n*(h*min(i/10,1)-.0006) for u,h in
                             [(-.013,0),(-.004,.003),(0,.0045),(.006,.002),(.012,0)]])
            P[key].append(band('Bonnet swage' if key=='hood' else 'Tail lid swage',rows,M['paint']))


def cockpit(P,M):
    body = P['body']
    # Low-backed, pleated front seats. Back stitching is in the tilted
    # seat frame, the base and the steel runners stay on the floor.
    for x,y,z,w,d,h,tilt in [(.348,-.119,.454,.526,.479,.525,.212),
                            (-.348,-.119,.454,.526,.479,.525,.212),
                            (0,.677,.467,1.217,.443,.493,.241)]:
        name = 'Front seat' if x else 'Rear bench'
        for dx in (-.173,.173):
            body.append(rbox('Seat rail',(x+dx,y,.33),(.034,.49,.038),M['satin'],.006,2))
        body.append(rbox(name+' base',(x,y,.387),(w-.11,d-.063,.104),M['black'],.025))
        body.append(rbox(name+' cushion',(x,y,z),(w,d,.141),M['seat'],.057,5))
        back = Matrix.Translation((x,y+d/2-.022,z+.023)) @ Matrix.Rotation(-tilt,4,'X')
        def tilted(u,v,t):
            return back @ Vector((u,v,t))
        pad=rbox(name+' back',tilted(0,0,h/2),(w,.122,h),M['seat'],.051,5)
        pad.rotation_euler.x=-tilt
        body.append(pad)
        for dx in np.linspace(-w/2+.088,w/2-.088,8 if x else 21):
            body.append(tube(name+' cushion welt',[(x+dx,y+v,z+.071) for v in (-d/2+.055,d/2-.075)],
                             .0024,M['piping'],5))
            body.append(rod(name+' fluting',[tilted(dx,-.061,t) for t in (.079,h-.067)],.0024,M['piping'],5))
        seam=rp([(-w/2+.034,.04),(w/2-.034,.04),(w/2-.034,h-.031),(-w/2+.034,h-.031)],.042)
        body.append(ck.sweep(name+' perimeter',[tilted(u,-.059,v) for u,v in seam],
                    [(.003*cos(a),.003*sin(a)) for a in np.arange(6)*pi/3],M['piping'],
                    up=(0,1,0),closed_path=True))
        if x:
            body.append(lathe('Recliner',[(.037,0),(.04,.023),(.032,.026),(0,.028)],
                        M['black'],24,tilted(math.copysign(w/2-.006,x),0,.054),(math.copysign(1,x),0,0)))
    body.append(rbox('Parcel shelf',(0,1.117,.883),(1.322,.372,.042),M['seat'],.019))
    body.append(rbox('Dashboard',(0,-.851,.818),(1.433,.255,.19),M['black'],.045,5))
    body.append(rbox('Dashboard top',(0,-.842,.904),(1.401,.261,.046),M['seat'],.021,5))
    body.append(rbox('Dashboard fascia',(0,-.725,.807),(1.339,.026,.13),M['wood'],.009))
    for z in (.742,.873):
        body.append(tube('Dashboard brightwork',[(-.67,-.708,z),(.67,-.708,z)],.004,M['steel']))
    # Binnacle, radio, glove compartment and heater controls.
    for name,x,z,w,h,rect in [('Speedometer',.325,.864,.443,.116,(0,0,1024,256)),
                              ('Radio',-.06,.82,.201,.054,(258,342,766,508))]:
        for y,key,margin in [(-.72,'black',.048),(-.684,'chrome',.015),(-.677,'dark',.006)]:
            depth=.076 if key=='black' else .011
            body.append(rbox('Dashboard '+name,(x,y,z),(w+margin,depth,h+margin),M[key],min(depth*.44,.027)))
        decal(body,M,(x,-.670,z),(0,1,0),(w,h),rect)
    body.append(rbox('Glove compartment',(-.438,-.707,.809),(.433,.016,.105),M['black'],.007))
    body.append(rbox('Glove box insert',(-.438,-.697,.809),(.421,.006,.093),M['wood'],.003))
    for x in [-.44,-.19,.069,.17,.22,.435,.485]:
        z=.815 if x<.1 else .765
        body.append(lathe('Dashboard switch',[(.014,0),(.015,.021),(.012,.024),(0,.024)],
                          M['chrome'],16,(x,-.708,z),(0,1,0)))
        body.append(lathe('Knob',[(.011,0),(.014,.007),(.013,.014),(0,.015)],M['wheel'],16,
                          (x,-.688,z),(0,1,0)))
    for i in range(5):
        body.append(rbox('Radio preset',(-.117+i*.028,-.687,.763),(.024,.048,.016),M['ivory'],.005,2))
    body.append(rbox('Heater',(0,-.752,.572),(.311,.215,.305),M['black'],.023))
    for i in range(6):
        body.append(rbox('Heater vane',(0,-.64,.558+.019*i),(.215,.023,.009),M['hose'],.003,2))
    for x in (.184,.31,.454):
        body.append(rod('Pedal lever',[(x,-.821,.73),(x,-.754,.431)],.009,M['bay']))
        pedal=rbox('Pedal pad',(x,-.745,.425),(.056 if x<.2 else .081,.018,.099 if x<.2 else .061),M['rubber'],.006)
        pedal.rotation_euler.x=-.25
        body.append(pedal)
    # Thin two-spoke Bakelite wheel and concentric horn ring.
    hub = Vector(HUB)
    column = Vector((0,cos(WHEEL_TILT),sin(WHEEL_TILT)))
    top = Vector((0,-column.z,column.y))
    rim = P['steering_wheel']
    for radius,depth,thick,key in [(.186,0,.012,'wheel'),(.125,.011,.003,'chrome')]:
        pts=[hub+column*depth+Vector((radius*cos(a),0,0))+top*(radius*sin(a)) for a in np.arange(64)*pi/32]
        rim.append(ck.sweep('Steering wheel rim',pts,[(thick*cos(i*pi/5),thick*sin(i*pi/5)) for i in range(10)],
                            M[key],up=column,closed_path=True))
    for s in (-1,1):
        a,b=hub-column*.012,hub+Vector((s*.18,0,0))-top*.042
        rim.append(D.strip('Steering spoke',[a,b],.029,.014,M['wheel'],up=column))
        rim.append(D.strip('Spoke inlay',[a+column*.014,b+column*.014],.009,.002,M['steel'],up=column))
    rim.append(lathe('Horn push',[(.041,-.052),(.052,0),(.05,.022),(.041,.032),(0,.033)],M['wheel'],36,hub,column))
    crest(rim,hub+column*.033,column,.028,M)
    body.append(rod('Column jacket',[hub-column*.36,hub-column*.045],.033,M['black'],16))
    body.append(rod('Indicator stalk',[hub-column*.094,(.496,-.57,.84)],.006,M['steel']))
    body.append(rod('Stalk tip',[(.49,-.57,.84),(.539,-.566,.84)],.011,M['wheel']))
    body.append(rbox('Floor tunnel',(0,-.056,.335),(.216,1.628,.145),M['floor'],.062,5))
    for k in range(5):
        r=.077-.009*k
        body.append(lathe('Gaiter',[(r-.012,0),(r,.012),(r-.018,.023)],M['rubber'],20,
                          (0,-.36,.397+k*.016),(0,0,1)))
    body.append(rod('Four speed lever',[(0,-.36,.466),(0,-.271,.675)],.009,M['chrome'],12))
    body.append(lathe('Gear knob',[(.013,-.03),(.029,-.02),(.034,0),(.029,.02),(.024,.025),(0,.025)],
                      M['wheel'],24,(0,-.271,.676),(0,0,1)))
    decal(body,M,(0,-.271,.7015),(0,0,1),(.044,.044),(770,258,1022,510),True)
    body.append(rod('Parking brake',[(0,.155,.403),(0,-.082,.492)],.011,M['satin']))
    body.append(rod('Handgrip',[(0,.032,.448),(0,-.094,.496)],.018,M['wheel']))
    body.append(rod('Mirror post',[(0,-.568,1.35),(0,-.565,1.25)],.009,M['black']))
    body.append(rbox('Rear view mirror',(0,-.563,1.253),(.193,.024,.059),M['black'],.012))
    body.append(rbox('Mirror glass',(0,-.549,1.253),(.175,.004,.046),M['mirror'],.002))

def powertrain(body,M):
    """Longitudinal OHV four. Cylinder stations drive the plugs and manifold."""
    zup=(0,0,1)
    forward=(0,-1,0)
    def box(name,p,size,mat,r=.01):
        body.append(rbox(name,p,size,M[mat],r,2))
    def pipe(name,route,r,mat='hose',smooth=False):
        body.append(rod(name,ck.spline(route,4) if smooth else route,r,M[mat]))
    def spun(name,p,profile,mat,axis=zup,n=24):
        body.append(lathe(name,profile,M[mat],n,p,axis))
    box('Oil pan',(0,-1.401,.291),(.268,.416,.16),'bay',.035)
    box('Cylinder block',(0,-1.4,.483),(.314,.445,.296),'engine',.024)
    box('Head gasket',(0,-1.4,.63),(.324,.453,.012),'dark')
    box('Cylinder head',(0,-1.4,.671),(.339,.459,.082),'engine')
    box('Valve gasket',(0,-1.4,.716),(.216,.443,.011),'rubber')
    box('Rocker cover',(0,-1.4,.756),(.209,.433,.076),'steel',.034)
    for x in (-.051,-.028,.028,.051):
        box('Cover rib',(x,-1.421,.794),(.008,.279,.007),'engine',.003)
    spun('Oil filler',(0,-1.249,.791),[(.034,0),(.04,.009),(.04,.025),(.034,.031),(0,.031)],'black')
    for y in (-1.542,-1.35):
        spun('Acorn nut',(0,y,.794),[(.011,0),(.011,.011),(0,.012)],'chrome',n=6)
    spun('Distributor',(.24,-1.265,.551),[(.041,0),(.048,.101),(.041,.122),(0,.123)],'redline')
    for i in range(4):
        y=-1.551+i*.1
        a=i*pi/2
        plug=(.24+.029*cos(a),-1.265+.029*sin(a),.674)
        pipe('Plug lead',[plug,(plug[0],plug[1],.718),(.194,y,.751-i*.008),(.146,y,.694)],.005,'black',True)
        pipe('Spark plug',[(.152,y,.668),(.179,y,.717)],.013,'ivory')
        pipe('Exhaust manifold',[(-.143,y,.667),(-.236,y,.64),(-.256,-1.397+i*.03,.482),
                                 (-.239,-1.257,.366)],.021,'satin',True)
        pipe('Inlet branch',[(-.145,y,.684),(-.207,y,.708),(-.24,-1.43,.699)],.017,'engine',True)
    spun('Carburettor',(-.243,-1.43,.663),[(.062,0),(.062,.065),(.051,.092)],'brass')
    spun('Air cleaner',(-.25,-1.43,.745),[(0,0),(.144,0),(.158,.016),(.158,.077),
         (.153,.082),(.153,.087),(.118,.089),(.115,.083),(.053,.085),(.042,.091),(0,.091)],'black',n=48)
    spun('Cleaner nut',(-.25,-1.43,.836),[(.012,0),(.012,.009),(0,.01)],'steel',n=6)
    box('Air intake',(-.302,-1.651,.78),(.074,.21,.044),'black')
    for x,y,z,r in [(0,-1.636,.428,.079),(0,-1.636,.616,.059),(.221,-1.636,.518,.048)]:
        spun('Fan pulley',(x,y,z),[(r*.44,-.047),(r,.001),(r,.032),(r*.55,.034),(0,.037)],'satin',forward)
    pipe('Fan belt',[(-.08,-1.653,.423),(-.06,-1.653,.647),(.012,-1.653,.675),
                     (.24,-1.653,.561),(.257,-1.653,.489),(.018,-1.653,.349),(-.08,-1.653,.423)],.009,'rubber')
    spun('Alternator',(.221,-1.62,.518),[(0,-.161),(.068,-.161),(.068,0),(0,.004)],'engine',forward)
    box('Radiator core',(0,-1.792,.566),(.745,.067,.428),'bay')
    box('Radiator top tank',(0,-1.79,.768),(.747,.082,.049),'black')
    spun('Pressure cap',(.176,-1.79,.792),[(.029,0),(.033,.014),(0,.018)],'brass')
    pipe('Upper water hose',[(.094,-1.56,.683),(.123,-1.669,.74),(.114,-1.776,.75)],.022,'hose',True)
    for x in np.linspace(-.344,.344,30):
        pipe('Cooling fins',[(x,-1.757,.398),(x,-1.757,.74)],.003,'engine')
    for s in (-1,1):
        box('Inner Wing',(s*.433,-1.401,.511),(.102,.693,.313),'paint',.064)
        spun('Body shell spring turret',(s*.447,-1.408,.645),[(.094,0),(.086,.045),(.061,.069),(0,.069)],'paint')
        spun('Damper bush',(s*.447,-1.408,.711),[(.03,0),(.03,.012),(0,.014)],'rubber')
        spun('Damper stud',(s*.447,-1.408,.725),[(.012,0),(.012,.014),(0,.014)],'steel',n=6)
        pipe('Bonnet rest',[(s*.626,-1.857,.767),(s*.626,-1.082,.873)],.012,'rubber')
    box('Battery',(-.413,-1.149,.69),(.225,.147,.162),'black')
    box('Battery lid',(-.413,-1.149,.777),(.236,.157,.021),'bay')
    for x in np.linspace(-.495,-.331,6):
        spun('Cell cap',(x,-1.149,.788),[(.012,0),(.012,.008),(0,.009)],'ivory',n=12)
    for x,key in [(-.508,'black'),(-.317,'redline')]:
        pipe('Battery cable',[(x,-1.192,.787),(x,-1.187,.814),(x-.035,-1.092,.788),(x,-1.04,.594)],.008,key,True)
    spun('Brake servo',(.361,-1.034,.703),[(.096,0),(.102,.039),(.089,.078),(0,.088)],'bay',forward)
    pipe('Master cylinder',[(.361,-1.104,.717),(.361,-1.293,.717)],.028,'engine')
    box('Fluid reservoir',(.361,-1.191,.765),(.069,.117,.069),'ivory')
    spun('Reservoir cap',(.361,-1.191,.8),[(.024,0),(.025,.013),(0,.014)],'black')
    for i in range(2):
        pipe('Brake line',[(.386,-1.17-.065*i,.723),(.422,-1.221,.637),(.409,-1.43,.487)],.004,'brass',True)

def chassis(P,M):
    body=P['body']
    def box(name,p,size,mat,r=.013):
        body.append(rbox(name,p,size,M[mat],r,2))
    box('Floor pan',(0,-.209,.251),(1.474,1.631,.084),'arch')
    box('Rear pan',(0,.781,.281),(1.073,.414,.122),'arch')
    box('Floor carpet',(0,-.168,.303),(1.433,1.56,.025),'floor')
    box('Firewall',(0,-.982,.59),(1.481,.101,.613),'bay')
    box('Body shell scuttle',(0,-.972,.865),(1.344,.12,.081),'paint')
    box('Rear bulkhead',(0,1.012,.636),(1.04,.081,.492),'seat')
    box('Boot floor',(0,1.439,.363),(1.183,.824,.075),'floor')
    box('Front pan',(0,-1.445,.313),(1.024,.774,.057),'bay')
    box('Body shell nose apron',(0,-1.799,.329),(1.31,.086,.084),'paint')
    box('Number plate bracket',(0,-1.866,.303),(.233,.081,.047),'black')
    box('Body shell rear valance',(0,1.81,.346),(1.351,.084,.093),'paint')
    for s in (-1,1):
        box('Body shell sill return',(s*.722,-.204,.269),(.088,1.610,.072),'paint')
        box('Body shell b pillar',(s*.723,.056,.592),(.055,.032,.58),'paint')
        box('Body shell door stop',(s*.744,-.89,.59),(.066,.082,.594),'paint')
        box('Kick panel',(s*.711,-.955,.562),(.071,.136,.508),'seat')
        box('Boot lining',(s*.562,1.606,.395),(.31,.438,.064),'floor')
        box('Rear wheel housing',(s*.44,1.018,.466),(.094,.69,.309),'floor',.064)
        box('Frame rail',(s*.405,-.014,.263),(.061,3.575,.086),'bay')
        box('Boot side',(s*.678,1.57,.571),(.069,.477,.463),'floor')
        # Upper and lower wishbones, rear links and helical springs.
        for z in (.252,.403):
            body.append(rod('Front arm',[(s*.381,-1.599,z),(s*.609,AXLE_F,z),(s*.381,-1.221,z)],.021,M['engine']))
        body.append(rod('Radius arm',[(s*.505,.49,.238),(s*.544,AXLE_R,.274)],.022,M['bay']))
        for y in (AXLE_F,AXLE_R):
            mount=s*(.447 if y==AXLE_F else .514)
            spring=[(mount+.047*cos(a),y+.047*sin(a),.311+.209*a/(10*pi)) for a in np.linspace(0,10*pi,61)]
            body.append(rod('Coil spring',spring,.008,M['black'],6))
            body.append(rod('Damper',[(mount,y,.277),(mount,y,.669 if y==AXLE_F else .567)],.016,M['satin']))
    body.append(lathe('Four-speed case',[(.141,0),(.137,.134),(.095,.167),(.093,.412),(.05,.539)],
                      M['engine'],20,(0,-1.186,.331),(0,1,0)))
    body.append(rod('Propeller shaft',[(0,-.694,.305),(0,.961,.28)],.034,M['satin'],16))
    body.append(rod('Axle tube',[(-.604,AXLE_R,.29),(.604,AXLE_R,.29)],.049,M['bay'],16))
    body.append(lathe('Differential',[(.043,-.19),(.072,-.12),(.119,-.051),(.126,.04),(.092,.112),(0,.122)],
                      M['bay'],24,(0,AXLE_R,.29),(0,1,0)))
    body.append(rod('Downpipe',ck.spline([(-.24,-1.263,.37),(-.229,-1.11,.233),(-.22,-.92,.217),(-.212,.414,.217),(-.212,.594,.238),
                     (-.301,.93,.411),(-.321,1.35,.258),(-.321,1.751,.258)],6),.02,M['satin'],12))
    body.append(lathe('Silencer',[(.022,0),(.072,.025),(.072,.356),(.022,.377)],
                      M['satin'],20,(-.321,1.369,.258),(0,1,0)))
    body.append(lathe('Tailpipe',[(.023,0),(.026,.204),(.022,.206),(.021,.009)],M['satin'],24,
                      (-.321,1.727,.258),(0,1,0)))
    body.append(lathe('Tailpipe bore',[(.022,0),(0,0)],M['dark'],24,(-.321,1.899,.258),(0,1,0)))
    box('Petrol tank',(.249,1.579,.305),(.514,.44,.153),'bay',.061)
    # A full-size spare, face up, in the luggage compartment.
    spare=[]
    wheel(spare,(0,0,0),1,M,True)
    place=Matrix.Translation((.182,1.495,.482)) @ Matrix.Rotation(-pi/2,4,'Y')
    for o in spare:
        o.data.transform(place)
        body.append(o)
    box('Tool case',(-.354,1.505,.463),(.224,.406,.122),'leather')
    for y in (1.391,1.627):
        box('Tool strap',(-.354,y,.464),(.229,.026,.13),'strap',.006)


def lid_frames(b,P,M):
    for key,y0,y1 in [('hood',-1.837,-1.127),('trunk',1.398,1.842)]:
        panel = 'Bonnet' if key=='hood' else 'Tail lid'
        frame = rp([(-.585,y0),(.585,y0),(.585,y1),(-.585,y1)],.057)
        pts = D.surf_curve(b,'top',ck.resample_closed(frame,.033),-.015)
        P[key].append(tube(panel+' inner frame',pts,.011,M['paint'],8,closed=True))
        for s in (-1,1):
            edge=y0 if key=='hood' else y1
            near=y1 if key=='hood' else y0
            brace = [(s*x,y) for x,y in zip(np.linspace(.026,.547,20),np.linspace(edge,near,20))]
            P[key].append(tube(panel+' reinforcement',D.surf_curve(b,'top',brace,-.013),.009,M['paint'],8))
            y = -1.891 if key=="hood" else BOOT_Y+.021
            p,n=D.surf_at(b,'top',(s*.418,y))
            P[key].append(rod('Hinge barrel',[p+Vector((u,0,-.016)) for u in (-.039,.039)],.012,M['steel']))

def dress(b,dom,G,P,M):
    piv = {'body': (0,0,0), 'steering_wheel': HUB}
    for key,y in [('hood',-1.905),('trunk',BOOT_Y)]:
        piv[key] = tuple(D.surf_at(b,'top',(0,y))[0])
    for s,sd,letter in [(1,'left','L'),(-1,'right','R')]:
        for key,y in [('front',-.836),('rear',.074)]:
            piv[key+'_'+sd] = (s*.79,y,.79)
        for y,ax,tr in [(AXLE_F,'F',TRACK_F),(AXLE_R,'R',TRACK_R)]:
            key = 'wheel_'+ax+letter
            piv[key] = (s*tr/2,y,WHEEL_R)
            wheel(P[key],piv[key],s,M)
        flank(b,P,s,sd,M)
    face(b,dom,G,P,M)
    decks(b,P,M)
    lid_frames(b,P,M)
    cockpit(P,M)
    powertrain(P['body'],M)
    chassis(P,M)
    return piv
