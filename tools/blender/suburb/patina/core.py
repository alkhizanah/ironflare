import ctypes
import json
import os
import struct

import numpy as np

LIB = ctypes.CDLL(os.environ.get("PATINA_LIB", os.path.expanduser("~/ssd/tmp/props-japan/libpatina.so")))
LIB.scene_new.restype = ctypes.c_void_p
TYPES = {5126: np.float32, 5123: np.uint16, 5121: np.uint8, 5125: np.uint32, 5120: np.int8, 5122: np.int16}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def fp(a):
    return a.ctypes.data_as(ctypes.c_void_p)


def load(path):
    data = open(path, "rb").read()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    prim = doc["meshes"][0]["primitives"][0]

    def stream(i):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        kind = TYPES[a["componentType"]]
        width = WIDTH[a["type"]]
        start = 28 + size + view.get("byteOffset", 0) + a.get("byteOffset", 0)
        assert view.get("byteStride", 0) in (0, np.dtype(kind).itemsize * width)

        return np.frombuffer(data, kind, a["count"] * width, start).reshape(a["count"], width)

    at = prim["attributes"]
    color = stream(at["COLOR_0"])
    top = np.iinfo(color.dtype).max
    m = {
        "doc": doc,
        "p": stream(at["POSITION"]).astype(np.float64),
        "n": stream(at["NORMAL"]).astype(np.float64),
        "uv": stream(at["TEXCOORD_0"]).astype(np.float64) if "TEXCOORD_0" in at else None,
        "rgb": color[:, :3].astype(np.float64) / top,
        "layer": np.rint(color[:, 3].astype(np.float64) / top * 64).astype(int),
        "tri": stream(prim["indices"]).reshape(-1, 3).astype(np.int64),
        "wide": color.dtype == np.uint16,
    }
    side = path[:-4] + ".ao"
    m["ao"] = np.fromfile(side, np.uint8)[1:].copy() if os.path.exists(side) else np.full(len(m["p"]), 0xf0, np.uint8)

    return m


def save(m, path):
    used = np.union1d(np.unique(m["tri"]), np.asarray(m.get("hold", ()), np.int64)).astype(np.int64)
    remap = np.full(len(m["p"]), -1)
    remap[used] = np.arange(len(used))
    order = remap[m["tri"]].ravel()
    pos = np.round(m["p"][used] * 4096).astype(np.float32) / 4096
    nor = m["n"][used]
    nor = np.round(nor / np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9) * 256).astype(np.float32) / 256
    rgb = np.round(np.clip(m["rgb"][used], 0, 1) * 85).astype(np.int64) * 3
    alpha = m["layer"][used]
    top = 65535 if m["wide"] else 255
    unit = top // 255
    color = np.concatenate([rgb * unit, np.rint(alpha * (top / 64)).astype(np.int64)[:, None]], 1).astype(np.uint16 if m["wide"] else np.uint8)
    ao = m["ao"][used]
    cols = [pos, nor]
    kinds = [("POSITION", 5126, "VEC3"), ("NORMAL", 5126, "VEC3")]

    if m["uv"] is not None:
        cols.append(np.round(m["uv"][used] * 2048).astype(np.float32) / 2048)
        kinds.append(("TEXCOORD_0", 5126, "VEC2"))

    cols.append(color)
    kinds.append(("COLOR_0", 5123 if m["wide"] else 5121, "VEC4"))
    key = np.concatenate([np.ascontiguousarray(c).view(np.uint8).reshape(len(used), -1) for c in cols] + [ao[:, None]], 1)
    _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True)
    rank = np.full(len(first), -1)
    seq = back.ravel()[order]
    _, at = np.unique(seq, return_index=True)
    walk = seq[np.sort(at)]
    rank[walk] = np.arange(len(walk))
    seq = rank[seq]
    take = first[walk]

    if len(m.get("hold", ())):
        spare = np.searchsorted(used, m["hold"])
        take = np.concatenate([take, spare])

    count = len(take)
    doc = json.loads(json.dumps(m["doc"]))
    prim = doc["meshes"][0]["primitives"][0]
    views = []
    accs = []
    out = b""
    prim["attributes"] = {}

    for (name, kind, shape), c in zip(kinds, cols):
        body = c[take].tobytes()
        views.append({"buffer": 0, "byteOffset": len(out), "byteLength": len(body), "target": 34962})
        acc = {"bufferView": len(views) - 1, "componentType": kind, "count": count, "type": shape}

        if name == "POSITION":
            acc["min"] = c[take].min(0).tolist()
            acc["max"] = c[take].max(0).tolist()

        if kind != 5126:
            acc["normalized"] = True

        prim["attributes"][name] = len(accs)
        accs.append(acc)
        out += body + b"\0" * (-len(body) % 4)

    body = seq.astype(np.uint16 if count <= 65535 else np.uint32).tobytes()
    views.append({"buffer": 0, "byteOffset": len(out), "byteLength": len(body), "target": 34963})
    accs.append({"bufferView": len(views) - 1, "componentType": 5123 if count <= 65535 else 5125, "count": len(seq), "type": "SCALAR"})
    out += body + b"\0" * (-len(body) % 4)
    prim["indices"] = len(accs) - 1
    doc["bufferViews"] = views
    doc["accessors"] = accs
    doc["buffers"] = [{"byteLength": len(out)}]
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(out), 0x004E4942) + out
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 12 + len(blob)) + blob)
    open(path[:-4] + ".ao", "wb").write(b"\x02" + ao[take].tobytes())

    return count, len(seq) // 3


class Scene:
    def __init__(self, p, tri):
        self.p = np.ascontiguousarray(p, np.float32)
        self.t = np.ascontiguousarray(tri, np.uint32)
        self.s = ctypes.c_void_p(LIB.scene_new(fp(self.p), len(self.p), fp(self.t), len(self.t)))

    def cast(self, o, d, far, near=0.0):
        o = np.ascontiguousarray(o, np.float32)
        d = np.ascontiguousarray(np.broadcast_to(d, o.shape), np.float32)
        out = np.zeros(len(o), np.float32)
        hit = np.zeros(len(o), np.int32)
        LIB.cast(self.s, len(o), fp(o), fp(d), ctypes.c_float(near), ctypes.c_float(far), fp(out), fp(hit))

        return out, hit

    def visible(self, p, n, dirs, reach, ground):
        p = np.ascontiguousarray(p, np.float32)
        n = np.ascontiguousarray(n, np.float32)
        out = np.zeros(len(p), np.float32)
        LIB.visible(self.s, len(p), fp(p), fp(n), len(dirs), fp(dirs), ctypes.c_float(reach), ctypes.c_float(ground), fp(out))

        return out

    def seen(self, p, n, dirs):
        p = np.ascontiguousarray(p, np.float32)
        n = np.ascontiguousarray(n, np.float32)
        out = np.zeros(len(p), np.float32)
        LIB.seen(self.s, len(p), fp(p), fp(n), len(dirs), fp(dirs), fp(out))

        return out

    def front(self, o, d):
        o = np.ascontiguousarray(o, np.float32)
        d = np.ascontiguousarray(d, np.float32)
        out = np.zeros(len(o), np.float32)
        hit = np.zeros(len(o), np.int32)
        LIB.front(self.s, len(o), fp(o), fp(d), fp(out), fp(hit))

        return out, hit


def rays(lo, hi, count, seed, low=-0.35, high=0.5):
    rng = np.random.default_rng(seed)
    at = rng.uniform(lo, hi, (count, 3))
    turn = rng.uniform(0, 2 * np.pi, count)
    lift = rng.uniform(low, high, count)
    back = np.stack([np.cos(turn) * np.cos(lift), np.sin(lift), np.sin(turn) * np.cos(lift)], 1)

    return at + back * 60, -back


def sphere(n):
    i = np.arange(n) + 0.5
    y = 1 - 2 * i / n
    a = np.pi * (1 + 5 ** 0.5) * i
    r = np.sqrt(1 - y * y)

    return np.ascontiguousarray(np.stack([np.cos(a) * r, y, np.sin(a) * r], 1), np.float32)


def cdt(pts, segs):
    n = len(pts)
    buf = np.zeros((n + 3, 2), np.int64)
    buf[:n] = pts
    out = np.zeros((n * 2 + 16, 3), np.int32)
    s = np.ascontiguousarray(segs, np.int32)
    m = LIB.cdt(n, fp(buf), len(s), fp(s), fp(out))

    return None if m < 0 else out[:m]


def raster(tri, xy, w, h):
    which = np.zeros(w * h, np.int32)
    bary = np.zeros((w * h, 3), np.float32)
    tri = np.ascontiguousarray(tri, np.int32)
    xy = np.ascontiguousarray(xy, np.float32)
    LIB.raster(len(tri), fp(tri), fp(xy), int(w), int(h), fp(which), fp(bary))

    return which.reshape(h, w), bary.reshape(h, w, 3)


def distance(mask):
    h, w = mask.shape
    m = np.ascontiguousarray(mask, np.uint8)
    d = np.zeros(w * h, np.float32)
    LIB.edge_distance(int(w), int(h), fp(m), fp(d))

    return d.reshape(h, w)


def hash2(x, y, seed=0):
    x = np.atleast_1d(np.asarray(np.floor(x), np.int64)).astype(np.uint64)
    y = np.atleast_1d(np.asarray(np.floor(y), np.int64)).astype(np.uint64)
    h = (x * np.uint64(374761393) + y * np.uint64(668265263) + np.uint64(seed * 2246822519 & 0xFFFFFFFF)) & np.uint64(0xFFFFFFFF)
    h = ((h ^ (h >> np.uint64(13))) * np.uint64(1274126177)) & np.uint64(0xFFFFFFFF)
    h ^= h >> np.uint64(16)

    return (h & np.uint64(0xFFFF)).astype(np.float64) / 65535


def noise(x, y, seed=0):
    fx, fy = np.floor(x), np.floor(y)
    tx, ty = x - fx, y - fy
    tx = tx * tx * (3 - 2 * tx)
    ty = ty * ty * (3 - 2 * ty)
    a = hash2(fx, fy, seed) * (1 - tx) + hash2(fx + 1, fy, seed) * tx
    b = hash2(fx, fy + 1, seed) * (1 - tx) + hash2(fx + 1, fy + 1, seed) * tx

    return a * (1 - ty) + b * ty


def fbm(x, y, seed=0, octaves=3):
    s = 0
    amp = 1
    total = 0

    for o in range(octaves):
        s = s + noise(x * 2 ** o, y * 2 ** o, seed + o * 17) * amp
        total += amp
        amp *= 0.5

    return s / total
