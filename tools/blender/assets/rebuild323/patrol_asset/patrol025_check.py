"""Validate source audits and actual GLB buffers, assemble six-direction reviews."""
from pathlib import Path
import json,hashlib,os,struct,sys
import numpy as np
from PIL import Image

D=Path(os.environ['TMPDIR'])/'patrol_asset323'
D.mkdir(exist_ok=True)
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['025']
KEYS=['025','025-medium','025-high']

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
        if mat["name"]=="Thermal glass":
            # The old cabin has three openings, no rear glass.
            assert len(indices)==6
            centers=[]
            for axis,side in ((1,-1),(0,1),(0,-1)):
                group=pos[np.isclose(pos[:,axis],side*1.87)]
                assert len(group)==4
                centers.append(group.mean(axis=0))
            np.testing.assert_allclose(centers,[[-.83,-1.87,2.221],[1.87,0,2.048],[-1.87,0,2.048]],atol=.0001)
        if mat["name"]=="Galvanized steel":
            mast=pos[np.isclose(pos[:,2],5.56)]
            assert np.allclose(np.linalg.norm(mast[:,:2]-[1.35,1.55],axis=1),.032,atol=.0001)
        print(key,mat['name'],len(indices),'triangles',len(payload),'bytes',textures[mat['name']][:10])
        points.extend(pos)
    assert set(textures)=={'Painted pine','Thermal glass','Galvanized steel','Powder','Ice'}
    assert len(set(textures.values()))==len(doc['images'])==1
    assert triangles==report['counts']['triangles_with_instances']<=[1439,2158,2878][KEYS.index(key)]
    np.testing.assert_allclose(np.min(points,axis=0),SPEC['lo'],atol=.002)
    np.testing.assert_allclose(np.max(points,axis=0),SPEC['hi'],atol=.002)
    print(key,triangles,'triangles. Bounds, pivot, three openings, antenna, packed materials, normals and UV areas passed.')
    if all((OUT/f'{key}-{a}.png').is_file() for a in ('entry','right')):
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
    ref=np.array(Image.open('zig-out/environment-review/rebuild323/references/025-patrol.png').convert('RGB'))
    im=np.array(Image.open(OUT/f'{key}-entry.png').convert('RGB'))
    print('Median sRGB values for reference and studio entry view')
    patches={
      'clapboards':((126,409,326,521),(245,468,378,548)),
      'door leaf':((384,350,457,473),(463,430,526,525)),
      'trim':((355,305,366,507),(445,371,452,565)),
      'shutter':((160,249,285,317),(267,327,366,384)),
      'window':((159,328,208,372),(268,393,308,444)),
      'snow':((121,146,502,158),(274,253,536,263)),
      'fascia':((185,172,481,182),(284,276,518,285)),
      'post':((95,264,107,492),(205,377,218,542)),
      'base':((149,554,311,565),(378,592,423,600))}
    for label,(source,target) in patches.items():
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
