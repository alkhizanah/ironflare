import json
import os
import struct
import sys

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1 :]
src_root, glb, gid, out_png = args[0], args[1], args[2], args[3]
size = int(args[4]) if len(args) > 4 else 1024
sys.argv = [sys.argv[0], "--", src_root, os.path.dirname(out_png)]

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)

import gunbake
import gunspec


def read_glb(path):
    data = open(path, "rb").read()
    n = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20 : 20 + n])
    return doc, data[28 + n :]


def accessor(doc, blob, index):
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    kind = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a["componentType"]]
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    return np.frombuffer(blob, kind, a["count"] * width, start).reshape(a["count"], width).astype(np.float64)


cfg = gunspec.GUNS[gid]
path, doc, chunks = gunbake.load(gid, cfg)
chunks = gunbake.sort_parts(cfg, chunks)
spos = np.concatenate([c["pos"] for c in chunks])
suv = np.concatenate([c["uv"] for c in chunks])
suv = suv - np.floor(suv.min(1, keepdims=True) + 1e-5)
names = [m for c in chunks for m in c["matof"]]
order = sorted(set(names))
smat = np.array([order.index(m) for m in names])
mats = [gunbake.material(path, doc, m) for m in order]
verts = [Vector(p) for p in spos.reshape(-1, 3)]
faces = [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(spos))]
tree = BVHTree.FromPolygons(verts, faces, all_triangles=True)

gdoc, gblob = read_glb(glb)
tris_pos, tris_uv = [], []
for mesh in gdoc["meshes"]:
    for prim in mesh["primitives"]:
        attrs = prim["attributes"]
        if "TEXCOORD_0" not in attrs:
            continue
        p = accessor(gdoc, gblob, attrs["POSITION"])
        t = accessor(gdoc, gblob, attrs["TEXCOORD_0"])
        idx = accessor(gdoc, gblob, prim["indices"]).astype(np.int64).reshape(-1, 3) if "indices" in prim else np.arange(len(p)).reshape(-1, 3)
        p = np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)
        tris_pos.append(p[idx])
        tris_uv.append(t[idx])
tpos = np.concatenate(tris_pos)
tuv = np.concatenate(tris_uv)

res = size * 2
hit = np.full(res * res, -1, np.int64)
bary = np.zeros((res * res, 2), np.float64)
px = tuv * res - 0.5
for grow in (1.2, 0.0):
    for t in range(len(tpos)):
        a, b, c = px[t]
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(d) < 1e-12:
            continue
        x0 = max(int(np.floor(min(a[0], b[0], c[0]) - grow)), 0)
        x1 = min(int(np.ceil(max(a[0], b[0], c[0]) + grow)), res - 1)
        y0 = max(int(np.floor(min(a[1], b[1], c[1]) - grow)), 0)
        y1 = min(int(np.ceil(max(a[1], b[1], c[1]) + grow)), res - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        wb = ((gx - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (gy - a[1])) / d
        wc = ((b[0] - a[0]) * (gy - a[1]) - (gx - a[0]) * (b[1] - a[1])) / d
        wa = 1 - wb - wc
        tol = np.zeros(3)
        if grow:
            sides = np.array([np.linalg.norm(c - b), np.linalg.norm(c - a), np.linalg.norm(b - a)])
            tol = grow * sides / abs(d)
        inside = (wa >= -tol[0] - 1e-6) & (wb >= -tol[1] - 1e-6) & (wc >= -tol[2] - 1e-6)
        at = gy[inside] * res + gx[inside]
        hit[at] = t
        bary[at, 0] = wb[inside]
        bary[at, 1] = wc[inside]

filled = np.nonzero(hit >= 0)[0]
t = hit[filled]
w = np.stack([1 - bary[filled, 0] - bary[filled, 1], bary[filled, 0], bary[filled, 1]], 1)
w = np.clip(w, 0, 1)
w /= w.sum(1, keepdims=True)
pts = (tpos[t] * w[:, :, None]).sum(1)
src_uv = np.zeros((len(filled), 2))
src_mat = np.zeros(len(filled), np.int64)
src_pos = np.zeros((len(filled), 3))
gaps = []
for k, q in enumerate(pts):
    loc, _, face, dist = tree.find_nearest(Vector(q))
    if face is None:
        continue
    gaps.append(dist)
    A, B, C = spos[face]
    v0, v1, v2 = B - A, C - A, np.array(loc) - A
    d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
    d20, d21 = v2 @ v0, v2 @ v1
    den = max(d00 * d11 - d01 * d01, 1e-18)
    bb = (d11 * d20 - d01 * d21) / den
    cc = (d00 * d21 - d01 * d20) / den
    aa = 1 - bb - cc
    src_uv[k] = suv[face, 0] * aa + suv[face, 1] * bb + suv[face, 2] * cc
    src_mat[k] = smat[face]
    src_pos[k] = loc

base = np.zeros((len(filled), 3))
bump = np.tile(np.array([0.5, 0.5, 1.0]), (len(filled), 1))
mr = np.zeros((len(filled), 3))
rough = np.zeros(len(filled))
metal = np.zeros(len(filled))
for i, m in enumerate(mats):
    sel = src_mat == i
    if not sel.any():
        continue
    if m["base"] is not None:
        base[sel] = gunbake.linear(gunbake.sample(m["base"], src_uv[sel])[:, :3]) * m["factor"] * cfg.get("tint", 1.0)
    else:
        base[sel] = m["factor"] * cfg.get("tint", 1.0)
    if m["normal"] is not None:
        bump[sel] = gunbake.sample(m["normal"], src_uv[sel])[:, :3]
    if m["mr"] is not None:
        s = gunbake.sample(m["mr"], src_uv[sel])
        mr[sel] = s[:, :3]
        rough[sel] = s[:, 1] * m["rough"]
        metal[sel] = s[:, 2] * m["metal"]
    else:
        rough[sel] = m["rough"]
        metal[sel] = m["metal"]

box_lo = spos.reshape(-1, 3).min(0)
box_size = spos.reshape(-1, 3).max(0) - box_lo
frac = (src_pos - box_lo) / box_size
for face, (x0, x1), (z0, z1), *kind in cfg.get("paint", []):
    sel = (frac[:, 0] >= x0) & (frac[:, 0] <= x1) & (frac[:, 2] >= z0) & (frac[:, 2] <= z1) & ((src_pos[:, 1] >= 0) == (face == "A"))
    if not sel.any():
        continue
    spot = frac[sel][:, [0, 2]]
    reach = np.minimum(spot - [x0, z0], np.array([x1, z1]) - spot)
    blend = np.clip(reach.min(1) / 0.006, 0, 1)[:, None]
    old = base[sel]
    pick = old
    if kind:
        plain = (old[:, 0] < old[:, 1] * 1.9) & (old[:, 2] < old[:, 1])
        pick = old[plain] if plain.sum() > 100 else old
    base[sel] = old * (1 - blend) + np.median(pick, axis=0) * blend

mask = (hit >= 0).reshape(size, 2, size, 2).sum((1, 3))


def resolve(values, rest):
    out = np.zeros((res * res, 3))
    out[filled] = values
    img = out.reshape(size, 2, size, 2, 3).sum((1, 3)) / np.maximum(mask, 1)[:, :, None]
    have = mask > 0
    for _ in range(24):
        total = np.zeros_like(img)
        count = np.zeros((size, size))
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            total += np.roll(img * have[:, :, None], (dy, dx), (0, 1))
            count += np.roll(have, (dy, dx), (0, 1))
        new = ~have & (count > 0)
        img[new] = total[new] / count[new][:, None]
        have |= new
    img[~have] = rest
    return np.clip(img, 0, 1).astype(np.float32)


np.save(out_png + ".npy", resolve(gunbake.srgb(base), gunbake.srgb(base).mean(0)))
np.save(out_png + ".normal.npy", resolve(bump, [0.5, 0.5, 1.0]))
np.save(out_png + ".mr.npy", resolve(mr, mr.mean(0)))
gaps = np.array(gaps)
print("RESTORE", gid, "gap median", round(float(np.median(gaps)), 5), "p95", round(float(np.percentile(gaps, 95)), 5), "size", round(float(box_size.max()), 3), "rough", round(float(rough.mean()), 3), "metal", round(float(metal.mean()), 3), flush=True)
