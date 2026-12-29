"""Validate all three exported GLBs against the captured flame vertex stream.
Run from the project root with system Python after the Studio build.
"""
import json
import io
import struct
import sys
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from hearth_flame import flame

out=Path.home()/'ssd/ironflare/rebuild323/studio'
spec=json.loads((out.parent/'spec.json').read_text())['016']
def inspect(stem,cap):
    src=(out/(stem+'.glb')).read_bytes()
    size=struct.unpack_from('<I',src,12)[0]
    gltf=json.loads(src[20:20+size])
    node,=gltf['nodes']
    assert set(node)=={'mesh','name'}
    mesh,=gltf['meshes']
    pit,fire=mesh['primitives']
    def blob(n):
        v=gltf['bufferViews'][n]
        k=size+28+v.get('byteOffset',0)
        return src[k:k+v['byteLength']]
    def data(n,fmt):
        a=gltf['accessors'][n]
        return list(struct.iter_unpack('<'+fmt,blob(a['bufferView'])))
    def image(prim):
        mat=gltf['materials'][prim['material']]
        tex=mat['pbrMetallicRoughness']['baseColorTexture']['index']
        index=gltf['textures'][tex]['source']
        return mat['name'],blob(gltf['images'][index]['bufferView'])
    positions=[]
    for prim in (pit,fire):
        attrs=prim['attributes']
        assert set(attrs)>={'POSITION','NORMAL','TEXCOORD_0'}
        positions.extend((x,-z,y) for x,y,z in data(attrs['POSITION'],'3f'))
    for key,fun in [('lo',min),('hi',max)]:
        bounds=[fun(a) for a in zip(*positions)]
        assert max(abs(a-b) for a,b in zip(bounds,spec[key]))<.002
    ids=data(fire['indices'],'H')
    xyz=data(fire['attributes']['POSITION'],'3f')
    uv=data(fire['attributes']['TEXCOORD_0'],'2f')
    tex=Image.open(io.BytesIO(image(fire)[1]))
    tri=sum(gltf['accessors'][p['indices']]['count'] for p in (pit,fire))//3
    assert tri<=cap and len(ids)==270
    for i,(p,col) in enumerate(v for f in flame() for v in f):
        j=ids[i][0]
        x,y,z=xyz[j]
        assert (x,-z,y)==p, (i,p,xyz[j])
        u,v=uv[j]
        assert tex.getpixel((int(u*tex.width),int(v*tex.height)))==col
    print(stem,tri,cap,'90 animated triangles, positions and color texels exact')
    return image(pit),image(fire)
if __name__=='__main__':
    base=inspect('016',1115)
    assert inspect('016-medium',1672)==base
    assert inspect('016-high',2230)==base
