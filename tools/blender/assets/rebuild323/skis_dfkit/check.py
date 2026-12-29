"""Verify the game-ready GLBs and compare the 800px six-view render set with the sheet."""
from pathlib import Path
import json,struct,io
import numpy as np
from PIL import Image
root=Path('/home/siduck/ssd/ironflare/rebuild323/dfkit')
spec=json.loads((root.parent/'spec.json').read_text())['034']
shared = None
for name,limit in [('034',924),('034-medium',1386),('034-high',1848)]:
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
    print(name,len(data),num,limit,xyz.min(0),xyz.max(0),len(texs),'OK')

sheet = Image.open('zig-out/environment-review/rebuild323/references/034-skis.png').convert('RGB')
patches = [
    ('entry','ash',(89,73,116,148),(180,83,202,148)),
    ('entry','ash tail',(109,416,131,539),(204,441,224,551)),
    ('entry','cider',(310,88,338,156),(419,86,439,168)),
    ('entry','cider tail',(284,412,301,553),(387,441,401,552)),
    ('entry','honey',(471,81,498,182),(557,87,576,182)),
    ('entry','honey tail',(467,421,487,547),(548,441,564,548)),
    ('entry','grip',(54,210,62,249),(146,226,153,265)),
    ('entry','strap',(101,297,125,310),(196,315,215,331)),
    ('entry','heel',(105,386,126,401),(199,407,217,426)),
    ('entry','snow',(97,574,177,590),(203,582,269,598)),
    ('back','tracking groove',(746,246,765,514),(590,278,610,532)),
]
for folder,name in [(root.parent/'before','034')]+[(root,k) for k in ('034','034-medium','034-high')]:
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
