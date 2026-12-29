"""Check the actual exported front and back faces of the carving at all 20 stations."""
import json
from pathlib import Path
import struct
import sys
import numpy as np

folder=Path('/home/siduck/ssd/ironflare/rebuild323/asset')
for key in sys.argv[1:] or ['011','011-medium','011-high']:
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
    # Reject even a small triangle spanning a central hole or the open waist.
    mask=(xyz[:,:,1]>-5.253)&(xyz[:,:,1]<-5.177)&(xyz[:,:,2]>3.632)&(xyz[:,:,2]<4.732)
    boards=xyz[np.all(mask,axis=1)][:,:,[0,2]]
    a,b,c=boards.transpose(1,0,2)
    denominator=cross(b-a,c-a)
    valid=abs(denominator)>1e-9
    def hit(x,z):
        p=np.array([x,z])
        u=cross(p-a,c-a)[valid]/denominator[valid]
        v=cross(b-a,p-a)[valid]/denominator[valid]
        return np.count_nonzero((u>=0)&(v>=0)&(u+v<=1))
    for bay in range(4):
        for k in range(5):
            x=(bay-2)*2.55+.121+(k+.5)*.4616
            assert hit(x+.006,4.183)==0
            assert hit(x+.147,4.183)>=2
            assert hit(x+.176,3.883)==0
    print(key,'verified 20 open piercings, solid shoulders, scalloped gaps, UV and normal checks')
