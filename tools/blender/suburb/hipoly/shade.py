import json
import os
import struct
import sys

import numpy as np

KIND = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def read(path):
    data = open(path, "rb").read()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    blob = data[28 + size:]

    def pull(i):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        kind, width = np.dtype(KIND[a["componentType"]]), WIDTH[a["type"]]
        step = view.get("byteStride", kind.itemsize * width)
        start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        rows = np.lib.stride_tricks.as_strided(np.frombuffer(blob, np.uint8, offset=start), (a["count"], step), (step, 1))
        return np.ascontiguousarray(rows[:, :kind.itemsize * width]).view(kind).reshape(a["count"], width).astype(float)

    prim = doc["meshes"][0]["primitives"][0]
    node = next(n for n in doc["nodes"] if "mesh" in n)
    P = pull(prim["attributes"]["POSITION"]) * node.get("scale", [1, 1, 1]) + node.get("translation", [0, 0, 0])
    N = pull(prim["attributes"]["NORMAL"])
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    tint = prim["attributes"]["COLOR_0"]
    layer = np.round(pull(tint)[:, 3] / np.iinfo(KIND[doc["accessors"][tint]["componentType"]]).max * 64)
    return P, N, pull(prim["indices"]).astype(int).reshape(-1, 3), layer


WALLS = (4, 9, 39, 45, 60)


def lift(values, layer):
    out = values.copy()
    wall, sheet = np.isin(layer, WALLS), (layer >= 62) | (layer == 46) | (layer == 44)
    out[wall, 0] = np.round(15 - (15 - out[wall, 0]) * 0.55)
    out[sheet, 0] = np.round(15 - (15 - out[sheet, 0]) * 0.3)
    out[sheet, 1] = 0
    return out


def scatter(P, N, F, layer, per, rng):
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    n = np.maximum(3, np.ceil(area * per)).astype(int)
    tri = np.repeat(np.arange(len(F)), n)
    u, v = rng.random(len(tri)), rng.random(len(tri))
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    w = np.stack([1 - u - v, u, v], 1)
    at = F[tri]
    return at, w, (P[at] * w[..., None]).sum(1), (N[at] * w[..., None]).sum(1), (area / n)[tri]


def cells(X, N, size):
    axis = np.abs(N).argmax(1)
    face = axis * 2 + (N[np.arange(len(N)), axis] > 0)
    k = np.floor(X / size).astype(np.int64) + 4096
    return ((k[:, 0] << 40) + (k[:, 1] << 20) + k[:, 2]) * 8 + face


def refit(base, values, far, rng):
    at, w, X, N, area = scatter(*base, 160, rng)
    source = (values[at] * w[..., None]).sum(1)
    P2, N2, F2, _ = far
    at2, w2, X2, M2, area2 = scatter(*far, 120, rng)
    goal = np.full((len(X2), 2), np.nan)
    for size in (0.12, 0.3, 0.8, 2.5):
        key, inv = np.unique(cells(X, N, size), return_inverse=True)
        total = np.bincount(inv, area)
        mean = np.stack([np.bincount(inv, area * source[:, i]) / total for i in range(2)], 1)
        want = cells(X2, M2, size)
        spot = np.clip(np.searchsorted(key, want), 0, len(key) - 1)
        hit = (key[spot] == want) & np.isnan(goal[:, 0])
        goal[hit] = mean[spot[hit]]
    goal[np.isnan(goal[:, 0])] = source.mean(0)
    n = len(P2)
    weight = np.bincount(at2.reshape(-1), (w2 * area2[:, None]).reshape(-1), n)
    out = np.zeros((n, 2))
    for i in range(2):
        start = np.bincount(at2.reshape(-1), (w2 * (area2 * goal[:, i])[:, None]).reshape(-1), n) / np.maximum(weight, 1e-12)
        ridge = 0.05 * weight + 1e-9

        def apply(x):
            return np.bincount(at2.reshape(-1), (w2 * (area2 * (x[at2] * w2).sum(1))[:, None]).reshape(-1), n) + ridge * x

        r = np.bincount(at2.reshape(-1), (w2 * (area2 * goal[:, i])[:, None]).reshape(-1), n) + ridge * start - apply(start)
        x, p, rr = start.copy(), r.copy(), r @ r
        for _ in range(60):
            if rr < 1e-14:
                break
            q = apply(p)
            step = rr / (p @ q)
            x += step * p
            r -= step * q
            new = r @ r
            p = r + new / rr * p
            rr = new
        out[:, i] = np.clip(np.round(x), 0, 15)
    return out


def main(models, baked, out):
    rng = np.random.default_rng(5)
    for file in sorted(os.listdir(models)):
        if not file.endswith(".pc.glb"):
            continue
        stem = file[:-4]
        source = os.path.join(baked, f"{sys.argv[4]}.{stem}.ao")
        if not os.path.exists(source):
            continue
        raw = np.fromfile(source, np.uint8)
        base = read(os.path.join(models, file))
        assert len(raw) == len(base[0]) + 1, stem
        values = lift(np.stack([raw[1:] >> 4, raw[1:] & 15], 1).astype(float), base[3])
        near = values.astype(np.uint8)
        np.concatenate([raw[:1], near[:, 0] << 4 | near[:, 1]]).astype(np.uint8).tofile(os.path.join(out, stem + ".ao"))
        for i in range(1, 8):
            path = os.path.join(models, f"{stem}.lod{i}.glb")
            if not os.path.exists(path):
                break
            got = refit(base, values, read(path), rng).astype(np.uint8)
            np.concatenate([raw[:1], got[:, 0] << 4 | got[:, 1]]).astype(np.uint8).tofile(os.path.join(out, f"{stem}.lod{i}.ao"))


main(sys.argv[1], sys.argv[2], sys.argv[3])
