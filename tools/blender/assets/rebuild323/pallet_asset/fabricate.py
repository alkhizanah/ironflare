"""Small UV-aware fabrication helpers for isolated Asset Studio scenes."""
from pathlib import Path
import math, sys, json, os
from math import pi,sin,cos,tau
import bpy
from mathutils import Vector as V
X,Y,Z=map(V,[(1,0,0),(0,1,0),(0,0,1)])
S=(-1,1)
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
RECT=((.003,.003),(.997,.003),(.997,.997),(.003,.997))
def basis(d):
    i=(Y if abs(d.y)<.92 else Z).cross(d).normalized()
    return i,d.cross(i)
class Model:
    def __init__(self,id,t):
        self.id=id
        self.t=t
        self.key=(id,id+'-medium',id+'-high')[t]
        self.folder=Path(os.environ['TMPDIR'])/('bas-'+id+'-asset')
        self.p=[];self.f=[];self.n=[];self.m=[];self.uv=[];self.map={}
    def index(self,v):
        j=tuple(v)
        if j not in self.map:
            self.map[j]=len(self.p)
            self.p.append(j)
        return self.map[j]
    def face(self,v,m,uv=None,normal=None):
        v=list(map(V,v))
        if uv is None:
            n=(v[1]-v[0]).cross(v[2]-v[0]).normalized()
            i,j=basis(n)
            uv=[(.091+i.dot(a)/1.04,.362+j.dot(a)/1.04) for a in v]
        self.f.append([self.index(a) for a in v]);self.uv+=list(uv);self.m.append(m)
        self.n+=normal if normal is not None else [None]*len(v)
    def panel(self,v,m,out,uv=RECT):
        a,b,c=map(V,v[:3])
        if (b-a).cross(c-a).dot(out)<0:v=v[::-1];uv=uv[::-1]
        self.face(v,m,uv)
    def beam(self,a,b,w,d,m,cut=0,caps=True,up=Z):
        a,b=V(a),V(b)
        k=(b-a).normalized()
        i=up.cross(k).normalized()
        if i.length<.01:i,j=basis(k)
        else:j=k.cross(i)
        x=w/2;y=d/2
        xy=[(-x,-y),(x,-y),(x,y),(-x,y)]
        if cut:
            r=cut
            xy=[(-x+r,-y),(x-r,-y),(x,-y+r),(x,y-r),(x-r,y),(-x+r,y),(-x,y-r),(-x,-y+r)]
        uvlen=(b-a).length
        l=[a+i*u+j*v for u,v in xy];h=[b+i*u+j*v for u,v in xy]
        for q in range(len(xy)):
            r=max((l[q]-l[q-1]).length,.03)
            z=max(1,round(uvlen/r*.23))
            self.face([l[q-1],l[q],h[q],h[q-1]],m,[(0,0),(1,0),(1,z),(0,z)])
        if caps:self.face(l[::-1],m);self.face(h,m)
    def box(self,x,y,z,w,d,h,m,cut=0,caps=True):
        if w>=max(d,h):self.beam((x-w/2,y,z),(x+w/2,y,z),d,h,m,cut,caps)
        elif d>h:self.beam((x,y-d/2,z),(x,y+d/2,z),w,h,m,cut,caps)
        else:self.beam((x,y,z-h/2),(x,y,z+h/2),w,d,m,cut,caps)
    def cyl(self,a,b,r,m,n=8,caps=True,r2=None,flat=False,phase=0):
        a,b=V(a),V(b);k=(b-a).normalized()
        i,j=basis(k)
        ring=[i*cos(l*tau/n+phase)+j*sin(l*tau/n+phase) for l in range(n)]
        l=[a+q*r for q in ring];h=[b+q*(r if r2 is None else r2) for q in ring]
        repeat=max(1,round((b-a).length/(6*r)))
        for q in range(n):
            u,v=q/n,(q+1)/n
            self.face([l[q-1],l[q],h[q],h[q-1]],m,[(u,0),(v,0),(v,repeat),(u,repeat)],None if flat else [ring[q-1],ring[q],ring[q],ring[q-1]])
        if caps:self.face(l[::-1],m);self.face(h,m)
    def triangles(self):return sum(len(f)-2 for f in self.f)
    def save(self,label,properties={}):
        spec=json.loads((ROOT/'spec.json').read_text())[self.id]
        n=self.triangles();cap=int(spec['cap']*(1+self.t*.5))
        lo,hi=([fn(x) for x in zip(*self.p)] for fn in (min,max))
        print('BUDGET',self.key,n,cap,lo,hi,flush=True)
        assert n<=cap and max(abs(v-w) for v,w in zip(lo+hi,spec['lo']+spec['hi']))<.0019
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        mesh=bpy.data.meshes.new(label);mesh.from_pydata(self.p,[],self.f);mesh.update()
        assert not mesh.validate(verbose=True)
        obj=bpy.data.objects.new(label,mesh);bpy.context.scene.collection.objects.link(obj)
        uv=mesh.uv_layers.new(name='UVMap')
        for l,p in zip(uv.data,self.uv):l.uv=p
        mats={}
        for name in sorted(set(self.m)):
            rough,metal=properties.get(name,(.72,.0))
            mat=bpy.data.materials.new(label+' | '+name);mat.use_nodes=True
            tr=mat.node_tree;bs=tr.nodes['Principled BSDF']
            bs.inputs['Roughness'].default_value=rough
            bs.inputs['Metallic'].default_value=metal
            bs.inputs['Specular IOR Level'].default_value=.21
            pic=tr.nodes.new('ShaderNodeTexImage')
            pic.location=(-480,260)
            pic.image=bpy.data.images.load(str(self.folder/(name+'.jpg')));pic.image.pack()
            tr.links.new(pic.outputs['Color'],bs.inputs['Base Color'])
            mats[name]=len(mesh.materials);mesh.materials.append(mat)
        normals=[]
        for f,name in zip(mesh.polygons,self.m):
            f.material_index=mats[name];f.use_smooth=True
            for l in f.loop_indices:normals.append(f.normal.copy() if self.n[l] is None else self.n[l])
        mesh.normals_split_custom_set(normals);mesh.update()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(self.key+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(self.key+'.glb')),export_format='GLB',export_animations=False,export_image_format='AUTO')
def run(id,build):
    for key in sys.argv[sys.argv.index('--')+1:]:
        build(Model(id,[id,id+'-medium',id+'-high'].index(key)))

