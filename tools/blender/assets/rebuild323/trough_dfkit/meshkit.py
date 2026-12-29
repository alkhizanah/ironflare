"""DFKit mesh and export helpers for independently staged, textured props."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
from random import Random
from math import pi, cos, sin, tau
import json

import bpy
from mathutils import Matrix, Vector as V

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent/'alpine_dfkit'),str(HERE.parents[2]/'kit')]
import dfkit as k


ROOT = Path('/home/siduck/ssd/ironflare/rebuild323')
OUT = ROOT/'dfkit'
SPECS = json.loads((ROOT/'spec.json').read_text())
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
class Mesh:
    def __init__(self,tier,stem,paint):
        self.paint,self.spec = paint,SPECS[stem]
        self.tier = tier
        self.verts,self.faces,self.uvs,self.roles,self.smooth = [],[],[],[],[]
        self.weld = {}
        self.stats = {}

    def face(self,m,pts,n,grain=Z,uv=None,group=None,seed=0):
        pts = list(map(V,pts))
        n = V(n).normalized()
        if uv is None:
            t = V(grain).normalized()
            if abs(n.dot(t))>.98:
                t = X if abs(n.x)<.7 else Y
            b = n.cross(t).normalized()
            t = b.cross(n).normalized()
            scale = self.paint.swatch[m][2]
            uv = [(p.dot(b)/scale+seed,p.dot(t)/scale+seed*.617) for p in pts]
            if m=='Reflection':
                bounds = [(min(q[j] for q in uv),max(q[j] for q in uv)) for j in range(2)]
                uv = [tuple(.014+.972*(q[j]-a)/max(b-a,1e-7) for j,(a,b) in enumerate(bounds)) for q in uv]
        if (pts[1]-pts[0]).cross(pts[2]-pts[0]).dot(n)<0:
            pts.reverse()
            uv = uv[::-1]
        face = []
        for p in pts:
            key = (group,tuple(p))
            if group is None or key not in self.weld:
                self.weld[key] = len(self.verts)
                self.verts.append(tuple(p))
            face.append(self.weld[key])
        self.faces.append(face)
        self.uvs.extend(uv)
        self.roles.append(m)
        self.smooth.append(group is not None)

    def part(self,ob,m,grain,hide=(),seed=0):
        ob.data.update()
        for f in ob.data.polygons:
            if any(f.normal.dot(axis)>.997 for axis in hide):
                continue
            pts = [ob.data.vertices[i].co for i in f.vertices]
            self.face(m,pts,f.normal,grain,seed=seed)
        bpy.data.objects.remove(ob,do_unlink=True)

    def box(self,m,at,d,grain=None,hide=(),taper=(1,1),seed=0):
        ob = k.box(m,d,(at[0],at[1],at[2]-d[2]*.5),taper=taper)
        self.part(ob,m,grain if grain is not None else (X,Y,Z)[max(range(3),key=d.__getitem__)],hide,seed)

    def beam(self,m,a,b,w,d=None,ends=True,seed=0):
        v = V(b)-V(a)
        ob = k.box(m,(w,d or w,v.length))
        ob.data.transform(Matrix.Translation(a) @ Z.rotation_difference(v.normalized()).to_matrix().to_4x4())
        self.part(ob,m,v,() if ends else (v.normalized(),-v.normalized()),seed)

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def save(self,name):
        mesh = bpy.data.meshes.new(self.spec['asset'])
        mesh.from_pydata(self.verts,[],self.faces)
        mesh.update()
        ob = bpy.data.objects.new(self.spec['asset'],mesh)
        bpy.context.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        layer = mesh.uv_layers.new(name='Baked')
        layer.data.foreach_set('uv',[p for uv in self.uvs for p in uv])
        for key in sorted(set(self.roles)):
            mesh.materials.append(self.paint.material(key))
        for poly,key,smooth in zip(mesh.polygons,self.roles,self.smooth):
            poly.material_index = mesh.materials.find(key)
            poly.use_smooth = smooth
        assert not mesh.validate()
        if hasattr(self.paint,'finish'):
            self.paint.finish(mesh,self)
        for j in range(3):
            lo,hi = min(v.co[j] for v in mesh.vertices),max(v.co[j] for v in mesh.vertices)
            assert abs(lo-self.spec['lo'][j])<.002 and abs(hi-self.spec['hi'][j])<.002,(lo,hi)
        print('BUILD',name,self.count(),'triangles',self.stats,flush=True)
        bpy.context.scene['recipe'] = self.spec['asset']
        bpy.context.scene['triangles'] = self.count()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',
                                  export_image_format='AUTO' if getattr(self.paint,'cutout',False) else 'JPEG',export_jpeg_quality=93,
                                  export_animations=False,export_yup=True)



def generate(stem,paint,functions,caps):
    for label in sys.argv[sys.argv.index('--')+1:]:
        tier = [stem,stem+'-medium',stem+'-high'].index(label)
        k.lpm.reset()
        bpy.context.preferences.filepaths.save_version = 0
        bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
        if hasattr(paint,'cache'):
            paint.cache.clear()
        m = Mesh(tier,stem,paint)
        for fn in functions:
            start = m.count()
            fn(m)
            m.stats[fn.__name__] = m.count()-start
        assert m.count()<=caps[tier],(m.count(),caps[tier],m.stats)
        m.save(label)
