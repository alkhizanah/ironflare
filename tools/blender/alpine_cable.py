"""Rebuild the phone chairlift wires from the full cable span and transfer their shading.

Pass the source Alpine kit and a separate empty output directory.
"""

from pathlib import Path
import math, struct, json, sys
import numpy as np
import islands_finish as a

source, d = map(Path, sys.argv[1:])
assert source.resolve() != d.resolve()
d.mkdir(parents=True, exist_ok=True)
src = source / "rope.ph.lod1.glb"
parent = src.with_name("rope.ph.glb")
j, b, _ = a.read(src)
h, hb, _ = a.read(parent)
source = h["meshes"][0]["primitives"][0]["attributes"]
vp = a.get(h, hb, source["POSITION"])
vn = a.get(h, hb, source["NORMAL"])
vn = vn / np.linalg.norm(vn, axis=1)[:, None]
va = np.frombuffer(parent.with_suffix(".ao").read_bytes()[1:], np.uint8)


def unit(x):
    return x / np.linalg.norm(x)


def emit(side, z, i):
    # Maintain the 1.799 m half gauge and exact mid-span sag from alpinelift.zig.
    t = math.pi * 0.5 * (i % 4) + math.pi * 0.125
    axis = unit(np.array([0.0, 1.0, -0.8 * z / 36]))
    n = math.cos(t) * np.array([1.0, 0.0, 0.0]) + math.sin(t) * axis
    p = np.array([side * 1.799, 0.4 * ((z / 6) ** 2 - 1), z]) + 0.042 * n
    return p, n


data = []
for side in (-1, 1):
    zs = np.linspace(-6.012, 6.012, 7)
    for z0, z1 in zip(zs[:-1], zs[1:]):
        for k in range(4):
            tri = []
            for i, z in ((k, z0), (k + 1, z0), (k + 1, z1), (k, z1)):
                p, n = emit(side, z, i)
                uv = (0.008 if z == z0 else 0.657, 0.318 + k * 0.0625 + 0.054 * (i - k))
                tri.append((p, n, uv))
            data.extend(tri[i] for i in (0, 1, 2, 2, 3, 0))
    for z in [zs[0], zs[-1]]:
        n = math.copysign(1, z) * unit(np.array([0.0, 0.8 * z / 36, 1.0]))
        for i in (0, 1, 2, 2, 3, 0) if z > 0 else (2, 1, 0, 0, 3, 2):
            p, _ = emit(side, z, i)
            data.append(
                (p, n, [(0.02, 0.33), (0.05, 0.33), (0.05, 0.37), (0.02, 0.37)][i])
            )
v, n, uv = (np.array(x, dtype="<f4") for x in zip(*data))
f = np.arange(len(v), dtype="<u2")
assert len(v) // 3 == 104 and len(v) <= j["accessors"][4]["count"]
j["accessors"][0].update(min=v.min(0).tolist(), max=v.max(0).tolist())
binary = b""
for idx, buf in enumerate([v, n, uv, np.full((len(v), 4), 255, np.uint8), f]):
    j["accessors"][idx]["count"] = len(buf)
    j["bufferViews"][idx].update(byteLength=buf.nbytes, byteOffset=len(binary))
    binary += buf.tobytes()
j["buffers"][0]["byteLength"] = len(binary)
header = json.dumps(j, separators=(",", ":")).encode()
header += b" " * ((-len(header)) % 4)
blob = (
    struct.pack(
        "<4sIII4s", b"glTF", 2, 28 + len(binary) + len(header), len(header), b"JSON"
    )
    + header
    + struct.pack("<I4s", len(binary), b"BIN\0")
    + binary
)
dst = d / src.name
dst.write_bytes(blob)
# Reproduce propao.zig transfer from the base mesh. Match by cell, normal and distance.
ao = bytearray([2])
for point, normal in zip(v, n):
    ring = np.max(np.abs(np.floor(vp / 0.1) - np.floor(point / 0.1)), axis=1)
    score = np.sum((vp - point) ** 2, axis=1) + 0.04 * (1 - vn @ normal)
    ix = None
    for r in range(5):
        if not np.any(ring <= r):
            continue
        ix = np.argmin(np.where(ring <= r, score, np.inf))
        if vn[ix] @ normal >= 0.5:
            break
    ao.append(va[ix] if ix is not None else 240)
dst.with_suffix(".ao").write_bytes(ao)
assert len(ao) == len(v) + 1
j, b, _ = a.read(dst)
assert np.array_equal(v, a.get(j, b, 0)) and np.array_equal(f, a.get(j, b, 4).ravel())
t = v.reshape(-1, 3, 3)
faces = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
assert (np.sum(faces * n.reshape(-1, 3, 3).mean(1), axis=1) > 0).all()
_, indices = np.unique(v, axis=0, return_inverse=True)
edges = indices.ravel().reshape(-1, 3)[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
assert np.all(np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)[1] == 2)
print(
    "GLB",
    len(blob),
    "AO",
    len(ao),
    "triangles",
    len(t),
    "all edges paired and normals outward",
)
for side in (-1, 1):
    for z in [-6.012, 0.0, 6.012]:
        pts = np.unique(v[(v[:, 0] * side > 0) & (abs(v[:, 2] - z) < 0.02)], axis=0)
        assert len(pts) == 4
        print("center", pts.mean(0))
