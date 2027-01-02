import ctypes
import os
import re
import shutil
import subprocess
import tempfile
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/blender/suburb"))

import numpy as np

import lean
import lodchain as L

PROPS = ROOT / "src/client/assets/props"
TABLE = Path(os.environ.get("BUDGET", ROOT / "src/client/propbudget.zig"))
FLOOR = 600
SHARES = (2, 1.5, 1, 0.5, 0.2)
GRID = 900
SLIDE = float(os.environ.get("SLIDE", "0.25"))
TRIES = ((0.25, 0.4), (0.05, 0.4), (1.0, 0.4), (0.25, 0.25), (0.05, 0.25), (0.25, 0))
KEEP = 0
SEEN = {}
FIRST = {"alpine/chalet": (18, 6, 16)}
URGENT = ()
HELD = 0
GENTLE = {"japan/barhut": ((-1.6, 1.3, 1.3), (1.6, 2.15, 1.47), 0.012)}


def limits():
    return {k: int(v) for k, v in re.findall(r'\.\{ "([^"]+)", (\d+) \}', TABLE.read_text())}


def directions():
    i = np.arange(64) + 0.5
    y = 1 - 1.45 * i / 64
    r = np.sqrt(np.maximum(0, 1 - y * y))
    a = i * 2.399963

    return np.stack([np.cos(a) * r, y, np.sin(a) * r], 1)


def seen(pos, tri):
    key = hash((pos.tobytes(), tri.tobytes()))

    if key not in SEEN:
        SEEN[key] = look(pos, tri)

    return SEEN[key]


def look(pos, tri):
    box = np.ptp(pos, 0).max()
    cell = box * 1.75 / GRID
    a, b, c = pos[tri[:, 0]], pos[tri[:, 1]], pos[tri[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    count = np.clip(np.ceil(area / (cell * cell) * 3.5), 4, 60000).astype(np.int64)
    owner = np.repeat(np.arange(len(tri)), count)
    rng = np.random.default_rng(1)
    u, v = rng.random(len(owner)), rng.random(len(owner))
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    points = a[owner] + (b - a)[owner] * u[:, None] + (c - a)[owner] * v[:, None]
    centre = (pos.min(0) + pos.max(0)) / 2
    points = points - centre
    visible = np.zeros(len(tri), bool)

    for d in directions():
        side = np.cross(d, [0, 1, 0] if abs(d[1]) < 0.95 else [1, 0, 0])
        side /= np.linalg.norm(side)
        up = np.cross(side, d)
        x = np.clip((points @ side / cell + GRID / 2).astype(np.int64), 0, GRID - 1)
        y = np.clip((points @ up / cell + GRID / 2).astype(np.int64), 0, GRID - 1)
        at = y * GRID + x
        depth = points @ d
        front = np.full(GRID * GRID, -np.inf)
        np.maximum.at(front, at, depth)
        visible[owner[depth >= front[at] - cell * 2.5]] = True

    return visible


def pieces(tri, count):
    label = np.arange(count)

    while True:
        before = label.copy()
        low = label[tri].min(1)

        for k in range(3):
            np.minimum.at(label, tri[:, k], low)

        label = label[label]

        if (label == before).all():
            break

    return np.unique(label, return_inverse=True)[1]


def pole(pos, nrm, uv, tri):
    used = np.unique(tri)
    p = pos[used].astype(np.float64)
    middle = (p.min(0) + p.max(0)) / 2
    axis = np.linalg.svd(p - p.mean(0), full_matrices=False)[2][0]
    ends = [p[(p - middle) @ axis < ((p - middle) @ axis).min() + 0.02], p[(p - middle) @ axis > ((p - middle) @ axis).max() - 0.02]]
    a, b = ends[0].mean(0), ends[1].mean(0)
    length = np.linalg.norm(b - a)

    if length < 0.3:
        return None

    axis = (b - a) / length
    off = (p - a) - ((p - a) @ axis)[:, None] * axis
    radius = np.median(np.linalg.norm(off, axis=1))

    if radius > 0.1 or radius < 0.004 or length < radius * 14 or np.mean(np.abs(np.linalg.norm(off, axis=1) / radius - 1) < 0.25) < 0.65:
        return None

    cross = np.linalg.svd(off - off.mean(0), full_matrices=False)[2][:2]
    spread = np.ptp(off @ cross.T, 0)
    face = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]]).astype(np.float64)
    area = np.linalg.norm(face, axis=1)
    if area.sum() / 2 < 4.4 * radius * length and spread.max() <= spread.min() * 1.35:
        return None

    half = np.array([np.clip(area.sum() / 16 / length, radius * 0.71, radius * 0.886)] * 2)

    if spread.max() > spread.min() * 1.35:
        half = spread / 2

        if not 0.8 < area.sum() / 2 / (spread.sum() * 2 * length + 2 * spread.prod()) < 1.25:
            return None

        middle = (off @ cross.T).min(0) + half
        a, b = a + middle @ cross, b + middle @ cross

    side = cross[0] - (cross[0] @ axis) * axis
    side /= np.linalg.norm(side)
    up = np.cross(axis, side)

    if (up @ cross[1]) ** 2 < 0.9:
        return None

    face /= np.maximum(area, 1e-12)[:, None]
    corners, normals, coords, source = [], [], [], []

    sides = [(side, up, *half, a, b), (up, -side, *half[::-1], a, b), (-side, -up, *half, a, b), (-up, side, *half[::-1], a, b)]

    if half.max() > 0.03:
        sides += [(axis, up, 0, half[1], b - side * half[0], b + side * half[0]), (-axis, up, 0, half[1], a - side * half[0], a + side * half[0])]

    for n, t, out, wide, first, last in sides:
        best = tri[np.argmax(area * np.clip(face @ n, 0, 1) ** 4)]
        e = np.stack([pos[best[1]] - pos[best[0]], pos[best[2]] - pos[best[0]]]).astype(np.float64)
        quad = [first + n * out - t * wide, first + n * out + t * wide, last + n * out + t * wide, last + n * out - t * wide]
        corners += quad
        normals += [n] * 4
        source += [best[0]] * 4

        if uv is not None:
            f = np.stack([uv[best[1]] - uv[best[0]], uv[best[2]] - uv[best[0]]]).astype(np.float64)
            low, high = uv[used].min(0), uv[used].max(0)
            coords += [np.clip(uv[best[0]] + (q - pos[best[0]]) @ np.linalg.pinv(e) @ f, low, high) for q in quad]

    return np.array(corners), np.array(normals), np.array(coords), np.array(source)


def extend(doc, blob, i, source, value, views, accessors, body):
    a = doc["accessors"][i]
    kind = L.TYPES[a["componentType"]]
    view = doc["bufferViews"][a["bufferView"]]
    wide = np.dtype(kind).itemsize * L.WIDTH[a["type"]]
    stride = view.get("byteStride", wide)
    start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    raw = np.frombuffer(blob, np.uint8)
    rows = raw[start + np.arange(a["count"])[:, None] * stride + np.arange(wide)[None]].copy().view(kind)
    more = rows[source].copy()

    if value is not None and len(source):
        scale = 1 if kind == np.float32 else np.iinfo(kind).max
        more[:, :value.shape[1]] = value if scale == 1 else np.round(np.clip(value, -1 if np.iinfo(kind).min < 0 else 0, 1) * scale)

    data = np.ascontiguousarray(np.concatenate([rows, more])).tobytes()
    accessors.append({**{k: v for k, v in a.items() if k not in ("byteOffset", "min", "max")}, "bufferView": len(views), "count": a["count"] + len(source)})
    views.append({"buffer": 0, "byteOffset": len(body), "byteLength": len(data)})
    body += L.pad(data)

    return len(accessors) - 1


def helper():
    source = Path(__file__).with_name("nearest.c")
    built = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / f"ironflare-nearest-{int(source.stat().st_mtime)}.so"

    if not built.exists():
        fresh = built.with_suffix(f".{os.getpid()}")
        subprocess.run(["cc", "-O3", "-ffast-math", "-shared", "-fPIC", "-o", fresh, source, "-lm"], check=True)
        fresh.rename(built)

    return ctypes.CDLL(str(built))


def reshade(doc, blob, parts, kept, error):
    lib = helper()
    views, accessors, body, meshes, out = [], list(doc["accessors"]), bytearray(), [], []
    at = 0

    for m in doc["meshes"]:
        prims = []

        for prim in m["primitives"]:
            pos, nrm, _, idx, _ = parts[at]
            tri = kept[at].reshape(-1, 3).astype(np.int64)
            at += 1
            own = L.accessor(doc, blob, prim["attributes"]["POSITION"]).astype(np.float32)
            shade = L.accessor(doc, blob, prim["attributes"]["NORMAL"]).astype(np.float32)[:, :3]
            face = np.cross(own[tri[:, 1]] - own[tri[:, 0]], own[tri[:, 2]] - own[tri[:, 0]])
            face /= np.maximum(np.linalg.norm(face, axis=1), 1e-12)[:, None]
            corner = own[tri]
            middle = corner.mean(1)

            def sample(points, toward):
                ask = np.ascontiguousarray(points.reshape(-1, 3), np.float32)
                toward = np.ascontiguousarray(toward, np.float32)
                found = np.zeros_like(ask)
                lib.nearest(L.ptr(pos, L.F32P), L.ptr(np.ascontiguousarray(nrm, np.float32), L.F32P), L.ptr(idx, L.U32P), len(idx) // 3, L.ptr(ask, L.F32P), L.ptr(toward, L.F32P), len(ask), ctypes.c_float(max(0.1, error * 4)), L.ptr(found, L.F32P))
                size = np.linalg.norm(found, axis=1)

                return np.where(size[:, None] > 0.2, found / np.maximum(size, 1e-9)[:, None], toward)

            facing = np.repeat(face, 3, axis=0)
            half = sample((corner + middle[:, None]) / 2, facing)
            core = np.repeat(sample(middle, face), 3, axis=0)
            found = half + (half - core) * ((half * core).sum(1) > 0.5)[:, None]
            found /= np.maximum(np.linalg.norm(found, axis=1), 1e-9)[:, None]
            found = np.where(((found * facing).sum(1) < 0.35)[:, None], facing, found)
            flat = tri.ravel()
            wrong = ((shade[flat] * found).sum(1) < 0.94) & (flat < len(pos))
            key = np.column_stack([flat[wrong], np.round(found[wrong] * 6).astype(np.int64)])
            group = np.unique(key, axis=0, return_inverse=True)[1].ravel() if wrong.any() else np.zeros(0, np.int64)
            count = group.max() + 1 if len(group) else 0
            value = np.zeros((count, 3))
            np.add.at(value, group, found[wrong])
            value /= np.maximum(np.linalg.norm(value, axis=1), 1e-9)[:, None]
            source = np.zeros(count, np.int64)
            source[group] = flat[wrong]
            flat = flat.copy()
            flat[wrong] = len(own) + group
            prims.append({**prim, "attributes": {name: extend(doc, blob, i, source, value if name == "NORMAL" else None, views, accessors, body) for name, i in prim["attributes"].items()}})
            out.append(np.ascontiguousarray(flat, np.uint32))

        meshes.append({**m, "primitives": prims})

    return {**doc, "meshes": meshes, "accessors": accessors, "bufferViews": views}, bytes(body), out


def poles(parts, doc, blob):
    views, accessors, body = [], list(doc["accessors"]), bytearray()
    done, sets, meshes = [], [], []
    made = 0
    at = 0

    for m in doc["meshes"]:
        prims = []

        for prim in m["primitives"]:
            pos, nrm, uv, idx, col = parts[at]
            at += 1
            tri = idx.reshape(-1, 3).astype(np.int64)
            weld = np.unique(np.round(pos, 4), axis=0, return_inverse=True)[1].ravel()
            label = pieces(weld[tri], weld.max() + 1)[weld[tri[:, 0]]]
            size = np.bincount(label)
            order = np.argsort(label, kind="stable")
            starts = np.cumsum(np.r_[0, size])
            keep = np.ones(len(tri), bool)
            fresh, count = [], len(pos)
            new = [[], [], [], []]

            for k in np.nonzero(size > 8)[0]:
                mine = order[starts[k]:starts[k + 1]]
                got = pole(pos, nrm, uv, tri[mine])

                if got is None:
                    continue

                keep[mine] = False
                quads = len(got[0]) // 4
                made += quads * 2

                for q in range(quads):
                    o = count + q * 4
                    fresh += [[o, o + 1, o + 2], [o, o + 2, o + 3]]

                count += quads * 4

                for store, value in zip(new, got):
                    store.append(value)

            fresh = np.array(fresh, np.int64).reshape(-1, 3)

            if len(fresh):
                P, N, U, S = [np.concatenate(v) for v in new]
                face = np.cross(P[fresh[:, 1] - len(pos)] - P[fresh[:, 0] - len(pos)], P[fresh[:, 2] - len(pos)] - P[fresh[:, 0] - len(pos)])
                wrong = (face * N[fresh[:, 0] - len(pos)]).sum(1) < 0
                fresh[wrong] = fresh[wrong][:, ::-1]
            else:
                P, N, U, S = np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 2)), np.zeros(0, np.int64)

            attributes = {name: extend(doc, blob, i, S, {"POSITION": P, "NORMAL": N, "TEXCOORD_0": U}.get(name), views, accessors, body) for name, i in prim["attributes"].items()}
            prims.append({**prim, "attributes": attributes})
            pos2 = np.concatenate([pos, P.astype(np.float32)])
            nrm2 = np.concatenate([nrm, N.astype(np.float32)])
            uv2 = None if uv is None else np.concatenate([uv, U.astype(np.float32)])
            done.append((np.ascontiguousarray(pos2), nrm2, uv2, np.ascontiguousarray(tri[keep].ravel(), np.uint32), np.concatenate([col, col[S]])))
            sets.append(np.ascontiguousarray(fresh.ravel(), np.uint32))

        meshes.append({**m, "primitives": prims})

    return {**doc, "meshes": meshes, "accessors": accessors, "bufferViews": views}, bytes(body), done, sets, made


def load(path):
    doc, blob = L.read(path)
    parts = []

    for m in doc["meshes"]:
        for prim in m["primitives"]:
            pos, nrm, uv, idx = lean.part(doc, blob, prim)
            at = prim["attributes"]
            col = L.accessor(doc, blob, at["COLOR_0"]) if "COLOR_0" in at else np.ones((len(pos), 4), np.float32)

            if col.shape[1] == 3:
                col = np.concatenate([col, np.ones((len(col), 1), np.float32)], 1)

            parts.append((pos, nrm, uv, idx, col))

    return doc, blob, parts


def sheets(pos, nrm):
    group = np.unique(np.round(pos, 4), axis=0, return_inverse=True)[1].ravel()
    order = np.argsort(group, kind="stable")
    g, n = group[order], nrm[order]
    paired = np.zeros(len(pos), bool)

    for step in range(1, min(12, len(pos))):
        twin = (g[step:] == g[:-step]) & ((n[step:] * n[:-step]).sum(1) < -0.9)
        paired[order[step:][twin]] = True
        paired[order[:-step][twin]] = True

    return np.ascontiguousarray(np.where(paired[:, None], pos + nrm * 0.0005, pos), np.float32)


def gentle(pos, idx, low, high):
    tri = idx.reshape(-1, 3).astype(np.int64)
    weld = np.unique(np.round(pos, 4), axis=0, return_inverse=True)[1].ravel()
    label = pieces(weld[tri], weld.max() + 1)[weld[tri[:, 0]]]
    out = np.zeros(label.max() + 1, bool)
    inside = ((pos[tri] >= low) & (pos[tri] <= high)).all((1, 2))
    np.logical_or.at(out, label, True)
    np.logical_and.at(out, label, inside)

    return out[label]


def prepare(parts, soft=None):
    everything = np.concatenate([p[0] for p in parts])
    offsets = np.cumsum([0] + [len(p[0]) for p in parts])
    tris = np.concatenate([p[3].reshape(-1, 3).astype(np.int64) + o for p, o in zip(parts, offsets)])
    keep = seen(everything.astype(np.float64), tris)
    extent = float(np.ptp(everything, 0).max())
    out = []
    at = 0

    for pos, nrm, uv, idx, col in parts:
        n = len(idx) // 3
        kept = np.ascontiguousarray(idx.reshape(-1, 3)[keep[at:at + n]].ravel(), np.uint32)
        at += n
        attrs, weights = [nrm], [0.03] * 3

        if uv is not None:
            t = idx.reshape(-1, 3)
            solid = np.linalg.norm(np.cross(pos[t[:, 1]] - pos[t[:, 0]], pos[t[:, 2]] - pos[t[:, 0]]), axis=1).sum()
            e, f = uv[t[:, 1]] - uv[t[:, 0]], uv[t[:, 2]] - uv[t[:, 0]]
            flat = np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]).sum()
            own = float(np.ptp(pos, 0).max())
            attrs.append(uv)
            weights += [SLIDE * np.sqrt(solid / max(flat, 1e-9)) / max(own, 1e-6)] * 2

        whole = [sheets(pos, nrm), np.ascontiguousarray(np.hstack(attrs), np.float32), np.array(weights, np.float32), kept, L.protect(pos, col)]

        if soft and len(kept):
            cloth = gentle(pos, kept, soft[0], soft[1])
            light = shrink((*whole[:3], np.ascontiguousarray(kept.reshape(-1, 3)[cloth].ravel(), np.uint32), whole[4]), soft[2], False)[0]
            whole[3] = np.ascontiguousarray(np.concatenate([kept.reshape(-1, 3)[~cloth].ravel(), light]), np.uint32)
            whole[4][np.unique(light)] = 1

        out.append(tuple(whole))

    return out, extent, int((~keep).sum())


def shrink(part, error, prune=True):
    pos, attrs, weights, idx, lock = part

    if len(idx) == 0:
        return idx, 0.0

    out = np.zeros(len(idx), np.uint32)
    result = ctypes.c_float(0)
    n = L.LIB.meshopt_simplifyWithAttributes(
        L.ptr(out, L.U32P), L.ptr(idx, L.U32P), len(idx), L.ptr(pos, L.F32P), len(pos), 12,
        L.ptr(attrs, L.F32P), attrs.shape[1] * 4, L.ptr(weights, L.F32P), len(weights), lock.ctypes.data,
        3, ctypes.c_float(error), L.ERROR_ABSOLUTE | (L.PRUNE if prune else 0) | L.PERMISSIVE, ctypes.pointer(result),
    )

    return out[:n].copy(), float(result.value)


def fit(parts, extent, limit, prune=True):
    low, high = 0.0, extent
    best = None

    for _ in range(22):
        mid = (low * high) ** 0.5 if low > 0 else high * 0.02
        done = [shrink(p, mid, prune) for p in parts]
        count = sum(len(i) for i, _ in done) // 3

        if count <= limit:
            if count > 0 and (best is None or count >= best[1]):
                best = ([i for i, _ in done], count, max(e for _, e in done))

            high = mid

            if count >= limit * 0.97:
                break
        else:
            low = mid

    return best


def simple(ready):
    sets, sizes, spans = [], [], []

    for pos, _, _, idx, _ in ready:
        tri = idx.reshape(-1, 3).astype(np.int64)

        if not len(tri):
            sets.append(np.zeros(0, int))
            continue

        weld = np.unique(np.round(pos, 4), axis=0, return_inverse=True)[1].ravel()
        label = pieces(weld[tri], weld.max() + 1)[weld[tri[:, 0]]]
        low = np.full((label.max() + 1, 3), np.inf)
        high = -low
        np.minimum.at(low, label, pos[tri].min(1))
        np.maximum.at(high, label, pos[tri].max(1))
        sets.append(label + len(sizes))
        sizes += np.bincount(label).tolist()
        spans += (high - low).max(1).tolist()

    sizes, spans = np.array(sizes), np.array(spans)

    return sets, sizes, spans


def split(ready, limit):
    sets, sizes, spans = simple(ready)
    fits = np.flatnonzero((sizes <= 24) & (spans >= 0.3))
    order = fits[np.argsort(-spans[fits] / sizes[fits], kind="stable")]
    rank = np.array([URGENT.index(k) if k in URGENT else 99 for k in sizes[order]])
    order = order[np.argsort(rank, kind="stable")]
    order = order[np.cumsum(sizes[order]) <= limit * KEEP]
    chosen = np.zeros(len(sizes), bool)
    chosen[order] = True
    rest, held = [], []

    for part, label in zip(ready, sets):
        tri = part[3].reshape(-1, 3)
        mine = chosen[label] if len(label) else np.zeros(0, bool)
        rest.append((*part[:3], np.ascontiguousarray(tri[~mine].ravel(), np.uint32), part[4]))
        held.append(np.ascontiguousarray(tri[mine].ravel(), np.uint32))

    return rest, held, int(sizes[chosen].sum())


def close(ready, extent, limit, share):
    global HELD

    if not KEEP or share < 1:
        return fit(ready, extent, limit)

    rest, held, count = split(ready, limit)
    HELD += count

    if not count:
        return fit(ready, extent, limit)

    found = fit(rest, extent, limit - count)

    return found and ([np.concatenate([a, b]) for a, b in zip(found[0], held)], found[1] + count, found[2])


def leafy(path):
    doc, _ = L.read(path)

    return all(m.get("alphaMode") == "MASK" for m in doc["materials"])


def one(path, plain):
    stem = path.name[:-4]
    lods = path.with_name(stem + ".lods")
    words = lods.read_text().split() if lods.exists() else []

    if "impostor" in words or ("foliage" in words and leafy(path)):
        return f"{path.parent.name}/{stem} plant, see trim.py"

    tag = ["foliage"] if "foliage" in words else []

    full = lean.tris(path)

    if full <= FLOOR:
        return f"{path.parent.name}/{stem} {full} under the floor"

    doc, blob, parts = load(path)

    if doc.get("images") or doc.get("extensionsRequired"):
        doc = {k: v for k, v in doc.items() if k not in ("images", "textures", "samplers", "extensionsRequired", "extensionsUsed")}
        doc["materials"] = [lean.plain(m) for m in doc.get("materials", [])]

    soft = GENTLE.get(f"{path.parent.name}/{stem[:-3]}")
    ready, extent, hidden = prepare(parts, soft)
    squared = None
    previous = full
    made = []

    for share in SHARES:
        limit = int(max(plain * share, FLOOR if share >= 1 else 12))

        if previous <= (limit if share >= 1 else limit * 1.15):
            continue

        found = close(ready, extent, limit, share)

        if share >= 1 and (found is None or found[2] > 0.012):
            if squared is None:
                sdoc, sblob, sparts, sets, number = poles(parts, doc, blob)
                squared = (prepare(sparts, soft)[0], sets, number, sdoc, sblob) if number else ()

            if squared and squared[2] <= limit * 0.75:
                rest = close(squared[0], extent, limit - squared[2], share)

                if rest:
                    found = ([np.concatenate([k, x]) for k, x in zip(rest[0], squared[1])], rest[1] + squared[2], rest[2], squared[3], squared[4])

        if found is None or found[1] > previous * (0.999 if share >= 1 else 0.85) or (share < 1 and found[2] > extent * 0.2):
            continue

        made.append(found)
        previous = found[1]

    for k in range(1, 6):
        path.with_name(f"{stem}.lod{k}.glb").unlink(missing_ok=True)

    errors = []

    for k, (kept, count, error, *own) in enumerate(made, 1):
        lean.save(path.with_name(f"{stem}.lod{k}.glb"), *reshade(*(own or (doc, blob)), parts, kept, error))
        errors.append(max(error, (errors[-1] * 1.15) if errors else 0.004))

    lods.write_text(" ".join(tag + [f"{e:.5f}" for e in errors] + ["exact", "lean"]) + "\n")

    return f"{path.parent.name}/{stem} plain {plain} full {full} hidden {hidden} -> " + " ".join(f"{c}@{e:.3f}" for (_, c, *_), e in zip(made, errors)) + (f" poles {squared[2]}" if squared else "")


def whole(path, plain):
    global SLIDE, KEEP, HELD, URGENT

    import closest
    import retexture

    lods = path.with_name(path.name[:-4] + ".lods")
    base = Path(os.environ.get("TRIES", Path.home() / ".cache/ironflare-tries"))
    base.mkdir(parents=True, exist_ok=True)
    made = []
    HELD = 0
    SEEN.clear()
    URGENT = FIRST.get(f"{path.parent.name}/{path.name[:-7]}", ())

    with tempfile.TemporaryDirectory(dir=base) as room:
        for slide, KEEP in TRIES:
            if KEEP < 0.4 and not HELD:
                continue

            own = Path(room) / f"{slide}{KEEP}" / path.parent.name / path.name
            own.parent.mkdir(parents=True)
            own.symlink_to(path)

            if lods.exists():
                shutil.copy(lods, own.with_name(lods.name))

            SLIDE = slide
            line = one(own, plain)

            if "->" not in line:
                return line

            retexture.one(own)
            steps = [q for k in range(1, 6) if (q := own.with_name(f"{own.name[:-4]}.lod{k}.glb")).exists()]
            made.append((steps, own.with_name(lods.name), closest.judge(path, steps) * (0.9 if KEEP else 1) if steps else np.zeros(0), line))

        size = min(len(m[0]) for m in made)
        picked = [int(np.argmin([m[2][k] for m in made])) for k in range(size)]
        first = made[picked[-1] if picked else 0]
        chosen = [made[picked[k]] if k < len(picked) else first for k in range(len(first[0]))]
        words = first[1].read_text().split()
        errors = [[w for w in m[1].read_text().split() if w[0].isdigit()] for m in chosen]
        rising = []

        for k, e in enumerate(errors):
            rising.append(max(float(e[k]), rising[-1] * 1.15 if rising else 0))

        for k in range(1, 6):
            path.with_name(f"{path.name[:-4]}.lod{k}.glb").unlink(missing_ok=True)

        for k, m in enumerate(chosen, 1):
            shutil.copy(m[0][k - 1], path.with_name(f"{path.name[:-4]}.lod{k}.glb"))

        lods.write_text(" ".join([w for w in words if w == "foliage"] + [f"{e:.5f}" for e in rising] + ["exact", "lean"]) + "\n")
        notes = f"held {HELD} " + " ".join(f"{TRIES[i][0]}+{TRIES[i][1]}:" + "/".join(f"{m[2][k] * 100:.1f}" for m in made) for k, i in enumerate(picked))

    return f"{first[3]} | picked {notes}"


def main():
    table = limits()
    jobs = []

    for name in sys.argv[1:]:
        for p in sorted(PROPS.glob(f"{name}.hd.glb" if "/" in name else f"{name}/*.hd.glb")):
            key = f"{p.parent.name}/{p.name[:-7]}"

            if key in table:
                jobs.append((p, table[key]))
            else:
                print("no limit known for", key)

    with ProcessPoolExecutor(int(os.environ.get("JOBS", "6"))) as pool:
        for line in pool.map(whole, *zip(*jobs)):
            print(line, flush=True)


if __name__ == "__main__":
    main()
