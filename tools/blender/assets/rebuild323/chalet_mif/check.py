"""Validate the actual stage GLBs and byte-identical embedded base colour."""
import struct,json,hashlib,numpy as np
from plan import OUT
spec=json.loads((OUT.parent/'spec.json').read_text())['011']
albedos=set()
for tier in ('','-medium','-high'):
    f=OUT/('011'+tier+'.glb')
    b=f.read_bytes();n=struct.unpack_from('<I',b,12)[0]
    d=json.loads(b[20:20+n]);data=b[28+n:]
    def view(i):
        a=d['bufferViews'][i]; off=a.get('byteOffset',0);return data[off:off+a['byteLength']]
    def arr(i,n):
        a=d['accessors'][i];return np.frombuffer(view(a['bufferView']),dtype={5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]).reshape((-1,n))
    assert len(d['nodes'])==len(d['meshes'])==len(d['materials'])==1 and set(d['nodes'][0])=={'mesh','name'}
    assert len(d['meshes'][0]['primitives'])==1
    prim=d['meshes'][0]['primitives'][0]
    pos,nrm,uv,ix=[arr(prim['attributes'][s],m) for s,m in zip(('POSITION','NORMAL','TEXCOORD_0'),(3,3,2))]+[arr(prim['indices'],3)]
    corners=pos[ix];norm=np.cross(corners[:,1]-corners[:,0],corners[:,2]-corners[:,0])
    assert len({tuple(sorted(map(tuple,tri))) for tri in corners})==len(ix)
    tex=uv[ix];a=tex[:,1]-tex[:,0];c=tex[:,2]-tex[:,0];area=abs(a[:,0]*c[:,1]-a[:,1]*c[:,0])
    print(f.name,len(ix),'uv min area',area.min(),'normal min agreement',np.sum(norm*nrm[ix].mean(axis=1),axis=-1).min())
    assert np.all(area>1e-10) and uv.min()>=0. and uv.max()<=1
    assert np.all(np.sum(norm*nrm[ix].mean(axis=1),axis=-1)>0)
    assert np.all(np.isfinite(nrm)) and np.allclose(np.linalg.norm(nrm,axis=1),1.,atol=.0001)
    xyz=pos[:,[0,2,1]]*np.asarray([1,-1,1])
    assert np.allclose(np.amin(xyz,axis=0),spec['lo'],atol=.002) and np.allclose(np.amax(xyz,axis=0),spec['hi'],atol=.002)
    mat=d['materials'][0]
    idx=mat['pbrMetallicRoughness']['baseColorTexture']['index'];img=d['images'][d['textures'][idx]['source']]
    albedos.add((mat['name'],hashlib.sha256(view(img['bufferView'])).hexdigest()))
    assert len(ix)<=int(spec['cap']*{'':1,'-medium':1.5,'-high':2}[tier])
assert len(albedos)==1
print('common albedo',albedos)
