"""Check rendered vegetation colours and packed, masked GLB textures from the repository root."""
from pathlib import Path
import io, struct, json, sys
import numpy as np
from PIL import Image

root=Path.home()/'ssd/ironflare/rebuild323'
ref=Path('zig-out/environment-review/rebuild323/references/027-pine.png')
def colors(label,path,top,base,width):
    picture=np.asarray(Image.open(path).convert('RGB'),float)[top:base,:width]
    # Register the vertical sampling bands to the ground plane and the leader.
    y=np.arange(len(picture))[:,None]/len(picture)
    r,g,b=picture.transpose(2,0,1)
    green=(g-b>4)&(g-r>-4)&(g<163)
    dark=g<164
    bark=(r-g>5)&(r<134)
    # Register a small patch over the near-side snow fork and exposed root collar.
    x=np.arange(picture.shape[1])[None,:]
    target=label=='target'
    fork=(x>=(309 if target else 384))&(x<(355 if target else 430))
    trunk=(x>=(277 if target else 381))&(x<(302 if target else 399))
    snow=(g>165)&(r>152)&(b>r)&(b-r<26)&fork&(y>.676)&(y<.718)
    collar=bark&trunk&(y>.977)&(y<.996)
    print(label,end=' ')
    for kind,mask in [('upper',green&(y<.48)),('middle',green&(y>.48)&(y<.73)),('lower',green&(y>.73)),('snow',snow),('collar',collar),('wood',bark&(y>.83)),('all dark',dark)]:
        if mask.any():
            print(kind,np.median(picture[mask],axis=0).astype(int),round(mask.sum()/len(picture)**2,4),end=' ')
    print()

def audit(path):
    blob=path.read_bytes()
    assert struct.unpack_from('<4sII',blob)==(b'glTF',2,len(blob))
    length=struct.unpack_from('<I',blob,12)[0]
    gltf=json.loads(blob[20:20+length])
    data=blob[28+length:]
    def read(i):
        a=gltf['accessors'][i]; view=gltf['bufferViews'][a['bufferView']]
        fmt='<'+{'SCALAR':'','VEC3':'3','VEC2':'2'}[a['type']]+{5123:'H',5126:'f',5125:'I'}[a['componentType']]
        size=struct.calcsize(fmt)
        return np.array([struct.unpack_from(fmt,data,view.get('byteOffset',0)+a.get('byteOffset',0)+v*view.get('byteStride',size)) for v in range(a['count'])])
    assert len(gltf['meshes'])==len(gltf['nodes'])==1
    assert not {'matrix','translation','scale','rotation'}.intersection(gltf['nodes'][0])
    count=0; paints={};pts=[]
    for prim in gltf['meshes'][0]['primitives']:
        mat=gltf['materials'][prim['material']]
        tex=gltf['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]
        im=gltf['images'][tex['source']]
        v=gltf['bufferViews'][im['bufferView']]
        paints[mat['name']]=data[v['byteOffset']:v['byteOffset']+v['byteLength']]
        img=Image.open(io.BytesIO(paints[mat['name']]))
        img.load()
        if mat['name']=='Winter sprays':
            assert mat['alphaMode']=='MASK' and abs(mat['alphaCutoff']-.43)<.001 and mat['doubleSided']
            a=np.asarray(img.getchannel('A'))
            assert a.min()==0 and a.max()==255 and .1<(a>109).mean()<.65
            print(path.name,'alpha coverage',round((a>109).mean(),3))
        pos=read(prim['attributes']['POSITION'])
        uv=read(prim['attributes']['TEXCOORD_0'])
        ind=read(prim['indices']);n=read(prim['attributes']['NORMAL'])
        assert len(pos)==len(uv)==len(n) and ind.max()<len(pos)
        assert all(np.isfinite(v).all() for v in (pos,uv,n))
        assert np.allclose(np.linalg.norm(n,axis=1),1,atol=.001)
        assert len(ind)%3==0 and len(set(ind.ravel()))==len(pos)
        pts.extend(pos[:,[0,2,1]]*[1,-1,1])
        count+=len(ind)//3
    assert set(paints)=={'Pine scales','Winter sprays'}
    spec=json.loads((root/'spec.json').read_text())['027']
    assert np.allclose(np.min(pts,axis=0),spec['lo'],atol=.0001)
    assert np.allclose(np.max(pts,axis=0),spec['hi'],atol=.0001)
    assert count<=int(spec['cap']*{'027':1,'027-medium':1.5,'027-high':2}[path.stem])
    print(path.name,count,'triangles',len(blob),'bytes')
    return paints

colors('target',ref,23,671,560)
colors('original',root/'before/027-entry.png',47,596,800)
baseline=None
for tag in sys.argv[1:] or ('027','027-medium','027-high'):
    folder=root/'studio'
    paints=audit(folder/(tag+'.glb'))
    if baseline: assert paints==baseline
    else:baseline=paints
    views=[folder/f'{tag}-{view}.png' for view in ('front','rear','entry','back','left','right')]
    def fresh(v):
        return v.exists() and v.stat().st_mtime>=(folder/(tag+'.blend')).stat().st_mtime
    if fresh(views[2]):
        colors(tag,views[2],47,596,800)
    if all(map(fresh,views)):
        for v in views:
            with Image.open(v) as frame:
                assert frame.size==(800,640)
                frame.verify()
        print(tag,'all six renders verified')
    elif len(sys.argv)==1:
        raise ValueError('Missing or outdated preview for '+tag)

