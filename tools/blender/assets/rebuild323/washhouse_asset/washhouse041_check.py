"""Validate source audits and actual GLB buffers, assemble six-direction reviews."""
from pathlib import Path
import json,hashlib,os,struct,sys
import numpy as np
from PIL import Image

D=Path(os.environ['TMPDIR'])/'washhouse_asset323'
D.mkdir(exist_ok=True)
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['041']
KEYS=['041','041-medium','041-high']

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
        assert payload[:2] in (b'\xff\xd8',b'\x89P')
        textures[mat['name']]=hashlib.sha256(payload).hexdigest()
        attrs=prim['attributes']
        pos=vec3(attrs['POSITION'])
        normal=vec3(attrs['NORMAL'])
        uv=array(attrs['TEXCOORD_0'])
        assert np.all(np.abs(np.linalg.norm(normal,axis=1)-1)<.0001)
        assert np.all(np.isfinite(uv)) and np.min(uv)>=0 and np.max(uv)<=1
        assert np.all(np.isfinite(pos))
        indices=array(prim['indices']).reshape(-1,3)
        triangles+=len(indices)
        tri=pos[indices]
        axes=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        assert np.all(np.linalg.norm(axes,axis=1)>1e-8)
        assert np.all(np.sum(axes*normal[indices].mean(axis=1),axis=1)>0)
        uvs=uv[indices]
        assert np.min(np.abs(np.linalg.det(uvs[:,1:]-uvs[:,:1])))>1e-9
        if mat['name']=='Zinc':
            for bay in [-3.15,-1.05,1.05,3.15]:
                # A separate strike, a pair of hinges and a three-slot grille.
                plate=pos[(pos[:,0]>bay+.34)&(pos[:,0]<bay+.48)&(pos[:,2]>1.19)&(pos[:,2]<1.58)]
                assert len(plate)>=16 and np.ptp(plate[:,1])>.16
                for z in (.487,2.312):
                    strap=pos[(pos[:,0]>bay-.62)&(pos[:,0]<bay-.24)&(abs(pos[:,2]-z)<.12)]
                    assert np.ptp(strap[:,0])>.32
                for z in [2.012,2.129,2.246]:
                    assert (abs(pos[:,2]-z)<.001)[abs(pos[:,0]-bay)<.219].any()
        if mat['name']=='Lantern glass':
            assert abs(pos[:,0].mean())<.001 and np.ptp(pos[:,2])>.30
        if mat['name']=='Snow':
            path=pos[(pos[:,1]<-2.2)&(pos[:,2]<.4)]
            assert np.ptp(path[:,0])>8.85 and np.ptp(path[:,1])>.44
        print(key,mat['name'],len(indices),'triangles',len(payload),'bytes',textures[mat['name']][:10])
        points.extend(pos)
    assert set(textures)==set(["Oiled larch","Zinc","Lantern glass","Snow","Stone"])
    assert len(set(textures.values()))==len(doc['images'])==1
    assert triangles==report['counts']['triangles_with_instances']<=[2300,3453,4604][KEYS.index(key)]
    np.testing.assert_allclose(np.min(points,axis=0),SPEC['lo'],atol=.002)
    np.testing.assert_allclose(np.max(points,axis=0),SPEC['hi'],atol=.002)
    print(key,triangles,'triangles. Bounds, pivot, packed materials, normals and UV areas passed.')
    colors(key)
    return textures

def review(key):
    board=Image.new('RGB',(1200,640))
    for i,angle in enumerate('front rear entry back left right'.split()):
        image=Image.open(OUT/f'{key}-{angle}.png')
        assert image.size==(800,640)
        board.paste(image.resize((400,320),Image.Resampling.LANCZOS),(i%3*400,i//3*320))
    board.save(D/f'{key}-overview.png')

def colors(key):
    ref=np.array(Image.open('zig-out/environment-review/rebuild323/references/041-washhouse.png').convert('RGB'))
    patches={"leaf":["entry",[130,214,201,317],[130,344,180,417]],"latch":["entry",[209,252,215,278],[188,372,194,390]],"rear boards":["back",[1079,153,1597,325],[176,273,619,395]],"side boards":["right",[1158,530,1264,664],[201,252,332,370]],"central post":["entry",[433,228,454,351],[379,340,393,441]],"lantern":["entry",[439,184,450,200],[382,327,392,341]],"snow":["back",[1361,372,1600,383],[420,442,614,454]],"threshold":["entry",[94,373,228,380],[107,469,218,473]]}
    print('Median sRGB patches, reference then actual studio')
    for label,(view,source,target) in patches.items():
        path=OUT/f'{key}-{view}.png'
        if not path.exists():continue
        im=np.array(Image.open(path).convert('RGB'))
        def med(a,box):
            x,y,r,b=box
            return np.median(a[y:b,x:r].reshape(-1,3),axis=0).astype(int)
        print(label,med(ref,source),med(im,target))

if __name__=='__main__':
    keys=sys.argv[1:] or KEYS
    materials=[validate(k) for k in keys]
    assert all(m==materials[0] for m in materials)
    for key in keys:
        if all((OUT/f'{key}-{a}.png').exists() for a in 'front rear entry back left right'.split()):
            review(key)
