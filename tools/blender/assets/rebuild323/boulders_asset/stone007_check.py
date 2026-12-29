"""Validate source audits and actual GLB buffers, assemble six-direction reviews."""
from pathlib import Path
import json,hashlib,os,struct,sys
import numpy as np
from PIL import Image

D=Path(os.environ['TMPDIR'])/'boulders_asset323'
D.mkdir(exist_ok=True)
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['007']
KEYS=['007','007-medium','007-high']

def validate(key):
    for fmt in ('blend','glb'):
        name=OUT/f'{key}.{fmt}'
        report=json.loads((OUT/f'{key}.{fmt}.audit.json').read_text())
        assert report['technical_limits_passed'] and not report['findings']
        assert hashlib.sha256(name.read_bytes()).hexdigest()==report['input_sha256']
        assert all(t['packed'] and not t['missing'] for t in report['textures'])
    data=name.read_bytes()
    length=struct.unpack_from('<I',data,12)[0]
    doc=json.loads(data[20:20+length])
    assert len(doc['nodes'])==len(doc['meshes'])==1
    assert not set(doc['nodes'][0])&{'matrix','scale','rotation','translation'}
    def view(idx):
        info=doc['bufferViews'][idx]
        a=28+length+info.get('byteOffset',0)
        return data[a:a+info['byteLength']]
    def array(idx):
        ac=doc['accessors'][idx]
        dtype={5126:'<f4',5123:'<u2',5125:'<u4'}[ac['componentType']]
        return np.frombuffer(view(ac['bufferView']),dtype).reshape(ac['count'],-1)
    def vec3(idx):
        return array(idx)[:,[0,2,1]]*[1,-1,1]
    textures={}
    points=[]
    triangles=0
    for prim in doc['meshes'][0]['primitives']:
        mat=doc['materials'][prim['material']]
        idx=mat['pbrMetallicRoughness']['baseColorTexture']['index']
        img=doc['images'][doc['textures'][idx]['source']]
        payload=view(img['bufferView'])
        assert payload[:2]==b'\xff\xd8'
        textures[mat['name']]=hashlib.sha256(payload).hexdigest()
        attrs=prim['attributes']
        pos=vec3(attrs['POSITION'])
        normal=vec3(attrs['NORMAL'])
        uv=array(attrs['TEXCOORD_0'])
        assert np.all(np.abs(np.linalg.norm(normal,axis=1)-1)<.0001)
        indices=array(prim['indices']).reshape(-1,3)
        triangles+=len(indices)
        tri=pos[indices]
        axes=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        assert np.all(np.linalg.norm(axes,axis=1)>1e-8)
        uvs=uv[indices]
        assert np.min(np.abs(np.linalg.det(uvs[:,1:]-uvs[:,:1])))>1e-9
        print(key,mat['name'],len(indices),'triangles',len(payload),'bytes',textures[mat['name']][:10])
        if 'Spindrift' in mat['name']:
            assert np.min(axes[:,2])>0, 'Folded snow triangle'
            floor=tri
        else:
            rock_triangles=tri
        points.extend(pos)
    # Join positions across the GLB's split normals and UV seam. The ten
    # separate outcrops all have to emerge from the same snow surface.
    links={}
    for triangle in rock_triangles:
        xyz=[tuple(a) for a in triangle]
        for pt in xyz:
            links.setdefault(pt,set()).update(xyz)
    def cross(a,b):
        return a[:,0]*b[:,1]-a[:,1]*b[:,0]
    a,b,c=floor.transpose(1,0,2)
    count=0
    while links:
        found=set()
        current=[next(iter(links))]
        while current:
            pt=current.pop()
            if pt not in found:
                found.add(pt)
                current.extend(links.pop(pt))
        distances=[]
        for pt in found:
            h=cross(b-a,c-a)
            u=cross(pt-a,c-a)/h
            v=cross(b-a,pt-a)/h
            inside=(u>=0)&(v>=0)&(u+v<=1)
            z=a[:,2]+(b[:,2]-a[:,2])*u+(c[:,2]-a[:,2])*v
            distances.extend(pt[2]-z[inside])
        assert min(distances)<0<max(distances), 'A stone is detached or buried'
        count+=1
    print(key, count, 'separate blocks intersect the drift')
    assert count==10
    assert triangles==report['counts']['triangles_with_instances']<=[777,1165,1554][KEYS.index(key)]
    np.testing.assert_allclose(np.min(points,axis=0),SPEC['lo'],atol=.002)
    np.testing.assert_allclose(np.max(points,axis=0),SPEC['hi'],atol=.002)
    return textures

def review(key):
    board=Image.new('RGB',(1200,640))
    for i,angle in enumerate('front rear entry back left right'.split()):
        image=Image.open(OUT/f'{key}-{angle}.png')
        assert image.size==(800,640)
        board.paste(image.resize((400,320),Image.Resampling.LANCZOS),(i%3*400,i//3*320))
    board.save(D/f'{key}-overview.png')

if __name__=='__main__':
    keys=sys.argv[1:] or KEYS
    materials=[validate(k) for k in keys]
    assert all(m==materials[0] for m in materials)
    for key in keys:
        if (OUT/f'{key}-right.png').exists():
            review(key)
