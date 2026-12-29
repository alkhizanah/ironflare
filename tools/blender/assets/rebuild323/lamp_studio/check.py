"""Verify the game-ready GLBs and compare the 800px six-view render set with the sheet."""
from pathlib import Path
import json,struct,io
import numpy as np
from PIL import Image
root=Path('/home/siduck/ssd/ironflare/rebuild323/studio')
spec=json.loads((root.parent/'spec.json').read_text())['063']
shared = None
for name,limit in [('063',1338),('063-medium',2007),('063-high',2676)]:
    path = root/(name+'.glb')
    data=path.read_bytes()
    length=struct.unpack_from('<I',data,12)[0]
    doc=json.loads(data[20:20+length])
    assert len(doc['nodes']) == len(doc['meshes']) == 1
    assert not set(doc['nodes'][0]).intersection(('matrix','scale','rotation','translation'))
    def buf(ref):
        b=doc['bufferViews'][ref]
        off=length+28+b.get('byteOffset',0)
        return data[off:off+b['byteLength']]
    def get(i):
        a=doc['accessors'][i]
        return np.frombuffer(buf(a['bufferView']),dtype={5126:'f4',5123:'u2',5125:'u4'}[a['componentType']],offset=a.get('byteOffset',0),count=a['count']*{'VEC3':3,'VEC2':2,'SCALAR':1}[a['type']]).reshape(a['count'],-1)
    coords=[]
    num=0
    texs={}
    for prim in doc['meshes'][0]['primitives']:
        pos=get(prim['attributes']['POSITION'])
        uv=get(prim['attributes']['TEXCOORD_0'])
        n=get(prim['attributes']['NORMAL'])
        assert np.isfinite(uv).all() and np.allclose(np.linalg.norm(n,axis=1),1,atol=1e-4)
        tri=get(prim['indices']).reshape(-1,3)
        num+=len(tri)
        a,b,c=pos[tri].transpose(1,0,2)
        assert np.linalg.norm(np.cross(b-a,c-a),axis=1).min()>1e-10
        assert (np.cross(b-a,c-a)*n[tri].mean(1)).sum(1).min()>0
        assert np.isfinite(pos).all()
        p,q,r=uv[tri].transpose(1,0,2).astype(np.float64)
        signed_area=(q-p)[:,0]*(r-p)[:,1]-(q-p)[:,1]*(r-p)[:,0]
        assert abs(signed_area).min()>1e-12
        coords.append(pos)
        m=doc['materials'][prim['material']]
        assert m.get('alphaMode','OPAQUE')=='OPAQUE'
        ref=doc['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
        texs[m['name']]=buf(doc['images'][ref]['bufferView'])
        Image.open(io.BytesIO(texs[m['name']])).verify()
    if shared is None: shared = texs
    assert texs == shared
    xyz=np.vstack(coords)[:,[0,2,1]]*[1,-1,1]
    assert np.allclose(xyz.min(0),spec['lo'],atol=.002) and np.allclose(xyz.max(0),spec['hi'],atol=.002)
    assert num<=limit
    stats = json.loads((root/(name+'.stats.json')).read_text())
    assert stats['triangles']==num and stats['asset']==spec['asset']
    assert np.allclose(stats['lo'],xyz.min(0),atol=1e-5)
    assert np.allclose(stats['hi'],xyz.max(0),atol=1e-5)
    for tag in ('front','rear','entry','back','left','right'):
        assert (root/f'{name}-{tag}.png').stat().st_mtime_ns >= path.stat().st_mtime_ns
    print(name,len(data),num,limit,xyz.min(0),xyz.max(0),len(texs),'OK')

sheet = Image.open('zig-out/environment-review/rebuild323/references/063-lamp.png').convert('RGB')
patches = [
    ('entry','upper reflector',(178,31,217,57),(348,48,373,65)),
    ('entry','lower reflector',(241,82,278,106),(389,80,411,97)),
    ('entry','bezel',(170,24,221,28),(346,43,375,46)),
    ('entry','top stage',(252,162,266,253),(396,142,404,208)),
    ('entry','middle stage',(250,288,266,399),(394,254,405,345)),
    ('entry','main stage',(248,450,271,583),(393,393,406,497)),
    ('entry','collar',(244,414,276,427),(390,359,410,367)),
    ('entry','lid',(186,602,334,610),(347,514,453,520)),
    ('entry','hatch',(268,625,307,692),(411,536,431,567)),
    ('entry','vent',(202,635,244,682),(364,537,391,568)),
    ('back','rear fins',(678,27,728,60),(345,49,375,67)),
    ('back','main stage',(758,446,777,583),(394,393,406,497)),
    ('back','hatch',(707,638,742,689),(368,534,389,569)),
    ('left','cabinet',(220,1387,300,1464),(373,533,427,575)),
]
for folder,name in [(root.parent/'before','063')]+[(root,k) for k in ('063','063-medium','063-high')]:
    print(folder.name,name,'sheet, render, standard deviations')
    images = {v: Image.open(folder/f'{name}-{v}.png').convert('RGB') for v in ('front','rear','entry','back','left','right')}
    assert all(im.size==(800,640) for im in images.values())
    errors = []
    for view,mat,aa,bb in patches:
        a,b = np.asarray(sheet.crop(aa)),np.asarray(images[view].crop(bb))
        print('%-19s'%(view+' '+mat),a.mean((0,1)).round().astype(int),b.mean((0,1)).round().astype(int),
              round(a.mean(2).std()),round(b.mean(2).std()))
        errors.append(np.abs(a.mean((0,1))-b.mean((0,1))))
    print('Mean absolute channel difference',round(np.mean(errors),2))
