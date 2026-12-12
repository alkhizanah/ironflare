import ctypes
import json
import os
import struct
import sys

import numpy as np

from lodlayers import bary, closest

LIB = ctypes.CDLL(os.environ.get("MESHOPT_LIB", os.path.expanduser("~/.cache/battle/libmeshopt.so")))
F32P = ctypes.POINTER(ctypes.c_float)
U32P = ctypes.POINTER(ctypes.c_uint)
SZ = ctypes.c_size_t
VP = ctypes.c_void_p

LIB.meshopt_generateVertexRemap.restype = SZ
LIB.meshopt_generateVertexRemap.argtypes = [U32P, U32P, SZ, VP, SZ, SZ]
LIB.meshopt_simplifyWithAttributes.restype = SZ
LIB.meshopt_simplifyWithAttributes.argtypes = [U32P, U32P, SZ, F32P, SZ, SZ, F32P, SZ, F32P, SZ, VP, SZ, ctypes.c_float, ctypes.c_uint, F32P]
LIB.meshopt_generatePositionRemap.restype = None
LIB.meshopt_generatePositionRemap.argtypes = [U32P, F32P, SZ, SZ]
LIB.meshopt_optimizeVertexCache.restype = None
LIB.meshopt_optimizeVertexCache.argtypes = [U32P, U32P, SZ, SZ]

ERROR_ABSOLUTE = 1 << 2
PRUNE = 1 << 3
PERMISSIVE = 1 << 5
REPROJECT = os.environ.get("REPROJECT", "1") == "1"
PROTECT = 1 << 1
TYPES = {5126: np.float32, 5123: np.uint16, 5121: np.uint8, 5125: np.uint32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src", "client", "assets", "props", "japan")
CREASE = float(os.environ.get("CREASE", "38"))
COLOR_WEIGHT = float(os.environ.get("COLOR_WEIGHT", "0.05"))
PAINT_EDGE = float(os.environ.get("PAINT_EDGE", "0.12"))


def ptr(a, t):
    return a.ctypes.data_as(t)


def read(path):
    data = open(path, "rb").read()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    at = 20 + size
    blen = struct.unpack_from("<I", data, at)[0]

    return doc, data[at + 8:at + 8 + blen]


def accessor(doc, blob, i):
    a = doc["accessors"][i]
    view = doc["bufferViews"][a["bufferView"]]
    kind = TYPES[a["componentType"]]
    width = WIDTH[a["type"]]
    start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    arr = np.frombuffer(blob, dtype=kind, count=a["count"] * width, offset=start).reshape(a["count"], width)

    if a["type"] != "SCALAR" and kind != np.float32:
        return arr.astype(np.float32) / np.iinfo(kind).max

    return arr.astype(np.float32) if kind == np.float32 else arr


def mesh(path):
    doc, blob = read(path)
    prim = doc["meshes"][0]["primitives"][0]
    at = prim["attributes"]
    pos = accessor(doc, blob, at["POSITION"])
    nor = accessor(doc, blob, at["NORMAL"])
    col = accessor(doc, blob, at["COLOR_0"]) if "COLOR_0" in at else np.ones((len(pos), 4), np.float32)
    uv = accessor(doc, blob, at["TEXCOORD_0"]) if "TEXCOORD_0" in at else None
    idx = accessor(doc, blob, prim["indices"]).ravel().astype(np.uint32)

    if col.shape[1] == 3:
        col = np.concatenate([col, np.ones((len(col), 1), np.float32)], 1)

    return doc, prim, pos, nor, col, uv, idx


def is_flat(pos, nrm, idx):
    tri = idx.reshape(-1, 3)
    face = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
    length = np.linalg.norm(face, axis=1, keepdims=True)
    face = face / np.where(length > 0, length, 1)
    dots = np.einsum("ij,ikj->ik", face, nrm[tri])

    return np.mean(dots > 0.995) > 0.97


def weld(key, idx):
    key = np.ascontiguousarray(key, np.float32)
    remap = np.zeros(len(key), np.uint32)
    unique = LIB.meshopt_generateVertexRemap(ptr(remap, U32P), ptr(idx, U32P), len(idx), key.ctypes.data, len(key), key.shape[1] * 4)
    first = np.full(unique, -1, np.int64)
    first[remap[::-1]] = np.arange(len(key))[::-1]

    return np.ascontiguousarray(remap[idx]), first


def protect(pos, col):
    remap = np.zeros(len(pos), np.uint32)
    LIB.meshopt_generatePositionRemap(ptr(remap, U32P), ptr(pos, F32P), len(pos), 12)
    hi = np.full((len(pos), 4), -1.0, np.float32)
    lo = np.full((len(pos), 4), 2.0, np.float32)
    np.maximum.at(hi, remap, col)
    np.minimum.at(lo, remap, col)
    spread = (hi - lo)[remap]
    paint = spread[:, :3].max(axis=1) > PAINT_EDGE
    layer = spread[:, 3] > 0.001

    return np.ascontiguousarray(np.where(paint | layer, PROTECT, 0).astype(np.uint8))


def crease_normals(pos, tri):
    face = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
    length = np.linalg.norm(face, axis=1, keepdims=True)
    unit = face / np.where(length > 0, length, 1)
    keys = np.round(pos[tri].reshape(-1, 3) * 1e5).astype(np.int64)
    _, group = np.unique(keys, axis=0, return_inverse=True)
    group = group.reshape(-1)
    owner = np.repeat(np.arange(len(tri)), 3)
    order = np.argsort(group, kind="stable")
    bounds = np.flatnonzero(np.diff(group[order])) + 1
    cos = np.cos(np.radians(CREASE))
    out = np.repeat(unit, 3, axis=0).copy()

    for members in np.split(order, bounds):
        if len(members) < 2:
            continue

        fn = unit[owner[members]]
        close = (fn @ fn.T) >= cos
        summed = close.astype(np.float64) @ face[owner[members]]
        norm = np.linalg.norm(summed, axis=1, keepdims=True)
        out[members] = summed / np.where(norm > 0, norm, 1)

    return out


def pad(b, fill=b"\0"):
    return b + fill * ((4 - len(b) % 4) % 4)


def write(path, doc, prim, p, nn, uv, c):
    c16 = np.round(np.clip(c, 0, 1) * 65535).astype(np.uint16)
    parts = [p.view(np.uint32), np.round(nn * 1e4).astype(np.int32).view(np.uint32), c16.astype(np.uint32)]

    if uv is not None:
        parts.insert(2, uv.view(np.uint32))

    _, first, remap = np.unique(np.concatenate(parts, 1), axis=0, return_index=True, return_inverse=True)
    count = len(first)
    order = np.ascontiguousarray(remap.ravel().astype(np.uint32))
    opt = np.zeros_like(order)
    LIB.meshopt_optimizeVertexCache(ptr(opt, U32P), ptr(order, U32P), len(order), count)
    big = count > 65535
    chunks = [p[first].tobytes(), nn[first].astype(np.float32).tobytes()]
    attrs = {"POSITION": 0, "NORMAL": 1}

    if uv is not None:
        attrs["TEXCOORD_0"] = len(chunks)
        chunks.append(uv[first].tobytes())

    attrs["COLOR_0"] = len(chunks)
    chunks.append(c16[first].tobytes())
    chunks.append(opt.astype(np.uint32 if big else np.uint16).tobytes())
    views = []
    out = b""

    for ch in chunks:
        views.append({"buffer": 0, "byteOffset": len(out), "byteLength": len(ch), "target": 34962})
        out += pad(ch)

    views[-1]["target"] = 34963
    acc = [
        {"bufferView": 0, "componentType": 5126, "count": count, "type": "VEC3", "min": p[first].min(0).tolist(), "max": p[first].max(0).tolist()},
        {"bufferView": 1, "componentType": 5126, "count": count, "type": "VEC3"},
    ]

    if uv is not None:
        acc.append({"bufferView": 2, "componentType": 5126, "count": count, "type": "VEC2"})

    acc.append({"bufferView": len(acc), "componentType": 5123, "normalized": True, "count": count, "type": "VEC4"})
    acc.append({"bufferView": len(acc), "componentType": 5125 if big else 5123, "count": len(opt), "type": "SCALAR"})
    doc["bufferViews"] = views
    doc["accessors"] = acc
    prim["attributes"] = attrs
    prim["indices"] = len(acc) - 1
    doc["buffers"] = [{"byteLength": len(out)}]
    text = pad(json.dumps(doc, separators=(",", ":")).encode(), b" ")
    body = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(out), 0x004E4942) + out
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)


def simplify(src, error):
    doc, prim, pos, nrm, col, uv, idx = mesh(src)
    flat = is_flat(pos, nrm, idx)
    key = np.hstack([pos, np.round(col * 1000)] + ([uv] if uv is not None and not REPROJECT else []))
    welded, first = weld(key, idx)
    wpos = np.ascontiguousarray(pos[first], np.float32)
    wcol = np.ascontiguousarray(col[first], np.float32)
    wuv = uv[first] if uv is not None else None
    lock = protect(wpos, wcol)
    attrs = np.ascontiguousarray(wcol[:, :3], np.float32)
    weights = np.full(3, COLOR_WEIGHT, np.float32)
    out = np.zeros(len(welded), np.uint32)
    result = ctypes.c_float(0)
    n = LIB.meshopt_simplifyWithAttributes(
        ptr(out, U32P), ptr(welded, U32P), len(welded), ptr(wpos, F32P), len(wpos), 12,
        ptr(attrs, F32P), 12, ptr(weights, F32P), 3, lock.ctypes.data,
        3, ctypes.c_float(error), ERROR_ABSOLUTE | PRUNE | PERMISSIVE, ctypes.pointer(result),
    )
    tri = out[:n].reshape(-1, 3)
    p = wpos[tri].reshape(-1, 3)

    if flat:
        face = np.cross(wpos[tri[:, 1]] - wpos[tri[:, 0]], wpos[tri[:, 2]] - wpos[tri[:, 0]])
        face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-12)
        nn = np.repeat(face, 3, axis=0)
    else:
        nn = crease_normals(wpos, tri)

    if wuv is None:
        tuv = None
    elif REPROJECT:
        tuv = reproject(pos, uv, idx.reshape(-1, 3), wpos[tri])
    else:
        tuv = wuv[tri].reshape(-1, 2).astype(np.float32)

    return doc, prim, p.astype(np.float32), nn.astype(np.float32), tuv, wcol[tri].reshape(-1, 4), len(tri), float(result.value)


def reproject(spos, suv, stri, corners):
    a, b, c = spos[stri[:, 0]], spos[stri[:, 1]], spos[stri[:, 2]]
    sn = np.cross(b - a, c - a)
    sn /= np.maximum(np.linalg.norm(sn, axis=1, keepdims=True), 1e-12)
    cen = corners.mean(1)
    fn = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    pick = np.zeros(len(corners), np.int64)

    for i in range(0, len(corners), 64):
        dist = closest(cen[i:i + 64, None, :], a[None], b[None], c[None])
        agree = (fn[i:i + 64, None, :] * sn[None]).sum(-1)
        pick[i:i + 64] = np.argmin(dist + np.where(agree > 0.98, 0.0, 1.0 + (1 - agree)), 1)

    w = bary(corners, a[pick][:, None], b[pick][:, None], c[pick][:, None])
    uvt = suv[stri[pick]]

    return (w[..., None] * uvt[:, None, :, :]).sum(2).reshape(-1, 2).astype(np.float32)


def tris(path):
    doc, blob = read(path)
    prim = doc["meshes"][0]["primitives"][0]

    return doc["accessors"][prim["indices"]]["count"] // 3


def chain(root, name, errors):
    src = os.path.join(root, name + ".glb")
    previous = tris(src)
    kept = []

    for level in range(1, 9):
        path = os.path.join(root, f"{name}.lod{level}.glb")

        if os.path.exists(path):
            os.remove(path)

    for error in errors:
        doc, prim, p, nn, uv, c, count, err = simplify(src, error)

        if count < 4 or count >= previous * 0.8:
            continue

        write(os.path.join(root, f"{name}.lod{len(kept) + 1}.glb"), doc, prim, p, nn, uv, c)
        kept.append(max(err, kept[-1] if kept else 0))
        previous = count

    with open(os.path.join(root, name + ".lods"), "w") as f:
        f.write(" ".join([f"{e:.5f}" for e in kept] + ["chain"]) + "\n")

    print(f"CHAIN {name} {tris(src)} -> " + " ".join(f"{tris(os.path.join(root, f'{name}.lod{i + 1}.glb'))}@{e * 100:.1f}cm" for i, e in enumerate(kept)))


def main():
    root = os.environ.get("ROOT_DIR", ROOT)
    names = sys.argv[1:] or sorted(f[:-4] for f in os.listdir(root) if f.endswith(".glb") and ".lod" not in f)
    steps = [float(e) for e in os.environ.get("STEPS", "0.01 0.04 0.08 0.2 0.5").split()]

    for name in names:
        chain(root, name, steps)


if __name__ == "__main__":
    main()
