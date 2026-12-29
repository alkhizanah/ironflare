"""Inspect exported data in place, including the bytes of every material's embedded atlas."""
from hashlib import sha256
import json
from pathlib import Path
import struct

root=Path.home()/'ssd/ironflare/rebuild323'
spec=json.loads((root/'spec.json').read_text())['213']
shared=None
for tier,label in enumerate(('213','213-medium','213-high')):
    data=(root/'studio'/f'{label}.glb').read_bytes()
    magic,version,size,js_size,chunk=struct.unpack_from('<4sIII4s',data)
    assert (magic,version,size,chunk)==(b'glTF',2,len(data),b'JSON')
    document=json.loads(data[20:20+js_size])
    payload=data[28+js_size:]
    assert len(document['meshes'])==len(document['nodes'])==1
    node=document['nodes'][0]
    assert not node.keys() & {'translation','rotation','scale','matrix'}
    bounds=[]
    tris=0
    inputs={}
    for primitive in document['meshes'][0]['primitives']:
        assert {'TEXCOORD_0','NORMAL','POSITION'}<=primitive['attributes'].keys()
        assert primitive.get('mode',4)==4
        tris+=document['accessors'][primitive['indices']]['count']//3
        bounds.append(document['accessors'][primitive['attributes']['POSITION']])
        material=document['materials'][primitive['material']]
        texture=material['pbrMetallicRoughness']['baseColorTexture']['index']
        image=document['images'][document['textures'][texture]['source']]
        view=document['bufferViews'][image['bufferView']]
        start=view.get('byteOffset',0)
        embedded=payload[start:start+view['byteLength']]
        assert embedded.startswith((b'\xff\xd8',b'\x89PNG'))
        inputs[material['name']]=sha256(embedded).hexdigest()
    if shared is None: shared=inputs
    assert shared==inputs
    for key,op,reference in [('min',min,[spec['lo'][0],spec['lo'][2],-spec['hi'][1]]),
                             ('max',max,[spec['hi'][0],spec['hi'][2],-spec['lo'][1]])]:
        vals=[op(b[key][i] for b in bounds) for i in range(3)]
        assert max(abs(a-b) for a,b in zip(vals,reference))<.002
    assert tris<=int(spec['cap']*(1+tier*.5))
    print(label,tris,'triangles',len(data),'bytes',len(inputs),'materials')
print('All tiers share',len(set(shared.values())),'embedded atlas',next(iter(shared.values())))

