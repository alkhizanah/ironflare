"""Check normal lengths, UVs, trestle, doors and flights on exported GLB."""
import json
from pathlib import Path
import struct
import sys
import numpy as np

folder=Path('/home/siduck/ssd/ironflare/rebuild323/asset')
for key in sys.argv[1:] or ['022','022-medium','022-high']:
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
    def vertices_near(pt,tol=3e-5):
        return np.count_nonzero(np.max(np.abs(v-np.asarray(pt)),axis=1)<tol)
    def turn(i,x,y,z):
        a,b=[(x,y),(-y,x),(-x,-y),(y,-x)][i]
        return a,b,z
    for j,(z0,z1,sign) in enumerate([(.05,2.9,1),(2.9,5.15,-1),(5.15,7.45,1)]):
        x=.42 if j==1 else -.42
        for n in range(10):
            f=(n+.5)*.1
            y=sign*(2*f-1)*1.35
            z=z0+(z1-z0)*f
            assert vertices_near((x-.375,y-.1285,z+.06))
            assert vertices_near((x+.375,y+.1285,z))
        assert vertices_near((-1,sign*1.35-.299,z1+.020))
    for i in range(4):
        # Reconstruct the eight corners of each diagonal independently from
        # the original bay spacing and rake, then look for them in the GLB.
        def reach(z):return 2.4-.54*z/7.55
        for j,(lo,hi) in enumerate(zip((.57,2.9,5.15),(2.9,5.15,7.24))):
            sign=1 if (j+i)%2==0 else -1
            a=np.array((sign*reach(lo),-reach(lo),lo))
            b=np.array((-sign*reach(hi),-reach(hi),hi))
            d=(b-a)/np.linalg.norm(b-a)
            side=np.cross([0,0,1],d)
            side/=np.linalg.norm(side)
            up=np.cross(d,side)
            for end in (a,b):
                for q in (-1,1):
                    for t in (-1,1):
                        pt=end+q*side*.0665+t*up*.076
                        assert vertices_near(turn(i,*pt))
        cap=reach(7.262)
        for sign in (-1,1):
            for edge in (-.143,.143):assert vertices_near(turn(i,sign*cap+edge,-cap+.143,7.262))
        assert 7.262>7.231 and 1.88-.112-.0915 < cap-.143 < cap+.143 < 1.88+.112+.0915

        for off in (-.112,.112):
            x=2.081 if i%2==0 else 1.688
            for s in (-1,1):assert vertices_near(turn(i,s*x,-1.88+off+.0915,7.231))
        for s in (-1,1):assert vertices_near(turn(i,s*1.88-.175,-2.11,7.027))
        for cx in ([-1.24,1.24] if i==0 else [-1.2,0,1.2]):
            half=.47 if not i else .49
            assert vertices_near(turn(i,cx-half+.092,-1.801,9.508))
    assert vertices_near((.5215,-1.952,7.811))
    assert not vertices_near((.5215,1.952,7.811))
    print(key,'12 braces, 30 treads and 3 landings, seated paired carriers, 8 steel bearing faces, 11 recessed lights, front door, UV and normal checks passed')
