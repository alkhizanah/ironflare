import ctypes
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import glblod as g


def nearest(points, a, b, c):
    ab, ac, ap = b - a, c - a, points[:, None] - a
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    d00, d01, d11 = (ab * ab).sum(-1), (ab * ac).sum(-1), (ac * ac).sum(-1)
    den = np.maximum(d00 * d11 - d01 * d01, 1e-14)
    v, w = (d11 * d1 - d01 * d2) / den, (d00 * d2 - d01 * d1) / den
    inside = (v >= 0) & (w >= 0) & (v + w <= 1)
    best = np.where(inside, ((ap - v[..., None] * ab - w[..., None] * ac) ** 2).sum(-1), np.inf)
    bv, bw = v.copy(), w.copy()

    for kind in range(3):
        if kind == 0:
            t = np.clip(d1 / np.maximum(d00, 1e-14), 0, 1)
            pv, pw = t, np.zeros_like(t)
        elif kind == 1:
            t = np.clip(d2 / np.maximum(d11, 1e-14), 0, 1)
            pv, pw = np.zeros_like(t), t
        else:
            bc = c - b
            t = np.clip(((points[:, None] - b) * bc).sum(-1) / np.maximum((bc * bc).sum(-1), 1e-14), 0, 1)
            pv, pw = 1 - t, t

        d = ((ap - pv[..., None] * ab - pw[..., None] * ac) ** 2).sum(-1)
        better = d < best
        best = np.where(better, d, best)
        bv, bw = np.where(better, pv, bv), np.where(better, pw, bw)

    return best, bv, bw


def charts(idx, count):
    parent = np.arange(count)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]

        return i

    for x, y, z in idx:
        parent[find(y)] = find(x)
        parent[find(z)] = find(x)

    root = np.array([find(i) for i in range(count)])

    return np.unique(root[idx[:, 0]], return_inverse=True)[1].ravel()


def simplify(pos, idx, target):
    simple = g.LIB.meshopt_simplify
    simple.restype = g.SZ
    simple.argtypes = [g.U32P, g.U32P, g.SZ, g.F32P, g.SZ, g.SZ, g.SZ, ctypes.c_float, ctypes.c_uint, g.F32P]
    err = ctypes.c_float(0)
    out = np.zeros(len(idx), np.uint32)
    n = simple(g.ptr(out, g.U32P), g.ptr(idx, g.U32P), len(idx), g.ptr(pos, g.F32P), len(pos), 12, target * 3, 1.0, 0, ctypes.pointer(err))

    return out[:n].reshape(-1, 3)


def build(folder, name, level, target):
    doc, blob = g.read_glb(os.path.join(folder, name + ".glb"))
    prim = doc["meshes"][0]["primitives"][0]
    data = {k: g.raw(doc, blob, i) for k, i in prim["attributes"].items()}
    pos, nrm, uv = (data[k].astype(np.float32) for k in ("POSITION", "NORMAL", "TEXCOORD_0"))
    src = g.raw(doc, blob, prim["indices"]).astype(np.uint32).reshape(-1, 3)
    _, first, weld = np.unique(np.round(pos / 1e-5).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    weld = weld.ravel()
    solid = weld[src].astype(np.uint32)
    solid = solid[(solid[:, 0] != solid[:, 1]) & (solid[:, 1] != solid[:, 2]) & (solid[:, 0] != solid[:, 2])]
    base = np.ascontiguousarray(pos[first])
    tri = simplify(base, np.ascontiguousarray(solid.ravel()), target)
    chart = charts(src, len(pos))
    a, b, c = (pos[src[:, k]] for k in range(3))
    face = np.cross(b - a, c - a)
    face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-12)
    P = base[tri]
    N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    spots = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4]], np.float32)
    spots /= spots.sum(1, keepdims=True)
    centre = (a + b + c) / 3
    reach = min(500, len(src) - 1)
    new = {k: [] for k in data}
    index, seen = [], {}
    split = [np.flatnonzero(weld == i) for i in range(len(first))]

    for t in range(len(tri)):
        points = np.concatenate((spots @ P[t], P[t])).astype(np.float32)
        near = np.argpartition(((centre - points[0]) ** 2).sum(1), reach)[:reach]
        d = nearest(points, a[near], b[near], c[near])[0]
        d[:4] += 0.0016 * (1 - face[near] @ N[t])[None]
        cost = {}

        for k in np.unique(chart[near]):
            best = d[:, chart[near] == k].min(1)
            cost[k] = best[:4].sum() + 0.5 * best[4:].sum()

        mine = np.flatnonzero(chart == min(cost, key=cost.get))
        d, v, w = nearest(P[t].astype(np.float32), a[mine], b[mine], c[mine])
        corners = []

        for i in range(3):
            n = d[i].argmin()
            f, x, y = mine[n], v[i, n], w[i, n]
            at = (1 - x - y) * uv[src[f, 0]] + x * uv[src[f, 1]] + y * uv[src[f, 2]]
            options = split[tri[t, i]]
            pick = int(options[(nrm[options] @ N[t]).argmax()])
            key = (pick, round(float(at[0]) * 8192), round(float(at[1]) * 8192))

            if key not in seen:
                seen[key] = len(seen)

                for n in data:
                    new[n].append(at if n == "TEXCOORD_0" else data[n][pick])

            corners.append(seen[key])

        index.append(corners)

    index = np.array(index, np.uint32).ravel()
    fresh = {k: np.array(v, data[k].dtype) for k, v in new.items()}
    out = index.copy()
    g.LIB.meshopt_optimizeVertexCache(g.ptr(out, g.U32P), g.ptr(index, g.U32P), len(index), len(seen))
    write(doc, blob, prim, fresh, out.astype(np.uint16), os.path.join(folder, f"{name}.lod{level}.glb"))

    return len(out) // 3, len(seen)


def write(doc, blob, prim, fresh, index, path):
    body, views, accessors, moved = b"", [], [], {}
    names = {i: k for k, i in prim["attributes"].items()}

    for i, acc in enumerate(doc["accessors"]):
        item = {k: v for k, v in acc.items() if k not in ("byteOffset", "min", "max")}
        view = {"buffer": 0, "byteOffset": len(body)}

        if i in names:
            rows = fresh[names[i]]
            item["count"] = len(rows)
            view["target"] = 34962

            if names[i] == "POSITION":
                item.update(min=rows.min(0).tolist(), max=rows.max(0).tolist())
        elif i == prim["indices"]:
            rows = index
            item.update(count=len(index), componentType=5123)
            view["target"] = 34963
        else:
            rows = g.raw(doc, blob, i)

        raw = rows.tobytes()
        view["byteLength"] = len(raw)
        item["bufferView"] = len(views)
        moved[i] = len(accessors)
        views.append(view)
        accessors.append(item)
        body = g.pad4(body + raw)

    prim["attributes"] = {k: moved[i] for k, i in prim["attributes"].items()}
    prim["indices"] = moved[prim["indices"]]

    for skin in doc.get("skins", []):
        if "inverseBindMatrices" in skin:
            skin["inverseBindMatrices"] = moved[skin["inverseBindMatrices"]]

    for key in ("images", "textures", "samplers"):
        doc.pop(key, None)

    for m in doc.get("materials", []):
        for key in ("baseColorTexture", "metallicRoughnessTexture"):
            m.get("pbrMetallicRoughness", {}).pop(key, None)

        for key in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            m.pop(key, None)

    doc.update(accessors=accessors, bufferViews=views, buffers=[{"byteLength": len(body)}])
    text = g.pad4(g.json.dumps(doc, separators=(",", ":")).encode(), b" ")

    with open(path, "wb") as f:
        f.write(g.struct.pack("<III", 0x46546C67, 2, 20 + len(text) + 8 + len(body)))
        f.write(g.struct.pack("<II", len(text), 0x4E4F534A) + text)
        f.write(g.struct.pack("<II", len(body), 0x004E4942) + body)


if __name__ == "__main__":
    folder, name = sys.argv[1:3]
    targets = [int(t) for t in os.environ.get("TARGETS", "2000,1000,500").split(",")]
    print("LODS", name, [build(folder, name, k + 1, t) for k, t in enumerate(targets)])
