"""Check normal lengths, UVs, part stations and openings on exported GLB."""

import json
from pathlib import Path
import struct
import sys
import numpy as np

folder = Path("/home/siduck/ssd/ironflare/rebuild323/asset")
for key in sys.argv[1:] or ["038", "038-medium", "038-high"]:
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

    for i in range(-2, 3):
        x = i * 0.074
        for y in (-0.308, -0.194, 0.181, 0.427):
            h = probe(x, y)
            assert np.allclose(sorted(h), [0.170, 0.200], atol=0.0001), (x, y, h)
        if i < 2:
            for y in (-0.181, 0.17, 0.392):
                assert not probe(x + 0.037, y).size
        for y in (-0.25, 0.31):
            assert np.isclose(max(probe(x, y)), 0.2145)
    for x in (-0.2, 0.2):
        for y in np.linspace(-0.235, 0.471, 24):
            h = probe(x, y)
            assert np.isclose(min(h), -0.0018)
            assert np.any(np.isclose(h, 0.03718))
        for z in np.linspace(0.035, 0.253, 15):
            assert probe(x, z, (0, 2, 1)).min() < -0.347
        assert np.isclose(probe(x, -0.379).max(), 0.27749)
        assert np.isclose(probe(x, 0.089).max(), 0.20)
    h = probe(0.0, 0.063, (0, 2, 1))
    assert len(h) >= 2 and h.min() < -0.47
    assert probe(0, -0.429).max() > 0.22
    for z in (0.087, 0.123, 0.144):
        h = probe(0.0, z, (1, 2, 0))
        assert not h.size
        for y in (-0.25, 0.31):
            sides = probe(y, z, (1, 2, 0))
            assert np.allclose(sorted(sides), [-0.2205, -0.1795, 0.1795, 0.2205])
    print(
        key,
        "verified two runner sweeps, four stanchions, five slats, air gaps, battens, tow bar and slung cord",
    )
