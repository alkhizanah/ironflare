"""Verify the game-ready GLBs and compare the 800px six-view render set with the sheet."""
from pathlib import Path
import json,struct,io
import numpy as np
from PIL import Image
root=Path('/home/siduck/ssd/ironflare/rebuild323/studio')
spec=json.loads((root.parent/'spec.json').read_text())['062']
shared = None
for name,limit in [('062',468),('062-medium',702),('062-high',936)]:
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

sheet = Image.open('zig-out/environment-review/rebuild323/references/062-ibc.png').convert('RGB')
patches = [
    ('entry','crown',(190,82,317,93),(277,114,390,130)),
    ('entry','cap',(364,38,450,54),(440,91,520,106)),
    ('entry','plastic west',(151,135,215,206),(241,195,300,245)),
    ('entry','plastic east',(401,137,485,198),(492,202,557,245)),
    ('entry','plastic low',(253,372,359,431),(341,433,441,479)),
    ('entry','upright',(231,128,241,194),(321,192,329,243)),
    ('entry','rim',(248,100,340,109),(338,148,422,156)),
    ('entry','placard',(254,300,339,319),(342,349,424,368)),
    ('entry','outlet',(428,438,453,461),(521,465,542,488)),
    ('entry','pallet',(293,514,329,542),(382,554,421,579)),
    ('back','plastic',(794,140,837,198),(249,193,304,244)),
    ('back','plastic low',(876,380,994,463),(342,428,454,495)),
    ('left','tank',(203,754,257,813),(289,195,338,253)),
    ('right','tank',(975,756,1032,817),(462,198,514,252)),
]
for folder,name in [(root.parent/'before','062')]+[(root,k) for k in ('062','062-medium','062-high')]:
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
