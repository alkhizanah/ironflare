"""Indexed DFKit profiles. Reapply authored UV islands after the kit weld and budget pass."""
import bpy,json,sys
from mathutils import Vector as V
from math import sin,cos,pi,tau
from plan import *
sys.path.insert(0,str(Path('tools/blender/kit').resolve()))
import dfkit as k
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
SPEC=json.loads((ROOT/'spec.json').read_text())[ID]
UV=[(0,0),(1,0),(1,1),(0,1)]
def key(q):return tuple(round(float(x),6) for x in V(q))
def init(t):
    global verts,faces,lookup
    k.reset();k.set_mid(False)
    bpy.context.preferences.filepaths.save_version=0
    verts={};faces=[];lookup={}
def face(p,tex,uv=UV,smooth=False):
    a,b,w,h=PATCH[tex]
    pts=[key(q) for q in p]
    coords=[((a+2+u*(w-4))/2048,1-(b+2+(1-v)*(h-4))/1024) for u,v in uv]
    assert len(p)==len(uv)
    faces.append([verts.setdefault(q,len(verts)) for q in pts])
    lookup[tuple(sorted(pts))]=(dict(zip(pts,coords)),smooth)
def done(stem,t):
    cap=int(SPEC['cap']*(1+t*.5))
    if not t:cap=min(cap,json.loads((ROOT/'before'/(ID+'.stats.json')).read_text())['triangles'])
    bm=k.lpm._bm_from(list(verts),faces)
    raw=k.lpm._object(ASSET,bm,0)
    obj=k.finish(ASSET,[raw],budget=cap,center=False,ground=False)
    me=obj.data
    stats=k.stats(obj)
    print('DFKit',stats,flush=True)
    assert stats['tris']==sum(len(p)-2 for p in faces)<=cap
    uv=me.uv_layers.new(name='Unwrapped')
    for p in me.polygons:
        pts=[key(me.vertices[i].co) for i in p.vertices]
        coords,p.use_smooth=lookup[tuple(sorted(pts))]
        for i,q in zip(p.loop_indices,pts):uv.data[i].uv=coords[q]
    me.materials.clear()
    for ca in list(me.color_attributes):me.color_attributes.remove(ca)
    assert not me.validate(verbose=True)
    for fun,name in [(min,'lo'),(max,'hi')]:
        bounds=[fun(axis) for axis in zip(*verts)]
        assert all(abs(a-b)<.0018 for a,b in zip(bounds,SPEC[name])),(bounds,SPEC[name])
    mat=bpy.data.materials.new(MAT)
    mat.use_nodes=True
    nt=mat.node_tree
    im=bpy.data.images.load(str(TMP/(ID+'.jpg')));im.pack()
    node=nt.nodes.new('ShaderNodeTexImage');node.image=im;node.location=(-500,140)
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.78
    bs.inputs['Specular IOR Level'].default_value=.117
    nt.links.new(node.outputs['Color'],bs.inputs['Base Color'])
    me.materials.append(mat)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(stem+'.blend')),compress=True)
    k.export(obj,str(OUT/(stem+'.glb')))
def main(build):
    for stem in sys.argv[sys.argv.index('--')+1:]:
        t=[ID,ID+'-medium',ID+'-high'].index(stem);init(t);build(t);done(stem,t)
