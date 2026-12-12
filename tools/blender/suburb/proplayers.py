import hashlib
import importlib.util
import json
import os
import shutil
import struct
import sys

import numpy as np

TYPES = {5126: np.float32, 5123: np.uint16, 5121: np.uint8, 5125: np.uint32, 5122: np.int16, 5120: np.int8}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def read(path):
    data = open(path, "rb").read()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    at = 20 + size
    blen = struct.unpack_from("<I", data, at)[0]

    return doc, data[at + 8:at + 8 + blen]


def accessor(doc, blob, i, raw=False):
    a = doc["accessors"][i]
    view = doc["bufferViews"][a["bufferView"]]
    kind = TYPES[a["componentType"]]
    width = WIDTH[a["type"]]
    start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = view.get("byteStride", 0)
    item = np.dtype(kind).itemsize * width

    if stride and stride != item:
        rows = [np.frombuffer(blob, dtype=kind, count=width, offset=start + r * stride) for r in range(a["count"])]
        arr = np.array(rows)
    else:
        arr = np.frombuffer(blob, dtype=kind, count=a["count"] * width, offset=start).reshape(a["count"], width)

    if raw:
        return arr.astype(np.float64)

    if a.get("normalized"):
        return np.maximum(arr.astype(np.float32) / np.iinfo(kind).max, -1.0)

    return arr.astype(np.float32)


def project(p, n, tile):
    ax = np.abs(n)

    if ax[1] >= ax[0] and ax[1] >= ax[2]:
        uv = p[:, [0, 2]]
    elif ax[0] >= ax[2]:
        uv = p[:, [2, 1]]
    else:
        uv = p[:, [0, 1]]

    return uv / tile


def axes(n):
    ax = np.abs(n)

    if ax[1] >= ax[0] and ax[1] >= ax[2]:
        return [0, 2]

    if ax[0] >= ax[2]:
        return [2, 1]

    return [0, 1]


def panes(pm, normals, layers, wanted):
    faces = [f for f in range(len(layers)) if int(layers[f]) in wanted]
    parent = {f: f for f in faces}

    def root(f):
        while parent[f] != f:
            parent[f] = parent[parent[f]]
            f = parent[f]

        return f

    seen = {}

    for f in faces:
        plane = (int(layers[f]), *np.round(normals[f], 2), round(float(normals[f] @ pm[f * 3]), 2))

        for v in pm[f * 3:f * 3 + 3]:
            key = (plane, *np.round(v, 4))

            if key in seen:
                parent[root(f)] = root(seen[key])
            else:
                seen[key] = f

    groups = {}

    for f in faces:
        groups.setdefault(root(f), []).append(f)

    rects = {}

    for members in groups.values():
        a = axes(normals[members[0]])
        pts = np.concatenate([pm[f * 3:f * 3 + 3][:, a] for f in members])
        lo = pts.min(0)
        hi = pts.max(0)

        for f in members:
            rects[f] = (a, lo, hi)

    return rects


def pane_uv(points, rect):
    a, lo, hi = rect

    return ((points[:, a] - lo) / np.maximum(hi - lo, 1e-6)).astype(np.float32)


def pad(b, fill=b"\0"):
    return b + fill * ((4 - len(b) % 4) % 4)


def process(path, name, roles):
    doc, blob = read(path)
    prim = doc["meshes"][0]["primitives"][0]
    attrs = prim["attributes"]
    pa = doc["accessors"][attrs["POSITION"]]
    quant = pa["componentType"] != 5126
    small = doc["accessors"][attrs["COLOR_0"]]["componentType"] == 5121
    node = (doc.get("nodes") or [{}])[0]
    scale = np.array(node.get("scale", [1, 1, 1]), np.float64)
    pos = accessor(doc, blob, attrs["POSITION"], raw=True)
    unit = scale / (np.iinfo(TYPES[pa["componentType"]]).max if pa.get("normalized") else 1)
    nor = accessor(doc, blob, attrs["NORMAL"])
    col = accessor(doc, blob, attrs["COLOR_0"])
    idx = accessor(doc, blob, prim["indices"]).ravel().astype(np.int64)

    if col.shape[1] == 3:
        col = np.concatenate([col, np.ones((len(col), 1), np.float32)], 1)

    tri = idx.reshape(-1, 3)
    p = pos[tri].reshape(-1, 3)
    pm = p * unit
    nn = nor[tri].reshape(-1, 3)
    c = col[tri].reshape(-1, 4).copy()
    uv = np.zeros((len(p), 2), np.float32)

    layers = np.zeros(len(tri), np.int64)
    normals = np.zeros((len(tri), 3))

    for f in range(len(tri)):
        k = slice(f * 3, f * 3 + 3)
        face = np.cross(pm[f * 3 + 1] - pm[f * 3], pm[f * 3 + 2] - pm[f * 3])

        if np.linalg.norm(face) < 1e-12:
            face = nn[f * 3].astype(np.float64)

        normals[f] = face / max(np.linalg.norm(face), 1e-12)
        layers[f] = roles.classify(name, c[k, :3].mean(0), normals[f], pm[k].mean(0))

    rects = panes(pm, normals, layers, getattr(roles, "PANES", set()))

    for f in range(len(tri)):
        k = slice(f * 3, f * 3 + 3)
        n = normals[f]
        layer = int(layers[f])
        tile = roles.TILE.get(layer, TILES.get(layer, 1.0))
        uv[k] = project(pm[k], n, roles.tile(name, layer, tile) if hasattr(roles, "tile") else tile)

        if f in rects:
            own = roles.uv(name, layer, pm[k], n, rects[f]) if hasattr(roles, "uv") else pane_uv(pm[k], rects[f])

            if own is not None:
                uv[k] = own

        if hasattr(roles, "recolour"):
            c[k, :3] = np.clip(roles.recolour(name, c[k, :3], layer, n), 0, 1)

        c[k, 3] = 1.0 if layer is None or layer < 0 or layer >= 37 else (layer * 2 if layer < 32 else (layer - 32) * 2 + 1) / 64.0

    if quant:
        pq = np.zeros((len(p), 4), np.int16)
        pq[:, :3] = np.round(p).astype(np.int16)
        nq = np.zeros((len(p), 4), np.int8)
        nq[:, :3] = np.clip(np.round(nn * 127), -127, 127).astype(np.int8)
    else:
        pq = p.astype(np.float32)
        nq = nn.astype(np.float32)

    cq = np.round(np.clip(c, 0, 1) * 255).astype(np.uint8) if small else np.round(np.clip(c, 0, 1) * 65535).astype(np.uint16)
    wide = getattr(roles, "UV_SCALE", 0)

    if wide:
        if np.abs(uv).max() > wide * 0.5:
            print("WARNING uv out of range", path, float(np.abs(uv).max()))

        uvf = np.round(np.clip(uv / wide + 0.5, 0, 1) * 65535).astype(np.uint16)
    else:
        uvf = uv.astype(np.float32)
    key = np.concatenate([pq.view(np.uint8).reshape(len(p), -1), nq.view(np.uint8).reshape(len(p), -1), uvf.view(np.uint8).reshape(len(p), -1), cq.view(np.uint8).reshape(len(p), -1)], 1)
    _, first, remap = np.unique(key, axis=0, return_index=True, return_inverse=True)
    pq, nq, uvf, cq = pq[first], nq[first], uvf[first], cq[first]
    count = len(pq)
    big = count > 65535
    order = remap.ravel().astype(np.uint32 if big else np.uint16)
    chunks = [pq.tobytes(), nq.tobytes(), uvf.tobytes(), cq.tobytes(), order.tobytes()]
    views = []
    out = b""

    for ch in chunks:
        views.append({"buffer": 0, "byteOffset": len(out), "byteLength": len(ch)})
        out += pad(ch)

    views[4]["target"] = 34963

    for v in views[:4]:
        v["target"] = 34962

    if quant:
        views[0]["byteStride"] = 8
        views[1]["byteStride"] = 4

    pk = pq[:, :3].astype(np.float64)
    doc["bufferViews"] = views
    doc["accessors"] = [
        {"bufferView": 0, "componentType": pa["componentType"] if quant else 5126, "count": count, "type": "VEC3", "min": pk.min(0).tolist(), "max": pk.max(0).tolist()},
        {"bufferView": 1, "componentType": 5120 if quant else 5126, "count": count, "type": "VEC3"},
        {"bufferView": 2, "componentType": 5123 if wide else 5126, "count": count, "type": "VEC2", "normalized": bool(wide)},
        {"bufferView": 3, "componentType": 5121 if small else 5123, "normalized": True, "count": count, "type": "VEC4"},
        {"bufferView": 4, "componentType": 5125 if big else 5123, "count": len(order), "type": "SCALAR"},
    ]

    if quant:
        doc["accessors"][0]["normalized"] = bool(pa.get("normalized", False))
        doc["accessors"][1]["normalized"] = True

    prim["attributes"] = {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 3}
    prim["indices"] = 4
    doc["buffers"] = [{"byteLength": len(out)}]
    text = pad(json.dumps(doc, separators=(",", ":")).encode(), b" ")
    body = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(out), 0x004E4942) + out
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)

    return len(tri)


TILES = {0: 1.2, 11: 1.2, 12: 1.6, 13: 2.4, 1: 1.25, 2: 1.0, 3: 1.0, 4: 0.9, 5: 1.6, 6: 2.4, 7: 0.6, 14: 1.0, 15: 1.0, 16: 1.0, 17: 1.2, 18: 2.0, 19: 1.0, 20: 4.0, 21: 3.0, 22: 1.0, 23: 1.5, 24: 3.0, 25: 1.2, 26: 1.2, 27: 2.0, 28: 1.0, 29: 1.5, 30: 2.0, 31: 2.0}
ORIG = os.path.expanduser("~/.cache/df-patches/look/orig")


def load(path):
    spec = importlib.util.spec_from_file_location("roles", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    if not hasattr(mod, "TILE"):
        mod.TILE = {}

    return mod


def digest(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()


def source(path, kit):
    keep = os.path.join(ORIG, kit, os.path.basename(path))
    mark = keep + ".out"
    os.makedirs(os.path.dirname(keep), exist_ok=True)
    fresh = not os.path.exists(keep) or not os.path.exists(mark) or open(mark).read() != digest(path)

    if fresh:
        shutil.copyfile(path, keep)
    else:
        shutil.copyfile(keep, path)

    return mark


def main():
    if len(sys.argv) < 3:
        sys.exit("usage: proplayers.py <roles.py> <props dir> [names...]")

    roles = load(sys.argv[1])
    root = sys.argv[2]
    kit = os.path.basename(os.path.normpath(root))

    if getattr(roles, "KIT", kit) != kit:
        sys.exit("roles file is for %s, not %s" % (roles.KIT, kit))
    names = sys.argv[3:] or getattr(roles, "PROPS", None) or sorted({f.split(".")[0] for f in os.listdir(root) if f.endswith(".glb")})

    for name in names:
        for suffix in (".glb", ".lod.glb", ".lod1.glb", ".lod2.glb"):
            path = os.path.join(root, name + suffix)

            if os.path.exists(path):
                mark = source(path, kit)
                print("LAYERS", name + suffix, process(path, name, roles))
                open(mark, "w").write(digest(path))


main()
