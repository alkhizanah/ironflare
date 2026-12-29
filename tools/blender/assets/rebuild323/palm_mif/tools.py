"""Compact meshes with per-face atlas coordinates. Lengths in metres, Z up."""
from pathlib import Path
from math import sin,cos,tau,pi
from mathutils import Vector as V
from collections import Counter
import sys,json,bpy
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh
from plan import *
SPEC=json.loads((ROOT/'spec.json').read_text())[ID]
def init(level):
    global tier,verts,faces,uvs,smoothing,budget,region
    tier=level
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    verts={};faces=[];uvs=[];smoothing=[];budget=Counter();region='frame'
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
uv4=[(0,0),(1,0),(1,1),(0,1)]
def face(points,m,uv=uv4,smooth=False):
    ox,oy,w,h=PATCH[m]
    ids=[];tex=[]
    for q,(u,v) in zip(points,uv,strict=True):
        ids.append(verts.setdefault(tuple(round(float(k),7) for k in q),len(verts)))
        tex.append(((ox+2+u*(w-4))/2048,1-(oy+2+(1-v)*(h-4))/1024))
    uvs.append(tex);faces.append(ids);smoothing.append(smooth)
    budget[region]+=len(ids)-2

def save(stem):
    pts=list(verts)
    cap=int(SPEC['cap']*(1+tier*.5)) if tier else min(SPEC['cap'],json.loads((ROOT/'before'/f'{ID}.stats.json').read_text())['triangles'])
    print('MifBlender',stem,sum(budget.values()),cap,budget,flush=True)
    assert sum(budget.values())<=cap
    for fn,key in [(min,'lo'),(max,'hi')]:
        bounds=[fn(v) for v in zip(*pts)]
        assert all(abs(q-t)<.0015 for q,t in zip(bounds,SPEC[key])),(bounds,SPEC[key])
    m=bpy.data.materials.new(MAT)
    m.use_nodes=True
    nodes=m.node_tree
    tex=nodes.nodes.new('ShaderNodeTexImage')
    im=bpy.data.images.load(str(TMP/f'{ID}.png'))
    im.pack()
    tex.image=im
    tex.location=(-510,120)
    bs=nodes.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.79
    bs.inputs['Specular IOR Level'].default_value=.147
    nodes.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    gate=nodes.nodes.new('ShaderNodeMath')
    gate.operation='GREATER_THAN'
    gate.location=(-260,-120)
    gate.inputs[1].default_value=.405
    nodes.links.new(tex.outputs['Alpha'],gate.inputs[0])
    nodes.links.new(gate.outputs[0],bs.inputs['Alpha'])
    res=op_create_mesh(dict(name='Battle | '+ASSET,vertices=pts,faces=faces,uvs={ASSET:uvs},materials=[m.name],materialIndices=[0]*len(faces),smooth=smoothing))
    assert not res.get('zeroAreaFaces'),res
    obj=bpy.data.objects[res['name']]
    mesh=obj.data
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles)==sum(budget.values())
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(stem+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(stem+'.glb')),export_format='GLB',export_image_format='AUTO',export_yup=True,export_animations=False)
def make(build):
    for stem in sys.argv[sys.argv.index('--')+1:]:
        init([ID,ID+'-medium',ID+'-high'].index(stem))
        build(tier)
        save(stem)
