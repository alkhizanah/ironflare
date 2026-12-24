import argparse
import ctypes
import io
import json
import os
import re
import struct
import sys

import numpy as np
from PIL import Image

LIB = ctypes.CDLL(os.path.expanduser(os.environ.get("MESHOPT_LIB", "~/.cache/battle/libmeshopt.so")))
F32P = ctypes.POINTER(ctypes.c_float)
U32P = ctypes.POINTER(ctypes.c_uint)
SZ = ctypes.c_size_t
LIB.meshopt_simplifyWithAttributes.restype = SZ
LIB.meshopt_simplifyWithAttributes.argtypes = [U32P, U32P, SZ, F32P, SZ, SZ, F32P, SZ, F32P, SZ, ctypes.c_void_p, SZ, ctypes.c_float, ctypes.c_uint, F32P]
LIB.meshopt_optimizeVertexCache.restype = None
LIB.meshopt_optimizeVertexCache.argtypes = [U32P, U32P, SZ, SZ]
COMPONENT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
ATLAS = 2048
PAD = 4
MASK = 1024
COAT_ROUGH_FLOOR = 14 / 255
REPEAT = {}
REPEAT_TILE = 1024
REPEAT_MAX = 16


def ptr(a, t):
    return a.ctypes.data_as(t)


def load(path):
    doc = json.load(open(path))
    base = os.path.dirname(path)
    blob = open(os.path.join(base, doc["buffers"][0]["uri"]), "rb").read()

    return doc, blob, base


def accessor(doc, blob, index):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    dtype = np.dtype(COMPONENT[acc["componentType"]])
    width = WIDTH[acc["type"]]
    item = dtype.itemsize * width
    stride = view.get("byteStride", 0) or item
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    buf = np.frombuffer(blob, np.uint8, stride * (acc["count"] - 1) + item, start)
    rows = np.lib.stride_tricks.as_strided(buf, (acc["count"], stride), (stride, 1))
    out = np.ascontiguousarray(rows[:, :item]).view(dtype).reshape(acc["count"], width)

    if acc.get("normalized"):
        out = out.astype(np.float32) / np.iinfo(dtype).max

    return out


def local(node):
    if "matrix" in node:
        return np.array(node["matrix"], np.float64).reshape(4, 4).T

    t = np.eye(4)
    t[:3, 3] = node.get("translation", [0, 0, 0])
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    r = np.eye(4)
    r[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    s = np.diag(list(node.get("scale", [1, 1, 1])) + [1])

    return t @ r @ s


def parts(doc, blob):
    out = []

    def walk(i, parent):
        node = doc["nodes"][i]
        world = parent @ local(node)

        if "mesh" in node:
            for p in doc["meshes"][node["mesh"]]["primitives"]:
                a = p["attributes"]
                pos = accessor(doc, blob, a["POSITION"]).astype(np.float64)
                nrm = accessor(doc, blob, a["NORMAL"]).astype(np.float64)
                uv = accessor(doc, blob, a["TEXCOORD_0"]).astype(np.float64) if "TEXCOORD_0" in a else None
                idx = accessor(doc, blob, p["indices"]).ravel().astype(np.uint32) if "indices" in p else np.arange(len(pos), dtype=np.uint32)
                pos = pos @ world[:3, :3].T + world[:3, 3]
                inv = np.linalg.inv(world[:3, :3]).T
                nrm = nrm @ inv.T
                nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)

                if np.linalg.det(world[:3, :3]) < 0:
                    idx = idx.reshape(-1, 3)[:, ::-1].ravel().copy()

                out.append({"name": node.get("name", ""), "material": p.get("material", 0), "pos": pos, "nrm": nrm, "uv": uv, "idx": idx})

        for c in node.get("children", []):
            walk(c, world)

    for r in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        walk(r, np.eye(4))

    return out


def image(doc, base, mat_index, size):
    m = doc["materials"][mat_index]
    pbr = m.get("pbrMetallicRoughness", {})
    factor = np.array(pbr.get("baseColorFactor", [1, 1, 1, 1]), np.float32)
    tex = pbr.get("baseColorTexture")

    if tex is None:
        return Image.fromarray(np.full((size, size, 3), np.clip(factor[:3] ** (1 / 2.2) * 255 + 0.5, 0, 255), np.uint8))

    src = doc["images"][doc["textures"][tex["index"]]["source"]]
    im = Image.open(os.path.join(base, src["uri"])).convert("RGB")

    if mat_index in REPEAT:
        _, _, rx, ry = REPEAT[mat_index]
        im = Image.fromarray(np.tile(np.asarray(im), (ry, rx, 1)))

    if im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)

    if np.any(factor[:3] != 1):
        a = np.asarray(im).astype(np.float32) * factor[:3]
        im = Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8))

    return im


def tile_size(doc, base, mat_index):
    tex = doc["materials"][mat_index].get("pbrMetallicRoughness", {}).get("baseColorTexture")

    if tex is None:
        return 0

    src = doc["images"][doc["textures"][tex["index"]]["source"]]

    return max(Image.open(os.path.join(base, src["uri"])).size)


def pow2(n):
    return 1 << max(6, int(np.ceil(np.log2(max(n, 1)))))


def pack(sizes, order, atlas):
    free = [(0, 0, atlas)]
    out = {}

    for m in order:
        want = sizes[m]
        fits = sorted((f for f in free if f[2] >= want), key=lambda f: (f[2], f[1], f[0]))

        if not fits:
            return None

        x, y, sz = fits[0]
        free.remove(fits[0])

        while sz > want:
            sz //= 2
            free += [(x + sz, y, sz), (x, y + sz, sz), (x + sz, y + sz, sz)]

        out[m] = (x, y, sz)

    return out


def layout(doc, base, used, wheel_mats, cap):
    global ATLAS, MASK
    textured = [m for m in used if tile_size(doc, base, m) > 0]
    sizes = {m: (min(REPEAT_TILE, pow2(tile_size(doc, base, m) * max(REPEAT[m][2:]))) if m in REPEAT else pow2(tile_size(doc, base, m))) if m in textured else 64 for m in used}
    sizes[-1] = 64
    order = sorted(sizes, key=lambda m: (-sizes[m], m not in wheel_mats, m))
    shrink = 1

    while True:
        for atlas in (2048, 4096):
            if atlas > cap:
                continue

            tiles = pack({m: max(min(v, 256), v // shrink) for m, v in sizes.items()}, order, atlas)

            if tiles:
                ATLAS, MASK = atlas, atlas // 2
                flat = tiles.pop(-1)

                return tiles, flat, shrink

        shrink *= 2


def to_atlas(uv, tile, mat=None):
    x, y, s = tile

    if mat in REPEAT:
        fu, fv, rx, ry = REPEAT[mat]
        uv = (uv - (fu, fv)) / (rx, ry)

    uv = np.clip(uv, 0, 1)

    return np.stack(((x + PAD + uv[:, 0] * (s - 2 * PAD)) / ATLAS, (y + PAD + uv[:, 1] * (s - 2 * PAD)) / ATLAS), 1)


def flat_uv(n, slot):
    return np.tile([(slot[0] + slot[2] / 2) / ATLAS, (slot[1] + slot[2] / 2) / ATLAS], (n, 1))


def merge(items):
    pos, nrm, uv, idx = [], [], [], []
    base = 0

    for it in items:
        pos.append(it["pos"])
        nrm.append(it["nrm"])
        uv.append(it["auv"])
        idx.append(it["idx"] + base)
        base += len(it["pos"])

    return {"pos": np.concatenate(pos).astype(np.float32), "nrm": np.concatenate(nrm).astype(np.float32), "uv": np.concatenate(uv).astype(np.float32), "idx": np.concatenate(idx).astype(np.uint32)}


def simplify(m, target):
    tris = len(m["idx"]) // 3

    if tris <= target:
        return m

    attrs = np.ascontiguousarray(np.concatenate((m["nrm"], m["uv"]), 1), np.float32)
    weights = np.array((0.4, 0.4, 0.4, 16, 16), np.float32)
    out = np.zeros(len(m["idx"]), np.uint32)
    err = ctypes.c_float(0)

    for options in (0, 1 << 5):
        n = LIB.meshopt_simplifyWithAttributes(ptr(out, U32P), ptr(m["idx"], U32P), len(m["idx"]), ptr(m["pos"], F32P), len(m["pos"]), 12, ptr(attrs, F32P), attrs.shape[1] * 4, ptr(weights, F32P), attrs.shape[1], None, target * 3, ctypes.c_float(1.0), options, ctypes.pointer(err))

        if n <= target * 3 * 1.1:
            break

    return dict(m, idx=out[:n].copy())


def compact(m):
    idx = m["idx"].copy()
    LIB.meshopt_optimizeVertexCache(ptr(idx, U32P), ptr(m["idx"].copy(), U32P), len(idx), len(m["pos"]))
    used, remap = np.unique(idx, return_inverse=True)

    return {"pos": m["pos"][used], "nrm": m["nrm"][used], "uv": m["uv"][used], "idx": remap.astype(np.uint32)}


def pad4(b, fill=b"\0"):
    return b + fill * ((4 - len(b) % 4) % 4)


def write_glb(path, name, m, material=None, png=None):
    m = compact(m)
    n = len(m["pos"])
    if n >= 65536:
        raise SystemExit(f"{name}: {n} vertices, raylib needs < 65536")

    idx = m["idx"].astype(np.uint16)
    col = np.full((n, 4), 255, np.uint8)
    chunks = [m["pos"].astype(np.float32).tobytes(), m["nrm"].astype(np.float32).tobytes(), m["uv"].astype(np.float32).tobytes(), col.tobytes(), idx.tobytes()]
    blob = b""
    views = []

    for i, c in enumerate(chunks):
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(c), "target": 34963 if i == 4 else 34962})
        blob = pad4(blob + c)

    acc = [
        {"bufferView": 0, "componentType": 5126, "count": n, "type": "VEC3", "min": m["pos"].min(0).tolist(), "max": m["pos"].max(0).tolist()},
        {"bufferView": 1, "componentType": 5126, "count": n, "type": "VEC3"},
        {"bufferView": 2, "componentType": 5126, "count": n, "type": "VEC2"},
        {"bufferView": 3, "componentType": 5121, "normalized": True, "count": n, "type": "VEC4"},
        {"bufferView": 4, "componentType": 5123, "count": len(idx), "type": "SCALAR"},
    ]
    prim = {"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 3}, "indices": 4}
    doc = {"asset": {"version": "2.0", "generator": "ironflare faithful.py"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}], "meshes": [{"primitives": [prim]}], "accessors": acc, "bufferViews": views, "buffers": [{}]}

    if material is not None:
        doc["materials"] = [material]
        prim["material"] = 0

        if png is not None:
            views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(png)})
            blob = pad4(blob + png)
            doc["images"] = [{"bufferView": len(views) - 1, "mimeType": "image/png"}]
            doc["samplers"] = [{"magFilter": 9729, "minFilter": 9987}]
            doc["textures"] = [{"sampler": 0, "source": 0}]
            material["pbrMetallicRoughness"]["baseColorTexture"] = {"index": 0}

    doc["buffers"][0]["byteLength"] = len(blob)
    js = pad4(json.dumps(doc, separators=(",", ":")).encode(), b" ")
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob
    open(path, "wb").write(out)

    return len(idx) // 3


def png_bytes(im):
    b = io.BytesIO()
    im.save(b, "PNG", optimize=True)

    return b.getvalue()


def fit(src, dst):
    sc, dc = src.mean(0), dst.mean(0)
    a, b = src - sc, dst - dc
    s = (a * b).sum() / (a * a).sum()

    return s, dc - s * sc


def old_bounds(path):
    data = open(path, "rb").read()
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + n])
    acc = [doc["accessors"][pr["attributes"]["POSITION"]] for m in doc["meshes"] for pr in m["primitives"]]

    return np.min([a["min"] for a in acc], 0), np.max([a["max"] for a in acc], 0)


def index_islands(n, idx):
    tri = idx.reshape(-1, 3)
    lab = np.arange(n)

    while True:
        m = lab[tri].min(1)
        before = lab.copy()

        for k in range(3):
            np.minimum.at(lab, tri[:, k], m)

        lab = lab[lab]

        if np.array_equal(lab, before):
            return lab


def shift_islands(items):
    for it in items:
        if it["uv"] is None:
            continue

        uv = it["uv"]

        if uv.min() >= -0.01 and uv.max() <= 1.01:
            continue

        lab = index_islands(len(uv), it["idx"])
        order = np.argsort(lab)
        starts = np.flatnonzero(np.r_[True, lab[order][1:] != lab[order][:-1]])
        low = np.minimum.reduceat(uv[order], starts, axis=0)
        per = np.repeat(np.floor(low + 1e-4), np.diff(np.r_[starts, len(order)]), axis=0)
        shift = np.empty_like(uv)
        shift[order] = per
        it["uv"] = uv - shift


def find_repeats(items, doc):
    REPEAT.clear()
    capped = []
    by_mat = {}
    shift_islands(items)

    for it in items:
        if it["uv"] is None:
            continue

        by_mat.setdefault(it["material"], []).append(it["uv"])

    for m, uvs in by_mat.items():
        if doc["materials"][m].get("pbrMetallicRoughness", {}).get("baseColorTexture") is None:
            continue

        uv = np.concatenate(uvs)
        lo = np.floor(np.percentile(uv, 0.2, 0) + 1e-3)
        hi = np.ceil(np.percentile(uv, 99.8, 0) - 1e-3)
        rx, ry = int(max(1, hi[0] - lo[0])), int(max(1, hi[1] - lo[1]))

        if rx == 1 and ry == 1 and lo[0] == 0 and lo[1] == 0:
            continue

        if max(rx, ry) > REPEAT_MAX:
            capped.append((m, rx, ry))
            rx, ry = min(rx, REPEAT_MAX), min(ry, REPEAT_MAX)

        REPEAT[m] = (float(lo[0]), float(lo[1]), rx, ry)

    return capped


def components(pos, idx):
    key = np.round(pos / 1e-4).astype(np.int64)
    _, weld = np.unique(key, axis=0, return_inverse=True)
    weld = weld.ravel()
    tri = weld[idx.reshape(-1, 3)]
    lab = np.arange(weld.max() + 1)

    while True:
        m = lab[tri].min(1)
        before = lab.copy()

        for k in range(3):
            np.minimum.at(lab, tri[:, k], m)

        lab = lab[lab]

        if np.array_equal(lab, before):
            break

    return lab[tri[:, 0]]


def drop_floor(items):
    low = min(i["pos"][:, 1].min() for i in items)
    marks = []
    area = 0.0

    for it in items:
        tri = it["idx"].reshape(-1, 3)
        p = it["pos"][tri]
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        a = np.linalg.norm(n, axis=1)
        flat = (np.abs(n[:, 1]) > 0.95 * np.maximum(a, 1e-12)) & (p[:, :, 1].max(1) < low + 0.06)
        marks.append(flat)
        area += float(a[flat].sum() / 2)

    flat_pts = [i["pos"][i["idx"].reshape(-1, 3)[f].ravel()] for i, f in zip(items, marks) if f.any()]
    rest_pts = [i["pos"][i["idx"].reshape(-1, 3)[~f].ravel()] for i, f in zip(items, marks) if (~f).any()]

    if not flat_pts or not rest_pts:
        return items, 0

    fp, rp = np.concatenate(flat_pts), np.concatenate(rest_pts)
    span = max(np.ptp(rp, 0)[[0, 2]])

    if area < 0.15 * span * span or max(np.ptp(fp, 0)[[0, 2]]) < span * 1.3:
        return items, 0

    out, gone = [], 0

    for it, flat in zip(items, marks):
        tri = it["idx"].reshape(-1, 3)
        gone += int(flat.sum())

        if (~flat).any():
            out.append(dict(it, idx=tri[~flat].ravel().astype(np.uint32)))

    return out, gone


def drop_junk(items):
    items, floor = drop_floor(items)
    cen = np.concatenate([i["pos"][i["idx"].reshape(-1, 3)].mean(1) for i in items])
    lo, hi = np.percentile(cen, 1, 0), np.percentile(cen, 99, 0)
    span = hi - lo
    reach = span.max() * 0.25
    keep, junk = [], 0

    for it in items:
        tri = it["idx"].reshape(-1, 3)
        lab = components(it["pos"], it["idx"])
        good = np.ones(len(tri), bool)

        for c in np.unique(lab):
            sel = lab == c
            p = it["pos"][np.unique(tri[sel])]
            plo, phi = p.min(0), p.max(0)
            mid = (plo + phi) / 2

            if np.any(mid < lo - reach) or np.any(mid > hi + reach):
                good &= ~sel
                junk += int(sel.sum())
            elif np.any(phi - plo > span * 1.6 + 0.05):
                tc = it["pos"][tri].mean(1)
                out = sel & (np.any(tc < lo - 0.1, 1) | np.any(tc > hi + 0.1, 1))
                good &= ~out
                junk += int(out.sum())

        if good.all():
            keep.append(it)
        elif good.any():
            keep.append(dict(it, idx=tri[good].ravel().astype(np.uint32)))

    return keep, junk + floor


def round_parts(it, sel_tri, centre, radius, strict=True):
    tri = it["idx"].reshape(-1, 3)[sel_tri]

    if not len(tri):
        return sel_tri

    sub = dict(it, idx=tri.ravel())
    lab = components(it["pos"], sub["idx"])
    ok = np.zeros(len(tri), bool)

    for c in np.unique(lab):
        sel = lab == c
        p = it["pos"][np.unique(tri[sel])] - centre
        r = np.hypot(p[:, 1], p[:, 2])
        ang = np.arctan2(p[:, 1], p[:, 2])
        bins = np.unique(np.floor((ang + np.pi) / (2 * np.pi) * 24).astype(int))

        mid = (p.min(0) + p.max(0)) / 2

        if strict and r.max() >= radius * 0.55 and np.hypot(mid[1], mid[2]) > 0.04 * max(radius, 0.2) + 0.01:
            continue

        if len(bins) >= 21 or (r.max() < radius * 0.55 and len(bins) >= 16):
            ok |= sel

    out = sel_tri.copy()
    out[np.flatnonzero(sel_tri)[~ok]] = False

    return out


def build_mask(doc, base, used, tiles):
    mask = np.zeros((MASK, MASK, 3), np.float32)
    mask[..., 2] = 1
    k = MASK / ATLAS

    for m in used:
        mat = doc["materials"][m]
        pbr = mat.get("pbrMetallicRoughness", {})
        x, y, sz = tiles[m]
        x0, y0, n = int(x * k), int(y * k), int(sz * k)
        rough = np.full((n, n), pbr.get("roughnessFactor", 1.0), np.float32)
        metal = np.full((n, n), pbr.get("metallicFactor", 1.0), np.float32)
        mr = pbr.get("metallicRoughnessTexture")

        if mr is not None:
            src = doc["images"][doc["textures"][mr["index"]]["source"]]
            a = np.asarray(Image.open(os.path.join(base, src["uri"])).convert("RGB").resize((n, n), Image.LANCZOS)).astype(np.float32) / 255
            rough *= a[..., 1]
            metal *= a[..., 2]

        cc = mat.get("extensions", {}).get("KHR_materials_clearcoat")

        if cc:
            w = np.full((n, n), cc.get("clearcoatFactor", 0), np.float32)

            if "clearcoatTexture" in cc:
                src = doc["images"][doc["textures"][cc["clearcoatTexture"]["index"]]["source"]]
                w *= np.asarray(Image.open(os.path.join(base, src["uri"])).convert("RGB").resize((n, n), Image.LANCZOS)).astype(np.float32)[..., 0] / 255

            top = max(cc.get("clearcoatRoughnessFactor", 0), COAT_ROUGH_FLOOR)
            rough = rough + (top - rough) * w

        occ = mat.get("occlusionTexture")
        ao = np.ones((n, n), np.float32)

        if occ is not None:
            src = doc["images"][doc["textures"][occ["index"]]["source"]]
            ao = np.asarray(Image.open(os.path.join(base, src["uri"])).convert("RGB").resize((n, n), Image.LANCZOS)).astype(np.float32)[..., 0] / 255

        mask[y0 : y0 + n, x0 : x0 + n] = np.stack((np.maximum(rough, COAT_ROUGH_FLOOR), metal, ao), -1)

    return mask


def ring_select(it, sel_tri, centre, radius, fine=True):
    tri = it["idx"].reshape(-1, 3)
    cand = np.flatnonzero(sel_tri)

    if not len(cand):
        return sel_tri

    corners = it["pos"][tri[cand]] - centre
    c = corners.mean(1)
    r = np.hypot(c[:, 1], c[:, 2])
    va = (np.degrees(np.arctan2(corners[:, :, 1], corners[:, :, 2])) + 360) % 360
    bands, slab = (12, 0.05) if fine else (8, 0.08)

    if fine:
        va = (np.degrees(np.arctan2(c[:, 1], c[:, 2]))[:, None] + 360) % 360

    cell = np.floor(r / radius * bands).astype(int) * 1000 + np.floor(c[:, 0] / slab).astype(int)
    keep = np.zeros(len(cand), bool)

    for k in np.unique(cell):
        sel = cell == k
        a = np.sort(np.unique(np.floor(va[sel].ravel() / 10).astype(int))) * 10.0

        if len(a) < 4:
            continue

        gaps = np.diff(np.r_[a, a[0] + 360])

        if gaps.max() < 100:
            keep |= sel

    out = np.zeros_like(sel_tri)
    out[cand[keep]] = True

    return out


def split_wheels(items, axle_pts, radius, half):
    corners = []

    for k, c in enumerate(axle_pts):
        corners.append({"key": f"corner{k}", "items": [], "centre": c, "radius": radius[k]})

    keep = []

    for it in items:
        tri = it["idx"].reshape(-1, 3)
        cen = it["pos"][tri].mean(1)
        owner = np.full(len(tri), -1)

        for k, c in enumerate(axle_pts):
            d = cen - c
            inside = (np.hypot(d[:, 1], d[:, 2]) <= radius[k] * 1.08) & (np.abs(d[:, 0]) <= half)
            inside = round_parts(it, (owner < 0) & inside, c, radius[k], False)
            owner[inside] = k

        if (owner < 0).all():
            keep.append(it)
            continue

        if (owner >= 0).any():
            for k in range(len(axle_pts)):
                sel = tri[owner == k]

                if len(sel):
                    corners[k]["items"].append(dict(it, idx=sel.ravel().astype(np.uint32)))

        rest = tri[owner < 0]

        if len(rest):
            keep.append(dict(it, idx=rest.ravel().astype(np.uint32)))

    return keep, corners


def geometric(items, old, front, rear, wheel_r):
    lo, hi = old_bounds(old)
    pos = np.concatenate([i["pos"] for i in items])
    slo, shi = pos.min(0), pos.max(0)
    ext = shi - slo
    turns = [np.eye(3), np.diag([-1.0, 1.0, -1.0])]

    if ext[0] > ext[2]:
        q = np.array([[0.0, 0, -1], [0, 1, 0], [1, 0, 0]])
        turns = [q, np.diag([-1.0, 1.0, -1.0]) @ q]

    axle_pts = [np.array([front[0], front[1], front[2]]), np.array([-front[0], front[1], front[2]]), np.array([rear[0], rear[1], rear[2]]), np.array([-rear[0], rear[1], rear[2]])]
    radius = [wheel_r[0]] * 2 + [wheel_r[1]] * 2
    best = None

    for turn in turns:
        p = pos @ turn.T
        plo, phi = p.min(0), p.max(0)
        s = (hi[2] - lo[2]) / (phi[2] - plo[2])
        t = np.array([(lo[0] + hi[0]) / 2 - s * (plo[0] + phi[0]) / 2, lo[1] - s * plo[1], (lo[2] + hi[2]) / 2 - s * (plo[2] + phi[2]) / 2])
        q = p * s + t
        score = 0

        for k, c in enumerate(axle_pts):
            d = q - c
            score += int(((np.hypot(d[:, 1], d[:, 2]) <= radius[k]) & (np.abs(d[:, 0]) <= 0.2)).sum())

        if best is None or score > best[0]:
            best = (score, turn, s, t)

    _, turn, s, t = best

    for it in items:
        it["pos"] = (it["pos"] @ turn.T) * s + t
        it["nrm"] = it["nrm"] @ turn.T

    keep, corners = split_wheels(items, axle_pts, radius, 0.2)

    for _ in range(2):
        found = []

        for c in corners:
            if not c["items"]:
                return keep, corners, s, t

            p = np.concatenate([i["pos"][np.unique(i["idx"])] for i in c["items"]])
            found.append((p.min(0) + p.max(0)) / 2)

        s2, t2 = fit(np.array(found), np.array(axle_pts))

        for it in items:
            it["pos"] = it["pos"] * s2 + t2

        s, t = s * s2, t * s2 + t2
        keep, corners = split_wheels(items, axle_pts, radius, 0.2)

    return keep, corners, s, t


def voxels(pos, size=0.05):
    return set(map(tuple, np.floor(pos / size).astype(np.int64)))


def overlap(pos, old):
    if old is None:
        return 0.0

    a, b = voxels(pos), old

    return len(a & b) / max(1, len(a | b))


def old_points(path):
    if not path or not os.path.exists(path):
        return None

    data = open(path, "rb").read()
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + n])
    blob = data[20 + n + 8 :]

    return voxels(accessor(doc, blob, doc["meshes"][0]["primitives"][0]["attributes"]["POSITION"]).astype(np.float64))


def yaw(theta):
    c, s = np.cos(theta), np.sin(theta)

    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def name_fit(items, rest, corners, front, rear, args):
    cen = np.array([c["centre"] for c in corners])
    d = cen[:, [0, 2]] - cen[:, [0, 2]].mean(0)
    w, v = np.linalg.eigh(d.T @ d)
    axis = v[:, np.argmax(w)]
    base = yaw(-np.arctan2(axis[0], axis[1]))
    old = old_points(args.old)
    tagged = [c for c in corners if re.search(args.front_tag, c["key"])]
    best = None

    for flip in (0.0, np.pi):
        turn = yaw(flip) @ base
        moved = cen @ turn.T
        fronts = tagged if len(tagged) == 2 else [corners[i] for i in np.argsort(-moved[:, 2])[:2]]
        src_c, dst_c = [], []

        mx = moved[:, 0].mean()

        for c, m in zip(corners, moved):
            g = front if c in fronts else rear
            src_c.append(m)
            dst_c.append(np.array([g[0] if m[0] < mx else -g[0], g[1], g[2]]))

        s, t = fit(np.array(src_c), np.array(dst_c))
        resid = float(np.abs(np.array(src_c) * s + t - np.array(dst_c)).max())
        sample = np.concatenate([i["pos"][:: max(1, len(i["pos"]) // 2000)] for i in items]) @ turn.T * s + t
        score = overlap(sample, old) if len(tagged) != 2 else -resid
        cand = (score, -resid, flip, turn, fronts, s, t, resid)

        if best is None or cand[:2] > best[:2]:
            best = cand

    _, _, flip, turn, fronts, s, t, resid = best

    for it in items:
        it["pos"] = (it["pos"] @ turn.T) * s + t
        it["nrm"] = it["nrm"] @ turn.T

    for c in corners:
        c["centre"] = (turn @ c["centre"]) * s + t
        c["radius"] *= s

    return rest, fronts, s, t, resid


def tag_merge(items):
    pos, nrm, uv, mat, idx = [], [], [], [], []
    base_n = 0

    for it in items:
        n = len(it["pos"])
        pos.append(it["pos"])
        nrm.append(it["nrm"])
        uv.append(it["uv"] if it["uv"] is not None else np.zeros((n, 2)))
        mat.append(np.full(n, it["material"]))
        idx.append(it["idx"] + base_n)
        base_n += n

    return {"pos": np.concatenate(pos).astype(np.float32), "nrm": np.concatenate(nrm).astype(np.float32), "uv": np.concatenate(uv).astype(np.float32), "mat": np.concatenate(mat), "idx": np.concatenate(idx).astype(np.uint32)}


def tag_simplify(m, target, slack=1.0):
    tris = len(m["idx"]) // 3

    if tris <= target:
        return m

    span = np.ones((len(m["uv"]), 2), np.float32)

    for k in np.unique(m["mat"]):
        sel = m["mat"] == k
        span[sel] = np.maximum(1, np.ptp(m["uv"][sel], 0))

    attrs = np.ascontiguousarray(np.concatenate((m["nrm"], m["uv"] / span), 1), np.float32)
    weights = np.array((0.4, 0.4, 0.4, 16, 16), np.float32)
    out = np.zeros(len(m["idx"]), np.uint32)
    err = ctypes.c_float(0)
    n = 0

    for options in (0, 1 << 5):
        for goal in (target, int(target * 0.95), int(target * 0.85), int(target * 0.7)):
            n = LIB.meshopt_simplifyWithAttributes(ptr(out, U32P), ptr(m["idx"], U32P), len(m["idx"]), ptr(m["pos"], F32P), len(m["pos"]), 12, ptr(attrs, F32P), attrs.shape[1] * 4, ptr(weights, F32P), attrs.shape[1], None, goal * 3, ctypes.c_float(1.0), options, ctypes.pointer(err))

            if n <= target * 3 * slack:
                return dict(m, idx=out[:n].copy())

    return dict(m, idx=out[:n].copy())


def write_multi(path, name, m, mats, images):
    tri = m["idx"].reshape(-1, 3)
    owner = m["mat"][tri[:, 0]]
    blob = b""
    views, acc, prims = [], [], []

    def add(data, a, target=None):
        nonlocal blob
        v = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)}

        if target:
            v["target"] = target

        views.append(v)
        blob = pad4(blob + data)
        acc.append(dict(a, bufferView=len(views) - 1))

        return len(acc) - 1

    total = 0

    for j, src_mat in enumerate(mats):
        sel = tri[owner == src_mat]

        if not len(sel):
            continue

        used, remap = np.unique(sel.ravel(), return_inverse=True)

        if len(used) >= 65536:
            raise SystemExit(f"{name}: material {src_mat} has {len(used)} vertices")

        ix = remap.astype(np.uint32)
        LIB.meshopt_optimizeVertexCache(ptr(ix, U32P), ptr(ix.copy(), U32P), len(ix), len(used))
        p, nr, uv = m["pos"][used], m["nrm"][used], m["uv"][used]
        attrs = {
            "POSITION": add(p.tobytes(), {"componentType": 5126, "count": len(used), "type": "VEC3", "min": p.min(0).tolist(), "max": p.max(0).tolist()}, 34962),
            "NORMAL": add(nr.tobytes(), {"componentType": 5126, "count": len(used), "type": "VEC3"}, 34962),
            "TEXCOORD_0": add(uv.tobytes(), {"componentType": 5126, "count": len(used), "type": "VEC2"}, 34962),
            "COLOR_0": add(np.full((len(used), 4), 255, np.uint8).tobytes(), {"componentType": 5121, "normalized": True, "count": len(used), "type": "VEC4"}, 34962),
        }
        prims.append({"attributes": attrs, "indices": add(ix.astype(np.uint16).tobytes(), {"componentType": 5123, "count": len(ix), "type": "SCALAR"}, 34963), "material": j})
        total += len(ix) // 3

    doc = {"asset": {"version": "2.0", "generator": "ironflare faithful.py"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}], "meshes": [{"primitives": prims}]}
    doc["materials"] = [json.loads(json.dumps(images["materials"][k])) for k in mats]

    if images.get("embed"):
        doc["images"], doc["textures"], doc["samplers"] = [], [], images["samplers"]

        seen = {}

        for k, mat in zip(mats, doc["materials"]):
            src = images["files"].get(k)

            if src is None:
                continue

            key = (src[0], src[2])

            if key not in seen:
                data = open(src[0], "rb").read()
                views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
                blob = pad4(blob + data)
                doc["images"].append({"bufferView": len(views) - 1, "mimeType": src[1]})
                doc["textures"].append({"sampler": src[2], "source": len(doc["images"]) - 1})
                seen[key] = len(doc["textures"]) - 1

            mat["pbrMetallicRoughness"]["baseColorTexture"] = {"index": seen[key]}

            if images.get("emissive"):
                mat["emissiveTexture"] = {"index": seen[key]}
                mat["emissiveFactor"] = [1, 1, 1]

        if not doc["images"]:
            for k in ("images", "textures", "samplers"):
                doc.pop(k)

    doc["accessors"], doc["bufferViews"], doc["buffers"] = acc, views, [{"byteLength": len(blob)}]
    js = pad4(json.dumps(doc, separators=(",", ":")).encode(), b" ")
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob
    open(path, "wb").write(out)

    return total


def source_material(doc, base, k):
    m = doc["materials"][k]
    pbr = m.get("pbrMetallicRoughness", {})
    lin = pbr.get("baseColorFactor", [1, 1, 1, 1])
    srgb = [float(max(c, 0.0) ** (1 / 2.2)) for c in lin[:3]] + [float(lin[3]) if len(lin) > 3 else 1.0]
    out = {"name": m.get("name", f"m{k}"), "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": srgb, "metallicFactor": 0, "roughnessFactor": 1}}

    if m.get("alphaMode") == "MASK":
        srgb[3] = 252 / 255
        out["alphaMode"] = "MASK"
        out["alphaCutoff"] = m.get("alphaCutoff", 0.5)
    tex = pbr.get("baseColorTexture")
    file = None

    if tex is not None:
        t = doc["textures"][tex["index"]]
        img = doc["images"][t["source"]]
        path = os.path.join(base, img["uri"])
        mime = img.get("mimeType") or ("image/png" if path.lower().endswith(".png") else "image/jpeg")
        file = (path, mime, t.get("sampler", 0))

    return out, file


def mask_texture(doc, base, k, path):
    mat = doc["materials"][k]
    pbr = mat.get("pbrMetallicRoughness", {})
    mr = pbr.get("metallicRoughnessTexture")
    occ = mat.get("occlusionTexture")
    cc = mat.get("extensions", {}).get("KHR_materials_clearcoat")
    size = None
    load = lambda ref: Image.open(os.path.join(base, doc["images"][doc["textures"][ref["index"]]["source"]]["uri"])).convert("RGB")
    layers = {}

    for key, ref in (("mr", mr), ("occ", occ), ("cc", cc.get("clearcoatTexture") if cc else None)):
        if ref is not None:
            layers[key] = load(ref)
            size = layers[key].size if size is None else size

    size = size or (4, 4)
    arr = lambda key, ch, fill: np.asarray(layers[key].resize(size, Image.LANCZOS)).astype(np.float32)[..., ch] / 255 if key in layers else np.full((size[1], size[0]), fill, np.float32)
    rough = pbr.get("roughnessFactor", 1.0) * arr("mr", 1, 1.0)
    metal = pbr.get("metallicFactor", 1.0) * arr("mr", 2, 1.0)
    ao = arr("occ", 0, 1.0)

    # Constant paint properties leave only occlusion detail in the ETC2 mask.
    if occ and np.ptp(rough) == 0 and np.ptp(metal) == 0:
        ao = np.minimum(np.rint(ao * 255 / 8) * 8, 255) / 255

    Image.fromarray(np.clip(np.stack((np.maximum(rough, COAT_ROUGH_FLOOR), metal, ao), -1) * 255 + 0.5, 0, 255).astype(np.uint8)).save(path)

    if cc and cc.get("clearcoatFactor", 0) > 0:
        return cc.get("clearcoatFactor", 0), cc.get("clearcoatRoughnessFactor", 0)

    return None


def normal_texture(doc, base, k, path):
    ref = doc["materials"][k].get("normalTexture")

    if ref is None:
        return False

    Image.open(os.path.join(base, doc["images"][doc["textures"][ref["index"]]["source"]]["uri"])).convert("RGB").save(path)

    return True


def emit_multi(doc, base, args, body, glass, wheels, wheel_parts, lamps=()):
    mats = sorted({i["material"] for i in body + wheel_parts})
    info = {"materials": {}, "files": {}, "samplers": doc.get("samplers", [{}]) or [{}], "embed": True}

    for k in mats:
        info["materials"][k], f = source_material(doc, base, k)

        if f:
            info["files"][k] = f

    bare = dict(info, embed=False)
    os.makedirs(args.dest, exist_ok=True)
    body_m = tag_merge(body)
    wheel_m = {label: tag_merge(its) for label, (its, c) in wheels.items()}
    glass_m = tag_merge(glass) if glass else None
    src = {"body": len(body_m["idx"]) // 3, "glass": len(glass_m["idx"]) // 3 if glass_m else 0}
    src.update({k: len(v["idx"]) // 3 for k, v in wheel_m.items()})
    total = src["body"] + src["glass"] + 2 * src["wheel"] + 2 * src["wheelR"]

    if total > args.budget:
        ratio = args.budget / total
        heavy = 2 * (src["wheel"] + src["wheelR"]) > args.budget * 0.4

        if heavy:
            wheel_m = {k: tag_simplify(v, int(src[k] * ratio)) for k, v in wheel_m.items()}

            if glass_m:
                glass_m = tag_simplify(glass_m, int(src["glass"] * ratio))

        rest = args.budget - 2 * sum(len(v["idx"]) // 3 for v in wheel_m.values()) - (len(glass_m["idx"]) // 3 if glass_m else 0)
        body_m = tag_simplify(body_m, rest)

    report = {"source_tris": total, "split_source": src, "materials": len(mats), "textures": {doc["materials"][k].get("name", str(k)): os.path.basename(f[0]) for k, f in info["files"].items()}}
    report["body"] = write_multi(f"{args.dest}/body.glb", "body", body_m, mats, info)

    body_now = len(body_m["idx"]) // 3

    body_lods = [int(v) for v in args.mid.split(",")] if args.mid else [int(body_now * float(f)) for f in args.lod_frac.split(",")]
    lod_slack = 1.1 if args.mid or args.lod_frac != "0.5,0.25" else 3.0

    for lvl, target in zip(("body.lod1", "body.lod2"), body_lods, strict=True):
        report[lvl] = write_multi(f"{args.dest}/{lvl}.glb", lvl, tag_simplify(body_m, target, lod_slack), mats, bare)

    for label in ("wheel", "wheelR"):
        w = wheel_m[label]
        report[label + ".far"] = write_multi(f"{args.dest}/{label}.far.glb", label + ".far", tag_simplify(w, max(200, len(w["idx"]) // 3 // 3), 3.0), mats, bare)

    parts_all = {"pos": [body_m["pos"]], "nrm": [body_m["nrm"]], "uv": [body_m["uv"]], "mat": [body_m["mat"]], "idx": [body_m["idx"]]}
    offset = len(body_m["pos"])

    for label, (its, c) in wheels.items():
        for i in its:
            parts_all["pos"].append((i["pos"] + c["centre"]).astype(np.float32))
            parts_all["nrm"].append(i["nrm"].astype(np.float32))
            parts_all["uv"].append((i["uv"] if i["uv"] is not None else np.zeros((len(i["pos"]), 2))).astype(np.float32))
            parts_all["mat"].append(np.full(len(i["pos"]), i["material"]))
            parts_all["idx"].append(i["idx"] + offset)
            offset += len(i["pos"])

    whole_m = {k: np.concatenate(v) for k, v in parts_all.items()}
    whole_m["idx"] = whole_m["idx"].astype(np.uint32)

    for label in ("wheel", "wheelR"):
        report[label] = write_multi(f"{args.dest}/{label}.glb", label, wheel_m[label], mats, bare)
        report[label + "_radius"] = wheels[label][1]["radius"]

    if glass_m:
        gm = doc["materials"][int(glass_m["mat"][0])].get("pbrMetallicRoughness", {})
        glass_m["mat"][:] = -1
        report["glass"] = write_multi(f"{args.dest}/glass.glb", "glass", glass_m, [-1], {"materials": {-1: {"name": "glass_mat", "alphaMode": "BLEND", "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": gm.get("baseColorFactor", [1, 1, 1, 0.5]), "metallicFactor": gm.get("metallicFactor", 0), "roughnessFactor": gm.get("roughnessFactor", 0.5)}}}, "files": {}})

    coats = []

    for j, k in enumerate(mats):
        coat = mask_texture(doc, base, k, f"{args.dest}/body.k{j + 1}.png")

        if coat:
            coats.append(f"{j + 1} {coat[0]:g} {coat[1]:g}")

        if normal_texture(doc, base, k, f"{args.dest}/body.n{j + 1}.png"):
            report.setdefault("normals", []).append(j + 1)

    if coats:
        open(f"{args.dest}/body.coat", "w").write("\n".join(coats) + "\n")

    if lamps:
        lamp_m = tag_merge(lamps)
        lamp_mats = sorted({i["material"] for i in lamps})
        lamp_info = {"materials": {}, "files": {}, "samplers": info["samplers"], "embed": True, "emissive": True}

        for k in lamp_mats:
            lamp_info["materials"][k], f = source_material(doc, base, k)
            lamp_info["materials"][k]["alphaMode"] = "BLEND"

            if f:
                lamp_info["files"][k] = f

        report["lamps"] = write_multi(f"{args.dest}/lamps.glb", "lamps", lamp_m, lamp_mats, lamp_info)

    Image.fromarray(np.full((4, 4, 3), (209, 0, 255), np.uint8)).save(f"{args.dest}/body.mat.png")
    Image.fromarray(np.full((4, 4, 3), 128, np.uint8)).save(f"{args.dest}/body.nrm.png")
    report["total"] = report["body"] + report.get("glass", 0) + 2 * report["wheel"] + 2 * report["wheelR"]

    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gltf")
    ap.add_argument("dest")
    ap.add_argument("--front", required=True, help="x,y,z of the game's left front wheel centre")
    ap.add_argument("--rear", required=True, help="x,y,z of the game's left rear wheel centre")
    ap.add_argument("--budget", type=int, default=30000)
    ap.add_argument("--wheels", default=r"(?i)^wheel|_rin_|llanta|_disk_|tyre|tire")
    ap.add_argument("--front-tag", default=r"(?i)wheel_?f|front")
    ap.add_argument("--drop", default=r"(?i)glows?([._]|$)")
    ap.add_argument("--atlas-cap", type=int, default=4096)
    ap.add_argument("--atlas", action="store_true")
    ap.add_argument("--old", default="")
    ap.add_argument("--wheel-r", default="")
    ap.add_argument("--mid", help="Triangle targets for the two reduced body meshes")
    ap.add_argument("--distant", type=int, default=1327)
    ap.add_argument("--lamps", default="")
    ap.add_argument("--lod-frac", default="0.5,0.25")
    ap.add_argument("--fit-tol", type=float, default=0.05)
    args = ap.parse_args()

    doc, blob, base = load(args.gltf)
    items = parts(doc, blob)
    dropped = [it["name"] for it in items if args.drop and re.search(args.drop, it["name"])]
    items = [it for it in items if it["name"] not in dropped]
    items, junk = drop_junk(items)
    front = np.array([float(v) for v in args.front.split(",")])
    rear = np.array([float(v) for v in args.rear.split(",")])
    wheel_items = [it for it in items if re.search(args.wheels, it["name"])]
    rest = [it for it in items if it not in wheel_items]
    glassy = {i for i, m in enumerate(doc["materials"]) if m.get("alphaMode") == "BLEND"}
    groups = {}

    for it in wheel_items:
        key = re.sub(r"(?i)_pivot.*|_(rims?|tires?|tyres?).*", "", it["name"])
        groups.setdefault(key, []).append(it)

    if len(groups) != 4 and len(wheel_items) >= 4:
        pts = np.array([i["pos"].mean(0)[[0, 2]] for i in wheel_items])
        seeds = [pts[0]]

        for _ in range(3):
            seeds.append(pts[np.argmax(np.min([((pts - c) ** 2).sum(1) for c in seeds], 0))])

        seeds = np.array(seeds)

        for _ in range(10):
            lab = np.argmin(((pts[:, None] - seeds[None]) ** 2).sum(2), 1)
            seeds = np.array([pts[lab == k].mean(0) if (lab == k).any() else seeds[k] for k in range(4)])

        groups = {}

        for it, k in zip(wheel_items, lab):
            groups.setdefault(f"corner{k}", []).append(it)

    corners = []

    for key, its in groups.items():
        p = np.concatenate([i["pos"] for i in its])
        lo, hi = p.min(0), p.max(0)
        corners.append({"key": key, "items": its, "centre": (lo + hi) / 2, "radius": float((hi[1] - lo[1]) / 2)})

    if len(corners) != 4:
        if not args.old:
            raise SystemExit(f"expected 4 wheels, got {[c['key'] for c in corners]}")

        wr = [float(v) for v in args.wheel_r.split(",")]
        rest, corners, s, t = geometric(items, args.old, front, rear, wr)
        wheel_items = [i for c in corners for i in c["items"]]
        items = rest + wheel_items
        fronts = corners[:2]
        resid = -1.0
        print("GEOMETRIC wheel split", [sum(len(i["idx"]) // 3 for i in c["items"]) for c in corners], file=sys.stderr)
    else:
        saved = [dict(i, pos=i["pos"].copy(), nrm=i["nrm"].copy()) for i in items]
        rest, fronts, s, t, resid = name_fit(items, rest, corners, front, rear, args)

        if resid > args.fit_tol and args.old:
            print("name fit residual", resid, "falling back to the axle cut", file=sys.stderr)
            items = saved
            wr = [float(v) for v in args.wheel_r.split(",")]
            rest, corners, s, t = geometric(items, args.old, front, rear, wr)
            wheel_items = [i for c in corners for i in c["items"]]
            items = rest + wheel_items
            fronts = corners[:2]
            resid = -1.0
        fronts = fronts

    if not args.atlas:
        wheels = {}

        for label, want_front in (("wheel", True), ("wheelR", False)):
            c = next(c for c in corners if (c in fronts) == want_front and c["centre"][0] < 0)
            wheels[label] = ([dict(i, pos=i["pos"] - c["centre"]) for i in c["items"]], c)

        lamps = [i for i in rest if args.lamps and re.search(args.lamps, i["name"])]
        rest = [i for i in rest if not any(i is l for l in lamps)]
        report = emit_multi(doc, base, args, [i for i in rest if i["material"] not in glassy], [i for i in rest if i["material"] in glassy], wheels, [i for c in corners for i in c["items"]], lamps)
        report.update({"scale": float(s), "axle_residual": float(resid), "dropped": dropped, "junk_tris": junk})
        print(json.dumps(report, indent=1))

        return

    used = sorted({it["material"] for it in items if it["material"] not in glassy})
    tiles, flat_slot, shrink = layout(doc, base, used, {i["material"] for i in wheel_items}, args.atlas_cap)
    atlas = Image.new("RGB", (ATLAS, ATLAS), (0, 0, 0))

    for m, (x, y, sz) in tiles.items():
        atlas.paste(image(doc, base, m, sz), (x, y))

    capped = find_repeats(items, doc)
    uv_out = int(sum(((it["uv"] < -0.01) | (it["uv"] > 1.01)).any(1).sum() for it in items if it["uv"] is not None))

    for it in items:
        if it["material"] in glassy or it["material"] not in tiles:
            it["auv"] = flat_uv(len(it["pos"]), flat_slot)
        elif it["uv"] is None or tile_size(doc, base, it["material"]) == 0:
            it["auv"] = flat_uv(len(it["pos"]), tiles[it["material"]])
        else:
            it["auv"] = to_atlas(it["uv"], tiles[it["material"]], it["material"])

    mask = build_mask(doc, base, used, tiles)

    for m in doc["materials"]:
        if "normalTexture" in m or "emissiveTexture" in m:
            print("WARN material", m.get("name"), "has normal or emissive maps this importer does not carry yet")

    os.makedirs(args.dest, exist_ok=True)
    glass = [it for it in rest if it["material"] in glassy]
    body = [it for it in rest if it["material"] not in glassy]
    wheel_out = {}
    boxes = [tiles[i["material"]] for c in corners for i in c["items"] if i["material"] in tiles]
    crop = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[0] + b[2] for b in boxes), max(b[1] + b[2] for b in boxes))
    pot = lambda v: v & (v - 1) == 0

    if not (pot(crop[2] - crop[0]) and pot(crop[3] - crop[1])):
        crop = (0, 0, ATLAS, ATLAS)


    for label, want_front in (("wheel", True), ("wheelR", False)):
        c = next(c for c in corners if (c in fronts) == want_front and c["centre"][0] < 0)
        its = [dict(i, pos=i["pos"] - c["centre"]) for i in c["items"]]
        wm = merge(its)
        wm["uv"] = np.stack(((wm["uv"][:, 0] * ATLAS - crop[0]) / (crop[2] - crop[0]), (wm["uv"][:, 1] * ATLAS - crop[1]) / (crop[3] - crop[1])), 1).astype(np.float32)
        wheel_out[label] = (wm, c)

    glass_m = merge(glass) if glass else None
    glass_tris = len(glass_m["idx"]) // 3 if glass_m else 0
    wheel_tris = sum(2 * len(w[0]["idx"]) // 3 for w in wheel_out.values())
    body_m = merge(body)
    body_src = len(body_m["idx"]) // 3
    whole_tris = body_src + wheel_tris + glass_tris

    if whole_tris > args.budget and wheel_tris > (args.budget - glass_tris) * 0.4:
        ratio = (args.budget - glass_tris) / (body_src + wheel_tris)

        for label, (wm, c) in list(wheel_out.items()):
            wheel_out[label] = (simplify(wm, int(len(wm["idx"]) // 3 * ratio)), c)

        wheel_tris = sum(2 * len(w[0]["idx"]) // 3 for w in wheel_out.values())

        if glass_m:
            glass_m = simplify(glass_m, int(glass_tris * ratio))
            glass_tris = len(glass_m["idx"]) // 3

    target = args.budget - wheel_tris - glass_tris
    full = body_m
    body_m = simplify(full, target)

    for _ in range(6):
        if len(body_m["idx"]) // 3 <= target:
            break

        body_m = simplify(full, max(100, int((target - 50) * (0.9 ** (_ + 1)))))
    wheel_atlas = atlas.crop(crop)
    report = {"scale": float(s), "offset": t.tolist(), "axle_residual": float(resid), "source_tris": sum(len(i["idx"]) // 3 for i in items), "body_source": body_src, "body_target": target, "dropped": dropped, "atlas": ATLAS, "downscaled": shrink, "uv_outside": uv_out, "junk_tris": junk, "repeats": {str(k): v[2:] for k, v in REPEAT.items()}, "repeat_capped": capped}
    plain = lambda nm, a=1.0: {"name": nm, "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, a], "metallicFactor": 0, "roughnessFactor": 1}, "doubleSided": True}
    report["body"] = write_glb(f"{args.dest}/body.glb", "body", body_m, plain("body_mat"), png_bytes(atlas))

    for lvl, tgt in zip(("body.lod1", "body.lod2"), [int(v) for v in (args.mid or "7448,4409").split(",")], strict=True):
        report[lvl] = write_glb(f"{args.dest}/{lvl}.glb", lvl, simplify(body_m, tgt))

    whole = [{"pos": body_m["pos"], "nrm": body_m["nrm"], "auv": body_m["uv"], "idx": body_m["idx"]}]

    for c in corners:
        for i in c["items"]:
            whole.append(i)

    report["body.lod3"] = write_glb(f"{args.dest}/body.lod3.glb", "body.lod3", simplify(merge(whole), args.distant))

    if glass_m:
        gm = next(m for i, m in enumerate(doc["materials"]) if i in glassy)
        gp = gm.get("pbrMetallicRoughness", {})
        mat = {"name": "glass_mat", "alphaMode": "BLEND", "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": gp.get("baseColorFactor", [1, 1, 1, 0.5]), "metallicFactor": gp.get("metallicFactor", 0), "roughnessFactor": gp.get("roughnessFactor", 0.5)}}
        report["glass"] = write_glb(f"{args.dest}/glass.glb", "glass", glass_m, mat)

    for label, (wm, c) in wheel_out.items():
        report[label] = write_glb(f"{args.dest}/{label}.glb", label, wm, plain(f"{label}_mat"), png_bytes(wheel_atlas))
        report[label + "_radius"] = c["radius"]

    report["total"] = report["body"] + glass_tris + 2 * report["wheel"] + 2 * report["wheelR"]
    Image.fromarray(np.clip(mask * 255 + 0.5, 0, 255).astype(np.uint8)).save(f"{args.dest}/body.mat.png")
    Image.fromarray(np.full((64, 64, 3), 128, np.uint8)).save(f"{args.dest}/body.nrm.png")
    wmask = (np.clip(mask[crop[1] // 2 : crop[3] // 2, crop[0] // 2 : crop[2] // 2] * 255 + 0.5, 0, 255)).astype(np.uint8)

    for label in ("wheel", "wheelR"):
        Image.fromarray(wmask).save(f"{args.dest}/{label}.mat.png")
        Image.fromarray(np.full((64, 64, 3), 128, np.uint8)).save(f"{args.dest}/{label}.nrm.png")

    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
