"""Verify actual front and rear pocket depth from the exported GLBs."""
from pathlib import Path
import json,struct,sys
import numpy as np
from paint import TIES

folder=Path.home()/"ssd/ironflare/rebuild323/asset"
for key in sys.argv[1:]:
    blob=(folder/(key+".glb")).read_bytes()
    size=struct.unpack_from("<I",blob,12)[0]
    doc=json.loads(blob[20:20+size])
    def data(i,dtype):
        a=doc["accessors"][i]
        v=doc["bufferViews"][a["bufferView"]]
        offset=28+size+v.get("byteOffset",0)+a.get("byteOffset",0)
        return np.frombuffer(blob,dtype=dtype,count=a["count"],offset=offset)
    prim=next(p for p in doc["meshes"][0]["primitives"] if "cement" in doc["materials"][p["material"]]["name"])
    xyz=data(prim["attributes"]["POSITION"],"(3,)<f4")
    tri=xyz[data(prim["indices"],"<u2")].reshape(-1,3,3)[:,:,[0,2,1]]
    tri[:,:,1]*=-1
    a,b,c=tri.transpose(1,0,2)
    u=b-a
    v=c-a
    d=u[:,0]*v[:,2]-v[:,0]*u[:,2]
    for x,z in TIES:
        m=abs(d)>1e-10
        ux=((x-a[:,0])*v[:,2]-(z-a[:,2])*v[:,0])/np.where(m,d,1)
        uy=(u[:,0]*(z-a[:,2])-u[:,2]*(x-a[:,0]))/np.where(m,d,1)
        use=m&(ux>=-1e-5)&(uy>=-1e-5)&(ux+uy<=1.00001)
        hits=(a[:,1]+u[:,1]*ux+v[:,1]*uy)[use]
        assert len(hits)>=2 and -.122<hits.min()<-.111 and .111<hits.max()<.122
    print(key,"32 sockets recessed at least 28 mm with no face spanning their centres")
