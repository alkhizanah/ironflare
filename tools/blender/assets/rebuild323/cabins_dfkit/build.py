import sys, json
from pathlib import Path
from math import cos,sin,tau,pi
from random import Random
import bpy
from mathutils import Vector as V, Matrix
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as k
import paint

ROOT = Path.home()/'ssd/ironflare/rebuild323'
OUT = ROOT/'dfkit'
SPEC = json.loads((ROOT/'spec.json').read_text())['050']
TAGS = ['050','050-medium','050-high']
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
SIDES = [(X,-Y),(Y,X),(-X,Y),(-Y,-X)]
QUAD = [(.003,.003),(.997,.003),(.997,.997),(.003,.997)]


class Cabins:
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
            if top and n.z>.92:
                role = top
            self.face(role,[ob.data.vertices[j].co for j in f.vertices],n,d,
                      seed=seed)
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
        me = bpy.data.meshes.new('Cabins')
        me.from_pydata(self.verts,[],self.faces)
        me.update()
        obj = bpy.data.objects.new('Construction • cabins',me)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        me.uv_layers.new(name='Detail').data.foreach_set('uv',[v for q in self.uvs for v in q])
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


def opening(c,p,n,w,h,door=False,lite=False,divide=False):
    # Extruded returns descend from the outside lip to a separate compression seal.
    u = Z.cross(n)
    def loop(offset,depth):
        return [p + u*(w*.5-offset)*i + Z*(h*.5-offset)*j + n*depth
                for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    prev_of = prev_d = 0
    last = loop(0,0)
    skin = 'Jamb' if door or lite else 'Profile'
    rim = .046 if door else .018 if lite else .071
    border = .045 if lite else .08
    bands = [(0,border,skin),(rim,border,skin),(rim+.017,.036,'Rubber')]
    if c.tier:
        bands = [(0,border-.014,skin),(.013,border,skin),(rim,border,skin),
                 (rim+.008,.048,'Rubber'),(rim+.02,.036,'Rubber')]
    if c.tier==2:
        bands[2:3] = [(rim-.009,border,skin),(rim,border-.01,skin),(rim,.052,skin)]
    for of,d,m in bands:
        ring = loop(of,d)
        for i,axis in enumerate((-u,-Z,u,Z)):
            normal = n*(of-prev_of)+axis*(d-prev_d)
            c.face(m,[last[i-1],last[i],ring[i],ring[i-1]],normal)
        prev_of,prev_d,last = of,d,ring
    c.face('Door' if door else 'Glass',last,n,uv=QUAD)
    if divide:
        c.beam('Profile',p+Z*(rim-h*.5)+n*.059,p+Z*(h*.5-rim)+n*.059,.053,.055,ends=False)
    if not door and not lite:
        c.block('Profile',p-Z*(h*.5-.018)+n*.045,(w+.069,.08988,.056),hide=(-n,))
    if door:
        opening(c,p+n*.036+Z*.534,n,.48,.5,lite=True)
        q = p+n*.05+u*.408-Z*.081
        c.block('Zinc',q,(.062,.045,.207),hide=(-n,))
        c.block('Pin',q+n*.048+Z*.03-u*.055,(.156,.06,.034))
        if c.tier:
            for s in (-1,1):
                for j in (-.86,.87):
                    c.block('Zinc',p+u*.511*s+Z*j+n*.088,(.028,.035,.114),ends=False)
            c.pin(q+n*.021-Z*.042,n,.019,.009)


def modules(c):
    for x,z in [(0,0),(4.1,0),(8.2,0),(2.05,3.4),(6.15,3.4)]:
        base = V((x,1,z))
        c.block('Tie iron',base+Z*.08,(3.96,5.98,.16))
        for u,n in SIDES:
            half = 1.92 if u.x else 2.92
            center = base + n*(4.84-half)
            pts = [center+u*half*i+Z*h for i,h in [(-1,.16),(1,.16),(1,3.17),(-1,3.17)]]
            c.face('Cladding',pts,n,uv=[((p-center).dot(u)/1.86+.25,(p.z-z-.16)/3.01) for p in pts])
            if n.x and (c.tier or (x in (0,2.05) and n.x<0) or (x in (8.2,6.15) and n.x>0)):
                for j in range(-3,3):
                    b = center+u*(j+.5)*.93
                    for m,low,high in [('Door',.16,.915),('Profile',.915,3.16)]:
                        c.beam(m,b+Z*low,b+Z*high,.033,.026,hide=(-n,),ends=False)
            if n.y:
                if n.y<0:
                    opening(c,center-X*1.105+Z*1.815,n,1.23,1.16,divide=True)
                    opening(c,center+X*.26+Z*1.29,n,1.12,2.26,door=True)
                    opening(c,center+X*1.36+Z*1.815,n,.695,1.16)
                else:
                    for side in (-1,1):
                        opening(c,center+X*(.88*side)+Z*1.82,n,1.19,1.15)
            if c.tier==2:
                h = half+.071
                p = center+n*.066+Z*3.275
                c.beam('Fold',p-u*h,p+u*h,.025,.035,ends=False,hide=(-n,))
        for i in (-1,1):
            for j in (-1,1):
                p = base+X*1.9*i+Y*2.9*j
                c.beam('Tie iron',p+Z*.16,p+Z*3.16,.16,ends=False)
                for h in (.21,3.08):
                    c.plate(p+Z*h+Y*.083*j,X,Y*j,.137,.121,solid=False)
                    if c.tier==2:
                        c.plate(p+Z*h+X*.089*i,Y,X*i,.124,.121,.012)
                if z==0:
                    c.block('Zinc',p+Z*.033,(.239,.217,.066))
                else:
                    c.block('Tie iron',p,(.19,.189,.064),ends=False)
        c.block('Roof',base+Z*3.24,(3.962,5.98,.18),hide=(Z,))
        c.block('Fold',base+Z*3.357,(3.977,6,.066),top='Roof')



def foot(c,x,y,w,h,bottom=0):
    c.block('Zinc',(x,y,(.064+bottom)/2),(w,h,.064-bottom))
    if c.tier:
        c.block('Tie iron',(x,y,.094),(w*.74,h*.72,.06),ends=False)
    if c.tier==2:
        for i in (-1,1):
            for j in (-1,1):
                c.block('Pin',(x+w*.388*i,y+h*.38*j,.089),(.036,.036,.05),hide=(-Z,))


def platform(c):
    c.block('Deck',(4.1,-2.91,3.37),(12.3,1.785,.06))
    for y in (-3.704,-2.082):
        c.beam('Tie iron',(-2.05,y,3.228),(10.25,y,3.228),.151,.228)
        for h in (3.117,3.327):
            c.beam('Zinc',(-2.05,y,h),(10.25,y,h),.201,.041)
    for i in range(9):
        x = -1.974+i*1.5185
        c.beam('Tie iron',(x,-3.7,3.224),(x,-2.05,3.224),.151,.212,ends=False)
        if c.tier:
            c.beam('Zinc',(x,-3.7,3.121),(x,-2.05,3.121),.183,.031,ends=False,hide=(Z,))
    for x in (-2,2,6,10.2):
        foot(c,x,-3.69,.26,.312)
        if c.tier:
            for sign in (1,-1):
                if -1.99 < x+sign*.51 < 10.24:
                    c.beam('Tie iron',(x,-3.69,2.754),(x+sign*.502,-3.69,3.156),.075,.074,ends=False)
        c.beam('Tie iron',(x,-3.69,.06),(x,-3.69,3.13),.14,ends=False)
        c.block('Zinc',(x,-3.69,3.061),(.235,.236,.086),ends=False)
        c.plate(V((x,-3.825,3.23)),X,-Y,.246,.281,.059)
        if c.tier==2:
            for h in (3.162,3.292):
                for dx in (-.067,.067):
                    c.pin(V((x+dx,-3.825,h)),-Y,.026,.025)


def stairs(c):
    # Both channels run behind the nosings and land on ground and header shoes.
    for y in (-3.73,-2.1):
        foot(c,-9.13492,y,.352,.246,-.08706069)
        c.block('Tie iron',(-9.133,y,.125),(.21,.137,.138))
        a,b = V((-9.25,y,.066)),V((-2.027,y,3.285))
        c.beam('Zinc',a,b,.115,.251)
        for j in (-1,1):
            c.beam('Tie iron',a+Z*.117*j,b+Z*.117*j,.149,.036)
        for x,z in ((-9.135,.13),(-2.047,3.233)):
            c.plate(V((x,y-.083,z)),X,-Y,.197,.202)
            if c.tier:
                c.plate(V((x,y+.082,z)),X,Y,.19,.202)
        x = -5.255
        foot(c,x,y,.342,.242)
        c.beam('Tie iron',(x,y,.056),(x,y,1.779),.13,ends=False)
        c.plate(V((x,y-.088,1.823)),X,-Y,.211,.201)
        if c.tier:
            c.block('Zinc',(x,y,1.677),(.198,.183,.068),ends=False)
    for i in range(18):
        x = -9.25+i*.4
        h = 3.4*(i+1)/18
        c.block('Zinc',(x+.201,-2.915,h-.04),(.395,1.555,.08),top='Deck')
        if c.tier:
            c.beam('Zinc',(x,-3.69,h-.006),(x,-2.14,h-.006),.038,.027,ends=False)
        if c.tier==2:
            c.beam('Tie iron',(x+.03,-3.687,h-.061),(x+.03,-2.138,h-.061),.04,.092,ends=False)
    c.block('Tie iron',(-2.045,-2.916,3.217),(.156,1.731,.244))
    for y in (-3.722,-2.11):
        c.plate(V((-2.144,y,3.218)),Y,-X,.237,.261)


def tube(c,a,b,w,h=None):
    if h and h!=w:
        c.beam('Paint',a,b,w,h)
        return
    a,b = V(a),V(b)
    axis = (b-a).normalized()
    u = (Y if abs(axis.z)>.97 else Z).cross(axis).normalized()
    v = axis.cross(u)
    seg = (6,8,12)[c.tier]
    ring = [(u*cos(tau*j/seg)+v*sin(tau*j/seg))*w*.5 for j in range(seg)]
    for i,r in enumerate(ring):
        s = ring[i-1]
        c.face('Paint',[a+r,a+s,b+s,b+r],r+s,axis)
    c.face('Paint',[a+r for r in ring],-axis)
    c.face('Paint',[b+r for r in ring],axis)


def rails(c):
    y = -3.82
    for i in range(7):
        x = -2.05+2.05*i
        tube(c,(x,y,3.298),(x,y,4.492),.06988)
        c.block('Paint',(x,-3.79,3.477),(.105,.125,.165),ends=False)
        if i%2:
            c.plate(V((x,-3.829,3.224)),X,-Y,.188,.231,.06)
    for h,w in [(4.472,.06988),(3.948,.049),(3.475,.039)]:
        tube(c,(-2.06,y,h),(10.25,y,h),w,.151 if h<3.5 else w)
        tube(c,(10.25,y,h),(10.25,-1.995,h),w,.151 if h<3.5 else w)
    tube(c,(10.25,-2.026,3.335),(10.25,-2.026,4.49),.06988)
    for h,w in [(4.472,.06988),(3.948,.049)]:
        tube(c,(-9.223,y,h-3.285),(-2.05,y,h),w)
    for i in range(3):
        x = -9.223+2.391*i
        z = .117+1.095*i
        tube(c,(x,y,z),(x,y,z+1.08),.06988)
        c.block('Paint',(x,-3.8,z+.022),(.092,.103,.125))
        if c.tier:
            c.plate(V((x,-3.845,z)),X,-Y,.115,.127,.069)


def build(key):
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    paint.cache.clear()
    c = Cabins(TAGS.index(key))
    stats = {}
    for fn in (modules,platform,stairs,rails):
        a = c.count()
        fn(c)
        stats[fn.__name__] = c.count()-a
    limit = 3830 if not c.tier else int(SPEC['cap']*(1+c.tier*.5))
    print('COUNT',key,c.count(),limit,stats,flush=True)
    assert c.count()<=limit
    c.save(key)


for name in sys.argv[sys.argv.index('--')+1:]:
    build(name)
