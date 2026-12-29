import sys, json
from pathlib import Path
from math import cos,sin,tau,pi
from random import Random
import bpy
from mathutils import Vector as V, Matrix
from mathutils.geometry import tessellate_polygon
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as k
import paint

ROOT = Path.home()/'ssd/ironflare/rebuild323'
OUT = ROOT/'dfkit'
SPEC = json.loads((ROOT/'spec.json').read_text())['052']
TAGS = ['052','052-medium','052-high']
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
SIDES = [(X,-Y),(Y,X),(-X,Y),(-Y,-X)]
QUAD = [(.003,.003),(.997,.003),(.997,.997),(.003,.997)]


class Core:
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

    def save(self,key):
        me = bpy.data.meshes.new('Core')
        me.from_pydata(self.verts,[],self.faces)
        me.update()
        obj = bpy.data.objects.new('Construction • core',me)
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


def socket_face(c,axis):
    sign=axis.y
    role = 'Plywood face' if sign<0 else 'Fair face'
    def pt(x,z,d=0):
        return V((x,sign*(.15-d),z))
    def uv(q):
        return (.006+.988*(q.x+2)/4,.005+.99*(q.z/6.4))
    def poly(cx,h,r,count):
        rot = .19*sin(cx*7+h*3)+.051
        return [pt(cx+r*cos(tau*j/count+rot),h-r*sin(tau*j/count+rot)) for j in range(count)]
    def socket_uv(t,r):
        return (.5+.49*cos(t)*r,.5-.49*sin(t)*r)
    loops = [[pt(-2,0),pt(2,0),pt(2,6.4),pt(-2,6.4)]]
    segments = (6,9,8)[c.tier]
    for section in (-1.498,-.499,.499,1.498):
        for dx,h in ((-.2495,.7),(.2495,2.4),(-.2495,4.01),(.2495,5.71)):
            cx = section+dx
            r = .056 if c.tier==0 else .053
            outer = poly(cx,h,r,segments)
            loops.append(outer)
            if c.tier==2:
                mid = [p-axis*.023 for p in poly(cx,h,.041,segments)]
                for i in range(segments):
                    indices = [i-1,i,i,i-1]
                    q = [outer[i-1],outer[i],mid[i],mid[i-1]]
                    coords = [socket_uv(tau*j/segments,r0) for j,r0 in zip(indices,(1,1,.72,.72))]
                    c.face('Socket',q,pt(cx,h)-q[1]+axis*.015,uv=coords)
                c.face('Socket',mid,axis,uv=[socket_uv(tau*j/segments,.72) for j in range(segments)])
            else:
                center = pt(cx,h,.036)
                for i in range(segments):
                    c.face('Socket',[outer[i-1],outer[i],center],axis,
                           uv=[socket_uv(tau*j/segments,1) for j in (i-1,i)]+[(.5,.5)])
    # Triangulate a single continuous face around the actual staggered apertures.
    flat = [[V((p.x,p.z,0)) for p in loop] for loop in loops]
    triangles = tessellate_polygon(flat)
    verts = [p for loop in loops for p in loop]
    assert len(triangles)==16*(segments+2)+2,len(triangles)
    area = 0.
    for tri in triangles:
        points = [verts[i] for i in tri]
        a,b,d = points
        area += (b-a).cross(d-a).length*.5
        c.face(role,points,axis,uv=[uv(p) for p in points])
    expected = 25.6-16*segments*r*r*sin(tau/segments)*.5
    assert abs(area-expected)<.00005,(area,expected)


def wall(c):
    socket_face(c,-Y)
    socket_face(c,Y)
    for side in (-1,1):
        x = 2*side
        pts = [(x,-.15,0),(x,.15,0),(x,.15,6.4),(x,-.15,6.4)]
        c.face('Arris',pts,X*side,uv=QUAD)
        z = 0 if side<0 else 6.4
        c.face('Crown',[(-2,-.15,z),(2,-.15,z),(2,.15,z),(-2,.15,z)],Z*side,grain=X)


def anchors(c):
    for normal in (-Y,Y):
        for x in (-1.498,0,1.498):
            root = X*x+normal*.15+Z*3.11
            base = [root+X*(i*.14)+Z*(j*.09) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
            top = [p+normal*(.008 if i<2 or c.tier else 0) for i,p in enumerate(base)]
            c.face('Ochre',top,normal,uv=QUAD)
            for i,n in enumerate((-X,-Z,X,Z)):
                ring = [base[i-1],base[i]]
                if (top[i]-base[i]).length>.001:
                    ring.append(top[i])
                if (top[i-1]-base[i-1]).length>.001:
                    ring.append(top[i-1])
                if len(ring)>2:
                    c.face('Oxide',ring,n)


def steel(c):
    # Preserve each measured projection, including the taller far starter.
    for side,heights in [
            (-1,(.523,.579,.543,.584,.589,.521,.602,.538,.559)),
            ( 1,(.569,.546,.523,.596,.546,.615,.614,.560,.631994))]:
        for i,h in enumerate(heights):
            z=6+h
            x,y=(i-4)*.45425,.08*side
            if c.tier:
                c.beam('Oxide',(x,y,6.392),(x,y,z),.033,.033,hide=(-Z,))
            else:
                a = [V((x+.021*cos(tau*j/3),y+.021*sin(tau*j/3),6.397)) for j in range(3)]
                b = [V((p.x,p.y,z)) for p in a]
                for j in range(3):
                    n = ((a[j-1]+a[j])*.5-V((x,y,6.397))).normalized()
                    c.face('Oxide',[a[j-1],a[j],b[j],b[j-1]],n)
                c.face('Oxide',b,Z)
        c.beam('Oxide',(-1.877,.08*side,6.5),(1.877,.08*side,6.5),.022,.022)


def build(key):
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    paint.cache.clear()
    c = Core(TAGS.index(key))
    stats = {}
    for fn in (wall,anchors,steel):
        a = c.count()
        fn(c)
        stats[fn.__name__] = c.count()-a
    limit = 652 if not c.tier else int(SPEC['cap']*(1+c.tier*.5))
    print('COUNT',key,c.count(),limit,stats,flush=True)
    assert c.count()<=limit
    c.save(key)


for name in sys.argv[sys.argv.index('--')+1:]:
    build(name)
