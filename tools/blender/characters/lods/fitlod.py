import ctypes
import io
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import splu

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "meshy")]

import chartlod as c
import glblod as g
import normals as fit

SIZE = 512
NORMAL = float(os.environ.get("LOD_NORMAL", "0.02"))
COLOUR = float(os.environ.get("LOD_COLOUR", "0.02"))
STIFF = float(os.environ.get("LOD_STIFF", "0.03"))
NEAR = float(os.environ.get("LOD_NEAR", "8"))
SEAM = float(os.environ.get("LOD_SEAM", "0.03"))
SHRINK = 0.03
SLIDE = 0.05
MOVE = 0.03
PRUNE = 1 << 3


def picture(model):
    view = model.doc["bufferViews"][model.doc["images"][0]["bufferView"]]
    at = view.get("byteOffset", 0)
    image = Image.open(io.BytesIO(bytes(model.blob[at : at + view["byteLength"]]))).convert("RGB")

    return np.asarray(image.resize((SIZE, SIZE), Image.BOX), np.float64) / 255


def look(image, uv):
    x, y = (np.clip((uv[..., k] * SIZE).astype(int), 0, SIZE - 1) for k in (0, 1))

    return image[y, x]


def simplify(pos, attrs, weights, idx, target):
    for options in (0, PRUNE):
        out = np.zeros(len(idx), np.uint32)
        err = ctypes.c_float(0)
        n = g.LIB.meshopt_simplifyWithAttributes(g.ptr(out, g.U32P), g.ptr(idx, g.U32P), len(idx), g.ptr(pos, g.F32P), len(pos), 12, g.ptr(attrs, g.F32P), attrs.shape[1] * 4, g.ptr(weights, g.F32P), attrs.shape[1], None, target * 3, 1.0, options, ctypes.pointer(err))

        if n <= target * 3:
            break

    return out[:n].reshape(-1, 3).astype(np.int64)


class Shell:
    def __init__(self, pos, tri):
        self.pos, self.tri = pos, tri
        self.cross = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
        self.face = fit.unit(self.cross)


def settle(pos, tri, points, normals, rounds=4):
    start, count = pos.copy(), len(pos)

    for _ in range(rounds):
        shell = Shell(pos, tri)
        face, weight, dist = fit.project(shell, points, normals, 12)
        ok = ((shell.face[face] * normals).sum(1) > 0.3) & (dist < 0.04)
        n, w, v = normals[ok], weight[ok], tri[face[ok]]
        gap = points[ok] - (pos[v] * w[..., None]).sum(1)
        rows = np.arange(ok.sum())
        r, k = np.repeat(rows, 9), (v[:, :, None] * 3 + np.arange(3)).reshape(-1)
        A = coo_matrix(((w[:, :, None] * n[:, None]).reshape(-1), (r, k)), (len(rows), count * 3)).tocsc()
        load = np.repeat(np.bincount(v.ravel(), w.ravel(), count), 3)
        keep = STIFF * np.maximum(load, np.median(load) * 0.3)
        step = splu((A.T @ A + diags(keep)).tocsc()).solve(A.T @ (gap * n).sum(1) + keep * SLIDE * (start - pos).ravel())
        fresh = pos + step.reshape(-1, 3)
        off = fresh - start
        fresh = start + off * np.minimum(1, MOVE / np.maximum(np.linalg.norm(off, axis=1), 1e-9))[:, None]

        for _ in range(12):
            bad = (Shell(fresh, tri).face * shell.face).sum(1) < 0.35

            if not bad.any():
                break

            worst = np.unique(tri[bad])
            fresh[worst] = (fresh[worst] + pos[worst]) / 2

        pos = fresh

    return pos


def gap(image, uv, truth):
    return np.sqrt(((look(image, uv) - truth) ** 2).mean())


def dress(base, image, chart, pos, tri):
    corner = base.pos[base.tri]
    centre = corner.mean(1)
    shell = Shell(pos, tri)
    dots = np.array([(i, j, 5 - i - j) for i in range(6) for j in range(6 - i)], np.float64) * 0.94 / 5 + 0.02
    reach = min(500, len(base.tri) - 1)
    members = [np.flatnonzero(chart == k) for k in range(chart.max() + 1)]
    choices = []

    for t in range(len(tri)):
        P = pos[tri[t]]
        points = dots @ P
        near = np.argpartition(((centre - P.mean(0)) ** 2).sum(1), reach)[:reach]
        d, v, w = c.nearest(points, *(corner[near, k] for k in range(3)))
        d += 0.0016 * (1 - base.face[near] @ shell.face[t])
        best = d.argmin(1)
        r = np.arange(len(points))
        x, y = v[r, best], w[r, best]
        corners = base.uv[base.tri[near[best]]]
        exact = (1 - x - y)[:, None] * corners[:, 0] + x[:, None] * corners[:, 1] + y[:, None] * corners[:, 2]
        truth, home = look(image, exact), chart[near[best]]
        cost = {k: d[:, chart[near] == k].min(1).sum() for k in np.unique(chart[near])}
        found = {}

        for k in sorted(cost, key=cost.get)[:6]:
            mine = members[k]
            e, v, w = c.nearest(P, *(corner[mine, j] for j in range(3)))
            f = e.argmin(1)
            x, y = v[np.arange(3), f], w[np.arange(3), f]
            q = base.uv[base.tri[mine[f]]]
            at = (1 - x - y)[:, None] * q[:, 0] + x[:, None] * q[:, 1] + y[:, None] * q[:, 2]
            far = NEAR * np.sqrt(cost[k] / len(points))
            found[k, 1.0] = gap(image, dots @ at, truth) + far, at

            if (home == k).any():
                seen = exact[home == k]
                hub = seen[np.abs(look(image, seen) - truth.mean(0)).sum(1).argmin()]

                for size in (0.5, 0.15):
                    small = hub + (at - hub) * size
                    found[k, size] = gap(image, dots @ small, truth) + far + SHRINK, small

        choices.append(found)

    owner = [min(f, key=lambda k: f[k][0]) for f in choices]
    edges = {}

    for t, corners in enumerate(tri):
        for j in range(3):
            edges.setdefault(frozenset((corners[j], corners[(j + 1) % 3])), []).append(t)

    beside = [[] for _ in tri]

    for group in edges.values():
        for t in group:
            beside[t] += [o for o in group if o != t]

    for _ in range(6):
        for t, f in enumerate(choices):
            owner[t] = min(f, key=lambda k: f[k][0] + SEAM * sum(owner[o] != k or k[1] < 1 for o in beside[t]))

    return np.array([f[k][1] for f, k in zip(choices, owner)])


def build(folder, out, name, level, target):
    base = fit.Model(Path(folder) / f"{name}.glb")
    data = {k: base.read(k) for k in base.prim["attributes"]}
    image = picture(base)
    weld = base.weld
    first = np.unique(weld, return_index=True)[1]
    solid = weld[base.tri]
    solid = solid[(solid[:, 0] != solid[:, 1]) & (solid[:, 1] != solid[:, 2]) & (solid[:, 0] != solid[:, 2])]
    area = np.linalg.norm(base.cross, axis=1)
    share = np.zeros(len(base.pos))
    np.add.at(share, base.tri, area[:, None])
    total = np.maximum(np.bincount(weld, share), 1e-12)[:, None]
    shade = look(image, base.uv)
    attrs = [np.stack([np.bincount(weld, share * v[:, k]) for k in range(3)], 1) for v in (base.nrm, shade)]
    attrs = np.concatenate((fit.unit(attrs[0]), attrs[1] / total), 1).astype(np.float32)
    weights = np.array((NORMAL,) * 3 + (COLOUR,) * 3, np.float32)
    start = np.ascontiguousarray(base.pos[first], np.float32)
    kept, tri = np.unique(simplify(start, np.ascontiguousarray(attrs), weights, np.ascontiguousarray(solid.ravel(), np.uint32), target), return_inverse=True)
    tri = tri.reshape(-1, 3)
    points, normals = fit.scatter(base.pos, base.nrm, base.tri, 60000)
    pos = settle(start[kept].astype(np.float64), tri, points, fit.unit(normals))
    uv = dress(base, image, c.charts(base.tri, len(base.pos)), pos, tri)
    spare = [np.flatnonzero(weld == k) for k in kept]
    new, index, seen = {k: [] for k in data}, [], {}

    for t in range(len(tri)):
        for j, v in enumerate(tri[t]):
            options = spare[v]
            pick = int(options[np.linalg.norm(base.uv[options] - uv[t, j], axis=1).argmin()])
            key = v, round(uv[t, j, 0] * 4096), round(uv[t, j, 1] * 4096)

            if key not in seen:
                seen[key] = len(seen)

                for k in data:
                    new[k].append(uv[t, j] if k == "TEXCOORD_0" else pos[v] if k == "POSITION" else data[k][pick])

            index.append(seen[key])

    fresh = {k: np.array(v, data[k].dtype) for k, v in new.items()}
    index = np.array(index, np.uint32)
    order = index.copy()
    g.LIB.meshopt_optimizeVertexCache(g.ptr(order, g.U32P), g.ptr(index, g.U32P), len(index), len(seen))
    doc, blob = g.read_glb(Path(folder) / f"{name}.glb")
    path = Path(out) / f"{name}.lod{level}.glb"
    c.write(doc, blob, doc["meshes"][0]["primitives"][0], fresh, order.astype(np.uint16), path)
    model = fit.Model(path)
    model.save(path, fit.fitted(model, points, fit.unit(normals)))

    return len(order) // 3, len(seen)


if __name__ == "__main__":
    folder, out, *names = sys.argv[1:]
    Path(out).mkdir(parents=True, exist_ok=True)

    for name in names:
        for suffix, targets in (("", (5000, 2000, 1000)), (".phone", (2000, 1000, 500))):
            print("LODS", name + suffix, [build(folder, out, name + suffix, k + 1, t) for k, t in enumerate(targets)], flush=True)
