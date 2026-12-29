"""Validate source audits and actual GLB buffers, assemble six-direction reviews."""
from pathlib import Path
import json,hashlib,os,struct,sys,importlib
import numpy as np
from PIL import Image

D=Path(os.environ['TMPDIR'])/'scaffolding323'
D.mkdir(exist_ok=True)
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'dfkit'
SPECS=json.loads((ROOT/'spec.json').read_text())
def validate(key):
    SPEC=SPECS[key[:3]]
    art=importlib.import_module('paint'+key[:3])
    name=OUT/f'{key}.glb'
    cap=int(SPEC['cap']*(1+.5*('','-medium','-high').index(key[3:])))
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
    positions={}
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
        if mat['name']=='Pole mouths':
            import io
            assert mat['alphaMode']=='MASK' and mat['alphaCutoff']==.5
            alpha=np.asarray(Image.open(io.BytesIO(payload)))[:,:,3]
            assert set(np.unique(alpha))=={0,255}
            x,y,w,h=art.RECT['rim']
            cut=alpha[y:y+h,x:x+w]
            assert cut[h//2,w//2]==0 and cut[h//2,17]==255
            assert .17<np.mean(cut==255)<.23
            assert len(indices)==80
            mouths=tri.reshape(40,-1,3)
            centers=(mouths.max(axis=1)+mouths.min(axis=1))/2
            assert np.count_nonzero(centers[:,0]<0)==20
            assert np.count_nonzero(axes[:,0]*tri[:,0,0]>0)==80
            for end in (-1,1):
                zs,n=np.unique(np.round(centers[centers[:,0]*end>0,2],4),return_counts=True)
                assert len(zs)==4 and np.all(n==5)
            print('Forty annular cuts with open centers in four rows of five at each end.')
        uvs=uv[indices]
        assert np.min(np.abs(np.linalg.det(uvs[:,1:]-uvs[:,:1])))>1e-9
        print(key,mat['name'],len(indices),'triangles',len(payload),'bytes',textures[mat['name']][:10])
        points.extend(pos)
        positions[mat["name"]]=pos

    assert set(textures)=={a[0] for a in art.MATS}
    assert len(set(textures.values()))==len(doc['images'])==1
    assert triangles<=cap
    np.testing.assert_allclose(np.min(points,axis=0),SPEC['lo'],atol=.002)
    np.testing.assert_allclose(np.max(points,axis=0),SPEC['hi'],atol=.002)
    print(key,triangles,'triangles. Bounds, pivot, packed materials, normals and UV areas passed.')
    return textures

def review(key):
    board=Image.new('RGB',(1200,640))
    for i,angle in enumerate('front rear entry back left right'.split()):
        image=Image.open(OUT/f'{key}-{angle}.png')
        assert image.size==(800,640)
        board.paste(image.resize((400,320),Image.Resampling.LANCZOS),(i%3*400,i//3*320))
    board.save(D/f'{key}-overview.png')


def colors(key):
    n=key[:3]
    sheet=Image.open(next(Path('zig-out/environment-review/rebuild323/references').glob(n+'-*.png')))
    def sample(im,rect):
        return np.median(np.array(im.crop(rect).convert('RGB')),axis=(0,1)).astype(int).tolist()
    for k,r,angle,rect in importlib.import_module('paint'+n).SAMPLES:
        print(key,k,'sheet',sample(sheet,r),'render',sample(Image.open(OUT/f'{key}-{angle}.png'),rect))

if __name__=='__main__':
    hashes={}
    for key in sys.argv[1:]:
        if key.startswith('--'):continue
        mats=validate(key)
        assert mats==hashes.setdefault(key[:3],mats)
        if '--review' in sys.argv:
            colors(key)
            if all((OUT/f'{key}-{v}.png').is_file() for v in 'entry back left right front rear'.split()):review(key)
