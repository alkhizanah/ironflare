import glob
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
sys.path.insert(0, os.path.join(here, "..", "vehicles", "fleet"))

import gunspec
import msimp

args = sys.argv[sys.argv.index("--") + 1 :]
src_root, out_dir = args[0], args[1]
SIZE = 1024
SUPER = 2
BUDGET = int(os.environ.get("GUN_TRIS", "20000"))
ALBEDO = os.environ.get("GUN_ALBEDO") == "1"
YAW = {"+X": 0, "+Y": -90, "-X": 180, "-Y": 90}
PARTS = ("body", "magazine", "bolt")


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def components(me):
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]

        return a

    q = np.round(co / (np.ptp(co, axis=0).max() + 1e-12) * 20000).astype(np.int64)
    first = {}

    for i, k in enumerate(map(tuple, q.tolist())):
        if k in first:
            parent[find(i)] = find(first[k])
        else:
            first[k] = i

    for e in me.edges:
        a, b = e.vertices
        parent[find(a)] = find(b)

    return np.array([find(i) for i in range(n)])


def load(gid, cfg):
    path = glob.glob(os.path.join(src_root, gid, "**", "*.gltf"), recursive=True)[0]
    doc = json.load(open(path))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    dg = bpy.context.evaluated_depsgraph_get()
    turn = Matrix.Rotation(math.radians(YAW[cfg["face"]]), 4, "Z")
    chunks = []

    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.name.startswith("Icosphere"):
            continue

        names = [o.name]
        p = o.parent

        while p is not None and len(names) < 3:
            names.append(p.name)
            p = p.parent

        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        nt = len(me.loop_triangles)

        if nt == 0:
            continue

        world = turn @ o.matrix_world
        lin = np.array(world.to_3x3(), np.float64)
        off = np.array(world.translation, np.float64)
        tl = np.empty(nt * 3, np.int32)
        me.loop_triangles.foreach_get("loops", tl)
        tp = np.empty(nt, np.int32)
        me.loop_triangles.foreach_get("polygon_index", tp)
        lv = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", lv)
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3).astype(np.float64) @ lin.T + off
        cn = np.empty(len(me.loops) * 3, np.float32)
        me.corner_normals.foreach_get("vector", cn)
        cn = unit(cn.reshape(-1, 3).astype(np.float64) @ np.linalg.inv(lin))
        uv = np.zeros((len(me.loops), 2), np.float32)

        if me.uv_layers:
            flat = np.empty(len(me.loops) * 2, np.float32)
            me.uv_layers[0].data.foreach_get("uv", flat)
            uv = flat.reshape(-1, 2)

        mi = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", mi)
        mats = [m.name if m else "" for m in o.data.materials] or [""]
        comp = components(me)
        pos = co[lv[tl]].reshape(nt, 3, 3)
        nrm = cn[tl].reshape(nt, 3, 3)
        tuv = uv[tl].reshape(nt, 3, 2).astype(np.float64)
        tcomp = comp[lv[tl]].reshape(nt, 3)[:, 0]
        tmat = mi[tp]

        if np.linalg.det(lin) < 0:
            pos, nrm, tuv = pos[:, ::-1], nrm[:, ::-1], tuv[:, ::-1]

        for c in np.unique(tcomp):
            sel = tcomp == c
            chunks.append({"name": "|".join(names), "mat": mats[min(int(tmat[sel][0]), len(mats) - 1)], "pos": pos[sel], "nrm": nrm[sel], "uv": tuv[sel], "matof": [mats[min(int(k), len(mats) - 1)] for k in tmat[sel]], "uvless": not me.uv_layers})

        ev.to_mesh_clear()

    return path, doc, chunks


def bounds(chunks):
    pts = np.concatenate([c["pos"].reshape(-1, 3) for c in chunks])

    return pts.min(0), pts.max(0)


def matches(r, c, lo, hi, raw):
    if r["obj"] is not None and r["obj"] not in c["name"]:
        return False

    if r["mat"] is not None and r["mat"] not in c["mat"]:
        return False

    if r["tris"] is not None and not r["tris"][0] <= len(c["pos"]) <= r["tris"][1]:
        return False

    if r["box"] is not None:
        p = c["pos"].reshape(-1, 3)

        if raw is not None:
            p = p @ raw
        mid = ((p.min(0) + p.max(0)) / 2 - lo) / np.maximum(hi - lo, 1e-9)

        if any(not r["box"][i][0] <= mid[i] <= r["box"][i][1] for i in range(3)):
            return False

    return True


def principal(chunks, key, axes):
    pts = np.concatenate([c["pos"].reshape(-1, 3) for c in chunks if key in c["name"]])[:, axes]
    pts = pts - pts.mean(0)
    w, v = np.linalg.eigh(pts.T @ pts)

    return v[:, -1]


def rotate(chunks, axis, angle):
    m = np.array(Matrix.Rotation(angle, 3, axis))

    for c in chunks:
        c["pos"] = c["pos"] @ m.T
        c["nrm"] = c["nrm"] @ m.T


def sort_parts(cfg, chunks):
    raw = None

    if cfg.get("keep_raw"):
        raw = np.array(Matrix.Rotation(math.radians(YAW[cfg["face"]]), 3, "Z"))

    pts = np.concatenate([c["pos"].reshape(-1, 3) for c in chunks])

    if raw is not None:
        pts = pts @ raw

    lo, hi = pts.min(0), pts.max(0)
    kept = []

    for c in chunks:
        if any(matches(r, c, lo, hi, raw) for r in cfg.get("drop", [])):
            continue

        if "keep" in cfg and not any(matches(r, c, lo, hi, raw) for r in cfg["keep"]):
            continue

        c["part"] = "body"

        for part, key in (("magazine", "mag"), ("bolt", "bolt")):
            if any(matches(r, c, lo, hi, raw) for r in cfg.get(key, [])):
                c["part"] = part
                break

        kept.append(c)

    if "level" in cfg:
        d = principal(kept, cfg["level"], [0, 2])
        a = math.atan2(d[1], d[0])
        a = (a + math.pi / 2) % math.pi - math.pi / 2
        rotate(kept, "Y", a)

    if "roll" in cfg:
        d = principal(kept, cfg["roll"], [1, 2])
        a = math.atan2(d[0], d[1])
        a = (a + math.pi / 2) % math.pi - math.pi / 2
        rotate(kept, "X", a)

    lo, hi = bounds(kept)
    mid = (lo + hi) / 2
    scale = 1.0 / (hi[0] - lo[0])

    for c in kept:
        c["pos"] = (c["pos"] - mid) * scale

    return kept


def pixels(path):
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)

    while max(w, h) > 2048:
        a = (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4
        h, w = a.shape[:2]

    return a


def material(path, doc, name):
    base_dir = os.path.dirname(path)
    entry = None

    for m in doc.get("materials", []):
        if m.get("name", "")[:60] == name[:60] or name.startswith(m.get("name", "\0") + "."):
            entry = m

            if m.get("name") == name:
                break

    if entry is None:
        entry = doc["materials"][0]

    def tex(t):
        if not t:
            return None

        uri = doc["images"][doc["textures"][t["index"]]["source"]]["uri"]

        return pixels(os.path.join(base_dir, uri))

    pbr = entry.get("pbrMetallicRoughness", {})

    return {
        "factor": np.array(pbr.get("baseColorFactor", [1, 1, 1, 1])[:3], np.float32),
        "metal": float(pbr.get("metallicFactor", 1.0)),
        "rough": float(pbr.get("roughnessFactor", 1.0)),
        "base": tex(pbr.get("baseColorTexture")),
        "mr": tex(pbr.get("metallicRoughnessTexture")),
        "ao": tex(entry.get("occlusionTexture")),
        "normal": tex(entry.get("normalTexture")),
    }


def sample(img, uv):
    h, w = img.shape[:2]
    x = np.mod(uv[:, 0], 1) * w - 0.5
    y = np.mod(uv[:, 1], 1) * h - 0.5
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    fx = (x - x0)[:, None]
    fy = (y - y0)[:, None]
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    x0 %= w
    y0 %= h
    top = img[y0, x0] * (1 - fx) + img[y0, x1] * fx
    bottom = img[y1, x0] * (1 - fx) + img[y1, x1] * fx

    return top * (1 - fy) + bottom * fy


def split(items, x, y, w, h, out):
    if len(items) == 1:
        out[items[0][0]] = (x, y, w, h)

        return

    total = sum(i[1] for i in items)
    acc, k = 0.0, 0

    while k < len(items) - 1 and acc + items[k][1] / 2 < total / 2:
        acc += items[k][1]
        k += 1

    k = max(k, 1)
    share = sum(i[1] for i in items[:k]) / total

    if w >= h:
        cut = int(round(w * share / 4)) * 4
        split(items[:k], x, y, cut, h, out)
        split(items[k:], x + cut, y, w - cut, h, out)
    else:
        cut = int(round(h * share / 4)) * 4
        split(items[:k], x, y, w, cut, out)
        split(items[k:], x, y + cut, w, h - cut, out)


def area(pos):
    return np.linalg.norm(np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0]), axis=1) / 2


def unwrap(tris):
    me = bpy.data.meshes.new("u")
    n = len(tris["pos"])
    verts, inv = np.unique(np.round(tris["pos"].reshape(-1, 3), 6), axis=0, return_inverse=True)
    me.from_pydata(verts.tolist(), [], inv.reshape(n, 3).tolist())
    ob = bpy.data.objects.new("u", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    flat = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", flat)

    if len(me.polygons) != n:
        raise SystemExit(f"unwrap lost faces {n} {len(me.polygons)}")

    tris["uv"] = flat.reshape(n, 3, 2).astype(np.float64)
    bpy.data.objects.remove(ob, do_unlink=True)


def occlusion(pos, nrm):
    verts = pos.reshape(-1, 3)
    n = len(pos)
    tree = BVHTree.FromPolygons(verts.tolist(), np.arange(n * 3).reshape(n, 3).tolist())
    key = np.round(np.hstack([verts * 2000, nrm.reshape(-1, 3) * 4])).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    rng = np.random.default_rng(3)
    dirs = unit(rng.normal(size=(24, 3)))
    out = np.ones(len(first), np.float32)

    for k, i in enumerate(first):
        p = Vector(verts[i])
        nn = Vector(nrm.reshape(-1, 3)[i])
        hit = 0.0
        total = 0.0

        for d in dirs:
            v = Vector(d)
            c = v.dot(nn)

            if c < 0:
                v = -v
                c = -c

            total += c
            res = tree.ray_cast(p + nn * 0.0015, v, 0.06)

            if res[0] is not None:
                hit += c * (1 - res[3] / 0.06 * 0.6)

        out[k] = 1 - 0.8 * hit / max(total, 1e-6)

    return out[inv.reshape(-1)].reshape(n, 3)


def sharp_edges(pos):
    n = len(pos)
    key = np.round(pos.reshape(-1, 3) * 5000).astype(np.int64)
    _, pid = np.unique(key, axis=0, return_inverse=True)
    pid = pid.reshape(n, 3)
    face = unit(np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0]))
    edges = {}

    for t in range(n):
        for e in range(3):
            a, b = pid[t, e], pid[t, (e + 1) % 3]
            edges.setdefault((min(a, b), max(a, b)), []).append((t, e))

    out = np.zeros((n, 3), bool)

    for users in edges.values():
        if len(users) < 2:
            continue

        t0, e0 = users[0]

        for t1, e1 in users[1:]:
            if face[t0] @ face[t1] < 0.82:
                other = pos[t1, (e1 + 2) % 3] - pos[t0, e0]

                if face[t0] @ other < -1e-6:
                    out[t0, e0] = True
                    out[t1, e1] = True

    return out


def noise(p, scale, seed):
    q = p * scale
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)

    def h(dx, dy, dz):
        v = (i[:, 0] + dx) * 73856093 ^ (i[:, 1] + dy) * 19349663 ^ (i[:, 2] + dz) * 83492791 ^ seed
        v = (v ^ (v >> 13)) * 1274126177

        return ((v >> 8) & 0xFFFF) / 65535.0

    x0 = h(0, 0, 0) * (1 - f[:, 0]) + h(1, 0, 0) * f[:, 0]
    x1 = h(0, 1, 0) * (1 - f[:, 0]) + h(1, 1, 0) * f[:, 0]
    x2 = h(0, 0, 1) * (1 - f[:, 0]) + h(1, 0, 1) * f[:, 0]
    x3 = h(0, 1, 1) * (1 - f[:, 0]) + h(1, 1, 1) * f[:, 0]

    return (x0 * (1 - f[:, 1]) + x1 * f[:, 1]) * (1 - f[:, 2]) + (x2 * (1 - f[:, 1]) + x3 * f[:, 1]) * f[:, 2]


def linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(c, 0, 1)

    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def studio(r, rough):
    up = r[:, 2]
    sky = 0.18 + 0.82 * np.clip(up * 0.6 + 0.45, 0, 1) ** 1.5
    key = unit(np.array([0.25, 0.0, 0.0]) + np.array([-0.2, 0.0, 0.9]))
    k = np.stack([r[:, 0], np.abs(r[:, 1]), r[:, 2]], 1)
    lobe = np.clip(k @ unit(np.array([-0.25, 0.55, 0.8])), 0, 1) ** (4 + 60 * (1 - rough) ** 2)
    strip = np.exp(-(((up - 0.28) / (0.07 + 0.35 * rough)) ** 2))
    fill = np.clip(k @ unit(np.array([0.6, 0.7, 0.1])), 0, 1) ** (3 + 20 * (1 - rough))

    return sky, lobe + 0.55 * strip + 0.25 * fill + 0.12 * np.clip(up, 0, 1)


def bake(cfg, path, doc, chunks):
    pos = np.concatenate([c["pos"] for c in chunks])
    nrm = np.concatenate([c["nrm"] for c in chunks])
    uv = np.concatenate([c["uv"] for c in chunks])
    names = [m for c in chunks for m in c["matof"]]
    parts = np.concatenate([np.full(len(c["pos"]), PARTS.index(c["part"])) for c in chunks])
    order = sorted(set(names))
    mat_id = np.array([order.index(m) for m in names])
    mats = [material(path, doc, m) for m in order]
    uvless = chunks[0]["uvless"] or all(m["base"] is None and m["normal"] is None for m in mats)
    uv = uv - np.floor(uv.min(1, keepdims=True) + 1e-5)

    if uvless:
        tris = {"pos": pos}
        unwrap(tris)
        uv = tris["uv"]
        rects = [(0.0, 0.0, 1.0, 1.0)] * len(order)
        tiles = {i: (0, 0, SIZE, SIZE) for i in range(len(order))}
    else:
        rects = []
        weights = []

        for i in range(len(order)):
            sel = mat_id == i
            lo = uv[sel].reshape(-1, 2).min(0)
            hi = uv[sel].reshape(-1, 2).max(0)
            hi = np.maximum(hi, lo + 1e-3)
            rects.append((lo[0], lo[1], hi[0], hi[1]))
            weights.append((i, float(area(pos[sel]).sum())))

        total = sum(w for _, w in weights)
        weights = sorted([(i, max(w / total, 0.035)) for i, w in weights], key=lambda t: -t[1])
        tiles = {}
        split(weights, 0, 0, SIZE, SIZE, tiles)

    new_uv = np.empty_like(uv)

    for i in range(len(order)):
        sel = mat_id == i
        x, y, w, h = tiles[i]
        pad = 0 if uvless else 3
        u0, v0, u1, v1 = rects[i]
        new_uv[sel, :, 0] = (x + pad + (uv[sel, :, 0] - u0) / (u1 - u0) * (w - 2 * pad)) / SIZE
        new_uv[sel, :, 1] = (y + pad + (uv[sel, :, 1] - v0) / (v1 - v0) * (h - 2 * pad)) / SIZE

    res = SIZE * SUPER
    hit = np.full(res * res, -1, np.int64)
    bary = np.zeros((res * res, 2), np.float32)
    px = new_uv * res - 0.5

    for grow in (1.2, 0.0):
        for t in range(len(pos)):
            a, b, c = px[t]
            d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])

            if abs(d) < 1e-9:
                continue

            x0 = max(int(math.floor(min(a[0], b[0], c[0]) - grow)), 0)
            x1 = min(int(math.ceil(max(a[0], b[0], c[0]) + grow)), res - 1)
            y0 = max(int(math.floor(min(a[1], b[1], c[1]) - grow)), 0)
            y1 = min(int(math.ceil(max(a[1], b[1], c[1]) + grow)), res - 1)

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

    ao_v = occlusion(pos, nrm)
    sharp = sharp_edges(pos)
    out = np.zeros((res * res, 3), np.float32)
    rough_out = np.zeros(res * res, np.float32)
    metal_out = np.zeros(res * res, np.float32)
    filled = np.nonzero(hit >= 0)[0]
    e1 = pos[:, 1] - pos[:, 0]
    e2 = pos[:, 2] - pos[:, 0]
    d1 = new_uv[:, 1] - new_uv[:, 0]
    d2 = new_uv[:, 2] - new_uv[:, 0]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(np.abs(det) < 1e-14, 1e-14, det)
    tan = unit((e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det[:, None])
    bit = unit((e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det[:, None])
    altitude = []

    for e in range(3):
        a, b, c = pos[:, e], pos[:, (e + 1) % 3], pos[:, (e + 2) % 3]
        altitude.append(2 * area(pos) / np.maximum(np.linalg.norm(b - a, axis=1), 1e-9))

    altitude = np.stack(altitude, 1)

    box_lo = pos.reshape(-1, 3).min(0)
    box_size = pos.reshape(-1, 3).max(0) - box_lo

    for start in range(0, len(filled), res * res):
        at = filled[start : start + res * res]
        t = hit[at]
        w = np.stack([1 - bary[at, 0] - bary[at, 1], bary[at, 0], bary[at, 1]], 1).astype(np.float64)
        w = np.clip(w, 0, 1)
        w /= w.sum(1, keepdims=True)
        p = (pos[t] * w[:, :, None]).sum(1)
        n = unit((nrm[t] * w[:, :, None]).sum(1))
        suv = (uv[t] * w[:, :, None]).sum(1)
        ao = (ao_v[t] * w).sum(1)
        base = np.zeros((len(at), 3))
        rough = np.zeros(len(at))
        metal = np.zeros(len(at))

        for i, m in enumerate(mats):
            sel = mat_id[t] == i

            if not sel.any():
                continue

            q = suv[sel]

            if m["base"] is not None:
                base[sel] = linear(sample(m["base"], q)[:, :3]) * m["factor"] * cfg.get("tint", 1.0)
            else:
                tone = 0.82 + 0.28 * noise(p[sel], 38, 11)[:, None] + 0.12 * noise(p[sel], 210, 5)[:, None]
                base[sel] = m["factor"] * tone * cfg.get("tint", 1.0)

            if m["mr"] is not None:
                s = sample(m["mr"], q)
                rough[sel] = s[:, 1] * m["rough"]
                metal[sel] = s[:, 2] * m["metal"]
            else:
                rough[sel] = cfg.get("rough", m["rough"] if m["rough"] < 0.99 else 0.55)
                metal[sel] = cfg.get("metal", m["metal"] if m["metal"] < 0.99 else 0.6)

            if m["ao"] is not None:
                ao[sel] = sample(m["ao"], q)[:, 0] * (0.5 + 0.5 * ao[sel])

            if m["normal"] is not None:
                s = sample(m["normal"], q)[:, :3] * 2 - 1
                tt, nn = t[sel], n[sel]
                tx = unit(tan[tt] - nn * (tan[tt] * nn).sum(1, keepdims=True))
                by = np.cross(nn, tx)
                by *= np.where((by * bit[tt]).sum(1, keepdims=True) < 0, -1.0, 1.0)
                n[sel] = unit(tx * s[:, :1] + by * s[:, 1:2] + nn * s[:, 2:3])

        frac = (p - box_lo) / box_size

        for face, (x0, x1), (z0, z1), *kind in cfg.get("paint", []):
            sel = (frac[:, 0] >= x0) & (frac[:, 0] <= x1) & (frac[:, 2] >= z0) & (frac[:, 2] <= z1) & ((p[:, 1] >= 0) == (face == "A"))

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
                oval = np.linalg.norm((spot - [(x0 + x1) / 2, (z0 + z1) / 2]) / [(x1 - x0) / 2, (z1 - z0) / 2], axis=1)
                blend = np.clip((1.15 - oval) / 0.35, 0, 1)[:, None]
                grain = p[sel] * np.array([1.0, 1.0, 0.18])
                tone = 0.5 + 0.55 * noise(grain, 70, 7)[:, None] + 0.3 * noise(grain, 230, 3)[:, None] + 0.15 * noise(p[sel], 600, 9)[:, None]
            else:
                tone = 0.9 + 0.14 * noise(p[sel] * np.array([0.25, 1, 1]), 130, 7)[:, None] + 0.08 * noise(p[sel], 520, 9)[:, None]

            base[sel] = old * (1 - blend) + np.median(pick, axis=0) * tone * blend
            rough[sel] = rough[sel] * (1 - blend[:, 0]) + np.median(rough[sel]) * blend[:, 0]
            metal[sel] = metal[sel] * (1 - blend[:, 0]) + np.median(metal[sel]) * blend[:, 0]
            smooth = unit((nrm[t[sel]] * w[sel][:, :, None]).sum(1))
            n[sel] = unit(n[sel] * (1 - blend) + smooth * blend)

        if ALBEDO:
            out[at] = srgb(base)
            rough_out[at] = rough
            metal_out[at] = metal
            continue

        side = np.clip(n[:, 1] * 3, -1, 1)
        view = unit(np.stack([np.full(len(at), -0.45), side * 0.8, np.full(len(at), 0.4)], 1))
        nv = np.clip((n * view).sum(1), 0, 1)
        r = n * (2 * (n * view).sum(1))[:, None] - view
        sky, lobe = studio(r, rough)
        gloss = np.clip(1 - rough, 0, 1)
        lum = base @ np.array([0.2126, 0.7152, 0.0722])
        mirror = metal * (0.35 + 0.65 * gloss)
        colour = base * (1 + mirror * (sky - 0.55) * 1.1)[:, None] * (0.9 + 0.14 * n[:, 2:3])
        tint = 1 - metal[:, None] * 0.5 + metal[:, None] * 0.5 * base / np.maximum(lum, 0.02)[:, None]
        tint = np.clip(tint, 0.4, 1.8)
        strength = (0.018 + 0.11 * metal) * (0.15 + gloss ** 1.4 * 1.6) + 0.12 * metal * lum ** 0.5
        fresnel = (1 - nv) ** 4 * gloss * (0.05 + 0.08 * metal)
        colour = colour + tint * (strength * lobe + fresnel * sky)[:, None]
        near = np.full(len(at), 1.0)

        for e in range(3):
            dist = w[:, (e + 2) % 3] * altitude[t, e]
            near = np.where(sharp[t, e], np.minimum(near, dist), near)

        edge = np.clip(1 - near / 0.0028, 0, 1) ** 1.5
        wear = edge * (0.35 + 0.9 * noise(p, 95, 21))
        colour = colour * (1 + wear * 0.45)[:, None] + (wear * (0.006 + 0.05 * metal * (0.4 + gloss)))[:, None] * tint
        colour *= (0.3 + 0.7 * np.clip(ao, 0, 1))[:, None]
        out[at] = srgb(colour)

    img = out.reshape(res, res, 3)
    mask = (hit >= 0).reshape(res, res).astype(np.float32)
    img = img.reshape(SIZE, SUPER, SIZE, SUPER, 3).sum((1, 3))
    weight = mask.reshape(SIZE, SUPER, SIZE, SUPER).sum((1, 3))
    img = img / np.maximum(weight, 1)[:, :, None]
    have = weight > 0

    for _ in range(24):
        total = np.zeros_like(img)
        count = np.zeros((SIZE, SIZE), np.float32)

        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            shifted = np.roll(have, (dy, dx), (0, 1))
            total += np.roll(img * have[:, :, None], (dy, dx), (0, 1))
            count += shifted

        new = ~have & (count > 0)
        img[new] = total[new] / count[new][:, None]
        have |= new

    img[~have] = img[have].mean(0)

    if ALBEDO:
        lit = hit >= 0
        print("SURFACE rough", round(float(rough_out[lit].mean()), 3), "metal", round(float(metal_out[lit].mean()), 3), flush=True)

    return pos, nrm, new_uv, parts, img.astype(np.float32)


def part_object(name, pos, nrm, uv, mat):
    n = len(pos)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n * 3)
    me.vertices.foreach_set("co", pos.reshape(-1).astype(np.float32))
    me.loops.add(n * 3)
    me.loops.foreach_set("vertex_index", np.arange(n * 3, dtype=np.int32))
    me.polygons.add(n)
    me.polygons.foreach_set("loop_start", np.arange(0, n * 3, 3, dtype=np.int32))
    layer = me.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", uv.reshape(-1).astype(np.float32))
    me.update(calc_edges=True)
    me.materials.append(mat)
    me.normals_split_custom_set(nrm.reshape(-1, 3).tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)

    return ob


def build(gid):
    cfg = gunspec.GUNS[gid]
    path, doc, chunks = load(gid, cfg)
    source = sum(len(c["pos"]) for c in chunks)
    chunks = sort_parts(cfg, chunks)
    pos, nrm, uv, parts, img = bake(cfg, path, doc, chunks)
    name = cfg["file"]
    png = os.path.join(out_dir, f"{name}.png")
    image = bpy.data.images.new("gun", SIZE, SIZE, alpha=False)
    rgba = np.ones((SIZE, SIZE, 4), np.float32)
    rgba[:, :, :3] = img
    image.pixels.foreach_set(rgba.ravel())
    image.filepath_raw = png
    image.file_format = "PNG"
    image.save()

    if ALBEDO:
        print("ALBEDO", name, png, flush=True)
        return
    mat = bpy.data.materials.new("gun")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Metallic"].default_value = 0.1
    bsdf.inputs["Roughness"].default_value = 0.55
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = image
    nt.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
    total = len(pos)
    made = []
    report = []

    for k, part in enumerate(PARTS):
        sel = parts == k

        if not sel.any():
            continue

        ob = part_object(part, pos[sel], nrm[sel], uv[sel], mat)
        count = int(sel.sum())
        target = max(int(count * BUDGET / total), 60)

        if total > BUDGET:
            msimp.reduce(ob, [{"name": part, "tris": target, "error": 1.0, "options": msimp.PERMISSIVE}])

            if len(ob.data.polygons) > target * 1.06:
                bpy.data.objects.remove(ob, do_unlink=True)
                ob = part_object(part, pos[sel], nrm[sel], uv[sel], mat)
                msimp.reduce(ob, [{"name": part, "tris": target, "error": 1.0, "options": msimp.PERMISSIVE, "protect": False}])

        ob.data.name = part
        made.append(ob)
        report.append(f"{part} {count}>{len(ob.data.polygons)}")

    bpy.ops.object.select_all(action="DESELECT")

    for ob in made:
        ob.select_set(True)

    bpy.context.view_layer.objects.active = made[0]
    glb = os.path.join(out_dir, f"{name}.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_materials="EXPORT", export_image_format="AUTO", export_normals=True, export_texcoords=True, export_yup=True)
    print("GUN", gid, name, "source", source, " ".join(report), "total", sum(len(o.data.polygons) for o in made), flush=True)


for gid in args[2:]:
    build(gid)
