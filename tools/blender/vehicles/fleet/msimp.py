import ctypes
import os

import bpy
import numpy as np

LIB_PATH = os.environ.get("MESHOPT_LIB", os.path.expanduser("~/.cache/battle/libmeshopt.so"))
LIB = ctypes.CDLL(LIB_PATH)
F32P = ctypes.POINTER(ctypes.c_float)
U32P = ctypes.POINTER(ctypes.c_uint)
SZ = ctypes.c_size_t
VP = ctypes.c_void_p


class Stream(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("size", ctypes.c_size_t), ("stride", ctypes.c_size_t)]


LIB.meshopt_generateVertexRemapMulti.restype = SZ
LIB.meshopt_generateVertexRemapMulti.argtypes = [U32P, U32P, SZ, SZ, ctypes.POINTER(Stream), SZ]
LIB.meshopt_simplifyWithAttributes.restype = SZ
LIB.meshopt_simplifyWithAttributes.argtypes = [U32P, U32P, SZ, F32P, SZ, SZ, F32P, SZ, F32P, SZ, VP, SZ, ctypes.c_float, ctypes.c_uint, F32P]

LOCK_BORDER = 1 << 0
ERROR_ABSOLUTE = 1 << 2
PRUNE = 1 << 3
PERMISSIVE = 1 << 5
PROTECT = 1 << 1
LAST = []


def ptr(a, t):
    return a.ctypes.data_as(t)


def corners(ob):
    me = ob.data
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    tri_loops = np.empty(nt * 3, np.int32)
    me.loop_triangles.foreach_get("loops", tri_loops)
    tri_poly = np.empty(nt, np.int32)
    me.loop_triangles.foreach_get("polygon_index", tri_poly)
    loop_vert = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", loop_vert)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    cn = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get("vector", cn)
    cn = cn.reshape(-1, 3)
    uvs = []

    for layer in me.uv_layers:
        a = np.empty(len(me.loops) * 2, np.float32)
        layer.data.foreach_get("uv", a)
        uvs.append(a.reshape(-1, 2))

    mat = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", mat)
    col = None

    if me.color_attributes and me.color_attributes[0].domain == "CORNER":
        col = np.empty(len(me.loops) * 4, np.float32)
        me.color_attributes[0].data.foreach_get("color", col)
        col = np.ascontiguousarray(col.reshape(-1, 4)[tri_loops])

    return {
        "pos": np.ascontiguousarray(co[loop_vert[tri_loops]]),
        "nrm": np.ascontiguousarray(cn[tri_loops]),
        "uv": [np.ascontiguousarray(u[tri_loops]) for u in uvs],
        "uv_names": [l.name for l in me.uv_layers],
        "mat": np.repeat(mat[tri_poly], 3).astype(np.float32),
        "tri_poly": tri_poly,
        "col": col,
    }


def unique(c):
    n = len(c["pos"])
    seq = np.arange(n, dtype=np.uint32)
    keep = [c["pos"], c["nrm"], c["mat"].reshape(-1, 1)] + c["uv"] + ([c["col"]] if c.get("col") is not None else [])
    keep = [np.ascontiguousarray(k, np.float32) for k in keep]
    streams = (Stream * len(keep))(*[Stream(k.ctypes.data, k.shape[1] * 4, k.shape[1] * 4) for k in keep])
    remap = np.zeros(n, np.uint32)
    count = LIB.meshopt_generateVertexRemapMulti(ptr(remap, U32P), ptr(seq, U32P), n, n, streams, len(keep))
    first = np.zeros(count, np.int64)
    first[remap[::-1]] = np.arange(n)[::-1]

    return remap.astype(np.uint32), first


def simplify(pos, attrs, weights, idx, target, error, lock, options):
    out = np.zeros(len(idx), np.uint32)
    result = ctypes.c_float(0)
    n = LIB.meshopt_simplifyWithAttributes(
        ptr(out, U32P), ptr(idx, U32P), len(idx), ptr(pos, F32P), len(pos), 12,
        ptr(attrs, F32P), attrs.shape[1] * 4, ptr(weights, F32P), attrs.shape[1],
        lock.ctypes.data if lock is not None else None,
        int(target), ctypes.c_float(error), options, ctypes.pointer(result),
    )

    return out[:n].copy(), float(result.value)


def reduce(ob, groups, uv_weight=20.0, nrm_weight=0.5):
    c = corners(ob)
    remap, first = unique(c)
    pos = np.ascontiguousarray(c["pos"][first], np.float32)
    nrm = c["nrm"][first]
    mat = c["mat"][first].astype(np.int32)
    uvs = [u[first] for u in c["uv"]]
    cols = [nrm * nrm_weight]

    if uvs:
        cols.append(uvs[0] * uv_weight)

    attrs = np.ascontiguousarray(np.hstack(cols), np.float32)
    weights = np.ones(attrs.shape[1], np.float32)
    tris = remap.reshape(-1, 3)
    tri_group = np.full(len(tris), -1, np.int32)

    for gi, g in enumerate(groups):
        if g.get("polys") is not None:
            sel = np.isin(c["tri_poly"], np.fromiter(g["polys"], np.int64))
        elif g.get("mats") is not None:
            sel = np.isin(mat[tris[:, 0]], list(g["mats"]))
        else:
            sel = tri_group < 0

        tri_group[sel & (tri_group < 0)] = gi

    tri_group[tri_group < 0] = len(groups) - 1
    key = np.round(pos * 1e5).astype(np.int64)
    _, pid = np.unique(key, axis=0, return_inverse=True)
    pid = pid.reshape(-1)
    owners = np.zeros((pid.max() + 1, len(groups)), bool)

    for gi in range(len(groups)):
        owners[pid[tris[tri_group == gi].reshape(-1)], gi] = True

    shared = owners.sum(1) > 1
    seam = np.zeros(pid.max() + 1, bool)

    if uvs:
        hi = np.full((pid.max() + 1, 3), -1e9)
        lo = np.full((pid.max() + 1, 3), 1e9)
        keyv = np.hstack([uvs[0], mat.reshape(-1, 1)]).astype(np.float64)
        np.maximum.at(hi, pid, keyv)
        np.minimum.at(lo, pid, keyv)
        seam = (hi - lo).max(1) > 1e-4
    out = []
    report = []

    for gi, g in enumerate(groups):
        idx = np.ascontiguousarray(tris[tri_group == gi].reshape(-1), np.uint32)

        if len(idx) == 0:
            continue

        lock = np.ascontiguousarray((shared[pid] * 1 + seam[pid] * (PROTECT if g.get("protect", True) else 0)).astype(np.uint8))
        target = min(len(idx), int(g["tris"]) * 3)
        options = ERROR_ABSOLUTE | g.get("options", 0)
        res, err = simplify(pos, attrs, weights, idx, target, g.get("error", 1.0), lock, options)
        out.append(res.reshape(-1, 3))
        report.append((g.get("name", str(gi)), len(idx) // 3, len(res) // 3, round(err, 5)))

    tris = np.vstack(out) if out else np.zeros((0, 3), np.uint32)
    print("REDUCE", report)
    LAST[:] = report

    return rebuild(ob, pos, nrm, mat, uvs, c["uv_names"], tris, c["col"][first] if c.get("col") is not None else None)


def rebuild(ob, pos, nrm, mat, uvs, uv_names, tris, col=None):
    key = np.round(pos * 1e6).astype(np.int64)
    uniq, weld = np.unique(key, axis=0, return_inverse=True)
    weld = weld.reshape(-1)
    used = np.unique(weld[tris.reshape(-1)])
    newid = np.full(len(uniq), -1, np.int64)
    newid[used] = np.arange(len(used))
    first = np.zeros(len(uniq), np.int64)
    first[weld[::-1]] = np.arange(len(pos))[::-1]
    verts = pos[first[used]]
    faces = newid[weld[tris]]
    good = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])
    faces = faces[good]
    tris = tris[good]
    start = np.argmin(faces, axis=1)
    turned = np.take_along_axis(faces, (start[:, None] + np.arange(3)[None, :]) % 3, axis=1)
    _, once = np.unique(turned, axis=0, return_index=True)
    once = np.sort(once)
    faces = faces[once]
    tris = tris[once]
    me = bpy.data.meshes.new(ob.data.name + "_r")
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.astype(np.float32).ravel())
    me.loops.add(len(faces) * 3)
    me.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, len(faces) * 3, 3, dtype=np.int32))
    me.polygons.foreach_set("material_index", mat[tris[:, 0]].astype(np.int32))
    corner = tris.reshape(-1)

    for name, u in zip(uv_names, uvs):
        layer = me.uv_layers.new(name=name)
        layer.data.foreach_set("uv", u[corner].astype(np.float32).ravel())

    if col is not None:
        ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        ca.data.foreach_set("color", col[corner].astype(np.float32).ravel())

    me.update(calc_edges=True)

    for m in ob.data.materials:
        me.materials.append(m)

    n = nrm[corner].astype(np.float64)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)

    if len(me.loops) == len(n):
        me.normals_split_custom_set(n.tolist())

    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)

    return ob
