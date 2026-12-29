"""Blender in background mode with -- NNN. Verify matched tiers, masked textures and all six studio elevations."""
from pathlib import Path
import io, struct, json, sys
import numpy as np
from PIL import Image

root=Path.home()/'ssd/ironflare/rebuild323'
tag=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else sys.argv[1]

def audit(path):
    blob=path.read_bytes()
    assert struct.unpack_from('<4sII',blob)==(b'glTF',2,len(blob))
    length=struct.unpack_from('<I',blob,12)[0]
    gltf=json.loads(blob[20:20+length])
    data=blob[28+length:]
    def read(i):
        a=gltf['accessors'][i]; view=gltf['bufferViews'][a['bufferView']]
        fmt='<'+{'SCALAR':'','VEC3':'3','VEC2':'2'}[a['type']]+{5123:'H',5126:'f',5125:'I'}[a['componentType']]
        size=struct.calcsize(fmt)
        return np.array([struct.unpack_from(fmt,data,view.get('byteOffset',0)+a.get('byteOffset',0)+v*view.get('byteStride',size)) for v in range(a['count'])])
    assert len(gltf['meshes'])==len(gltf['nodes'])==1
    assert not {'matrix','translation','scale','rotation'}.intersection(gltf['nodes'][0])
    count=0; paints={};pts=[]
    for prim in gltf['meshes'][0]['primitives']:
        mat=gltf['materials'][prim['material']]
        tex=gltf['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]
        im=gltf['images'][tex['source']]
        v=gltf['bufferViews'][im['bufferView']]
        paints[mat['name']]=data[v['byteOffset']:v['byteOffset']+v['byteLength']]
        img=Image.open(io.BytesIO(paints[mat['name']]))
        img.load()
        if mat['name']=='Palm pinnae':
            assert mat['alphaMode']=='MASK' and abs(mat['alphaCutoff']-.44)<.001 and mat['doubleSided']
            a=np.asarray(img.getchannel('A'))
            assert a.min()==0 and a.max()==255 and .1<(a>109).mean()<.65
            print(path.name,'alpha coverage',round((a>109).mean(),3))
        pos=read(prim['attributes']['POSITION'])
        uv=read(prim['attributes']['TEXCOORD_0'])
        ind=read(prim['indices']);n=read(prim['attributes']['NORMAL'])
        assert len(pos)==len(uv)==len(n) and ind.max()<len(pos)
        assert all(np.isfinite(v).all() for v in (pos,uv,n))
        assert np.allclose(np.linalg.norm(n,axis=1),1,atol=.001)
        assert len(ind)%3==0 and len(set(ind.ravel()))==len(pos)
        pts.extend(pos[:,[0,2,1]]*[1,-1,1])
        count+=len(ind)//3
    if tag=='043':assert 'Palm pinnae' in paints
    spec=json.loads((root/'spec.json').read_text())[tag]
    assert np.allclose(np.min(pts,axis=0),spec['lo'],atol=.0001)
    assert np.allclose(np.max(pts,axis=0),spec['hi'],atol=.0001)
    assert count<=int(spec['cap']*{tag:1,tag+'-medium':1.5,tag+'-high':2}[path.stem])
    if path.stem==tag:assert count<=json.loads((root/'before'/(tag+'.stats.json')).read_text())['triangles']
    print(path.name,count,'triangles',len(blob),'bytes')
    return paints,count

import bpy
from mathutils import Matrix
baseline=None
for name in (tag,tag+'-medium',tag+'-high'):
    folder=root/'studio'
    paints,count=audit(folder/(name+'.glb'))
    if baseline:assert paints==baseline
    else:baseline=paints
    file=folder/(name+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(file))
    ob,=bpy.context.scene.objects
    assert ob.type=='MESH' and ob.matrix_world==Matrix.Identity(4)
    me=ob.data
    assert len(me.uv_layers)==1 and len(me.materials)==len(paints)
    me.calc_loop_triangles()
    assert len(me.loop_triangles)==count
    assert min(t.area for t in me.loop_triangles)>0
    for mat in me.materials:
        tex,=[n.image for n in mat.node_tree.nodes if n.type=='TEX_IMAGE']
        assert tex.packed_file and tex.packed_file.size>0
    for view in ('front','rear','entry','back','left','right'):
        frame=folder/f'{name}-{view}.png'
        assert frame.stat().st_mtime>=file.stat().st_mtime
        with Image.open(frame) as f:
            assert f.size==(800,640)
            f.verify()
    print(name,'bounds, identity, packed albedos, topology, normals, UVs and six views verified')
