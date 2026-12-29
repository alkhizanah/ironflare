"""Verify the single-node glTF handoff and exact cross-tier albedo reuse without a viewer."""
import json
from pathlib import Path
from struct import unpack_from
import numpy as np

root = Path.home()/'ssd/ironflare/rebuild323'
spec = json.loads((root/'spec.json').read_text())['067']
previous = None
for i, suffix in enumerate(['', '-medium', '-high']):
    tag = '067'+suffix
    path = root/'dfkit'/(tag+'.glb')
    raw = path.read_bytes()
    assert unpack_from('<4sII', raw) == (b'glTF', 2, len(raw))
    size = unpack_from('<I', raw, 12)[0]
    d = json.loads(raw[20:20+size])
    buf = raw[28+size:]
    def getview(index):
        v = d['bufferViews'][index]
        start = v.get('byteOffset', 0)
        return buf[start:start+v['byteLength']]
    def read(index, dims):
        a = d['accessors'][index]
        b = getview(a['bufferView'])
        shape = (a['count'], dims)
        return np.frombuffer(b, dtype={5123:'<u2', 5125:'<u4', 5126:'<f4'}[a['componentType']], count=shape[0]*dims, offset=a.get('byteOffset', 0)).reshape(shape)
    assert len(d['nodes']) == len(d['meshes']) == 1
    assert not {'rotation', 'translation', 'scale', 'matrix'} & set(d['nodes'][0])
    assert d['nodes'][0]['mesh'] == 0
    albedos = {}
    triangles = 0
    positions = []
    for part in d['meshes'][0]['primitives']:
        assert part.get('mode', 4) == 4
        mat = d['materials'][part['material']]
        image = d['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
        payload = getview(d['images'][image]['bufferView'])
        assert payload.startswith((b'\xff\xd8', b'\x89PNG'))
        albedos[mat['name']] = payload
        att = part['attributes']
        normals = read(att['NORMAL'], 3)
        uv = read(att['TEXCOORD_0'], 2)
        pts = read(att['POSITION'], 3)
        assert np.all(np.isfinite(uv)) and len(pts) == len(uv) == len(normals)
        assert np.allclose(np.linalg.norm(normals, axis=1), 1, atol=.0002)
        index = read(part['indices'], 1).reshape(-1, 3)
        p, q, r = pts[index].transpose(1, 0, 2)
        assert np.min(np.linalg.norm(np.cross(q-p, r-p), axis=1)) > 1e-9, mat
        assert (np.cross(q-p,r-p)*normals[index].mean(1)).sum(1).min() > 0, mat
        assert uv.min()>=0 and uv.max()<=1
        st = uv[index]
        assert np.abs(np.linalg.det(st[:,1:]-st[:,:1])).min() > 1e-11, mat
        positions.extend(pts)
        triangles += len(index)
    if previous is not None:
        assert albedos == previous
    previous = albedos
    assert len(d['materials']) == len(albedos)
    coords = np.array(positions)[:, [0, 2, 1]]*[1, -1, 1]
    assert np.allclose(coords.min(0), spec['lo'], atol=.002)
    assert np.allclose(coords.max(0), spec['hi'], atol=.002)
    assert triangles <= int(spec['cap']*(1+.5*i))
    print(tag, triangles, 'triangles', len(albedos), 'shared albedos', len(raw), 'bytes')
