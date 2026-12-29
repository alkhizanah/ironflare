"""Validate source audits and actual GLB buffers, assemble six-direction reviews."""
from pathlib import Path
import json,hashlib,os,struct,sys
import numpy as np
from PIL import Image

D=Path(os.environ['TMPDIR'])/'trough_asset323'
D.mkdir(exist_ok=True)
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['040']
KEYS=['040','040-medium','040-high']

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
        if mat['name']=='Spring water':
            assert len(indices)==2
            np.testing.assert_allclose(pos.min(0),[-.204,-.7901,.521],atol=.0001)
            np.testing.assert_allclose(pos.max(0),[.204,.84397,.521],atol=.0001)
            assert np.min(normal[:,2])>.999
        if mat['name']=='Powder':
            # The middle remains free of snow end to end.
            assert np.all((np.abs(pos[:,0])>.24)|(pos[:,1]<-.86))
        if mat['name']=='Oiled fir':
            # Both ground sleepers and the post have flat bearing faces.
            feet=pos[pos[:,2]<.00001]
            for y in [-.935,-.575,.630]:
                assert np.sum(abs(feet[:,1]-y)<.161)>=4
        print(key,mat['name'],len(indices),'triangles',len(payload),'bytes',textures[mat['name']][:10])
        points.extend(pos)
    assert set(textures)==set(["Oiled fir","Adzed basin","Zinc","Powder","Spring water"])
    assert len(set(textures.values()))==len(doc['images'])==1
    assert triangles==report['counts']['triangles_with_instances']<=[503,754,1006][KEYS.index(key)]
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
    ref=np.array(Image.open('zig-out/environment-review/rebuild323/references/040-trough.png').convert('RGB'))
    patches={"timber":["right",[1005,709,1362,789],[226,281,568,347]],"post":["right",[822,638,852,931],[50,243,79,447]],"zinc":["right",[931,703,953,790],[164,272,184,346]],"cut":["back",[1041,241,1225,333],[331,369,471,423]],"foot":["right",[920,899,1039,944],[148,454,244,492]],"snow":["right",[829,577,846,588],[57,155,78,163]]}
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
