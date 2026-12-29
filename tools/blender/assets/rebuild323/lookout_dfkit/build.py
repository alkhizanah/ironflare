"""Piste lookout. Three structural bays, the original internal switchback, paired carrying timbers."""
import sys, json
from pathlib import Path
from math import cos,sin,tau
from random import Random
import bpy
from mathutils import Vector as V, Matrix
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent/'alpine_dfkit'),str(HERE.parents[2]/'kit')]
import dfkit as k
import paint

ROOT = Path.home()/'ssd/ironflare/rebuild323'
OUT = ROOT/'dfkit'
SPEC = json.loads((ROOT/'spec.json').read_text())['022']
TAGS = ['022','022-medium','022-high']
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
SIDES = [(X,-Y),(Y,X),(-X,Y),(-Y,-X)]
QUAD = [(.003,.003),(.997,.003),(.997,.997),(.003,.997)]


class Lookout:
    def __init__(self,tier):
        self.tier = tier
        self.verts,self.faces,self.roles,self.uvs = [],[],[],[]
        self.rng = Random(101)

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def face(self,m,pts,n,grain=Z,uv=None,fit=False,seed=0):
        pts = list(map(V,pts))
        n = V(n).normalized()
        if uv is None:
            t = V(grain).normalized()
            if abs(t.dot(n))>.989:
                t = X if abs(n.x)<.86 else Y
            b = t.cross(n).normalized()
            t = n.cross(b).normalized()
            span = paint.palette[m][1]
            uv = [(p.dot(b)/span+seed,p.dot(t)/span+seed*.37) for p in pts]
            if fit:
                limits = [(min(q[j] for q in uv),max(q[j] for q in uv)) for j in (0,1)]
                uv = [tuple(.005+.99*(q[j]-lo)/(hi-lo) for j,(lo,hi) in enumerate(limits)) for q in uv]
        if (pts[1]-pts[0]).cross(pts[2]-pts[0]).dot(n)<0:
            pts.reverse()
            uv = uv[::-1]
        i = len(self.verts)
        self.verts.extend(tuple(p) for p in pts)
        self.faces.append(tuple(range(i,i+len(pts))))
        self.roles.append(m)
        self.uvs.extend(uv)

    def beam(self,m,start,end,w,h=None,ends=True,hide=(),guide=None,top=None):
        start,end = V(start),V(end)
        d = (end-start).normalized()
        guide = (Z if abs(d.z)<.96 else Y) if guide is None else guide
        side = V(guide).cross(d).normalized()
        up = d.cross(side).normalized()
        frame = Matrix((side,up,d)).transposed().to_4x4()
        ob = k.box(m,(w,h or w,(end-start).length))
        ob.data.transform(Matrix.Translation(start) @ frame)
        ob.data.update()
        seed = self.rng.random()
        for f in ob.data.polygons:
            n = f.normal
            is_end = abs(n.dot(d))>.99
            if (not ends and is_end) or any(n.dot(v)>.99 for v in hide):
                continue
            role = m
            if is_end and m in ('Leg','Girt','Oak','Girder','Brace','Battens','Tread'):
                role = 'Endgrain'
            if top and n.z>.92:
                role = top
            self.face(role,[ob.data.vertices[j].co for j in f.vertices],n,d,
                      fit=role in ('Girt','Pier','Endgrain'),seed=seed)
        bpy.data.objects.remove(ob,do_unlink=True)

    def block(self,m,center,dims,**opts):
        self.beam(m,V(center)-Z*dims[2]*.5,V(center)+Z*dims[2]*.5,*dims[:2],**opts)

    def plate(self,p,u,n,w,h,depth=.032,role='Plate',solid=True):
        a = [p+u*w*i*.5+Z*h*j*.5 for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        self.face(role,a,n,uv=QUAD)
        if solid:
            for i in range(4):
                left,right = a[i-1],a[i]
                self.face('Tie iron',[left,right,right-n*depth,left-n*depth],(right+left)*.5-p)

    def pin(self,p,n,r=.053,depth=.048):
        a = Z.cross(n)
        ring = [p+(a*cos(tau*j/6)+Z*sin(tau*j/6))*r for j in range(6)]
        cap = [v+n*depth for v in ring]
        for i in range(6):
            self.face('Tie iron',[ring[i-1],ring[i],cap[i],cap[i-1]],ring[i]-p)
        self.face('Pin',cap,n,uv=[(.5+.48*cos(tau*i/6),.5+.48*sin(tau*i/6)) for i in range(6)])

    def save(self,key):
        me = bpy.data.meshes.new('Lookout')
        me.from_pydata(self.verts,[],self.faces)
        me.update()
        obj = bpy.data.objects.new('Alpine • switchback lookout',me)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        me.uv_layers.new(name='Timbers').data.foreach_set('uv',[v for q in self.uvs for v in q])
        for m in sorted(set(self.roles)):
            me.materials.append(paint.material(m))
        for f,m in zip(me.polygons,self.roles):
            f.material_index = me.materials.find(m)
        assert not me.validate()
        me.calc_loop_triangles()
        assert len(me.loop_triangles)==self.count() and min(f.area for f in me.loop_triangles)>1e-9
        for axis in range(3):
            a,b = min(v[axis] for v in self.verts),max(v[axis] for v in self.verts)
            assert abs(a-SPEC['lo'][axis])<.002 and abs(b-SPEC['hi'][axis])<.002,(axis,a,b)
        bpy.context.scene['recipe'] = SPEC['asset']
        bpy.context.scene['triangles'] = self.count()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',
                                  export_image_format='JPEG',export_jpeg_quality=89,
                                  export_animations=False,export_yup=True)


def span(z):
    return 2.383-(z-.271)*.07335


def trestle(c):
    r = c.tier
    for sx in (-1,1):
        for sy in (-1,1):
            axis = X*sx+Y*sy
            if r:
                c.block('Pier',axis*2.345+Z*.182,(.51,.51,.364),hide=(-Z,))
                c.block('Pier',axis*2.345+Z*.394,(.482,.482,.072),hide=(-Z,))
            else:
                c.block('Pier',axis*2.345+Z*.212,(.51,.51,.424),hide=(-Z,))
            c.beam('Leg',axis*span(.352)+Z*.352,axis*span(7.329)+Z*7.329,.325,.325,False)
            if r:
                c.block('Tie iron',axis*span(.492)+Z*.492,(.351,.351,.125),ends=True)
    # Each face is wound in local frame order. The far face supplies the
    # complementary diagonal through the open bay.
    for u,n in SIDES:
        for z in (2.90,5.15):
            d = span(z)
            c.beam('Girt',n*(d+.116)-u*(d+.135)+Z*z,n*(d+.116)+u*(d+.135)+Z*z,.147,.254,False)
            for s in (-1,1):
                p = n*(d+(.218 if r else .19))+u*(d-.018)*s+Z*z
                c.plate(p,u,n,.295,.264,.04,solid=bool(r))
                if r==2:
                    c.pin(p,u.cross(Z),.049,.032)
        for j,(a,b) in enumerate(((.57,2.9),(2.9,5.15),(5.15,7.27))):
            s = -1 if j==1 else 1
            p = span(a)*(u*s+n)+Z*a
            q = span(b)*(-u*s+n)+Z*b
            c.beam('Brace',p,q,.117,.159,ends=False,guide=n)
        for s in (-1,1):
            c.plate((u*s+n)*span(.651)+n*.165+Z*.651,u,n,.202,.246,.032,'Pin',solid=False)


def framing(c):
    # A pair of 220 mm carrying timbers on each leg head seats against
    # two perpendicular binders. Their four joints share wraparound steel shoes.
    r = c.tier
    for s in (-1,1):
        for shift in (-.126,.126):
            c.beam('Girder',(-2.064,s*1.868+shift,7.369),(2.064,s*1.868+shift,7.369),.219,.323)
        c.beam('Girder',(s*1.865,-2.054,7.321),(s*1.865,2.054,7.321),.324,.391)
    for u,n in SIDES:
        for s in (-1,1):
            p = n*2.136+u*1.868*s+Z*7.275
            # Seat the steel against the laminated joint, including the leg shim.
            c.plate(p,u,n,.386,.514,.197)
            if r:
                for k0 in (-1,1):
                    c.pin(p+u*k0*.105+Z*.13,n,.046,.035)
            if r==2:
                c.pin(p-Z*.123,n,.05,.031)
    # A planked deck with a real rear hatch, spanning the last stair flight.
    for x0,x1,y0,y1 in ((-2.6,2.6,-2.6,.73),(-2.6,2.6,1.725,2.6),
                         (-2.6,-.859,.73,1.725),(.016,2.6,.73,1.725)):
        c.beam('Plank',(x0,(y0+y1)*.5,7.659),(x1,(y0+y1)*.5,7.659),y1-y0,.302)
    for u,n in SIDES:
        c.beam('Battens',n*2.555-u*2.592+Z*7.681,n*2.555+u*2.592+Z*7.681,.086,.24)
    if r:
        for x in (-1.265,.51,1.265):
            c.beam('Girder',(x,-2.469,7.433),(x,2.469,7.433),.128,.171)


def stairs(c):
    # Preserve the original three 10-tread flights. The lower and upper runs
    # rise toward +Y at X=-0.42. The intermediate flight returns on the right.
    for i,(base,top) in enumerate(((.04642,2.925),(2.9,5.15),(5.15,7.45))):
        s = -1 if i==1 else 1
        x = -.42*s
        for dx in (-.38,.38):
            a = V((x+dx,-1.35*s,base))
            b = V((x+dx,1.35*s,top))
            c.beam('Oak',a,b,.079,.17,guide=Z)
        for j in range(10):
            t = (j+.5)/10
            z = base+(top-base)*t+.008
            y = s*(-1.35+t*2.7)
            c.beam('Tread',(x-.38,y,z),(x+.38,y,z),.254,.074,False)
        c.beam('Plank',(-.987,s*1.364,top-.055),(.987,s*1.364,top-.055),.59,.112)
        d = span(top)+.132
        c.beam('Girder',(-d,s*1.382,top-.115),(d,s*1.382,top-.115),.119,.127,False)
        if c.tier:
            off = x-.38*s
            for f in (.038,.947):
                z = base+(top-base)*f
                y = s*(2.7*f-1.35)
                c.beam('Guardrail',(off,y,z),(off,y,z+.596),.04,ends=False)
            c.beam('Guardrail',(off,-1.248*s,base+.596+.038*(top-base)),
                   (off,1.207*s,base+.596+.947*(top-base)),.047)
            if c.tier==2:
                # One knee-height handrail and a second full-height string of pins.
                for f in (.038,.947):
                    z = base+(top-base)*f
                    y = s*(2.7*f-1.35)
                    c.beam('Guardrail',(x+.38*s,y,z),(x+.38*s,y,z+.63),.038,ends=False)
                c.beam('Guardrail',(x+.38*s,-1.248*s,base+.63+.038*(top-base)),
                       (x+.38*s,1.207*s,base+.63+.947*(top-base)),.046)
    # The last stringer reaches the rear deck hatch sill in two short rises.
    c.beam('Tread',(-.848,1.57,7.623),(.005,1.57,7.623),.229,.095)


def balcony(c):
    for u,n in SIDES:
        for i in range(4):
            p = n*2.523+u*(i*1.2615-2.523)
            c.beam('Guardrail',p+7.734*Z,p+9.032*Z,.073,ends=False)
            if c.tier:
                c.plate(p+n*.041+Z*7.749,u,n,.132,.193,.024,'Pin',solid=False)
        for h,w in ((8.469,.045),(9.043,.075)):
            c.beam('Guardrail',n*2.523-u*2.551+h*Z,n*2.523+u*2.551+h*Z,w,top='Railing snow' if h>9 else None)
        if c.tier==2:
            # A wind shadow traps small, irregular snow tongues by the corner posts.
            center = n*2.349 + u*1.852 + Z*7.804
            b = [center+u*(.54*cos(tau*j/9))+n*(.213*sin(tau*j/9)) for j in range(9)]
            a = [v*.65+center*.35+Z*c.rng.uniform(.049,.105) for v in b]
            for j in range(9):
                c.face('Ice',[b[j-1],b[j],a[j],a[j-1]],b[j]-center)
                c.face('Ice',[a[j-1],a[j],center+Z*.128],Z)
        if c.tier:
            for s in (-1,1):
                c.beam('Ice',n*2.52+u*(s*.47)+9.089*Z,n*2.52+u*(s*2.395)+9.089*Z,.064,.029)


def room(c):
    r = c.tier
    for sx in (-1,1):
        for sy in (-1,1):
            p = (sx*X+sy*Y)*1.88
            c.beam('Leg',p+7.785*Z,p+11.315*Z,.216,ends=False)
    for k0,(u,n) in enumerate(SIDES):
        def p(x,depth,z):
            return u*x+depth*n+Z*z
        c.face('Plank',[p(-1.892,1.907,7.79),p(1.892,1.907,7.79),p(1.892,1.907,11.315),p(-1.892,1.907,11.315)],
               n,uv=[(-.433,.002),(1.433,.002),(1.433,.998),(-.433,.998)])
        for z in (9.272,11.167):
            for a,b in ([(-1.94,-.532),(.532,1.94)] if k0==0 and z<10 else [(-1.94,1.94)]):
                c.beam('Girder',p(a,1.954,z),p(b,1.954,z),.143,.154 if z<10 else .256,False)
        for x in ([-1.24,1.24] if k0==0 else [-1.2,0,1.2]):
            start,end = x-.495,x+.495
            c.face('Sky',[p(start,1.948,9.389),p(end,1.948,9.389),p(end,1.948,10.916),p(start,1.948,10.916)],n,uv=QUAD)
            for s in (-1,1):
                a = x+s*.504
                c.beam('Oak',p(a,1.971,9.371),p(a,1.971,10.942),.11,.19,False,guide=n,hide=(-n,))
                if r==2:
                    b = x+s*.446
                    c.beam('Battens',p(b,1.984,9.423),p(b,1.984,10.888),.038,.073,False,guide=n)
            for z in (9.374,10.919):
                c.beam('Battens' if z<10 else 'Oak',p(x-.587,1.993,z),p(x+.587,1.993,z),.223,.128,hide=(-n,))
            c.beam('Oak',p(x,1.975,9.42),p(x,1.975,10.89),.046,.059,False,guide=n)
            c.beam('Oak',p(x-.46,1.976,10.136),p(x+.46,1.976,10.136),.056,.061,False)
            if r:
                c.beam('Battens',p(x-.574,1.961,7.82),p(x-.574,1.961,9.24),.058,.075,False,guide=n)
        if k0==0:
            c.face('Plank',[p(-.511,1.994,7.807),p(.511,1.994,7.807),p(.511,1.994,10.317),p(-.511,1.994,10.317)],
                   n,uv=[(.098,.003),(.701,.003),(.701,.996),(.098,.996)])
            for s in (-1,1):
                c.beam('Oak',p(s*.561,2.009,7.808),p(s*.561,2.009,10.361),.122,.225,False,guide=n)
            c.beam('Oak',p(-.662,2.003,10.358),p(.662,2.003,10.358),.211,.137)
            for z in (8.21,9.059,9.966):
                c.beam('Battens',p(-.466,2.029,z),p(.466,2.029,z),.076,.115)
            c.beam('Tie iron',p(-.38,2.083,8.82),p(-.38,2.083,9.025),.055,.083)
            if r==2:
                for z in (8.205,9.968):
                    c.beam('Tie iron',p(.236,2.077,z),p(.554,2.077,z),.05,.066)
                    c.pin(p(.345,2.104,z),n,.028,.012)
                c.beam('Tie iron',p(-.431,2.146,8.943),p(-.236,2.146,8.943),.055)


def roof(c):
    r = c.tier
    c.block('Girder',(0,0,11.345),(4.958,4.958,.125),hide=(Z,))
    for u,n in SIDES:
        c.beam('Tie iron',n*2.471-u*2.51+Z*11.404,n*2.471+u*2.51+Z*11.404,.09,.086)
        if r:
            for j in range(-3,4):
                p = u*j*.651
                c.beam('Oak',p+n*1.934+Z*11.239,p+n*2.436+Z*11.253,.095,.106,hide=(-n,Z))
        # Profile the hip snow line across each eave. The ridge and adjoining
        # facets share their exact corners to keep the steep viewing angle clean.
        peak = Z*12.276
        length = 2.47
        row = []
        count = (5,9,14)[r]
        for j in range(count+1):
            t = j/count
            point = n*length+u*length*(2*t-1)+Z*11.435
            if j in (0,count):
                outer = point+Z*.022
            else:
                outer = point+n*c.rng.uniform(-.031,.028)+Z*c.rng.uniform(-.009,.06)
            row.append((point,outer))
        for j,((a,b),(d,e)) in enumerate(zip(row,row[1:])):
            c.face('Roof',[b,e,peak],n*.4+Z,uv=[(j/count,0),((j+1)/count,0),(.5,1)])
            c.face('Ice',[a,d,e,b],n)
        c.beam('Tie iron',n*length-u*length+Z*11.466,Z*12.293,.054,.06,False)
    c.block('Tie iron',(0,0,12.317),(.297,.297,.11))
    c.block('Ice',(0,0,12.385),(.244,.236,.05),hide=(-Z,))


def build(key):
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    paint.cache.clear()
    c = Lookout(TAGS.index(key))
    stats = {}
    for fn in (trestle,framing,stairs,balcony,room,roof):
        a = c.count()
        fn(c)
        stats[fn.__name__] = c.count()-a
    limit = int(SPEC['cap']*(1+c.tier*.5))
    print('COUNT',key,c.count(),limit,stats,flush=True)
    assert c.count()<=limit
    c.save(key)


for name in sys.argv[sys.argv.index('--')+1:]:
    build(name)
