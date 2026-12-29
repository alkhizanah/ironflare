"""Verify the game-ready GLBs and compare the 800px six-view render set with the sheet."""
from pathlib import Path
import json,struct,io
import numpy as np
from PIL import Image
root=Path('/home/siduck/ssd/ironflare/rebuild323/dfkit')
spec=json.loads((root.parent/'spec.json').read_text())['050']
shared = None
for name,limit in [('050',3830),('050-medium',5757),('050-high',7676)]:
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

sheet = Image.open('zig-out/environment-review/rebuild323/references/050-cabins.png').convert('RGB')
patches = [
    ('entry','glass',(271,293,289,322),(326,370,336,396)),
    ('entry','upper glass',(351,139,371,168),(401,244,411,270)),
    ('entry','door',(333,339,360,374),(378,409,399,434)),
    ('entry','upper door',(415,135,450,143),(452,241,480,247)),
    ('entry','panel',(345,110,489,125),(397,215,516,231)),
    ('entry','fascia',(343,90,482,98),(395,200,517,207)),
    ('entry','dado',(274,351,317,377),(323,418,362,435)),
    ('entry','toe plate',(352,226,413,231),(331,323,383,326)),
    ('left','panel',(234,560,497,666),(163,126,510,239)),
    ('left','dado',(234,690,497,714),(163,269,510,298)),
    ('left','lower panel',(234,764,485,862),(166,367,451,485)),
    ('left','lower dado',(234,892,485,918),(166,514,451,541)),
    ('left','eave',(230,537,480,542),(160,98,508,104)),
]
for folder,name in [(root.parent/'before','050')]+[(root,k) for k in ('050','050-medium','050-high')]:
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
