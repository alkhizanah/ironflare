"""Run with system Python after rendering. Check exported geometry and map sharing."""
import hashlib
import json
import struct
from io import BytesIO
from PIL import Image
import numpy as np
from layout import UNITS, OUT


def inspect(path, cap, bounds):
    data=path.read_bytes()
    magic,version,size,length,kind=struct.unpack_from('<4s4I',data)
    assert (magic,version,size,kind)==(b'glTF',2,len(data),0x4E4F534A)
    doc=json.loads(data[20:20+length])
    assert len(doc['meshes'])==len(doc['nodes'])==1
    assert not any(x in doc['nodes'][0] for x in ('matrix','rotation','translation','scale'))
    assert len(doc['materials'])==len(doc['images'])==2
    def view(i):
        v=doc['bufferViews'][i]
        assert v['buffer']==0 and 'byteStride' not in v
        a=28+length+v.get('byteOffset',0)
        return data[a:a+v['byteLength']]
    def array(i):
        a=doc['accessors'][i]
        cols={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
        fmt={5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        return np.frombuffer(view(a['bufferView']),fmt,count=a['count']*cols,
                             offset=a.get('byteOffset',0)).reshape(-1,cols)
    materials={}
    geometry=[]
    for pr in doc['meshes'][0]['primitives']:
        material=doc['materials'][pr['material']]
        assert material.get('alphaMode','OPAQUE')=='OPAQUE'
        albedo=material['pbrMetallicRoughness']['baseColorTexture']['index']
        src=doc['textures'][albedo]['source']
        image=view(doc['images'][src]['bufferView'])
        Image.open(BytesIO(image)).verify()
        materials[material['name']]=hashlib.sha256(image).hexdigest()
        a=pr['attributes']
        pos,uv,norm=(array(a[k]) for k in ('POSITION','TEXCOORD_0','NORMAL'))
        idx=array(pr['indices']).reshape(-1,3)
        assert np.isfinite(pos).all() and np.isfinite(norm).all()
        assert uv.min()>=0 and uv.max()<=1
        assert np.allclose(np.linalg.norm(norm,axis=1),1,atol=.0001)
        verts,t=pos[idx],uv[idx]
        cr=np.cross(verts[:,1]-verts[:,0],verts[:,2]-verts[:,0])
        assert np.min((cr[:,None,:]*norm[idx]).sum(-1))>0
        a,b=t[:,1]-t[:,0],t[:,2]-t[:,0]
        assert np.min(np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0]))>1e-11
        geometry.extend(verts)
    assert len(materials)==2
    assert len(geometry)==len({tuple(sorted(tuple(v) for v in tri)) for tri in geometry})<=cap
    coords=np.asarray(geometry).reshape(-1,3)[:,[0,2,1]]*[1,-1,1]
    for actual,key in [(coords.min(axis=0),'lo'),(coords.max(axis=0),'hi')]:
        assert np.allclose(actual,bounds[key],atol=.00001)
    print(path.name,len(geometry),'triangles,',size,'bytes')
    return materials


def compare(key):
    spec=json.loads((OUT.parent/'spec.json').read_text())[key]
    for level,cap in zip(('','-medium','-high'),(902,1353,1804)):
        stem=key+level
        result=inspect(OUT/(stem+'.glb'),cap,spec)
        if not level:
            original=result
        assert original==result
        stats=json.loads((OUT/(stem+'.stats.json')).read_text())
        assert stats['triangles']<=cap
        for angle in ('entry','back','left','right','front','rear'):
            path=OUT/(stem+'-'+angle+'.png')
            assert path.stat().st_mtime>=(OUT/(stem+'.blend')).stat().st_mtime
            im=Image.open(path)
            assert im.size==(800,640)
            im.verify()
    return original['Container | galvanised fittings']


if __name__=='__main__':
    assert len({compare(n) for n in UNITS})==1
