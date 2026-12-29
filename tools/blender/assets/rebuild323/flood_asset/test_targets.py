"""Check normal lengths, UVs, two open lamp stations and lens recess on exported GLB."""
import json
from pathlib import Path
import struct
import sys
import numpy as np

folder=Path('/home/siduck/ssd/ironflare/rebuild323/asset')
for key in sys.argv[1:] or ['017','017-medium','017-high']:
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
    # Trace +Y into the assembled head. Test the broad gap and tie, each
    # folded shade, front glass, raised rim, tilt bolt, and lower reveal.
    a,b,c=xyz[:,:,[0,2]].transpose(1,0,2)
    den=cross(b-a,c-a)
    good=abs(den)>1e-9
    def trace(x,z):
        p=np.array([x,z])
        u=cross(p-a,c-a)[good]/den[good]
        w=cross(b-a,p-a)[good]/den[good]
        poly=xyz[good,:,1]
        d=poly[:,0]+(poly[:,1]-poly[:,0])*u+(poly[:,2]-poly[:,0])*w
        return np.sort(d[(u>=0)&(w>=0)&(u+w<=1)])
    assert not len(trace(-.001,5.49))
    assert len(trace(-.001,5.906))
    for s in (-1,1):
        x=-.001015+s*.437
        assert not len(trace(x+s*.188,5.227))
        face=trace(x,5.538)[0]
        rim=trace(x+s*.249,5.537)[0]
        assert -.367<face<-.329 and rim<face-.02
        assert trace(x,5.803)[0]<-.49
        assert len(trace(x+s*.389,5.431))>=2
    print(key,'both recessed lenses, projecting shades, lower spacing, yokes, open centre, shared cap, normals and UVs passed')
