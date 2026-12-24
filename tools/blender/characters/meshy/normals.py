import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lods"))

import glblod as g

HARD = np.cos(np.radians(55))
PRIOR = 0.12


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Model:
    def __init__(self, path):
        self.doc, blob = g.read_glb(path)
        self.blob = bytearray(blob)
        self.prim = self.doc["meshes"][0]["primitives"][0]
        self.pos, self.nrm, self.uv = (self.read(k).astype(np.float64) for k in ("POSITION", "NORMAL", "TEXCOORD_0"))
        self.tri = g.raw(self.doc, bytes(self.blob), self.prim["indices"]).reshape(-1, 3).astype(np.int64)
        self.cross = np.cross(self.pos[self.tri[:, 1]] - self.pos[self.tri[:, 0]], self.pos[self.tri[:, 2]] - self.pos[self.tri[:, 0]])
        self.face = unit(self.cross)
        self.weld = np.unique(np.round(self.pos / 1e-5).astype(np.int64), axis=0, return_inverse=True)[1].ravel()

    def read(self, name):
        return g.raw(self.doc, bytes(self.blob), self.prim["attributes"][name])

    def save(self, path, normals):
        acc = self.doc["accessors"][self.prim["attributes"]["NORMAL"]]
        view = self.doc["bufferViews"][acc["bufferView"]]
        assert acc["componentType"] == 5126
        at = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        np.ndarray((len(normals), 3), "<f4", self.blob, at, (view.get("byteStride", 12), 4))[:] = normals.astype(np.float32)
        text = g.pad4(g.json.dumps(self.doc, separators=(",", ":")).encode(), b" ")
        body = g.pad4(bytes(self.blob))

        with open(path, "wb") as f:
            f.write(g.struct.pack("<III", 0x46546C67, 2, 20 + len(text) + 8 + len(body)))
            f.write(g.struct.pack("<II", len(text), 0x4E4F534A) + text + g.struct.pack("<II", len(body), 0x004E4942) + body)


def scatter(pos, nrm, tri, count, seed=3):
    rng = np.random.default_rng(seed)
    area = np.linalg.norm(np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]]), axis=1)
    t = rng.choice(len(tri), count, p=area / area.sum())
    r = np.sqrt(rng.random(count))
    s = rng.random(count)
    w = np.stack((1 - r, r * (1 - s), r * s), 1)[..., None]

    return (pos[tri[t]] * w).sum(1), unit((nrm[tri[t]] * w).sum(1))


def project(model, points, normals, near=24):
    corner = model.pos[model.tri]
    tree = cKDTree(np.concatenate((corner.mean(1), corner.reshape(-1, 3))))
    owner = np.concatenate((np.arange(len(corner)), np.repeat(np.arange(len(corner)), 3)))
    face, weight, dist = [], [], []

    for lo in range(0, len(points), 20000):
        p, n = points[lo : lo + 20000], normals[lo : lo + 20000]
        c = owner[tree.query(p, near)[1]]
        a, b, d = (corner[c][:, :, k] for k in range(3))
        w = closest(p[:, None], a, b, d)
        at = w[..., :1] * a + w[..., 1:2] * b + w[..., 2:] * d
        cost = np.linalg.norm(at - p[:, None], axis=2) + 0.012 * (1 - (model.face[c] * n[:, None]).sum(2))
        k = cost.argmin(1)
        r = np.arange(len(p))
        face.append(c[r, k])
        weight.append(w[r, k])
        dist.append(np.linalg.norm(at[r, k] - p, axis=1))

    return np.concatenate(face), np.concatenate(weight), np.concatenate(dist)


def closest(p, a, b, c):
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    d00, d01, d11 = (ab * ab).sum(-1), (ab * ac).sum(-1), (ac * ac).sum(-1)
    den = np.maximum(d00 * d11 - d01 * d01, 1e-18)
    v, w = (d11 * d1 - d01 * d2) / den, (d00 * d2 - d01 * d1) / den
    inside = (v >= 0) & (w >= 0) & (v + w <= 1)
    s, t = np.clip(d1 / np.maximum(d00, 1e-18), 0, 1), np.clip(d2 / np.maximum(d11, 1e-18), 0, 1)
    bc = c - b
    u = np.clip(((p - b) * bc).sum(-1) / np.maximum((bc * bc).sum(-1), 1e-18), 0, 1)
    zero = np.zeros_like(s)
    picks = np.stack((np.stack((1 - s, s, zero), -1), np.stack((1 - t, zero, t), -1), np.stack((zero, 1 - u, u), -1)))
    gap = [np.linalg.norm(x[..., :1] * a + x[..., 1:2] * b + x[..., 2:] * c - p, axis=-1) for x in picks]
    k = np.argmin(gap, 0)
    edge = np.take_along_axis(picks, k[None, ..., None], 0)[0]

    return np.where(inside[..., None], np.stack((1 - v - w, v, w), -1), edge)


def groups(model):
    angle = []

    for k in range(3):
        a, b, c = (model.pos[model.tri[:, (k + j) % 3]] for j in range(3))
        angle.append(np.arccos(np.clip((unit(b - a) * unit(c - a)).sum(1), -1, 1)))

    own = np.zeros_like(model.pos)

    for k in range(3):
        np.add.at(own, model.tri[:, k], model.face * angle[k][:, None])

    return own


def solve(count, key, model, face, weight, normals, ok, prior):
    rows = np.repeat(np.arange(ok.sum()), 3)
    B = coo_matrix((weight[ok].ravel(), (rows, key[model.tri[face[ok]]].ravel())), (ok.sum(), count)).tocsc()
    load = np.asarray(B.sum(0)).ravel()
    keep = PRIOR * np.maximum(load, np.median(load) * 0.2)

    return unit(splu((B.T @ B + diags(keep)).tocsc()).solve(B.T @ normals[ok] + prior * keep[:, None]))


def fitted(model, points, normals):
    face, weight, dist = project(model, points, normals)
    ok = ((model.face[face] * normals).sum(1) > 0.1) & (dist < 0.03)
    own = groups(model)
    count = len(model.pos)
    alone = solve(count, np.arange(count), model, face, weight, normals, ok, unit(own))
    order = np.argsort(model.weld, kind="stable")
    key = np.arange(count)

    for ids in np.split(order, np.flatnonzero(np.diff(model.weld[order])) + 1):
        for k, i in enumerate(ids):
            for j in ids[:k]:
                if alone[i] @ alone[j] > HARD:
                    key[key == key[i]] = key[j]

    key = np.unique(key, return_inverse=True)[1]
    total = np.zeros((key.max() + 1, 3))
    np.add.at(total, key, own)
    out = solve(len(total), key, model, face, weight, normals, ok, unit(total))[key]
    flat = unit(own)
    lean = (out * flat).sum(1)
    out = unit(np.where(lean[:, None] < 0.35, out + flat * (0.6 - lean)[:, None], out))
    lost = np.linalg.norm(out, axis=1) < 0.5

    if lost.any():
        out[lost] = normals[cKDTree(points).query(model.pos[lost])[1]]

    return out
