"""Check normal lengths, UVs, part stations and openings on exported GLB."""

import json
from pathlib import Path
import struct
import sys
import numpy as np

folder = Path("/home/siduck/ssd/ironflare/rebuild323/asset")
for key in sys.argv[1:] or ["030", "030-medium", "030-high"]:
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

    front = (0, 2, 1)
    for z in (0.54, 1.18, 1.94):
        assert not probe(-1.054, z, front).size
        assert len(probe(-1.76, z, front)) >= 4
    for x in [0.91, 1.902, 2.846]:
        assert np.isclose(probe(x, 1.529, front).min(), -1.174)
        assert np.isclose(probe(x, 1.239, front).min(), -1.831)
        assert np.isclose(probe(x, 2.118, front).min(), -1.367)
    assert np.isclose(probe(0.24, 0.462, (1, 2, 0)).max(), 4.106)
    assert np.isclose(probe(0.24, 1.27, (1, 2, 0)).max(), 4.106)
    assert np.isclose(probe(1.317, 1.24, (1, 2, 0)).max(), 4.18)
    assert np.isclose(probe(1.90, 0.0).max(), 4.842)
    flag = v[(v[:, 0] < -3.632) & (v[:, 2] > 6)]
    assert np.ptp(flag[:, 1]) > 0.14
    edges = np.unique(flag[flag[:, 0] < -4.7796, 2])
    assert len(edges) == 2 and 0.27 < np.ptp(edges) < 0.53
    print(
        key,
        "verified open bay, roof peak, raised shutter over three windows, sill, right door and forked cloth",
    )
