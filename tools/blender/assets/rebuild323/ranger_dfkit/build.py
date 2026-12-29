"""Ranger station, service counter and a wind-swept alpine signal flag."""
import sys, json
from pathlib import Path
from math import cos,sin,tau,pi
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
SPEC = json.loads((ROOT/'spec.json').read_text())['030']
TAGS = ['030','030-medium','030-high']
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
SIDES = [(X,-Y),(Y,X),(-X,Y),(-Y,-X)]
QUAD = [(.003,.003),(.997,.003),(.997,.997),(.003,.997)]


class Ranger:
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
            if m=='Pier' and fit and abs(n.z)<.1:
                bottom=min(p.z for p in pts)
                height=max(p.z for p in pts)-bottom
                uv = [(p.dot(b)/1.146+.381,(p.z-bottom)/height*.99+.005) for p in pts]
            elif fit:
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
            if is_end and m in ('Leg','Oak','Brace','Battens'):
                role = 'Endgrain'
            if top and n.z>.92:
                role = top
            self.face(role,[ob.data.vertices[j].co for j in f.vertices],n,d,
                      fit=role in ('Pier','Endgrain'),seed=seed)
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
        me = bpy.data.meshes.new('Ranger')
        me.from_pydata(self.verts,[],self.faces)
        me.update()
        obj = bpy.data.objects.new('Alpine • ranger kiosk',me)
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


def walls(c):
    c.block('Pier',(1.9,.27,-.5),(4.37,2.92,1.00034),hide=(Z,))
    c.block('Pier',(1.9,.27,.216),(4.68,3.18,.432),hide=(-Z,))
    # Broken rims of snow rest on the fieldstone lip.
    for u,n in SIDES:
        length = 4.68 if n.y else 3.18
        origin = X*1.9+Y*.27+n*(1.59 if n.y else 2.34)+Z*.433
        if n.x>0: continue
        for i in range(7+2*c.tier):
            a,b = (i+.04)/(7+c.tier*2)-.5,(i+.919)/(7+c.tier*2)-.5
            l,o = origin+u*a*length,origin+u*b*length
            mid = (l+o)*.5 + n*.018+Z*(.014+.011*sin(5*i))
            c.face('Ice',[l,mid,o,o-n*.051,l-n*.051],Z)
            c.face('Ice',[l-Z*.008,o-Z*.016,mid],n)
    # Recess the surface inside the corner posts.
    for x,n in [(-.38,-X),(4.18,X)]:
        c.face('Plank',[(x,y,z) for y,z in [(-1.26,.424),(1.8,.424),(1.8,2.81),(-1.26,2.81)]],n)
        for y in [-1.211,1.75]:
            c.block('Brace',(x,y,1.613),(.207,.206,2.402),ends=False)
        for z in [.47,2.748]:
            c.beam('Brace',(x,-1.21,z),(x,1.75,z),.126,.113,False)
        if c.tier:
            for j in range(1,15):
                y = -1.26+j*.2
                if n.x>0 and -.45<y<.93: continue
                c.beam('Battens',(x+n.x*.005,y,.524),(x+n.x*.005,y,2.684),.037,.022,False,hide=(-n,))
    for y,n in [(-1.26,-Y),(1.8,Y)]:
        c.face('Plank',[(x,y,z) for x,z in [(-.38,.427),(4.18,.427),(4.18,2.82),(-.38,2.82)]],n,X)
        for z in [.466,2.75]:
            c.beam('Brace',(-.38,y,z),(4.18,y,z),.149,.119,False)
        for j in range(8):
            if n.y<0 and j not in (0,7): continue
            x = .248+.472*j
            c.beam('Battens',(x,y+n.y*.036,.499),(x,y+n.y*.036,2.718 if n.y>0 else 1.182),.083,.084,False,hide=(-n,))
    # Door posts overlap a raised stone threshold, with strap hinges and a thumb latch.
    c.block('Door',(4.255,.24,1.177),(.091,1.066,2.297),hide=(-X,-Z,Z))
    c.block('Pier',(4.285,.24,.039),(.179,1.09,.076),hide=(-X,-Z))
    for y in [-.33,.81]:
        c.block('Red',(4.296,y,1.169),(.177,.134,2.338),ends=False)
    c.beam('Red',(4.298,-.44,2.372),(4.298,.921,2.372),.186,.154,hide=(-X,))
    for z in [.504,1.966]:
        c.beam('Tie iron',(4.319,-.293,z),(4.319,.389,z),.044,.069,hide=(-X,))
        c.block('Tie iron',(4.349,-.271,z),(.061,.051,.127))
        if c.tier:
            for y in [-.184,.305]: c.pin(V((4.336,y,z)),X,.018,.014)
    c.block('Tie iron',(4.313,.651,1.091),(.042,.08,.291),hide=(-X,))
    c.beam('Pin',(4.329,.65,1.121),(4.414,.65,1.121),.041,ends=False)
    c.beam('Pin',(4.412,.472,1.121),(4.412,.672,1.121),.038)
    if c.tier==2:
        for i in range(1,7):
            y = -.283+.142*i
            c.beam('Battens',(4.299,y,.081),(4.299,y,2.31),.017,.019,False,hide=(-X,))

def passage(c):
    for y in (-1.188,1.728):
        p = -1.76*X+y*Y
        d = Y if y<0 else -Y
        c.block('Pier',p+Z*.259,(.48,.48,.518),hide=(-Z,))
        c.block('Ice',p+Z*.519,(.445,.46,.045),hide=(-Z,))
        c.beam('Leg',p+Z*.50,p+Z*2.938,.253,ends=False)
        for a in [X,d]:
            c.beam('Leg',p+Z*2.107,p+a*.717+Z*2.825,.141,.134,False)
        for n in [-d,-X]:
            c.plate(p+n*.14+Z*.632,Z.cross(n),n,.114,.19,.018,solid=c.tier>0)
            c.plate(p+n*.14+Z*2.238,Z.cross(n),n,.084,.151,.018,solid=c.tier>0)
            if c.tier==2:
                for z in [.588,.671,2.208,2.277]: c.pin(p+n*.14+Z*z,n,.021,.019)
        c.beam('Brace',(-2.079,y,2.923),(4.484,y,2.923),.221,.244)
    for x in [-1.76,-.38,4.18]:
        c.beam('Brace',(x,-1.956,3.028),(x,1.997,3.028),.2,.229)
    for y in (-1.967,1.964):
        c.beam('Brace',(-2.239,y,3.036),(4.5,y,3.036),.114,.157)
    for i in range((6,7,8)[c.tier]):
        x = -1.712+5.868*i/(5+c.tier)
        c.beam('Oak',(x,-2.334,3.071),(x,2.334,3.071),.167,.16,hide=(Z,))
    for x,sign in [(-2.327,1),(4.686,-1)]:
        for j in range((3,4,5)[c.tier]):
            y = -1.473+2.946*j/(2+c.tier)
            c.beam('Oak',(x,y,3.075),(x+.678*sign,y,3.075),.165,.156,hide=(Z,))

def hatch(c):
    for i in range(3):
        x = .581+.879*i
        c.face('Sky',[(x,-1.307,1.277),(x+.874,-1.307,1.277),(x+.874,-1.307,2.12),(x,-1.307,2.12)],-Y,uv=QUAD)
    for x in [.568,1.457,2.337,3.232]:
        edge = x<1 or x>3
        c.block('Red' if edge else 'Battens',(x,-1.343,1.848),(.17 if edge else .065,.146 if edge else .092,1.19),ends=False,hide=(Y,))
    for z in [1.31,2.201]:
        c.beam('Brace',(.597,-1.368,z),(3.213,-1.368,z),.112,.067,False,hide=(Y,))
    c.face('Sash',[(.625,-1.416,1.906),(3.175,-1.416,1.906),(3.175,-1.416,2.415),(.625,-1.416,2.415)],-Y,uv=QUAD)
    c.beam('Zinc',(.614,-1.431,1.927),(3.19,-1.431,1.927),.058,.065)
    if c.tier:
        for j in range(1,6):
            z = 1.906+j*.0848
            c.beam('Zinc',(.625,-1.419,z),(3.175,-1.419,z),.024,.014,False,hide=(Y,))
        for x in [.716,1.38,2.33,3.068]:
            c.pin(V((x,-1.456,1.93)),-Y,.017,.01)
    for x in [.636,1.9,3.164]:
        c.block('Leg',(x,-1.38,.949),(.117,.226,.472),ends=False,hide=(Y,))
        c.beam('Oak',(x,-1.428,.803),(x,-1.756,1.183),.103,.122,False)
    c.beam('Sill',(.332,-1.536,1.223),(3.469,-1.536,1.223),.569,.125,hide=(Y,))
    for j in range(3+2*c.tier):
        x = .348+2.73*j/(2+2*c.tier)
        c.face('Ice',[(x,-1.608,1.288),(x+.091,-1.638,1.291),(x+.232,-1.595,1.288),(x+.063,-1.535,1.296)],Z)
    c.beam('Sill',(.344,-1.821,1.207),(3.456,-1.821,1.207),.026,.035,hide=(Y,))
    c.beam('Zinc',(1.9,-1.28,2.473),(1.9,-2.367,2.323),2.936,.055)
    c.beam('Zinc',(.429,-2.366,2.304),(3.371,-2.366,2.304),.062,.049)
    for x in (.432,3.368):
        c.face('Zinc',[(x,-1.354,2.464),(x,-1.354,2.306),(x,-2.354,2.306)],X if x>1 else -X)
    for x in [.487,3.313]:
        c.beam('Tie iron',(x,-1.36,1.619),(x,-2.286,2.301),.034,.037,False)
        c.plate(V((x,-1.432,1.65)),X,-Y,.062,.133,solid=c.tier>0)
    for x in [.473,1.17,1.9,2.63,3.327]:
        c.beam('Pin',(x,-1.28,2.503),(x,-2.369,2.35),.022,.025,hide=(-Z,))
    if c.tier==2:
        for x in (.577,3.222):
            for z in (1.363,1.774,2.141):
                c.pin(V((x,-1.414,z)),-Y,.02,.017)
        for x in (.487,1.168,1.9,2.632,3.313):
            c.pin(V((x,-2.392,2.309)),-Y,.015,.007)

def roof(c):
    M = V((1.179855,0,0))
    L,W = 3.599855,2.40008
    c.block('Brace',M+Z*3.197,(2*L-.077,2*W-.077,.141),hide=(Z,))
    for u,n in SIDES:
        size = L if abs(n.y)>.5 else W
        run = W if abs(n.y)>.5 else L
        p = M+n*(run-.081)
        c.beam('Oak',p-u*(size-.008)+Z*3.224,p+u*(size-.008)+Z*3.224,.148,.171,hide=(-n,Z))
        c.beam('Leg',p-u*(size-.004)+Z*3.3+n*.036,p+u*(size-.004)+Z*3.3+n*.036,.085,.038,hide=(-n,-Z))
        count = (9,10,10)[c.tier]
        def point(t,side):
            return M+n*(run-W*t)+u*((size-W*t)*side)+Z*(3.318+1.507*t)
        for j in range(count):
            a,b = j/count,(j+1)/count
            l,r = point(a,-1),point(a,1)
            dl,dr = point(b,-1),point(b,1)
            rise = Z*(.048 if j==0 else .031)
            shift = (.102 if j%2 else 0)+j*.392
            # Slightly overhung course edges. Shared hip boundaries and a continuous soffit.
            pts = [l+rise,r+rise,dr,dl] if (dl-dr).length>.001 else [l+rise,r+rise,dr]
            c.face('Roof',pts,n*.61+Z,uv=[(p.dot(u)/2.48+shift,.008 if i<2 else .995) for i,p in enumerate(pts)])
            c.face('Sash',[l,r,r+rise,l+rise],n,uv=[(p.dot(u),v) for p,v in zip([l,r,r,l],[.04,.04,.11,.11])])
        c.beam('Sash',point(0,-1)+u*.05-n*.05+Z*.026,point(1,-1)+Z*.032,.101,.039,hide=(-Z,))
    c.beam('Oak',(-.085,0,4.859),(2.445,0,4.859),.199,.063)
    if c.tier:
        c.beam('Ice',(.066,-.027,4.896),(1.155,-.027,4.896),.122,.017,hide=(-Z,))
        c.beam('Ice',(1.409,-.014,4.897),(2.295,-.014,4.897),.131,.019,hide=(-Z,))

def flag(c):
    p = V((-3.44,-1.14,0))
    r = c.tier
    def turned(m,rings,sides):
        prev = None
        for h,radius in rings:
            curr = [p+Z*h+radius*(X*cos(tau*j/sides)+Y*sin(tau*j/sides)) for j in range(sides)]
            if prev:
                for j in range(sides):
                    a,b,x,y = prev[j-1],prev[j],curr[j],curr[j-1]
                    c.face(m,[a,b,x,y] if radius else [a,b,x],(b-a).cross(x-a))
            prev=curr
    turned('Pole',[(.164,.097),(7.214,.08)],(8,12,16)[r])
    turned('Oak',[(7.181,.072),(7.193,.136),(7.247,.136),(7.251,.053),(7.313,.134),(7.44659,0)],(6,8,12)[r])
    for z in [6.291,6.966]:
        turned('Tie iron',[(z-.042,.077),(z-.041,.111),(z+.041,.111),(z+.042,.077)],(6,8,10)[r])
        c.beam('Tie iron',p-X*.217+Z*z,p+X*.067+Z*z,.166,.066)
        for n in [-Y,Y]: c.pin(p-X*.161+n*.08+Z*z,n,.026,.022)
    c.beam('Tie iron',p-X*.17+Z*6.234,p-X*.17+Z*7.012,.037,.056)
    c.plate(p-X*.156-Y*.033+Z*6.622,X,-Y,.079,.732,.065,'Tie iron')
    if r:
        for n in (-Y,Y):
            for z in (6.426,6.807):
                c.pin(p-X*.163+n*.031+Z*z,n,.019,.016)
    def fabric(t,s):
        q = max(0,(t-.799)/.201)
        x = -3.586-1.19371*t+.229*(1-abs(2*s-1))*q
        y = -1.14-.15*t+.103*sin(t*9+s*.72)*sin(pi*t)+.053*t*(s-.5)
        z = 6.174+.873*s+t*(.082-.399*s)+.047*t*sin(t*9+2.2*s)
        return V((x,y,z))
    nx,ny = [(8,2),(11,4),(16,6)][r]
    for j in range(ny):
        for i in range(nx):
            a,b = i/nx,(i+1)/nx
            if i==nx-2: b = .827 if nx==8 else b
            if i==nx-1: a = .827 if nx==8 else a
            uv = [(a,j/ny),(b,j/ny),(b,(j+1)/ny),(a,(j+1)/ny)]
            for n in [-Y,Y]: c.face('Flag',[fabric(*v)+n*.002 for v in uv],n,uv=uv)
    # Compact crowns pick up snow, with short drips over the pole-side stones.
    # Two interleaved rings of rock support the pole. Snow sticks to the upper facets.
    for layer,(number,radius,h,w) in enumerate([(6,.33,0,.294),(4,.176,.271,.244)]):
        for i in range(number):
            a = tau*(i+.31*layer)/number
            center = p+radius*(X*cos(a)+Y*sin(a))+Z*h
            n = (5,6,7)[r]
            height = c.rng.uniform(.31,.389)
            profile = [(0,.86),(.596,1),(.866,.657)] if r else [(0,.949),(.876,.713)]
            rings=[]
            for h0,s in profile:
                row = []
                for j in range(n):
                    angle = tau*j/n+a+.136*h0
                    row.append(center+w*s*c.rng.uniform(.91,1.082)*(X*cos(angle)+Y*sin(angle))+Z*h0*height*c.rng.uniform(.892,1.06))
                rings.append(row)
            for base,top in zip(rings,rings[1:]):
                for j in range(n): c.face('Pier',[base[j-1],base[j],top[j],top[j-1]],base[j]-center)
            cap = center+Z*height*1.108
            if layer or r:
                for j in range(n):
                    l0,l1=top[j-1],top[j]
                    tip=(l0+l1)*.5+((l0+l1)*.5-center-Z*height)*.089-Z*.024
                    c.face('Ice',[l0,l1,tip],tip-center-Z*height)
            for j in range(n):
                c.face('Ice' if j!=i%n else 'Pier',[top[j-1],top[j],cap],Z)

def build(key):
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    paint.cache.clear()
    c = Ranger(TAGS.index(key))
    stats = {}
    for fn in (walls,passage,hatch,roof,flag):
        a = c.count()
        fn(c)
        stats[fn.__name__] = c.count()-a
    limit = int(SPEC['cap']*(1+c.tier*.5))
    print('COUNT',key,c.count(),limit,stats,flush=True)
    assert c.count()<=limit
    c.save(key)


for name in sys.argv[sys.argv.index('--')+1:]:
    build(name)
