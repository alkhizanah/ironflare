"""Check normal lengths, UVs, part stations and openings on exported GLB."""

import json
from pathlib import Path
import struct
import sys
import numpy as np

folder = Path("/home/siduck/ssd/ironflare/rebuild323/asset")
for key in sys.argv[1:] or ["034", "034-medium", "034-high"]:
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

    for i, (x, lean) in enumerate([(-0.48, -0.052408), (0.02, 0.08749), (0.50, 0.03492)]):
        for s in (-1, 1):
            c = x + s * 0.055

            def crossing(z, dx=0):
                hits = probe(c + lean * z + dx, z, (0, 2, 1))
                return (min(hits), max(hits))

            waist = crossing(0.657)
            running = crossing(1.331)
            bent = crossing(1.636)
            assert bent[0] < -0.047 and bent[-1] < -0.023
            assert waist[0] < 0.003 and waist[1] > 0.014 and running[-1] > 0.018
            assert crossing(0.773)[0] < -0.059
            assert crossing(0.53)[0] < -0.017
            assert crossing(0.698)[0] > -0.012
            assert len(probe(c + lean * 1.386 + 0.042, 1.386, (0, 2, 1))) >= 2
            assert not probe(c + lean * 0.674 + 0.043, 0.674, (0, 2, 1)).size
            top = [(-0.71969, -0.299), (-0.145, 0.242), (0.345, 0.72399)][i][int(s > 0)]
            assert len(probe(top, 1.061, (0, 2, 1))) >= 2
            assert len(probe(x + s * 0.17 + (top - x - s * 0.17) * 0.541, 0.62, (0, 2, 1))) >= 2
        assert np.max(probe(x + 0.03, -0.021)) > 0.065
        for z in (0.713, 1.319, 1.485):
            assert not probe(x + lean * z, z, (0, 2, 1)).size
    print(
        key,
        "verified six running faces, gaps, sidecuts, separate toe and heel fittings, six poles and three mounds",
    )
