"""Validate source audits and actual GLB buffers, assemble six-direction reviews."""
from pathlib import Path
import json,hashlib,os,struct,sys
import numpy as np
from PIL import Image

D=Path(os.environ['TMPDIR'])/'finger_asset323'
D.mkdir(exist_ok=True)
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['015']
KEYS=['015','015-medium','015-high']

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
        print(key,mat['name'],len(indices),'triangles',len(payload),'bytes',textures[mat['name']][:10])
        points.extend(pos)
        if mat['name']=='Limewash':
            # Recover each blank blade from the GLB, project the tip relative
            # to the post centre and check the physical bearing and kerf.
            for z,angle in [(2.16,162),(1.88,-18),(1.60,-140),(1.38,42)]:
                a=np.deg2rad(angle)
                d=np.array([np.cos(a),np.sin(a)])
                n=np.array([-np.sin(a),np.cos(a)])
                xyz=pos[np.abs(pos[:,2]-z)<.1]
                assert abs((min(xyz[:,2])+max(xyz[:,2]))*.5-z)<1e-5
                bounds=xyz[:,:2]@n
                np.testing.assert_allclose([min(bounds),max(bounds)],[-.025,.025],atol=1e-5)
                tip=xyz[:,:2]@d
                assert .65<np.ptp(tip)<.70
                print(key,z,angle,round(np.ptp(tip),5))
        if mat['name']=='Black iron':
            assert all(any(abs(pos[:,2]-z)<.035) for z in (2.16,1.88,1.60,1.38))
    assert set(textures)=={'Larch','Limewash','Black iron','Blue enamel','Powder'}
    assert len(set(textures.values()))==len(doc['images'])==1
    assert triangles==report['counts']['triangles_with_instances']<=[428,642,856][KEYS.index(key)]
    np.testing.assert_allclose(np.min(points,axis=0),SPEC['lo'],atol=.002)
    np.testing.assert_allclose(np.max(points,axis=0),SPEC['hi'],atol=.002)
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
    ref=np.array(Image.open('zig-out/environment-review/rebuild323/references/015-finger.png').convert('RGB'))
    im=np.array(Image.open(OUT/f'{key}-entry.png').convert('RGB'))
    patches={
        'limewash':(10,[(222,77),(260,81),(375,157),(429,160),(225,226),(251,224),(402,277),(440,282)], [(273,108),(321,108),(467,173),(522,174),(300,238),(338,237),(460,284),(492,284)]),
        'post':(8,[(307,131),(327,104),(311,260),(327,309),(307,379),(324,431),(323,480),(310,505)],[(391,143),(406,143),(395,213),(393,315),(403,339),(391,405),(404,441),(397,487)]),
        'strap':(5,[(301,82),(330,158),(300,221),(332,281)],[(374,109),(416,173),(389,237),(426,285)]),
        'blue':(7,[(305,342),(325,342),(331,344)],[(390,370),(398,370),(410,370)]),
        'snow':(10,[(246,562),(322,558),(290,547),(385,566)],[(344,581),(381,565),(406,580),(446,576)]),
        'cap':(4,[(301,38),(331,38),(319,38)],[(385,62),(400,62),(415,62)])}
    for label,(k,source,target) in patches.items():
        def med(a,points):
            pixels=np.vstack([a[y-k:y+k,x-k:x+k].reshape(-1,3) for x,y in points])
            return np.median(pixels,axis=0).astype(int)
        print(label,med(ref,source),med(im,target))

if __name__=='__main__':
    keys=sys.argv[1:] or KEYS
    materials=[validate(k) for k in keys]
    assert all(m==materials[0] for m in materials)
    for key in keys:
        if all((OUT/f'{key}-{a}.png').exists() for a in 'front rear entry back left right'.split()):
            review(key)
