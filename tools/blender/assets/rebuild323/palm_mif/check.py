"""Check each binary GLB against the original envelope, paired renders and shared atlas."""
from pathlib import Path
from io import BytesIO
import struct,hashlib,json
import numpy as np
from PIL import Image
from match import compare
root=Path.home()/'ssd/ironflare/rebuild323'
from plan import ID,OUT as out
spec=json.loads((root/'spec.json').read_text())[ID]
images=set()
for tier,stem in enumerate((ID,ID+'-medium',ID+'-high')):
    cap=int(spec['cap']*(1+tier*.5))
    if not tier:cap=min(cap,json.loads((root/'before'/f'{ID}.stats.json').read_text())['triangles'])
    path=out/f'{stem}.glb'
    data=path.read_bytes()
    info=json.loads((out/f'{stem}.stats.json').read_text())
    n=struct.unpack_from('<I',data,12)[0]
    doc=json.loads(data[20:20+n])
    def view(i):
        info=doc['bufferViews'][i];offset=28+n+info.get('byteOffset',0)
        return data[offset:offset+info['byteLength']]
    def arr(i,m):
        info=doc['accessors'][i];dtype={5123:'<u2',5125:'<u4',5126:'<f4'}[info['componentType']]
        a=np.frombuffer(view(info['bufferView']),dtype=dtype).reshape(-1,m)
        assert np.isfinite(a).all()
        return a
    assert len(doc['meshes'])==len(doc['nodes'])==len(doc['materials'])==1
    assert not set(doc['nodes'][0]).intersection(['rotation','scale','translation','matrix'])
    [prim]=doc['meshes'][0]['primitives']
    attr=prim['attributes']
    p=arr(attr['POSITION'],3);uv=arr(attr['TEXCOORD_0'],2);normals=arr(attr['NORMAL'],3)
    t=arr(prim['indices'],3)
    assert len(t)==info['triangles']<=cap
    assert np.allclose(np.linalg.norm(normals,axis=1),1,atol=.0001)
    xyz=p[:,(0,2,1)]*np.array([1,-1,1])
    assert np.allclose(xyz.min(0),spec['lo'],atol=.002)
    assert np.allclose(xyz.max(0),spec['hi'],atol=.002)
    assert 0<=uv.min() and uv.max()<=1
    a,b,c=uv[t].transpose(1,0,2);u=b-a;v=c-a
    assert np.min(np.abs(u[:,0]*v[:,1]-u[:,1]*v[:,0]))>1e-10
    a,b,c=p[t].transpose(1,0,2)
    assert np.min(np.linalg.norm(np.cross(b-a,c-a),axis=1))>1e-9
    assert (np.einsum('ij,ij->i',np.cross(b-a,c-a),normals[t].mean(1))>0).all()
    assert len({tuple(sorted(map(tuple,tri))) for tri in p[t]})==len(t)
    [mat]=doc['materials']
    assert mat['alphaMode']=='MASK' and abs(mat['alphaCutoff']-.405)<.00001 and mat['doubleSided']
    tex=doc['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]
    payload=view(doc['images'][tex['source']]['bufferView'])
    images.add((mat['name'],hashlib.sha256(payload).hexdigest()))
    atlas=Image.open(BytesIO(payload))
    assert atlas.size==(2048,1024) and atlas.mode=='RGBA'
    mask=np.array(atlas.getchannel('A'))>255*mat['alphaCutoff']
    assert mask[:,:512].all()
    for i in range(8):
        x,y=512+768*(i%2),256*(i//2)
        cell=mask[y:y+256,x:x+768]
        assert .1<cell.mean()<.7 and cell[128,:750].all() and not cell[[0,-1],:].any(),(i,cell.mean())
    print(stem,len(t),'triangles, alpha coverage',round(mask[:,512:].mean(),3))
    for angle in ('front','rear','entry','back','left','right'):
        shot=out/f'{stem}-{angle}.png'
        assert shot.stat().st_mtime>=path.stat().st_mtime
        im=Image.open(shot);assert im.size==(800,640);im.verify()
    compare(out/f'{stem}-entry.png')
assert len(images)==1
print('Shared atlas',images)
