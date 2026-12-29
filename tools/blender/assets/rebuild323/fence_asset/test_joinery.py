"""Check normal lengths, UVs, visible picket gaps and joinery on exported GLB."""
import json
from pathlib import Path
import struct
import sys
import numpy as np

folder=Path('/home/siduck/ssd/ironflare/rebuild323/asset')
for key in sys.argv[1:] or ['014','014-medium','014-high']:
    blob=(folder/(key+'.glb')).read_bytes()
    size=struct.unpack_from('<I',blob,12)[0]
    data=json.loads(blob[20:20+size])
    prim=data['meshes'][0]['primitives'][0]
    def read(k,n):
        acc=data['accessors'][k]
        view=data['bufferViews'][acc['bufferView']]
        start=28+size+view.get('byteOffset',0)+acc.get('byteOffset',0)
        dtype={5126:'<f4',5123:'<u2',5125:'<u4'}[acc['componentType']]
        return np.frombuffer(blob,dtype=dtype,count=n*acc['count'],offset=start).reshape(-1,n)
    attrs=prim['attributes']
    v=read(attrs['POSITION'],3)
    v=np.column_stack([v[:,0],-v[:,2],v[:,1]])
    indices=read(prim['indices'],1).reshape(-1,3)
    xyz=v[indices]
    uv=read(attrs['TEXCOORD_0'],2)[indices]
    normal=read(attrs['NORMAL'],3)
    assert np.allclose(np.linalg.norm(normal,axis=1),1,atol=.001)
    assert np.all(np.linalg.norm(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]),axis=1)>1e-9)
    def cross(p,q):return p[...,0]*q[...,1]-p[...,1]*q[...,0]
    assert np.all(np.abs(cross(uv[:,1]-uv[:,0],uv[:,2]-uv[:,0]))>1e-10)
    # Shoot parallel rays at both rails, each clear gap and each slat midway up.
    a,b,c=xyz[:,:,[0,2]].transpose(1,0,2)
    den=cross(b-a,c-a)
    valid=abs(den)>1e-9
    def trace(x,z):
        p=np.array([x,z])
        u=cross(p-a,c-a)[valid]/den[valid]
        w=cross(b-a,p-a)[valid]/den[valid]
        poly=xyz[valid,:,1]
        hit=poly[:,0]+(poly[:,1]-poly[:,0])*u+(poly[:,2]-poly[:,0])*w
        return np.sort(hit[(u>=0)&(w>=0)&(u+w<=1)])
    for i in range(11):
        x=(i-5)*.152
        hits=trace(x,.845)
        assert len(hits)==2
        assert abs(hits[0]-(.24*.845-.02-.06*np.hypot(1,.24)))<.001
        assert abs(trace(x,1.33)[0]-hits[0]-.24*(1.33-.845))<.001
        if i<10:assert len(trace(x+.076,.84))==0
        for z in (.62,1.14):
            t=trace(x+.030,z)
            assert len(t)==4 and abs(t[2]-t[1])<.001
    for x in (-.93,.93):
        assert len(trace(x,.433))==4
        assert len(trace(x,1.14))>=7
    print(key,'verified 11 boards at 0.24 rake, open gaps, seated rails, legs, UVs and normals')
