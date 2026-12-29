"""Offline continuity checks for the authored spans, roller gauge and previews."""
from pathlib import Path
import json,struct
import numpy as np
from PIL import Image
root=Path.home()/'ssd/ironflare/rebuild323/mif'

def points(path):
    b=path.read_bytes()
    n=struct.unpack_from('<I',b,12)[0]
    doc=json.loads(b[20:20+n])
    p=[]
    for prim in doc['meshes'][0]['primitives']:
        attr=doc['accessors'][prim['attributes']['POSITION']]
        v=doc['bufferViews'][attr['bufferView']]
        o=28+n+v.get('byteOffset',0)+attr.get('byteOffset',0)
        p.append(np.frombuffer(b,dtype='<f4',offset=o,count=3*attr['count']).reshape(-1,3))
    return np.concatenate(p)[:,[0,2,1]]*[1,-1,1]

# See src/client/alpinelift.zig, src/shared/maps/alpine.zig. Each span is scaled
# independently along its length. Only a centreline check requires no rendering.
zs=[-9,2,18,34,50,58]
heights=[.344585+10.08]+[h+1.3*9.115 for h in (.163422,1.449454,3.106811,4.492760)]+[5.387988+10.81]
chair=[7.021407,8.656439,10.128132,11.649786,12.172598]
for tier in ('','-medium','-high'):
    pos=points(root/('032'+tier+'.glb'))
    tower=points(root/('029'+tier+'.glb'))
    for s in (-1,1):
        # Four actual grooves in the pylon mesh, spaced 3.64 m in local X.
        for y in (-.72,-.25,.25,.72):
            contact=(s*1.82,y,9.115-.04466/1.3)
            assert np.min(np.linalg.norm(tower-contact,axis=1))<.0001
        rope=pos[(s*pos[:,0]>0)&(np.abs(np.abs(pos[:,1])-5.195)>.2)]
        knots=np.unique(rope[:,1])
        assert len(knots)==9
        centers=np.array([(p.min(0)+p.max(0))*.5 for y in knots for p in [rope[rope[:,1]==y]]])
        assert np.allclose(centers[:,0]*1.82*1.3/1.799,s*1.82*1.3,atol=.0001)
        assert np.max(abs(centers[[0,-1],2]))<.0001
        assert abs(centers[4,2]+.4)<.0002
        prev=None
        for i,seat in enumerate(chair):
            a,b=heights[i:i+2]
            mean=(a+b)/2
            line=centers[:,2]*(mean-seat-3.84)/.4+mean+knots*(b-a)/12
            axis=(zs[i]+zs[i+1])/2+knots*(zs[i+1]-zs[i])/12
            if prev is not None:
                assert prev[0]>axis[0] # Positive overlap, no axial gap.
                assert abs(np.interp(zs[i],*prev[1])-np.interp(zs[i],axis,line))<.004
            prev=axis[-1],(axis,line)
            assert abs(np.interp(zs[i],axis,line)-a)<.004
            assert abs(np.interp(zs[i+1],axis,line)-b)<.004
    for view in ['left','right']:
        p=root/('032'+tier+'-'+view+'.png')
        assert p.is_file()
        val=np.array(Image.open(p)).astype(int).mean(axis=-1)
        for x in range(47,753):
            indices=np.flatnonzero(val[290:355,x]<190)
            assert len(indices)>=2 and indices[-1]-indices[0]>13
    print('032'+tier,'aligned at bearings, continuous in both side views')
