"""Verify the game-ready GLBs and compare the 800px six-view render set with the sheet."""
from pathlib import Path
import json,struct,io
import numpy as np
from PIL import Image
root=Path('/home/siduck/ssd/ironflare/rebuild323/dfkit')
spec=json.loads((root.parent/'spec.json').read_text())['017']
shared = None
for name,limit in [('017',588),('017-medium',882),('017-high',1176)]:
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
        coords.append(pos)
        m=doc['materials'][prim['material']]
        ref=doc['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
        texs[m['name']]=buf(doc['images'][ref]['bufferView'])
        Image.open(io.BytesIO(texs[m['name']])).verify()
    if shared is None: shared = texs
    assert texs == shared
    xyz=np.vstack(coords)[:,[0,2,1]]*[1,-1,1]
    assert np.allclose(xyz.min(0),spec['lo'],atol=.002) and np.allclose(xyz.max(0),spec['hi'],atol=.002)
    assert num<=limit
    print(name,len(data),num,limit,xyz.min(0),xyz.max(0),len(texs),'OK')

reference = Image.open('zig-out/environment-review/rebuild323/references/017-flood.png').convert('RGB')
patches = [
    ('entry','lens',(174,72,215,112),(347,72,374,99)),
    ('entry','left casting',(148,67,154,108),(332,69,336,103)),
    ('entry','cap',(158,32,227,42),(343,47,383,53)),
    ('entry','mast',(246,299,263,399),(373,252,387,344)),
    ('entry','strap',(242,246,266,254),(368,191,386,196)),
    ('entry','cabinet',(315,643,367,677),(417,552,442,576)),
    ('entry','slab',(220,714,367,729),(353,592,457,603)),
    ('entry','crossrail',(150,134,235,140),(331,119,371,124)),
    ('back','ribs',(670,54,740,96),(335,64,381,94)),
    ('left','casing',(258,822,300,841),(400,68,435,83)),
    ('left','visor',(327,819,352,827),(442,61,462,67)),
    ('left','yoke',(275,862,283,892),(416,98,422,118)),
]
for name in ('017','017-medium','017-high'):
    print(name,'sheet, render, standard deviations')
    images = {v: Image.open(root/f'{name}-{v}.png').convert('RGB') for v in ('entry','left','back')}
    assert reference.size==(1024,1536) and all(im.size==(800,640) for im in images.values())
    for view,mat,aa,bb in patches:
        a,b = np.asarray(reference.crop(aa)),np.asarray(images[view].crop(bb))
        print('%-13s'%mat,a.mean((0,1)).round().astype(int),b.mean((0,1)).round().astype(int),
              round(a.mean(2).std()),round(b.mean(2).std()))
