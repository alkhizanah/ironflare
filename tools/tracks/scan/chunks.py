import argparse
import ctypes
import json
import math
import multiprocessing
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

from PIL import Image

import pack

Image.MAX_IMAGE_PIXELS = None

LIB = ctypes.CDLL(os.environ.get("MESHOPT_LIB", os.path.expanduser("~/.cache/battle/libmeshopt.so")))
F32P = ctypes.POINTER(ctypes.c_float)
U32P = ctypes.POINTER(ctypes.c_uint)
SZ = ctypes.c_size_t
VP = ctypes.c_void_p

LIB.meshopt_simplifyWithAttributes.restype = SZ
LIB.meshopt_simplifyWithAttributes.argtypes = [U32P, U32P, SZ, F32P, SZ, SZ, F32P, SZ, F32P, SZ, VP, SZ, ctypes.c_float, ctypes.c_uint, F32P]
LIB.meshopt_optimizeVertexCache.restype = None
LIB.meshopt_optimizeVertexCache.argtypes = [U32P, U32P, SZ, SZ]
LIB.meshopt_optimizeVertexFetchRemap.restype = SZ
LIB.meshopt_optimizeVertexFetchRemap.argtypes = [U32P, U32P, SZ, SZ]

LOCK_BORDER = 1 << 0
ERROR_ABSOLUTE = 1 << 2

TILE = 1
KEEP = 2

LODS = [(1.0, 0.0), (0.35, 0.12), (0.12, 0.45), (0.04, 1.5)]
TILE_LODS = [(0.5, 0.5), (0.2, 2.0), (0.06, 6.0), (0.03, 12.0)]
TILE_CELL = 4
UV_WEIGHT = 20.0
NRM_WEIGHT = 0.25
PAD = 3
ROAD_WEIGHT = 1.0

parser = argparse.ArgumentParser()
parser.add_argument("source")
parser.add_argument("out")
parser.add_argument("--cell", type=float, default=48.0)
parser.add_argument("--scale", type=float, default=0.5)
parser.add_argument("--page", type=int, default=2048)
parser.add_argument("--jobs", type=int, default=6)
parser.add_argument("--noetc", action="store_true")
parser.add_argument("--etc-half", action="store_true")
parser.add_argument("--route", default="")
parser.add_argument("--far", type=float, default=0.25)
parser.add_argument("--legacy", action="store_true")
parser.add_argument("--plain", type=int, nargs="*", default=[])
parser.add_argument("--reach", type=float, default=12.0)
parser.add_argument("--pixel", type=float, default=0.0006)
args = parser.parse_args()

SOURCES = []
ROUTE = np.zeros((0, 2))
PARTS = []


def ptr(a, t):
    return a.ctypes.data_as(t)


def load():
    z = np.load(args.source)
    meta_path = Path(args.source).with_suffix(".json")
    meta = json.loads(meta_path.read_text())
    i = 0

    while f"pos{i}" in z.files:
        p = {
            "pos": z[f"pos{i}"].astype(np.float32),
            "uv": z[f"uv{i}"].astype(np.float32),
            "idx": z[f"idx{i}"].reshape(-1, 3).astype(np.uint32),
            "mat": int(z[f"mat{i}"].reshape(-1)[0]),
            "flags": int(z[f"flags{i}"].reshape(-1)[0]) if f"flags{i}" in z.files else 0,
            "nrm": z[f"nrm{i}"].astype(np.float32) if f"nrm{i}" in z.files else None,
            "road": np.clip(z[f"road{i}"].reshape(-1), 0, 1).astype(np.float32) if f"road{i}" in z.files else None,
        }
        PARTS.append(p)
        i += 1

    for p in PARTS:
        if meta.get("repeat") and meta["repeat"][p["mat"]]:
            p["flags"] |= TILE

        mode = meta["lod"][p["mat"]] if meta.get("lod") else ("keep" if p["flags"] & TILE and len(p["idx"]) < 20000 else "")

        if mode == "keep":
            p["flags"] |= KEEP

    return meta["textures"]


def normals():
    allpos = np.concatenate([p["pos"] for p in PARTS])
    key = np.round(allpos * 500).astype(np.int64)
    _, group = np.unique(key, axis=0, return_inverse=True)
    group = group.reshape(-1)
    acc = np.zeros((group.max() + 1, 3), np.float64)
    offset = 0

    for p in PARTS:
        n = len(p["pos"])
        g = group[offset : offset + n]
        t = p["idx"]
        a, b, c = p["pos"][t[:, 0]], p["pos"][t[:, 1]], p["pos"][t[:, 2]]
        fn = np.cross(b - a, c - a)

        for k in range(3):
            np.add.at(acc, g[t[:, k]], fn)

        p["group"] = g
        offset += n

    acc /= np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-9)

    for p in PARTS:
        if p["nrm"] is None:
            p["nrm"] = acc[p["group"]].astype(np.float32)


def islands(tris, nverts):
    label = np.arange(nverts, dtype=np.int64)

    while True:
        m = np.minimum(np.minimum(label[tris[:, 0]], label[tris[:, 1]]), label[tris[:, 2]])
        before = label.copy()

        for k in range(3):
            np.minimum.at(label, tris[:, k], m)

        label = label[label]

        if np.array_equal(label, before):
            break

    return label


def shelf(sizes, width):
    order = np.argsort(-sizes[:, 1], kind="stable")
    place = np.zeros((len(sizes), 2), np.int64)
    x = y = row = 0

    for i in order:
        w, h = sizes[i]

        if w > width:
            return None, 0

        if x + w > width:
            y += row
            x = row = 0

        place[i] = (x, y)
        x += w
        row = max(row, h)

    return place, y + row


def pow2(n):
    return 1 << max(2, math.ceil(math.log2(max(n, 4))))


def packpage(sizes):
    area = int((sizes[:, 0] * sizes[:, 1]).sum())
    best = None

    for width in range(128, 4097, 128):
        if width < sizes[:, 0].max():
            continue

        place, height = shelf(sizes, width)

        if place is None:
            continue

        h2 = max(128, -(-height // 128) * 128)

        if h2 > 3 * width or width > 3 * h2:
            continue

        cost = width * h2

        if best is None or cost < best[0]:
            best = (cost, width, h2, place)

        if width * width > area * 4:
            break

    return best


def simplify(pos, attrs, idx, ratio, error):
    if ratio >= 1.0:
        return idx.copy(), 0.0

    weights = np.ones(attrs.shape[1], np.float32)
    out = np.zeros(len(idx), np.uint32)
    result = ctypes.c_float(0)
    target = int(len(idx) * ratio) // 3 * 3
    n = LIB.meshopt_simplifyWithAttributes(
        ptr(out, U32P), ptr(idx, U32P), len(idx), ptr(pos, F32P), len(pos), 12,
        ptr(attrs, F32P), attrs.shape[1] * 4, ptr(weights, F32P), attrs.shape[1],
        None, target, ctypes.c_float(error), LOCK_BORDER | ERROR_ABSOLUTE, ctypes.pointer(result),
    )

    return out[:n].copy(), float(result.value)


def cache(idx, nverts):
    out = np.zeros(len(idx), np.uint32)
    LIB.meshopt_optimizeVertexCache(ptr(out, U32P), ptr(idx, U32P), len(idx), nverts)

    return out


def gather(entries):
    pos, nrm, uv, mat, keep, tris, road = [], [], [], [], [], [], []
    base = 0

    for pi, sel in entries:
        p = PARTS[pi]
        t = p["idx"][sel]
        used, inv = np.unique(t.reshape(-1), return_inverse=True)
        pos.append(p["pos"][used])
        nrm.append(p["nrm"][used])
        road.append(p["road"][used] if p["road"] is not None else np.zeros(len(used), np.float32))
        uv.append(p["uv"][used])
        mat.append(np.full(len(used), p["mat"], np.int32))
        keep.append(np.full(len(used), bool(p["flags"] & KEEP)))
        tris.append(inv.reshape(-1, 3).astype(np.uint32) + base)
        base += len(used)

    return {
        "pos": np.ascontiguousarray(np.concatenate(pos), np.float32),
        "nrm": np.ascontiguousarray(np.concatenate(nrm), np.float32),
        "uv": np.ascontiguousarray(np.concatenate(uv), np.float32),
        "mat": np.concatenate(mat),
        "keep": np.concatenate(keep),
        "road": np.ascontiguousarray(np.concatenate(road), np.float32),
        "tris": np.concatenate(tris),
    }


def lodsets(m, levels=LODS, uv_weight=UV_WEIGHT, nrm_weight=NRM_WEIGHT):
    tri_keep = m["keep"][m["tris"][:, 0]]
    fixed = m["tris"][tri_keep].reshape(-1)
    free = np.ascontiguousarray(m["tris"][~tri_keep].reshape(-1), np.uint32)
    attrs = np.ascontiguousarray(np.hstack([m["nrm"] * nrm_weight, m["uv"] * uv_weight, m["road"][:, None] * ROAD_WEIGHT]), np.float32)
    out = []

    for level, (ratio, error) in enumerate(levels):
        idx, err = simplify(m["pos"], attrs, free, ratio, error) if len(free) else (free, 0.0)
        hold = fixed

        if level == len(levels) - 1 and len(fixed):
            hold, held = simplify(m["pos"], attrs, np.ascontiguousarray(fixed, np.uint32), 0.25, error)
            err = max(err, held)

        idx = np.concatenate([idx, hold]).astype(np.uint32)
        out.append((cache(np.ascontiguousarray(idx), len(m["pos"])), err))

    return out


def split(m, idx, uv, texture):
    parts = []
    tris = idx.reshape(-1, 3)
    start = 0

    while start < len(tris):
        end = len(tris)

        while True:
            used = np.unique(tris[start:end].reshape(-1))

            if len(used) <= 65535:
                break

            end = start + (end - start) // 2

        remap = np.full(len(m["pos"]), -1, np.int64)
        remap[used] = np.arange(len(used))
        parts.append({
            "texture": texture,
            "pos": m["pos"][used],
            "nrm": m["nrm"][used],
            "uv": uv[used],
            "idx": remap[tris[start:end]].astype(np.uint16),
            "mask": np.round(m["road"][used] * 255).astype(np.uint8),
        })
        start = end

    return parts


def ranges(idx):
    tris = idx.reshape(-1, 3)
    out = []
    start = 0

    while start < len(tris):
        end = len(tris)

        while len(np.unique(tris[start:end].reshape(-1))) > 65535:
            end = start + (end - start) // 2

        out.append(tris[start:end].reshape(-1))
        start = end

    return out


def first_level(sphere, errors):
    if len(ROUTE) == 0:
        return 0

    d = float(np.sqrt(((ROUTE - np.array([sphere[0], sphere[2]])) ** 2).sum(1)).min()) - sphere[3] - args.reach
    d = max(d, 1.0)
    level = 0

    while level + 1 < len(errors) and errors[level + 1] / (d * args.pixel) <= 1.5 * 0.85:
        level += 1

    return level


def pool(m, uv, texture, sets, first):
    kept = [idx if level >= first else np.zeros(0, np.uint32) for level, (idx, _) in enumerate(sets)]
    joined = np.ascontiguousarray(np.concatenate(kept), np.uint32)
    remap = np.zeros(len(m["pos"]), np.uint32)
    unique = LIB.meshopt_optimizeVertexFetchRemap(ptr(remap, U32P), ptr(joined, U32P), len(joined), len(m["pos"]))
    used = remap != 0xFFFFFFFF
    order = np.zeros(unique, np.int64)
    order[remap[used]] = np.nonzero(used)[0]

    return {
        "texture": texture,
        "pos": m["pos"][order],
        "nrm": m["nrm"][order],
        "uv": uv[order],
        "mask": np.where(np.isin(m["mat"][order], args.plain) & (m["road"][order] <= 0), 1, np.round(m["road"][order] * 255)).astype(np.uint8),
        "levels": [ranges(remap[idx].astype(np.uint32)) if level >= first else [] for level, idx in enumerate(kept)],
    }


def pushpull(rgb, w):
    if min(w.shape) <= 1 or w.all():
        return np.clip(rgb, 0, 255).astype(np.uint8)

    h2, w2 = (w.shape[0] + 1) // 2 * 2, (w.shape[1] + 1) // 2 * 2
    pc = np.zeros((h2, w2, 3), np.float32)
    pw = np.zeros((h2, w2), np.float32)
    pc[: w.shape[0], : w.shape[1]] = rgb * w[..., None]
    pw[: w.shape[0], : w.shape[1]] = w
    sc = pc.reshape(h2 // 2, 2, w2 // 2, 2, 3).sum((1, 3))
    sw = pw.reshape(h2 // 2, 2, w2 // 2, 2).sum((1, 3))
    small = pushpull(sc / np.maximum(sw, 1e-6)[..., None], np.minimum(sw, 1)).astype(np.float32)
    up = np.repeat(np.repeat(small, 2, 0), 2, 1)[: w.shape[0], : w.shape[1]]
    out = np.where(w[..., None] > 0, rgb, up)

    return np.clip(out, 0, 255).astype(np.uint8)


def bake(m, scale):
    label = islands(m["tris"].astype(np.int64), len(m["pos"]))
    roots, inv = np.unique(label, return_inverse=True)
    inv = inv.reshape(-1)
    k = len(roots)
    mats = np.zeros(k, np.int32)
    mats[inv] = m["mat"]

    while True:
        lo = np.full((k, 2), np.inf)
        hi = np.full((k, 2), -np.inf)
        px = np.empty_like(m["uv"], dtype=np.float64)

        for t, src in enumerate(SOURCES):
            sel = m["mat"] == t
            px[sel] = m["uv"][sel] * np.array(src.size) * (scale / args.scale)

        np.minimum.at(lo, inv, px)
        np.maximum.at(hi, inv, px)
        x0 = np.floor(lo).astype(np.int64) - PAD
        x1 = np.ceil(hi).astype(np.int64) + PAD
        sizes = x1 - x0
        found = packpage(sizes)

        if found is not None and max(found[1], found[2]) <= args.page:
            break

        scale *= 0.75

    _, width, height, place = found
    page = Image.new("RGB", (width, height), (96, 100, 90))
    scaled = {}

    for i in range(k):
        t = int(mats[i])

        if (t, scale) not in scaled:
            scaled[(t, scale)] = SOURCES[t] if abs(scale - args.scale) < 1e-6 else SOURCES[t].resize((max(1, int(SOURCES[t].size[0] * scale / args.scale)), max(1, int(SOURCES[t].size[1] * scale / args.scale))), Image.BOX)

        page.paste(scaled[(t, scale)].crop((int(x0[i, 0]), int(x0[i, 1]), int(x1[i, 0]), int(x1[i, 1]))), (int(place[i, 0]), int(place[i, 1])))

    covered = np.zeros((height, width), bool)

    for i in range(k):
        covered[int(place[i, 1]) : int(place[i, 1] + sizes[i, 1]), int(place[i, 0]) : int(place[i, 0] + sizes[i, 0])] = True

    page = Image.fromarray(pushpull(np.asarray(page, np.float32), covered.astype(np.float32)))
    uv = (px - x0[inv] + place[inv]) / np.array([width, height])
    fill = float((sizes[:, 0] * sizes[:, 1]).sum()) / (width * height)

    return page, uv.astype(np.float32), fill, k


def work(job):
    cell, entries_page, entries_tile = job
    result = {"cell": cell, "lods": [[] for _ in LODS], "errors": [0.0 for _ in LODS], "page": None, "tile": []}
    allpos = []

    sets = []

    if entries_page:
        m = gather(entries_page)
        lo, hi = m["pos"].min(0), m["pos"].max(0)
        near = len(ROUTE) == 0 or bool(np.any((ROUTE[:, 0] > lo[0] - 15) & (ROUTE[:, 0] < hi[0] + 15) & (ROUTE[:, 1] > lo[2] - 15) & (ROUTE[:, 1] < hi[2] + 15)))
        page, uv, fill, count = bake(m, args.scale if near else min(args.far, args.scale))
        result["page"] = page
        result["fill"] = fill
        result["islands"] = count

        sets.append((m, uv, -1, lodsets(m)))
        allpos.append(m["pos"])

    for tex, entries in entries_tile.items():
        m = gather(entries)
        sets.append((m, m["uv"], tex, lodsets(m, TILE_LODS, 0.0, 0.1)))
        allpos.append(m["pos"])

    pts = np.concatenate(allpos)
    lo, hi = pts.min(0), pts.max(0)
    centre = (lo + hi) / 2
    result["sphere"] = (*centre.tolist(), float(np.linalg.norm(pts - centre, axis=1).max()))

    for m, uv, tex, lods in sets:
        for level, (idx, err) in enumerate(lods):
            result["errors"][level] = max(result["errors"][level], err)

    first = 0 if args.legacy else first_level(result["sphere"], result["errors"])
    result["first"] = first
    result["groups"] = []

    for m, uv, tex, lods in sets:
        if args.legacy:
            for level, (idx, err) in enumerate(lods):
                result["lods"][level].extend(split(m, idx, uv, tex))
        else:
            result["groups"].append(pool(m, uv, tex, lods, first))

    return result


def main():
    global ROUTE

    textures = load()

    if args.route:
        ROUTE = np.array(json.loads(Path(args.route).read_text())["points"], np.float64)[:, :2]
    normals()

    for path in textures:
        im = Image.open(path).convert("RGB")

        if args.scale != 1.0:
            im = im.resize((max(1, int(im.size[0] * args.scale)), max(1, int(im.size[1] * args.scale))), Image.BOX)

        SOURCES.append(im)

    lo = np.min([p["pos"].min(0) for p in PARTS], axis=0)
    cells = {}

    for pi, p in enumerate(PARTS):
        c = p["pos"][p["idx"]].mean(axis=1)
        coarse = p["flags"] & TILE and not p["flags"] & KEEP
        size = args.cell * (TILE_CELL if coarse else 1)
        gx = np.floor((c[:, 0] - lo[0]) / size).astype(np.int64)
        gz = np.floor((c[:, 2] - lo[2]) / size).astype(np.int64)
        key = gx * 4096 + gz + (1 << 40 if coarse else 0)

        for k in np.unique(key):
            sel = np.nonzero(key == k)[0]
            slot = cells.setdefault(int(k), ([], {}))

            if p["flags"] & TILE:
                slot[1].setdefault(p["mat"], []).append((pi, sel))
            else:
                slot[0].append((pi, sel))

    jobs = [(k, v[0], v[1]) for k, v in sorted(cells.items())]

    with multiprocessing.get_context("fork").Pool(args.jobs) as pool:
        results = pool.map(work, jobs, chunksize=1)

    tile_slots = sorted({t for r in results for lod in r["lods"] for part in lod if part["texture"] >= 0 for t in [part["texture"]]} | {g["texture"] for r in results for g in r["groups"] if g["texture"] >= 0})
    images = []
    tile_index = {}

    for t in tile_slots:
        tile_index[t] = len(images)
        images.append(Image.open(textures[t]).convert("RGB"))

    page_index = {}

    for r in results:
        if r["page"] is not None:
            page_index[r["cell"]] = len(images)
            images.append(r["page"])

    chunks = []
    total = [0 for _ in LODS]

    for r in results:
        for level, lod in enumerate(r["lods"]):
            for part in lod:
                part["texture"] = page_index[r["cell"]] if part["texture"] < 0 else tile_index[part["texture"]]
                total[level] += len(part["idx"])

        for g in r["groups"]:
            g["texture"] = page_index[r["cell"]] if g["texture"] < 0 else tile_index[g["texture"]]

            for level, parts in enumerate(g["levels"]):
                total[level] += sum(len(p) for p in parts)

        chunks.append({"sphere": r["sphere"], "lods": r["lods"], "errors": r["errors"], "groups": r["groups"], "first": r["first"]})
        if os.environ.get("VERBOSE"): print(r["cell"], [sum(len(p["idx"]) for p in lod) for lod in r["lods"]], round(r.get("fill", 0), 2), r.get("islands"))

    os.makedirs(args.out, exist_ok=True)
    pack.write_textures(args.out, images, etc=not args.noetc, etc_half=args.etc_half)
    write = pack.write_track if args.legacy else pack.write_track_packed
    size = write(os.path.join(args.out, "track.bin"), len(images), chunks)
    firsts = np.bincount([c["first"] for c in chunks], minlength=len(LODS)).tolist()
    print("first lod histogram", firsts)
    pixels = sum(im.size[0] * im.size[1] for im in images)
    fills = [r["fill"] for r in results if "fill" in r]
    print(f"chunks {len(chunks)} textures {len(images)} pixels {pixels / 1e6:.1f}M fill {np.mean(fills):.2f} tris {total} track.bin {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
