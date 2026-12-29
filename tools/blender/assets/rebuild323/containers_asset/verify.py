"""Validate source audits and actual GLB buffers, assemble six-direction reviews."""
from pathlib import Path
import json,hashlib,os,struct,sys
import numpy as np
from PIL import Image

D=Path(os.environ['TMPDIR'])/'containers_asset323'
D.mkdir(exist_ok=True)
ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPECS=json.loads((ROOT/'spec.json').read_text())
CAPS=[902,1353,1804]

def check_assembly(mesh):
    # Check decoded world-space vertices and physical dimensions, so these
    # assertions test the final export independently of the Blender generator.
    def contains(mat,expected):
        target=np.array(expected)
        assert np.any(np.max(abs(mesh[mat]-target),axis=1)<.0001), (mat,expected)
    for side in [-1,1]:
        for j in range(13):
            for u,depth in [(.152,1.204),(.304,1.143),(.696,1.143),(.848,1.204)]:
                dist=.0125+side*(5.72*((j+u)/13)-2.86)
                for z in [.146,2.451]:
                    contains('Enamel',(dist,-side*depth,z))
        for bar in [.23,.69]:
            transverse=side*bar
            for z in (.109,2.479):
                contains('Galvanized steel',(2.9865,transverse+.032,z))
            for z in (.107,2.48):
                for delta in [-1,1]:
                    contains('Galvanized steel',(3.0465,transverse+.066*delta,z+.033))
            for z in (.272,2.336):
                contains('Galvanized steel',(3.0295,transverse-.083,z-.061))
            grip=transverse+side*(.337 if bar==.23 else .225)
            contains('Galvanized steel',(3.0545,grip,1.111))
        for z in [.141,2.46]:
            contains('Rubber seal',(2.9525,side*.033,z))
    print('Verified 13 folds per side, 4 rods, 8 keepers, 8 saddles, 4 levers and the raised center gasket.')

def validate(key):
    SPEC=SPECS[key[:3]]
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
        uvs=uv[indices]
        assert np.min(np.abs(np.linalg.det(uvs[:,1:]-uvs[:,:1])))>1e-9
        print(key,mat['name'],len(indices),'triangles',len(payload),'bytes',textures[mat['name']][:10])
        points.extend(pos)
        positions[mat["name"]]=pos
    check_assembly(positions)
    assert set(textures)=={'Enamel','Galvanized steel','Rubber seal'}
    assert len(set(textures.values()))==len(doc['images'])==1
    assert triangles==report['counts']['triangles_with_instances']<=CAPS[('','-medium','-high').index(key[3:])]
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
    refs={'wall':(164,191,617,346),'post':(42,141,51,358),'fixed':(284,678,500,904),'door':(1026,720,1080,744),'roof':(170,85,541,93),'rod':(1006,636,1015,746) if n!='049' else (1019,626,1026,743)}
    def sample(im,rect):
        return np.median(np.array(im.crop(rect).convert('RGB')),axis=(0,1)).astype(int).tolist()
    if n!='049':refs['roof']=(203,86,216,91)
    for k,angle,rect in [('wall','entry',(180,269,610,421)),('post','entry',(49,242,63,441)),('fixed','left',(273,273,526,507)),('door','right',(289,315,336,361)),('roof','entry',(179,167,192,176) if n!='049' else (170,159,540,190)),('rod','right',(269,212,278,302))]:
        print(key,k,'sheet',sample(sheet,refs[k]),'render',sample(Image.open(OUT/f'{key}-{angle}.png'),rect))

if __name__=='__main__':
    hashes={}
    for key in sys.argv[1:]:
        if key.startswith('--'):continue
        mats=validate(key)
        assert mats==hashes.setdefault(key[:3],mats)
        if '--review' in sys.argv:
            colors(key)
            if all((OUT/f'{key}-{v}.png').is_file() for v in 'entry back left right front rear'.split()):review(key)
