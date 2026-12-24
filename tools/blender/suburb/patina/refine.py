import json
import os
import sys

import numpy as np

import core
import field
import marks
import planes
import tone
from kits import BUILDINGS, conf

ORDER = ("", ".lod1", ".lod2", ".lod3", ".lod4", ".lod5", ".lod6", ".lod7", ".lod")


def setup(m, r, cell, limit, scene, layers, cfg, level):
    squash = cfg["squash"] if abs(r.normal[1]) < 0.6 else 1.0

    if planes.outline(m, r, squash) is None:
        return None

    pts, tri = planes.mesh(r)

    if tri is None or abs(planes.area2(pts, tri) / planes.GRID ** 2 / squash / 2 / r.area - 1) > 0.01 and abs(planes.area2(pts, tri) / planes.GRID ** 2 / squash / r.area - 1) > 0.01:
        return None

    lo = r.pts.min(0) / r.scale
    hi = r.pts.max(0) / r.scale
    span = np.maximum(hi - lo, 1e-4)
    cu = max(cell, span.max() / limit)
    r.cell = np.minimum(np.array([cu, cu]), span / 2)
    dims = np.maximum(np.ceil(span / r.cell - 1e-6).astype(int), 2)
    r.cell = span / dims
    r.lo = lo
    r.dims = dims
    gu, gv = np.meshgrid((np.arange(dims[0]) + 0.5) * r.cell[0] + lo[0], (np.arange(dims[1]) + 0.5) * r.cell[1] + lo[1])
    r.which, r.bary = core.raster(np.arange(len(r.polys) * 3).reshape(-1, 3), ((r.polys.reshape(-1, 2) / r.scale) - lo) / r.cell, dims[0], dims[1])
    r.mask = r.which >= 0

    if not r.mask.any():
        return None

    r.off = np.zeros(r.mask.shape)
    raw = np.array([r.known[tuple(k)] @ r.normal for k in r.polys.reshape(-1, 2)]).reshape(-1, 3)
    r.off[r.mask] = (raw[r.which[r.mask]] * r.bary[r.mask]).sum(1)
    mean = r.off[r.mask].mean()
    r.off[~r.mask] = mean
    p = (gu + r.origin[0])[..., None] * r.t + (gv + r.origin[1])[..., None] * r.b + r.off[..., None] * r.normal
    r.goal, ledge, vis = field.shade(r, r.mask, p, scene, layers, cfg, float(r.cell.mean()))
    r.marks = marks.plan(r, r.mask, p, ledge, vis, cfg, level)
    r.spot = None
    r.torn = False
    r.skirt = False
    r.extra = np.zeros((0, 2), np.int64)
    r.tri, r.all = tri, pts

    return r


def solve(r):
    xy = (r.all / r.scale - r.lo) / r.cell
    which, bary = core.raster(r.tri, xy, r.dims[0], r.dims[1])
    good = (which >= 0) & r.mask
    ids = r.tri[which[good]]
    w = bary[good].astype(np.float64)
    want = r.goal[good]
    n = len(r.all)
    ix = np.clip(xy[:, 0].astype(int), 0, r.dims[0] - 1)
    iy = np.clip(xy[:, 1].astype(int), 0, r.dims[1] - 1)
    near = r.goal[iy, ix].copy()
    lost = ~r.mask[iy, ix]

    if lost.any() and good.any():
        near[lost] = want.mean(0)

    col = near

    if len(w):
        a = np.zeros((n, n))
        rhs = np.zeros((n, 3))

        for i in range(3):
            np.add.at(rhs, ids[:, i], w[:, i:i + 1] * want)

            for j in range(3):
                np.add.at(a, (ids[:, i], ids[:, j]), w[:, i] * w[:, j])

        low = r.skirt & (xy[:, 1] < 0.32 / r.cell[1])
        near[low] = near[low] * 0.4 + r.goal[:max(2, int(0.3 / r.cell[1]))][r.mask[:max(2, int(0.3 / r.cell[1]))]].mean(0) * 0.6 if low.any() else near[low]
        hold = 0.05 + np.where(low, 3.0, 0.02) * np.diag(a)
        a[np.arange(n), np.arange(n)] += hold
        col = np.linalg.solve(a, rhs + near * hold[:, None])

    r.col = np.clip(col, 0.012, 1)
    fit = (r.col[ids] * w[..., None]).sum(1)
    e = ((np.sqrt(np.maximum(fit, 1e-4)) - np.sqrt(np.maximum(want, 1e-4))) ** 2).sum(1)
    r.err = np.zeros(r.mask.shape)
    r.err[good] = e
    r.face = np.where(good, which, -1)


def candidates(r):
    good = r.face >= 0

    if not good.any():
        return []

    f = r.face[good]
    e = r.err[good]
    cells = np.argwhere(good)
    total = np.bincount(f, e, len(r.tri)) * r.cell.prod()
    order = np.argsort(-e)
    seen = np.full(len(r.tri), -1)
    fo = f[order]
    uniq, first = np.unique(fo, return_index=True)
    seen[uniq] = order[first]
    out = []

    for t in uniq:
        if total[t] < 1e-7:
            continue

        y, x = cells[seen[t]]
        q = np.round(((np.array([x, y]) + 0.5) * r.cell + r.lo) * r.scale).astype(np.int64)
        tri = r.all[r.tri[t]].astype(float) / r.scale

        if np.hypot(*((tri - q / r.scale).T)).min() < r.cell.max() * 1.1:
            continue

        out.append((total[t], q))

    return out


def attach(r, picked):
    old = r.pts, r.segs, r.all, r.tri
    q = [np.round(k.pts * r.scale).astype(np.int64) for k in picked]
    both = np.concatenate([r.pts, *q])
    uniq, back = np.unique(both, axis=0, return_inverse=True)
    back = back.ravel()
    order = [back[r.segs]]
    count = len(r.pts)

    for k in picked:
        order.append(back[np.array(k.segs) + count])
        count += len(k.pts)

    order = np.unique(np.sort(np.concatenate(order), 1), axis=0)
    r.pts, r.segs = uniq, order[order[:, 0] != order[:, 1]]
    r.all, r.tri = planes.mesh(r, r.extra) if len(r.extra) else planes.mesh(r)

    if r.tri is None:
        r.pts, r.segs, r.all, r.tri = old

        if len(picked) == 1:
            return 0

        half = len(picked) // 2

        return attach(r, picked[:half]) + attach(r, picked[half:])

    r.spot = r.spot or {}

    for k, pts in zip(picked, q):
        for v, t, b in zip(pts, k.tone, k.blend):
            if b > 0:
                r.spot[tuple(v)] = (t, b)

    return len(r.tri) - len(old[3])


def even(found, tones):
    if not tones:
        for layer in (2, 4, 10, 26):
            some = [r for r in found if r.layer == layer and abs(r.normal[1]) < 0.6]

            if some:
                w = np.array([r.area for r in some])
                c = np.array([r.rgb for r in some])
                mid = c[np.argsort(c.mean(1))][np.searchsorted(np.cumsum(w[np.argsort(c.mean(1))]), w.sum() / 2)]
                near = np.abs(c - mid).max(1) < 0.2
                tones[layer] = np.average(c[near], axis=0, weights=w[near])

    for r in found:
        want = tones.get(2 if r.layer == 18 else r.layer)

        if want is not None and abs(r.normal[1]) < 0.6 and np.abs(r.rgb - want).max() < 0.24:
            r.rgb = r.rgb * 0.15 + want * 0.85


def front(r):
    return 1.7 if r.normal[2] > 0.7 else 0.7 if r.normal[2] < -0.7 else 1.0


def skirt(rs, budget, cfg):
    spent = 0

    for r in sorted(rs, key=lambda r: -r.area):
        if r.layer not in (2, 4, 10, 26, 8, 34) or abs(r.normal[1]) > 0.3:
            continue

        foot = r.lo[1] + r.origin[1] * 1.0
        high = r.dims[1] * r.cell[1]
        wide = r.dims[0] * r.cell[0]

        if foot > 0.45 or high < 1.1 or wide < 0.5:
            continue

        row = min(int((0.62 - max(foot, 0)) / r.cell[1]), r.dims[1] - 2)
        count = max(2, int(np.ceil(wide / 1.8)) + 1)
        xs = np.unique(np.linspace(1, r.dims[0] - 2, count).astype(int))
        xs = [x for x in xs if r.mask[row - 1:row + 2, max(x - 1, 0):x + 2].all()]

        if not xs or spent + 2 * len(xs) > budget * 0.6:
            continue

        new = np.array([np.round(((np.array([x, row]) + 0.5) * r.cell + r.lo) * r.scale) for x in xs]).astype(np.int64)
        pts, tri = planes.mesh(r, new)

        if tri is None:
            continue

        spent += len(tri) - len(r.tri)
        r.extra, r.all, r.tri = np.unique(new, axis=0), pts, tri
        r.skirt = True

    return spent


def stamp(rs, budget, cfg):
    marks.settle(rs, budget * cfg["spend"], front)
    grown = 0
    count = 0

    for r in rs:
        if r.picked and grown < budget * 0.95:
            grown += attach(r, r.picked)
            count += len(r.picked)

    return grown, count


def refine(rs, budget, cfg):
    for r in rs:
        solve(r)

    left = budget
    rounds = 14

    for i in range(rounds):
        if left < 2:
            break

        pool = []

        for k, r in enumerate(rs):
            for e, q in candidates(r):
                pool.append((e, k, q))

        pool.sort(key=lambda c: -c[0])
        share = max(1, int(np.ceil(left / 2 * (0.22 if i < rounds - 1 else 1))))
        by = {}

        for e, k, q in pool[:share]:
            by.setdefault(k, []).append(q)

        if not by:
            break

        for k, new in by.items():
            r = rs[k]
            old = len(r.tri)
            extra = np.unique(np.concatenate([r.extra, np.array(new)]), axis=0)
            pts, tri = planes.mesh(r, extra)

            if tri is None or len(tri) - old > left:
                continue

            r.extra, r.all, r.tri = extra, pts, tri
            left -= len(tri) - old
            solve(r)

    return left


def rebuild(m, rs):
    drop = np.zeros(len(m["tri"]), bool)

    for r in rs:
        drop[r.faces] = True

    p, n, uv, rgb, layer, ao, tri = [m["p"]], [m["n"]], [m["uv"]], [m["rgb"]], [m["layer"]], [m["ao"]], [m["tri"][~drop]]
    count = len(m["p"])

    for r in rs:
        q = r.all / r.scale + r.origin
        cell = (r.all / r.scale - r.lo) / r.cell
        ix = np.clip(cell[:, 0].astype(int), 0, r.dims[0] - 1)
        iy = np.clip(cell[:, 1].astype(int), 0, r.dims[1] - 1)
        at = q[:, :1] * r.t + q[:, 1:] * r.b + r.off[iy, ix][:, None] * r.normal

        for i, k in enumerate(r.all):
            v = r.known.get(tuple(k))

            if v is not None:
                at[i] = v

        k = len(q)
        p.append(at)
        n.append(np.broadcast_to(r.normal, (k, 3)))

        if m["uv"] is not None:
            uv.append(q[:, :1] * r.fit[0] + q[:, 1:] * r.fit[1] + r.fit[2])

        col = r.col.copy()

        if r.spot:
            for i, v in enumerate(r.all):
                got = r.spot.get(tuple(v))

                if got is not None:
                    shade = min(1.0, col[i].mean() / max(r.rgb.mean(), 0.02))
                    col[i] += (got[0] * shade - col[i]) * got[1]

        rgb.append(col)
        layer.append(np.full(k, r.layer))
        ao.append(np.full(k, 0xf0, np.uint8))
        order = r.tri.copy()
        a, b, c = (at[order[:, j]] for j in range(3))
        wrong = (np.cross(b - a, c - a) @ r.normal) < 0
        order[wrong] = order[wrong][:, ::-1]
        tri.append(order + count)
        count += k

    m["p"] = np.concatenate(p)
    m["n"] = np.concatenate(n)
    m["uv"] = np.concatenate(uv) if m["uv"] is not None else None
    m["rgb"] = np.concatenate(rgb)
    m["layer"] = np.concatenate(layer)
    m["ao"] = np.concatenate(ao)
    m["tri"] = np.concatenate(tri)


def held(m, whole):
    p = m["p"][m["tri"]].reshape(-1, 3)
    keep = []

    for axis in range(3):
        if p[:, axis].min() - whole[0][axis] > 0.0004:
            keep.append(int(m["p"][:, axis].argmin()))

        if whole[1][axis] - p[:, axis].max() > 0.0004:
            keep.append(int(m["p"][:, axis].argmax()))

    return np.array(sorted(set(keep)), np.int64)


def run(name, src, dst):
    cfg = conf(name)
    base = core.load(os.path.join(src, name + ".glb"))
    scene = core.Scene(base["p"], base["tri"])
    layers = base["layer"][base["tri"][:, 0]]

    cfg["floor"] = float(base["p"][:, 1].min()) if name not in BUILDINGS else 0.0
    tones = {}

    for level, suffix in enumerate(ORDER):
        path = os.path.join(src, name + suffix + ".glb")

        if not os.path.exists(path):
            continue

        m = core.load(path)
        before = len(m["tri"])
        verts = len(m["p"])
        low, high = m["p"][m["tri"]].reshape(-1, 3).min(0), m["p"][m["tri"]].reshape(-1, 3).max(0)
        turned = hidden = 0
        whole = m["p"].min(0), m["p"].max(0)

        for extra, most in ((9999, 9999), (12, 9999), (4, 9999), (0, 9999), (0, 80), (0, 40), (0, 20), (0, 8), (0, 0)):
            m = core.load(path)
            turned = planes.orient(m, extra, most) if name in BUILDINGS else 0
            hidden = planes.cull(m)

            if len(m["tri"]) <= before:
                break

        if name not in BUILDINGS:
            tone.tone(name, m, cfg)

        found = planes.regions(m, cfg["area"], cfg["loose"], name in BUILDINGS)
        rs = []
        even(found, tones)

        for r in found:
            if r.layer not in cfg["layers"] and not (r.layer == 18 and r.rgb.mean() > 0.7):
                continue

            if setup(m, r, cfg["cell"], cfg["limit"], scene, layers, cfg, level) is not None:
                rs.append(r)

        now = len(m["tri"]) - sum(len(r.faces) for r in rs) + sum(len(r.tri) for r in rs)

        while now > before and rs:
            r = max(rs, key=lambda r: len(r.tri) - len(r.faces))
            now -= len(r.tri) - len(r.faces)
            rs.remove(r)

        now += skirt(rs, before - now, cfg) if name in BUILDINGS else 0
        grown, count = stamp(rs, before - now, cfg)
        now += grown
        left = refine(rs, before - now, cfg)
        rebuild(m, rs)
        m["hold"] = held(m, whole)
        v, t = core.save(m, os.path.join(dst, name + suffix + ".glb"))
        check = core.load(os.path.join(dst, name + suffix + ".glb"))
        gap = max(np.abs(check["p"].min(0) - low).max(), np.abs(check["p"].max(0) - high).max())
        assert t <= before, (name, suffix, t, before)
        print(f"{name + suffix:16} tri {before} -> {t} vert {verts} -> {v} turned {turned:.1f} hidden {hidden} regions {len(rs)} marks {count} cost {grown} spare {left} bounds {gap:.4f}", flush=True)


if __name__ == "__main__":
    os.makedirs(sys.argv[2], exist_ok=True)

    for name in sys.argv[3:]:
        run(name, sys.argv[1], sys.argv[2])

    sys.stdout.flush()
    os._exit(0)
