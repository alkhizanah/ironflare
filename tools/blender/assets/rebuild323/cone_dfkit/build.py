import sys, json
from pathlib import Path
from math import atan2,tau

import bpy
from mathutils import Vector as V
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as k
import paint

ROOT = Path.home()/'ssd/ironflare/rebuild323'
OUT = ROOT/'dfkit'
SPEC = json.loads((ROOT/'spec.json').read_text())['051']
TAGS = ['051','051-medium','051-high']
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))


class Cone:
    def __init__(self,tier):
        self.tier = tier
        self.verts,self.faces,self.roles,self.uvs = [],[],[],[]
        self.normals = []

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def face(self,m,points,uv,normals):
        start = len(self.verts)
        self.verts.extend(tuple(v) for v in points)
        self.faces.append(tuple(range(start,start+len(points))))
        self.roles.append(m)
        self.uvs.extend(uv)
        self.normals.extend(tuple(v.normalized()) for v in normals)

    def save(self,key):
        me = bpy.data.meshes.new('Cone')
        me.from_pydata(self.verts,[],self.faces)
        me.update()
        obj = bpy.data.objects.new('Construction • cone',me)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        me.uv_layers.new(name='Detail').data.foreach_set('uv',[v for q in self.uvs for v in q])
        for m in sorted(set(self.roles)):
            me.materials.append(paint.material(m))
        for f,m in zip(me.polygons,self.roles):
            f.material_index = me.materials.find(m)
            f.use_smooth = True
        assert not me.validate()
        me.normals_split_custom_set(self.normals)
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


def foot(c):
    # A low broad rubber chamfer. Reduce just the upper four corners at Low.
    layers = [(0,.175,.020,0),(.036,.174,.019,.74),(.055,.157,.014,1)]
    if c.tier==2:
        layers = [(0,.170,.018,0),(.006,.175,.019,.12),(.038,.173,.020,.74),(.055,.156,.016,1)]
    previous = None
    for z,w,k,h in layers:
        square = not c.tier and z==.055
        corners = [(w-k,w),(-w+k,w),(-w,w-k),(-w,-w+k),(-w+k,-w),(w-k,-w),(w,-w+k),(w,w-k)]
        if square:
            corners = [(w,w),(-w,w),(-w,w),(-w,-w),(-w,-w),(w,-w),(w,-w),(w,w)]
        loop = [V((x,y,z)) for x,y in corners]
        if not previous:
            c.face('Pad',loop[::-1],[(.5+v.x*2.7,.5+v.y*2.7) for v in loop[::-1]],[-Z]*8)
        else:
            for i in range(8):
                j = (i+1)%8
                pts = [previous[i],previous[j],loop[j],loop[i]]
                if (loop[j]-loop[i]).length<.0001:
                    pts.pop()
                flat = (pts[1]-pts[0]).cross(Z).normalized()
                left = (previous[i]-previous[i-1]).cross(Z).normalized()
                right = (previous[(j+1)%8]-previous[j]).cross(Z).normalized()
                norms = []
                for idx in range(len(pts)):
                    blend = .17 if i%2==0 else .55
                    n = flat.lerp(left if idx in (0,3) else right,blend)
                    rz = prev_h if idx<2 else h
                    norms.append(n+Z*(-.29 if rz==0 else .18 if rz<.7 else .49 if rz<1 else 2.32))
                u0 = i//2+.865*(i%2)
                u1 = (i+1)//2+.865*((i+1)%2)
                c.face('Edge',pts,[(u0,prev_h),(u1,prev_h),(u1,h),(u0,h)][:len(pts)],norms)
        previous,prev_h = loop,h
    top = [p for i,p in enumerate(previous) if i%2==0 or not square]
    c.face('Pad',top,[(.5+p.x*2.84,.5+p.y*2.84) for p in top],[Z]*len(top))


def body(c):
    # DFKit lathe, ascending over the tip then turning down inside the bore.
    # Radial normals keep the sleeve and body continuous across the rear lap.
    seg = (9,12,13)[c.tier]
    profile = [(.130,.054),(.0975,.290),(.071,.495),(.039,.744)]
    profile += [(.031,.75)] if not c.tier else [(.034,.75),(.0296,.7494)]
    if c.tier==2:
        profile += [(.028,.7477)]
    profile += [(0,.659)]
    lathe = k.lathe('Rotomold',profile,segments=seg)
    rings = []
    for radius,z in profile:
        loop = [v.co.copy() for v in lathe.data.vertices if abs(v.co.z-z)<.00001]
        loop.sort(key=lambda p: atan2(p.y,p.x)%tau)
        assert len(loop)==(seg if radius else 1)
        rings.append(loop)
    bpy.data.objects.remove(lathe,do_unlink=True)
    for row,(a,b) in enumerate(zip(rings,rings[1:])):
        bore = len(b)==1
        role = 'Bore' if bore or row==5 else 'Pearl' if row==1 else 'PVC'
        for i,p in enumerate(a):
            j = (i+1)%seg
            pts = [p,a[j],b[0]] if bore else [p,a[j],b[j],b[i]]
            u0,u1 = i/seg,(i+1)/seg
            if bore:
                uv = [(u0,.98),(u1,.98),((u0+u1)/2,.02)]
                normals = [V((-q.x,-q.y,.012)) for q in pts[:2]]+[Z]
            else:
                def normal(v,index):
                    r = V((v.x,v.y,0)).normalized()
                    if index<3:
                        return r+Z*(.04 if not index else .127)
                    if index==3:
                        return r+Z*.40
                    if index==4:
                        return Z+r*.16
                    return Z*1.6-r if index==5 else Z*.16-r
                normals = [normal(q,row+(k>1)) for k,q in enumerate(pts)]
                def height(v):
                    return .005+.99*((v.z-.29)/.205 if role=='Pearl' else (v.z-.054)/.696)
                uv = [(u0,height(p)),(u1,height(p)),(u1,height(b[j])),(u0,height(b[i]))]
            c.face(role,pts,uv,normals)


def build(key):
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    paint.cache.clear()
    c = Cone(TAGS.index(key))
    stats = {}
    for fn in (foot,body):
        a = c.count()
        fn(c)
        stats[fn.__name__] = c.count()-a
    limit = 120 if not c.tier else int(SPEC['cap']*(1+c.tier*.5))
    print('COUNT',key,c.count(),limit,stats,flush=True)
    assert c.count()<=limit
    c.save(key)


for name in sys.argv[sys.argv.index('--')+1:]:
    build(name)
