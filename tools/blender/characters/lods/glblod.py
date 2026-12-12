import ctypes
import json
import os
import struct
import sys

import numpy as np

LIB = ctypes.CDLL(os.path.expanduser(os.environ.get("MESHOPT_LIB", "~/.cache/battle/libmeshopt.so")))
F32P = ctypes.POINTER(ctypes.c_float)
U32P = ctypes.POINTER(ctypes.c_uint)
SZ = ctypes.c_size_t
VP = ctypes.c_void_p
LIB.meshopt_simplifyWithAttributes.restype = SZ
LIB.meshopt_simplifyWithAttributes.argtypes = [U32P, U32P, SZ, F32P, SZ, SZ, F32P, SZ, F32P, SZ, VP, SZ, ctypes.c_float, ctypes.c_uint, F32P]
LIB.meshopt_optimizeVertexCache.restype = None
LIB.meshopt_optimizeVertexCache.argtypes = [U32P, U32P, SZ, SZ]
PERMISSIVE = 1 << 5
UVW = float(os.environ.get("UVW", "8"))
COMPONENT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def ptr(a, t):
    return a.ctypes.data_as(t)


def read_glb(path):
    data = open(path, "rb").read()
    _, _, total = struct.unpack_from("<III", data, 0)
    off = 12
    doc, blob = None, b""

    while off < total:
        size, kind = struct.unpack_from("<II", data, off)
        chunk = data[off + 8 : off + 8 + size]

        if kind == 0x4E4F534A:
            doc = json.loads(chunk)
        else:
            blob = chunk

        off += 8 + size

    return doc, blob


def raw(doc, blob, index):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    dtype = np.dtype(COMPONENT[acc["componentType"]])
    width = WIDTH[acc["type"]]
    item = dtype.itemsize * width
    stride = view.get("byteStride", 0) or item
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    buf = np.frombuffer(blob, np.uint8, stride * (acc["count"] - 1) + item, start)
    rows = np.lib.stride_tricks.as_strided(buf, (acc["count"], stride), (stride, 1))

    return np.ascontiguousarray(rows[:, :item]).view(dtype).reshape(acc["count"], width)


def simplify(pos, nrm, uv, idx, target):
    attrs = np.ascontiguousarray(np.concatenate((nrm, uv), 1), np.float32)
    weights = np.array((0.4, 0.4, 0.4, UVW, UVW), np.float32)
    best = idx

    for options in (0, PERMISSIVE):
        out = np.zeros(len(idx), np.uint32)
        err = ctypes.c_float(0)
        n = LIB.meshopt_simplifyWithAttributes(ptr(out, U32P), ptr(idx, U32P), len(idx), ptr(pos, F32P), len(pos), 12, ptr(attrs, F32P), attrs.shape[1] * 4, ptr(weights, F32P), attrs.shape[1], None, target * 3, ctypes.c_float(1.0), options, ctypes.pointer(err))
        best = out[:n].copy()

        if n <= target * 3 * 1.1:
            break

    return best


def islands(pos, idx):
    key = np.round(pos / 0.0005).astype(np.int64)
    _, weld = np.unique(key, axis=0, return_inverse=True)
    weld = weld.ravel()
    parent = np.arange(weld.max() + 1)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]

        return i

    tri = weld[idx.reshape(-1, 3)]

    for a, b, c in tri:
        ra, rb, rc = find(a), find(b), find(c)
        parent[rb] = ra
        parent[find(rc)] = ra

    root = np.array([find(i) for i in range(len(parent))])

    return root[tri[:, 0]], weld, root


def clean(pos, idx, limit, gap):
    comp, weld, root = islands(pos, idx)
    ids, counts = np.unique(comp, return_counts=True)
    tri = idx.reshape(-1, 3)
    keep = np.ones(len(tri), bool)
    dropped = []

    for c, n in zip(ids, counts):
        if n >= limit:
            continue

        mine = np.unique(tri[comp == c])
        others = np.unique(tri[comp != c])
        d = float(np.median(np.sqrt(((pos[mine][:, None, :] - pos[others][None, :, :]) ** 2).sum(-1)).min(1)))

        if d > gap or (n < 40 and d > gap * 0.66):
            keep &= comp != c
            dropped.append((int(n), round(d, 3), tuple(np.round(pos[mine].mean(0), 2).tolist())))

    return tri[keep].ravel(), dropped


def pad4(b, fill=b"\0"):
    return b + fill * ((4 - len(b) % 4) % 4)


def build(src, dst, target, keep=False, tidy=False):
    doc, blob = read_glb(src)
    prim = doc["meshes"][0]["primitives"][0]
    attr = prim["attributes"]
    pos = raw(doc, blob, attr["POSITION"]).astype(np.float32)
    nrm = raw(doc, blob, attr["NORMAL"]).astype(np.float32)
    uv = raw(doc, blob, attr["TEXCOORD_0"]).astype(np.float32)
    idx = raw(doc, blob, prim["indices"]).astype(np.uint32).ravel()

    if tidy:
        idx, dropped = clean(pos, idx, int(os.environ.get("ISLAND_TRIS", "200")), float(os.environ.get("ISLAND_GAP", "0.06")))
        print("ISLANDS", os.path.basename(src), "removed", len(dropped), "islands", sum(d[0] for d in dropped), "tris", dropped)

    tri = simplify(pos, nrm, uv, idx, target)
    LIB.meshopt_optimizeVertexCache(ptr(tri, U32P), ptr(tri.copy(), U32P), len(tri), len(pos))
    used, remap = np.unique(tri, return_inverse=True)
    new_idx = remap.astype(np.uint16 if len(used) < 65536 else np.uint32)
    replaced = {a: raw(doc, blob, i)[used] for a, i in attr.items()}
    out = b""
    views = []
    accessors = []

    def add(data, acc, target_kind=None):
        nonlocal out
        view = {"buffer": 0, "byteOffset": len(out), "byteLength": len(data)}

        if target_kind:
            view["target"] = target_kind

        views.append(view)
        out = pad4(out + data)
        acc = dict(acc)
        acc["bufferView"] = len(views) - 1
        acc.pop("byteOffset", None)
        accessors.append(acc)

        return len(accessors) - 1

    remap_acc = {}

    for i, acc in enumerate(doc["accessors"]):
        name = next((a for a, j in attr.items() if j == i), None)

        if name:
            data = replaced[name]
            a = dict(acc, count=len(data))

            if name == "POSITION":
                a["min"] = data.min(0).tolist()
                a["max"] = data.max(0).tolist()

            remap_acc[i] = add(data.tobytes(), a, 34962)
        elif i == prim["indices"]:
            a = {k: v for k, v in acc.items() if k not in ("min", "max")}
            a.update(count=len(new_idx), componentType=5123 if new_idx.dtype == np.uint16 else 5125)
            remap_acc[i] = add(new_idx.tobytes(), a, 34963)
        else:
            remap_acc[i] = add(raw(doc, blob, i).tobytes(), acc)

    if keep:
        for img in doc.get("images", []):
            v = doc["bufferViews"][img["bufferView"]]
            data = blob[v.get("byteOffset", 0) : v.get("byteOffset", 0) + v["byteLength"]]
            views.append({"buffer": 0, "byteOffset": len(out), "byteLength": len(data)})
            out = pad4(out + data)
            img["bufferView"] = len(views) - 1

    prim["attributes"] = {a: remap_acc[j] for a, j in attr.items()}
    prim["indices"] = remap_acc[prim["indices"]]

    for skin in doc.get("skins", []):
        if "inverseBindMatrices" in skin:
            skin["inverseBindMatrices"] = remap_acc[skin["inverseBindMatrices"]]

    for key in ("images", "textures", "samplers"):
        if keep:
            break

        doc.pop(key, None)

    for m in [] if keep else doc.get("materials", []):
        m.get("pbrMetallicRoughness", {}).pop("baseColorTexture", None)
        m.get("pbrMetallicRoughness", {}).pop("metallicRoughnessTexture", None)

        for k in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            m.pop(k, None)

    doc["accessors"] = accessors
    doc["bufferViews"] = views
    doc["buffers"] = [{"byteLength": len(out)}]
    js = pad4(json.dumps(doc, separators=(",", ":")).encode(), b" ")

    with open(dst, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(out)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(out), 0x004E4942) + out)

    return len(tri) // 3


if __name__ == "__main__":
    src_dir, out_dir, name = sys.argv[1:4]

    if os.environ.get("LOD0"):
        print("LOD0", name, build(os.path.join(src_dir, name + ".glb"), os.path.join(out_dir, name + ".glb"), int(os.environ["LOD0"]), True, True))
        src_dir = out_dir

    targets = [int(t) for t in os.environ.get("TARGETS", "2000,1000,500").split(",")]
    got = [build(os.path.join(src_dir, name + ".glb"), os.path.join(out_dir, f"{name}.lod{k + 1}.glb"), t) for k, t in enumerate(targets)]
    print("LODS", name, got)
