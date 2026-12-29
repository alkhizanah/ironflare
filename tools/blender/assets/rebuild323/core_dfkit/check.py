"""Verify the game-ready GLBs and compare the 800px six-view render set with the sheet."""
from pathlib import Path
import json,struct,io
import numpy as np
from PIL import Image
root=Path('/home/siduck/ssd/ironflare/rebuild323/dfkit')
spec=json.loads((root.parent/'spec.json').read_text())['052']
shared = None
for name,limit in [('052',652),('052-medium',978),('052-high',1304)]:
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
    from collections import Counter
    wall_edges=Counter()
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
        if m['name'] in ('Fair face','Plywood face','Arris','Crown','Socket'):
            for t in tri:
                for i,j in zip(t,np.roll(t,-1)):
                    a,b = tuple(pos[i]),tuple(pos[j])
                    wall_edges[a,b]+=1
        ref=doc['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
        texs[m['name']]=buf(doc['images'][ref]['bufferView'])
        Image.open(io.BytesIO(texs[m['name']])).verify()
    if shared is None: shared = texs
    assert texs == shared
    xyz=np.vstack(coords)[:,[0,2,1]]*[1,-1,1]
    assert np.allclose(xyz.min(0),spec['lo'],atol=.002) and np.allclose(xyz.max(0),spec['hi'],atol=.002)
    assert num<=limit
    # Every lip has a matching inner wall, and all wall triangles face outward.
    assert all(v==1 and wall_edges[b,a]==1 for (a,b),v in wall_edges.items())
    stats = json.loads((root/(name+'.stats.json')).read_text())
    assert stats['triangles']==num and stats['asset']==spec['asset']
    assert np.allclose(stats['lo'],xyz.min(0),atol=1e-5)
    assert np.allclose(stats['hi'],xyz.max(0),atol=1e-5)
    for tag in ('front','rear','entry','back','left','right'):
        assert (root/f'{name}-{tag}.png').stat().st_mtime_ns >= path.stat().st_mtime_ns
    print(name,len(data),num,limit,xyz.min(0),xyz.max(0),len(texs),'OK')

sheet = Image.open('zig-out/environment-review/rebuild323/references/052-core.png').convert('RGB')
patches = [
    ('entry','upper lift',(78,169,147,295),(241,128,297,240)),
    ('entry','center',(171,109,218,293),(326,78,360,250)),
    ('entry','outer panel',(368,183,434,302),(497,143,558,247)),
    ('entry','socket',(137,150,143,156),(290,112,295,117)),
    ('entry','lower lift',(112,491,151,590),(271,417,307,530)),
    ('entry','patch',(105,391,125,402),(263,334,277,343)),
    ('entry','soil',(176,675,236,693),(324,588,384,605)),
    ('back','upper lift',(588,172,660,284),(242,138,305,245)),
    ('back','lower lift',(685,493,744,572),(327,427,385,504)),
    ('back','outer panel',(890,181,948,302),(500,145,551,246)),
    ('left','edge',(245,888,267,1102),(390,125,408,268)),
    ('right','edge',(759,889,777,1113),(391,128,408,266)),
]
for folder,name in [(root.parent/'before','052')]+[(root,k) for k in ('052','052-medium','052-high')]:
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
