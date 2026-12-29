"""Check normal lengths, UVs, plank gaps and the tabletop and support stations on exported GLB."""

import json
from pathlib import Path
import struct
import sys
import numpy as np

folder = Path("/home/siduck/ssd/ironflare/rebuild323/asset")
for key in sys.argv[1:] or ["026", "026-medium", "026-high"]:
    blob = (folder / (key + ".glb")).read_bytes()
    size = struct.unpack_from("<I", blob, 12)[0]
    data = json.loads(blob[20 : 20 + size])
    prim = data["meshes"][0]["primitives"][0]

    def read(k, n):
        acc = data["accessors"][k]
        view = data["bufferViews"][acc["bufferView"]]
        start = 28 + size + view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        dtype = {5126: "<f4", 5123: "<u2", 5125: "<u4"}[acc["componentType"]]
        return np.frombuffer(blob, dtype=dtype, count=n * acc["count"], offset=start).reshape(-1, n)

    attrs = prim["attributes"]
    v = read(attrs["POSITION"], 3)
    v = np.column_stack([v[:, 0], -v[:, 2], v[:, 1]])
    indices = read(prim["indices"], 1).reshape(-1, 3)
    xyz = v[indices]
    uv = read(attrs["TEXCOORD_0"], 2)[indices]
    normal = read(attrs["NORMAL"], 3)
    assert np.allclose(np.linalg.norm(normal, axis=1), 1, atol=0.001)
    raw = np.column_stack([normal[:, 0], -normal[:, 2], normal[:, 1]])[indices]
    normals = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
    aligned = (raw * normals[:, None, :]).sum(axis=2)
    assert np.all(aligned.mean(axis=1) > 0), np.where(aligned.mean(axis=1) <= 0)
    assert np.all(np.linalg.norm(np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]), axis=1) > 1e-9)

    def cross(p, q):
        return p[..., 0] * q[..., 1] - p[..., 1] * q[..., 0]

    assert np.all(np.abs(cross(uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0])) > 1e-10)
    assert np.isfinite(uv).all() and uv.min() >= 0 and uv.max() <= 1

    def probe(x, y, axes=(0, 1, 2)):
        a, b, c = xyz[:, :, axes].transpose(1, 0, 2)
        e1, e2 = b - a, c - a
        den = cross(e1, e2)
        visible = np.abs(den) > 1e-10
        p = np.array([x, y]) - a[:, :2]
        a, e1, e2, p, den = [m[visible] for m in (a, e1, e2, p, den)]
        u = cross(p, e2) / den
        w = cross(e1, p) / den
        h = a[:, 2] + u * e1[:, 2] + w * e2[:, 2]
        return h[(u >= 0) & (w >= 0) & (u + w <= 1)]

    for x in (-0.937, 0.236, 0.949):
        for y in (-0.32, -0.16, 0, 0.16, 0.32, -0.78, -0.60, 0.60, 0.78):
            z = 0.84 if abs(y) < 0.4 else 0.50
            hits = probe(x, y)
            assert np.any(np.isclose(hits, z, atol=0.0001))
            assert np.any(np.isclose(hits, z - 0.08, atol=0.0001))
        for y in (-0.69, -0.452, -0.24, -0.08, 0.08, 0.24, 0.453, 0.69):
            assert not probe(x, y).size, (key, x, y, probe(x, y))
    for y in (-1, 1):
        for z in (0.113, 0.241, 0.56):
            hits = probe(y * (0.58 - 0.34 * z / 0.77), z, (1, 2, 0))
            assert np.allclose(sorted(hits), [-0.83, -0.73, 0.73, 0.83], atol=0.0001)
        for x in (-0.78, 0.78):
            assert max(probe(x, y * 0.464)) > 0.426
            hits = probe(x, y * 0.666)
            assert np.any((hits > 0.001) & (hits < 0.055))
    print(
        key, "verified finite UVs, normals, nine board stations, eight open lanes and four splayed legs"
    )
