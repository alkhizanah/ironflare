"""Low foliage studies for Ironflare. Run with the adjacent stage.sh from project root."""
from pathlib import Path
import sys
import json
import os
import random as rng
from math import pi, tau, sin, cos, sqrt
import bpy
from mathutils import Vector as V

W = Path.home() / 'ssd/ironflare/rebuild323'
D = Path(os.environ['TMPDIR']) / 'green_asset323'
SPEC = json.loads((W/'spec.json').read_text())
OUT = W/'asset'
OUT.mkdir(exist_ok=True)
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
U = rng.uniform

def polar(a):
    return V((cos(a),sin(a),0))

def palette(name,alpha=True,rough=.73,fill=.18):
    if name in mats:
        return list(mats).index(name)
    m = bpy.data.materials.new(name)
    mats[name] = m
    m.use_nodes = True
    tree = m.node_tree
    bs = tree.nodes.get('Principled BSDF')
    tex = tree.nodes.new('ShaderNodeTexImage')
    tex.location = (-580,220)
    tex.image = bpy.data.images.load(str(D/(name+'.png')))
    tex.image.pack()
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Specular IOR Level'].default_value = .11 if alpha else .23
    tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    if alpha:
        tex.extension = 'CLIP'
        tree.links.new(tex.outputs['Alpha'],bs.inputs['Alpha'])
        # A little colour bleed approximates leaf translucency in deep overlapping sprays.
        tree.links.new(tex.outputs['Color'],bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value = fill
    return len(mats)-1

def face(points,mat,uv,smooth=True):
    ids=[]
    for p in points:
        key = (mat,tuple(p))
        if key not in indices:
            indices[key]=len(verts)
            verts.append(V(p))
        ids.append(indices[key])
    assert len(uv)==len(points) and len(set(ids))==len(points)
    faces.append(ids)
    uvs.extend(uv)
    roles.append((mat,smooth))

def strip(points,edges,mat,slot=0,cols=1,v0=0,v1=1):
    left,right=slot/cols,(slot+1)/cols
    for i in range(len(points)-1):
        a,b=points[i:i+2]
        e,f=edges[i:i+2]
        y=v0+(v1-v0)*i/(len(points)-1)
        z=v0+(v1-v0)*(i+1)/(len(points)-1)
        face([a-e,a+e,b+f,b-f],mat,[(left,y),(right,y),(right,z),(left,z)])

def save(tag):
    spec=SPEC[tag]
    lo=V([min(v[k] for v in verts) for k in range(3)])
    hi=V([max(v[k] for v in verts) for k in range(3)])
    a,b=V(spec['lo']),V(spec['hi'])
    points=[[(v[k]-lo[k])/(hi[k]-lo[k])*(b[k]-a[k])+a[k] for k in range(3)] for v in verts]
    mesh=bpy.data.meshes.new(spec['asset'])
    mesh.from_pydata(points,[],faces)
    mesh.update()
    assert not mesh.validate()
    for m in mats.values():
        mesh.materials.append(m)
    layer=mesh.uv_layers.new(name='Botanical')
    for i,uv in enumerate(uvs):
        layer.data[i].uv=uv
    for f,(material,smooth) in zip(mesh.polygons,roles):
        f.material_index=material
        f.use_smooth=smooth
    obj=bpy.data.objects.new(mesh.name,mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    mesh.calc_loop_triangles()
    print('MEASURED',tag,len(mesh.loop_triangles),'/',spec['cap'])
    assert len(mesh.loop_triangles)<=spec['cap']
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(tag+'.blend')),compress=True)

def fern():
    mat=palette('shield_fern',fill=.165)
    for j in range(16):
        tier=0 if j<7 else 1 if j<13 else 2
        theta=(j if tier==0 else j-7 if tier==1 else j-13)*tau/[7,6,3][tier]+tier*.57+U(-.17,.17)
        outward=polar(theta)
        side=Z.cross(outward)
        foot=outward*U(.006,.046)
        spread=U(.70,.91) if tier==0 else U(.37,.65) if tier==1 else U(.12,.38)
        height=U(.055,.26) if tier==0 else U(.36,.54) if tier==1 else U(.63,.78)
        curve=U(.21,.33) if tier==0 else U(.15,.24) if tier==1 else U(.04,.10)
        width=U(.105,.146) if tier!=2 else U(.083,.105)
        roll=U(-.46,.46)
        twist=U(-.48,.48)
        drift=U(-.115,.115)
        path=[]
        edges=[]
        for k in range(5):
            t=k/4
            path.append(foot+outward*spread*(.42*t+.58*t**1.58)+Z*(height*t+4*curve*t*(1-t))+side*drift*t**2)
            axis=(outward*spread*(.42+.92*t**.58)+Z*(height+4*curve*(1-2*t))).normalized()
            angle=roll+twist*t
            edges.append((side*cos(angle)+axis.cross(side)*sin(angle))*width)
        strip(path,edges,mat,rng.choice([[0,2,2,3],[0,0,1,2],[1,1,0]][tier]),4)

jobs={'106':fern}
for tag in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    rng.seed(int(tag))
    mats,verts,indices,faces,uvs,roles={},[],{},[],[],[]
    jobs[tag]()
    save(tag)
