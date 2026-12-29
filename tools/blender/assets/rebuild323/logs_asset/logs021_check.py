"""Validate source audits and actual GLB buffers, assemble six-direction reviews."""
from pathlib import Path
import json,hashlib,os,struct,sys
import numpy as np
from PIL import Image

D=Path(os.environ['TMPDIR'])/'logs_asset323'
D.mkdir(exist_ok=True)
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['021']
KEYS=['021','021-medium','021-high']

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
        if mat['name']=='Powder snow':
            assert mat['alphaMode']=='MASK' and np.all(axes[:,2]>0)
        if mat['name']=='End grain':
            assert mat['alphaMode']=='MASK'
            assert len(indices)==15*4 + 4*([8,12,16][KEYS.index(key)]-2)
            # Group 4 front/back cap vertices by their atlas tile. Verify that
            # both projected ends belong to the same 15 rounds.
            centers=[]
            for i in range(15):
                selected=pos[(uv[:,0]*1024//256==i%4)&(uv[:,1]*1024//256==i//4)]
                assert len(selected)==8
                front=selected[selected[:,1]<0]
                back=selected[selected[:,1]>0]
                assert len(front)==len(back)==4
                np.testing.assert_allclose(front.mean(0)[[0,2]],back.mean(0)[[0,2]],atol=.0043)
                centers.append(front.mean(0))
            centers=np.array(centers)
            np.testing.assert_array_equal(np.histogram(centers[:,2],bins=[.15,.48,.75,1.05])[0],[6,5,4])
            assert .125<np.ptp(centers[:,1])<.146
            print('Recess spread',np.ptp(centers[:,1]))
            skids=pos[(uv[:,0]>.75)&(uv[:,1]>.75)]
            for sign in (-1,1):
                sole=skids[skids[:,1]*sign>0]
                np.testing.assert_allclose([sole[:,0].min(),sole[:,0].max(),sole[:,2].min()],[-1.,1.,.0121],atol=1e-6)
    assert set(textures)=={'Scaly pine','End grain','Powder snow'}
    assert len(set(textures.values()))==3
    assert len(doc['images'])==3
    assert triangles==report['counts']['triangles_with_instances']<=[796,1194,1592][KEYS.index(key)]
    np.testing.assert_allclose(np.min(points,axis=0),SPEC['lo'],atol=.002)
    np.testing.assert_allclose(np.max(points,axis=0),SPEC['hi'],atol=.002)
    if all((OUT/f'{key}-{a}.png').is_file() for a in ('entry','right')):
        colors(key,centers)
    return textures

def review(key):
    board=Image.new('RGB',(1200,640))
    for i,angle in enumerate('front rear entry back left right'.split()):
        image=Image.open(OUT/f'{key}-{angle}.png')
        assert image.size==(800,640)
        board.paste(image.resize((400,320),Image.Resampling.LANCZOS),(i%3*400,i//3*320))
    board.save(D/f'{key}-overview.png')

def colors(key,centers):
    ref=np.array(Image.open('zig-out/environment-review/rebuild323/references/021-logs.png').convert('RGB'))
    im=np.array(Image.open(OUT/f'{key}-entry.png').convert('RGB'))
    side=np.array(Image.open(OUT/f'{key}-right.png').convert('RGB'))
    def med(a,points,k=10):
        pixels=np.vstack([a[y-k:y+k,x-k:x+k].reshape(-1,3) for x,y in points])
        return np.median(pixels,axis=0).astype(int)
    scale=800/1.12/2
    xy=[(round(400+x*scale),round(320-((z-.55155)*.99863+(y+.00389)*.052336)*scale)) for x,y,z in centers]
    sample=[(106,360),(219,360),(330,360),(445,360),(555,360),(669,360),(165,263),(282,263),(390,263),(499,263),(618,263),(232,168),(342,168),(445,168),(560,168)]
    print('Cuts',med(ref,sample,27),med(im,xy,27))
    print('Bark',med(ref,[(157,628),(242,624),(408,624),(610,624),(134,749),(322,749),(429,749),(589,749),(149,864),(301,864),(445,864),(559,864)],33),med(side,[(x,y) for y in (170,313,449) for x in (172,322,446,586)],33))
    print('Skids',med(ref,[(147,425),(306,425),(469,425),(636,425)],14),med(im,[(135,498),(275,498),(440,498),(627,498)],15))
    print('Skid ends',med(ref,[(178,948),(605,948),(948,948),(1362,948)],15),med(side,[(185,563),(632,563)],16))
    print('Snow',med(ref,[(284,103),(374,103),(488,103),(344,579),(519,576)],8),med(im,[(275,149),(390,155),(500,150)],8))

if __name__=='__main__':
    keys=sys.argv[1:] or KEYS
    materials=[validate(k) for k in keys]
    assert all(m==materials[0] for m in materials)
    for key in keys:
        if all((OUT/f'{key}-{a}.png').exists() for a in 'front rear entry back left right'.split()):
            review(key)
