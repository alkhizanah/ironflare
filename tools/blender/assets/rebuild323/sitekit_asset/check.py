"""Run with system Python after rendering. Check exported geometry and map sharing."""
import hashlib
import json
from pathlib import Path
import struct
from io import BytesIO
from PIL import Image
import numpy as np
OUT=Path.home()/"ssd/ironflare/rebuild323/asset"
import sys


def inspect(path, cap, bounds):
    data=path.read_bytes()
    magic,version,size,length,kind=struct.unpack_from('<4s4I',data)
    assert (magic,version,size,kind)==(b'glTF',2,len(data),0x4E4F534A)
    doc=json.loads(data[20:20+length])
    assert len(doc['meshes'])==len(doc['nodes'])==1
    assert not any(x in doc['nodes'][0] for x in ('matrix','rotation','translation','scale'))
    assert len(doc['materials'])==len(doc['images'])>=1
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
        masked=material['name'].endswith('cut rims')
        if masked:
            assert material['doubleSided'] and material['alphaMode']=='MASK'
            assert abs(material['alphaCutoff']-.45)<1e-5
        else:assert material.get('alphaMode','OPAQUE')=='OPAQUE'
        albedo=material['pbrMetallicRoughness']['baseColorTexture']['index']
        src=doc['textures'][albedo]['source']
        image=view(doc['images'][src]['bufferView'])
        Image.open(BytesIO(image)).verify()
        if masked:
            alpha=np.asarray(Image.open(BytesIO(image)))[:,:,3]
            assert alpha[128,128]==0 and alpha[128,12]>128 and alpha[0,0]==0
            assert .15<(alpha>128).mean()<.25
        materials[material['name']]=hashlib.sha256(image).hexdigest()
        a=pr['attributes']
        pos,uv,norm=(array(a[k]) for k in ('POSITION','TEXCOORD_0','NORMAL'))
        idx=array(pr['indices']).reshape(-1,3)
        assert np.isfinite(pos).all() and np.isfinite(norm).all()
        assert uv.min()>=0 and uv.max()<=1
        assert np.allclose(np.linalg.norm(norm,axis=1),1,atol=.0001)
        verts,t=pos[idx],uv[idx]
        if masked:
            # Reconstruct the centroid of every open cut end. The exported layout
            # must keep 4 x 5 distinct bores at both ends of the same tube bundle.
            assert len(idx)==40*8 and np.all(norm[:,0]*pos[:,0]>1.7)
            mm=.124*256/252
            centres=np.column_stack([np.sign(pos[:,0]),-pos[:,2]-(uv[:,0]-.5)*mm,
                                     pos[:,1]+(uv[:,1]-.5)*mm])
            for direction in (-1,1):
                yz=np.unique(np.round(centres[centres[:,0]==direction,1:],4),axis=0)
                assert len(yz)==20
                zs,counts=np.unique(yz[:,1],return_counts=True)
                assert len(zs)==4 and np.all(counts==5)
            assert np.all(np.max(np.abs(t-.5),axis=2)>.25)
        cr=np.cross(verts[:,1]-verts[:,0],verts[:,2]-verts[:,0])
        assert np.min((cr[:,None,:]*norm[idx]).sum(-1))>0
        a,b=t[:,1]-t[:,0],t[:,2]-t[:,0]
        assert np.min(np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0]))>1e-11
        geometry.extend(verts)
    assert len(materials)>=1
    assert len(geometry)==len({tuple(sorted(tuple(v) for v in tri)) for tri in geometry})<=cap
    coords=np.asarray(geometry).reshape(-1,3)[:,[0,2,1]]*[1,-1,1]
    for actual,key in [(coords.min(axis=0),'lo'),(coords.max(axis=0),'hi')]:
        assert np.allclose(actual,bounds[key],atol=.00001),(actual,bounds[key])
    print(path.name,len(geometry),'triangles,',size,'bytes')
    return materials


def compare(key):
    spec=json.loads((OUT.parent/'spec.json').read_text())[key]
    for level,cap in zip(('','-medium','-high'),(spec["cap"],spec["cap"]*3//2,spec["cap"]*2)):
        stem=key+level
        for ext in ("glb","blend"):
            r=json.loads((OUT/f"{stem}.{ext}.audit.json").read_text())
            assert r["input_sha256"]==hashlib.sha256((OUT/f"{stem}.{ext}").read_bytes()).hexdigest()
            assert r["technical_limits_passed"] and not r["findings"],r["findings"]
            assert all(t["packed"] for t in r["textures"])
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
    return original


if __name__=='__main__':
    print(compare(sys.argv[1]))
