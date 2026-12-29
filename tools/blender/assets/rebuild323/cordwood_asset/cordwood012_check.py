"""Validate source audits and actual GLB buffers, assemble six-direction reviews."""
from pathlib import Path
import json,hashlib,os,struct,sys
import numpy as np
from PIL import Image

D=Path(os.environ['TMPDIR'])/'cordwood_asset323'
D.mkdir(exist_ok=True)
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['012']
KEYS=['012','012-medium','012-high']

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
        if mat['name']=='End grain':
            assert mat['alphaMode']=='MASK'
            assert len(indices)==34*4
            # Group 4 front/back cap vertices by their atlas tile. Verify that
            # both projected ends belong to the same 34 rounds.
            centers=[]
            for i in range(34):
                selected=pos[(uv[:,0]*1024//170==i%6)&(uv[:,1]*1024//170==i//6)]
                assert len(selected)==8
                front=selected[selected[:,1]<0]
                back=selected[selected[:,1]>0]
                assert len(front)==len(back)==4
                np.testing.assert_allclose(front.mean(0)[[0,2]],back.mean(0)[[0,2]],atol=.0005)
                centers.append(front.mean(0))
            print('Recess spread',np.ptp(np.array(centers)[:,1]))
    assert set(textures)=={'Weathered spruce','End grain','Forged strap','Settled snow'}
    assert len(set(textures.values()))==2
    assert len(doc['images'])==2
    assert triangles==report['counts']['triangles_with_instances']<=[724,1086,1448][KEYS.index(key)]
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
    ref=np.array(Image.open('zig-out/environment-review/rebuild323/references/012-cordwood.png').convert('RGB'))
    im=np.array(Image.open(OUT/f'{key}-entry.png').convert('RGB'))
    side=np.array(Image.open(OUT/f'{key}-right.png').convert('RGB'))
    def med(a,points,k=10):
        pixels=np.vstack([a[y-k:y+k,x-k:x+k].reshape(-1,3) for x,y in points])
        return np.median(pixels,axis=0).astype(int)
    scale=800/1.12/1.97
    xy=[(round(400+x*scale),round(320-((z-.53)*.99863+(y+.01479)*.052336)*scale)) for x,y,z in centers]
    sample=[(145,173),(218,177),(283,163),(348,176),(405,177),(462,167),(537,175),(636,172),(111,233),(191,243),(265,235),(334,241),(410,225),(482,228),(584,225),(662,234),(153,293),(235,298),(303,303),(377,292),(458,277),(536,290),(627,299),(116,361),(191,358),(270,358),(346,354),(429,350),(499,352),(574,351),(653,356)]
    print('Bark',med(ref,[(410,655),(412,693),(362,825),(392,870),(373,904)],8),med(side,[(385,224),(390,250),(363,316),(435,436),(435,510)],8))
    print('Brace',med(ref,[(350,675),(368,723),(411,821),(435,871)],8),med(side,[(449,275),(417,325),(379,403),(351,465)],8))
    print('Sawn ends',med(ref,sample,14),med(im,xy,12))
    print('Posts',med(ref,[(55,189),(55,264),(54,346),(707,133),(707,243),(707,343)]),med(im,[(72,239),(72,337),(72,422),(728,239),(728,337),(728,422)]))
    print('Snow',med(ref,[(175,95),(334,97),(604,97)],8),med(im,[(202,170),(395,170),(592,170)],6))
    print('Iron',med(ref,[(340,756),(433,754)],8),med(side,[(340,351),(448,351)],8))

if __name__=='__main__':
    keys=sys.argv[1:] or KEYS
    materials=[validate(k) for k in keys]
    assert all(m==materials[0] for m in materials)
    for key in keys:
        if all((OUT/f'{key}-{a}.png').exists() for a in 'front rear entry back left right'.split()):
            review(key)
