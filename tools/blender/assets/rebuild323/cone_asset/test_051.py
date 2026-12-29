"""Check the packed physical response at the actual band heights in each GLB."""
from pathlib import Path
from PIL import Image
from io import BytesIO
import hashlib,sys,json,struct
import numpy as np

root=Path.home()/"ssd/ironflare/rebuild323/asset"
hashes=set()
for key in sys.argv[1:]:
    buf=(root/(key+".glb")).read_bytes()
    size=struct.unpack_from("<I",buf,12)[0]
    j=json.loads(buf[20:20+size])
    mat=next(m for m in j["materials"] if "PVC" in m["name"])
    sampler=mat["pbrMetallicRoughness"]["metallicRoughnessTexture"]["index"]
    im=j["images"][j["textures"][sampler]["source"]]
    view=j["bufferViews"][im["bufferView"]]
    offset=28+size+view["byteOffset"]
    png=buf[offset:offset+view["byteLength"]]
    hashes.add(hashlib.sha256(png).hexdigest())
    tex=np.asarray(Image.open(BytesIO(png)))
    def rough(z):
        v=round((5+982*(.743-z)/.689)*tex.shape[0]/1412)
        return np.median(tex[v-4:v+4,7:-7,1])/255
    assert rough(.36)<.34 and rough(.56)>.43 and rough(.23)>.43
    print(key,'sleeve/plastic roughness',rough(.36),rough(.56))
assert len(hashes)==1
