"""Plant construction in Blender Studio. Coordinates in metres, Z-up."""
import json
from pathlib import Path
from math import cos,sin,pi,tau
from random import uniform as R, choice, seed
from mathutils import Vector as V, Quaternion
from studio.ops import materials, scene
from collections import defaultdict

spec=json.loads((Path(base)/'spec.json').read_text())[subject]
atlas=json.loads((Path(work)/(subject+'.json')).read_text())
seed(int(subject)+500)
Z=V((0,0,1))
def D(a):
    return V((cos(a),sin(a),0))

def P(x,y,z):
    return V((x,y,z))

def material(name,cutout):
    m=materials.build_material(name,'paper',overrides={
        'Roughness':.8,'Specular IOR Level':.145})[0]
    t=m.node_tree
    bs=t.nodes['Principled BSDF']
    tex=t.nodes.new('ShaderNodeTexImage')
    tex.location=(-680,230)
    tex.image=bpy.data.images.load(str(Path(work)/(subject+'.png')),check_existing=True)
    if not tex.image.packed_file:tex.image.pack()
    t.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    if cutout:
        mask=t.nodes.new('ShaderNodeMath')
        mask.operation='GREATER_THAN'
        mask.inputs[1].default_value=.43
        mask.location=(-365,-125)
        t.links.new(tex.outputs['Alpha'],mask.inputs[0])
        t.links.new(mask.outputs[0],bs.inputs['Alpha'])
    return m

class Surface:
    def __init__(self):
        self.verts=[]
        self.faces=[]
        self.texcoords=[]
        self.smooth=[]
    def face(self,pts,key,uv=None,smooth=False):
        start=len(self.verts)
        self.verts.extend(pts)
        self.faces.append(tuple(range(start,len(self.verts))))
        self.smooth.append(smooth)
        x,y,w,h=atlas[key]
        uv=uv or [(0,0),(1,0),(1,1),(0,1)][:len(pts)]
        self.texcoords.extend((x+u*w,y+v*h) for u,v in uv)
    def emit(self,name,cutout):
        if not self.faces:return
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts,[],self.faces)
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        mesh.materials.append(material(name,cutout))
        uv=mesh.uv_layers.new()
        for i,p in enumerate(self.texcoords):uv.data[i].uv=p
        for f,s in zip(mesh.polygons,self.smooth):f.use_smooth=s
        # Weld coincident construction rings while preserving per-corner UVs.
        bm=bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001)
        bm.to_mesh(mesh)
        mesh.update()
        bm.free()

leaves=Surface()
wood=Surface()

def ribbon(rows,key):
    for (A,U,u),(B,W,v) in zip(rows,rows[1:]):
        leaves.face([A+U,A-U,B-W,B+W],key,
                    [(1,u),(0,u),(0,v),(1,v)],True)

def fern():
    # Arching basal rosette, successive cohorts become more erect toward the crown.
    for j in range(15):
        ring=0 if j<7 else 1 if j<12 else 2
        a=(j*[tau/7,tau/5,tau/3][ring])+[.14,.62,1.25][ring]+R(-.21,.21)
        f,x=D(a),D(a+pi/2)
        reach=[.85,.60,.29][ring]*R(.85,1.11)
        height=[.145,.43,.666][ring]*R(.72,1.13)
        lift=[.29,.221,.101][ring]*R(.87,1.19)
        tilt=R(-.55,.55)
        bend=R(-.14,.14)
        girth=[.124,.143,.093][ring]*R(.85,1.08)
        rows=[]
        n=5 if j<4 else 4
        for i in range(n+1):
            t=i/n
            mid=f*(.032+reach*t**1.27)+x*(bend*t*t)+Z*(t*height+4*t*(1-t)*lift)
            tangent=f*(1.27*reach*max(.01,t)**.27)+x*(2*bend*t)+Z*(height+4*(1-2*t)*lift)
            roll=tilt*(.2+t)+.15*sin(4*t+a)
            lateral=Quaternion(tangent.normalized(),roll)@x
            rows.append((mid,lateral*girth,t))
        ribbon(rows,'fern'+str(choice([[0,3,3],[0,1,2],[1,2,2]][ring])))

def finish():
    name=spec['asset'].split('/')[1]
    leaves.emit(name+' | foliage',True)
    wood.emit(name+' | structure',False)
    meshes=[obj.data for obj in bpy.context.scene.objects if obj.type=='MESH']
    verts=[v for mesh in meshes for v in mesh.vertices]
    for ax,(low,high) in enumerate(zip(spec['lo'],spec['hi'])):
        a,b=min(v.co[ax] for v in verts),max(v.co[ax] for v in verts)
        for v in verts:v.co[ax]=low+(v.co[ax]-a)*(high-low)/(b-a)
    for mesh in meshes:mesh.update()
    tris=sum(len(f.vertices)-2 for mesh in meshes for f in mesh.polygons)
    print(spec['asset'],tris,spec['cap'])
    assert tris<=spec['cap']

if "tier" not in globals():
    if subject=="106":fern()
    finish()
