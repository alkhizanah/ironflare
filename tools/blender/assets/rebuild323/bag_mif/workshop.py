"""Static prop adapter for MifBlender. Millimetre dimensions are authored in metres."""
from pathlib import Path
import json, sys
import bpy
from mathutils import Vector as V
from math import sin, cos, pi, tau
from random import Random
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path.home()/'ssd/ironflare/mif-test/blender-user/scripts/addons'))
from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_mesh_quality

X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'mif'
TMP=Path.home()/'ssd/tmp/studio4_batch5'
EPS=1e-7

class Paint:
    def __init__(self, size, seed):
        self.size=size
        self.rng=np.random.default_rng(seed)
        h,w=size[::-1]
        v,u=np.mgrid[:h,:w].astype('f')
        self.u,self.v=(u+.5)/w,(v+.5)/h
        self.grain=self.rng.standard_normal((h,w),dtype='f')
    def noise(self,nx,ny=None):
        f=self.rng.standard_normal((ny or nx,nx),dtype='f')
        return np.asarray(Image.fromarray(f).resize(self.size,Image.Resampling.BICUBIC))
    def layer(self):
        return .41*self.noise(7)+.27*self.noise(19)+.19*self.noise(43)+.13*self.noise(121)

def paint(name,im):
    rgb=Image.fromarray(np.clip(im,0,255).astype('uint8')[::-1])
    rgb.save(temp/(name+'.jpg'),quality=95,subsampling=0,optimize=True)

def material(desc):
    name,rough,metal=desc
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    mat.use_backface_culling=False
    tree=mat.node_tree
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Specular IOR Level'].default_value=.18 if rough>.7 else .29
    tex=tree.nodes.new('ShaderNodeTexImage')
    tex.location=(-425,227)
    tex.image=bpy.data.images.load(str(temp/(name+'.jpg')))
    tex.image.pack()
    tree.links.new(tex.outputs[0],bs.inputs['Base Color'])
    return mat.name

class Mesh:
    def __init__(self,tier):
        self.tier=tier
        self.points={}
        self.faces=[]
        self.layers=[]
        self.uvs=[]
        self.shading=[]
        self.normals=[]
    def face(self,points,m,uv=None,smooth=False,ns=None,out=None):
        p=list(map(V,points))
        if uv is None:uv=[(0,0),(1,0),(1,1),(0,1)]
        assert len(uv)==len(p)
        if out is not None and (p[1]-p[0]).cross(p[2]-p[0]).dot(out)<0:
            p.reverse()
            uv=uv[::-1]
            if ns is not None:ns=ns[::-1]
        self.faces.append([self.points.setdefault(tuple(round(k,6) for k in pt),len(self.points)) for pt in p])
        self.layers.append(m)
        self.uvs.append([tuple(float(t) for t in pair) for pair in uv])
        self.shading.append(smooth or ns is not None)
        self.normals.extend(ns if ns is not None else [(0.,0.,0.)]*len(p))
    def save(self,name,spec,paints,limit):
        n=sum(len(q)-2 for q in self.faces)
        print('TRIS',name,n,'CAP',limit,flush=True)
        assert n<=limit
        v=np.array(list(self.points))
        shifted=(v-v.min(axis=0))/np.ptp(v,axis=0)
        verts=(np.array(spec['lo'])+shifted*(np.array(spec['hi'])-np.array(spec['lo']))).tolist()
        response=op_create_mesh(dict(name=spec['asset'],vertices=verts,faces=self.faces,
            uvs={'Hand laid':self.uvs},materials=[material(m) for m in paints],
            materialIndices=self.layers,smooth=False))
        assert not response.get('zeroAreaFaces'),response
        ob=bpy.data.objects[response['name']]
        me=ob.data
        for f,smooth in zip(me.polygons,self.shading):f.use_smooth=smooth
        me.update()
        if any(any(norm) for norm in self.normals):me.normals_split_custom_set(self.normals)
        me.calc_loop_triangles()
        assert len(me.loop_triangles)==n and min(q.area for q in me.loop_triangles)>0
        assert len(bpy.context.scene.objects)==1
        assert all(img.packed_file for img in bpy.data.images if img.source=='FILE')
        report=op_mesh_quality(dict(object=ob.name,gameReady=True))
        (temp/(name+'-quality.json')).write_text(json.dumps(report,indent=2,default=str))
        for k in ['degenerateFaces','looseVerts','looseEdges','doubledFaces','zeroLengthEdges']:
            assert not report['checks'][k]['count'],k
        assert not report['checks']['uv']['nearZeroUvAreaFaces']
        print('QUALITY',report.get('concerns'),flush=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',
            export_image_format='AUTO',export_yup=True,export_animations=False)

def run(tag,paints,textures,model):
    global temp
    spec=json.loads((ROOT/'spec.json').read_text())[tag]
    old=json.loads((ROOT/'before'/(tag+'.stats.json')).read_text())['triangles']
    temp=TMP/(spec['asset'].split('/')[-1]+'_mif')
    temp.mkdir(parents=True,exist_ok=True)
    textures()
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [tag,tag+'-medium',tag+'-high']
    for name in args:
        tier=[tag,tag+'-medium',tag+'-high'].index(name)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        mesh=Mesh(tier)
        model(mesh,tier)
        limit=int(spec['cap']*(1+tier*.5)) if tier else min(old,spec['cap'])
        mesh.save(name,spec,paints,limit)

