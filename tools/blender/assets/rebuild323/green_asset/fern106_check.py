"""Check the native and GLB audits, the embedded atlas, and the six camera views."""
from pathlib import Path
from struct import unpack_from
import hashlib
import json
import os
import sys

from PIL import Image

ROOT=Path.home()/'ssd/ironflare/rebuild323'
SPEC=json.loads((ROOT/'spec.json').read_text())['106']
OUT=ROOT/'asset'
TIERS=['106','106-medium','106-high']
ANGLES='front rear entry back left right'.split()

def verify(key):
    tier=TIERS.index(key)
    for extension in ('blend','glb'):
        asset=OUT/f'{key}.{extension}'
        audit=json.loads((OUT/f'{key}.{extension}.audit.json').read_text())
        assert audit['technical_limits_passed'] and not audit['findings']
        assert hashlib.sha256(asset.read_bytes()).hexdigest()==audit['input_sha256']
        assert all(t['packed'] and not t['missing'] for t in audit['textures'])
        assert len(audit['objects'])==1 and not audit['objects'][0]['negative_transform']
    data=asset.read_bytes()
    magic,version,total,n,kind=unpack_from('<4sIII4s',data)
    assert (magic,version,total,kind)==(b'glTF',2,len(data),b'JSON')
    doc=json.loads(data[20:20+n])
    assert len(doc['nodes'])==len(doc['meshes'])==len(doc['materials'])==1
    assert not {'rotation','translation','scale','matrix'} & doc['nodes'][0].keys()
    [prim]=doc['meshes'][0]['primitives']
    assert set(prim['attributes'])>={'POSITION','NORMAL','TEXCOORD_0'}
    pos=doc['accessors'][prim['attributes']['POSITION']]
    lo,hi=pos['min'],pos['max']
    xyz=[lo[0],-hi[2],lo[1],hi[0],-lo[2],hi[1]]
    assert max(abs(a-b) for a,b in zip(xyz,SPEC['lo']+SPEC['hi']))<.002
    tris=doc['accessors'][prim['indices']]['count']//3
    assert tris==audit['counts']['triangles_with_instances']<=SPEC['cap']*(1+.5*tier)
    [mat]=doc['materials']
    assert mat['alphaMode']=='MASK' and mat['doubleSided']
    idx=mat['pbrMetallicRoughness']['baseColorTexture']['index']
    img=doc['images'][doc['textures'][idx]['source']]
    view=doc['bufferViews'][img['bufferView']]
    start=28+n+view.get('byteOffset',0)
    payload=data[start:start+view['byteLength']]
    assert payload.startswith(b'\x89PNG')
    print(key,tris,'tris, PNG',len(payload),'bytes, SHA256',hashlib.sha256(payload).hexdigest())
    return mat['name'],payload

def review(keys):
    board=Image.new('RGB',(3*400,len(keys)*2*320))
    for j,k in enumerate(keys):
        for n,a in enumerate(ANGLES):
            im=Image.open(OUT/f'{k}-{a}.png')
            assert im.size==(800,640)
            board.paste(im.resize((400,320),Image.Resampling.LANCZOS),(n%3*400,(j*2+n//3)*320))
    board.save(Path(os.environ['TMPDIR'])/'green_asset323'/f'{keys[0]}-overview.png')

if __name__=='__main__':
    assert len(set(verify(k) for k in TIERS))==1
    if len(sys.argv)>1:
        review(sys.argv[1:])
