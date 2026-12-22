import numpy as np

from core import Scene, cdt, rays, sphere

GRID = 4096.0
DIRS = sphere(320)


def faces(m):
    a, b, c = (m["p"][m["tri"][:, k]] for k in range(3))
    n = np.cross(b - a, c - a)
    area = np.linalg.norm(n, axis=1)

    return n / np.maximum(area, 1e-12)[:, None], area / 2


def cull(m, spare=None):
    n, area = faces(m)
    scene = Scene(m["p"], m["tri"])
    corners = m["p"][m["tri"]]
    centre = corners.mean(1)
    seen = np.zeros(len(n))
    total = np.zeros(len(n))
    weights = [(1 / 3, 1 / 3, 1 / 3)]

    for near in (0.94, 0.75, 0.5):
        for k in range(3):
            w = [(1 - near) / 2] * 3
            w[k] = near
            weights.append(tuple(w))

    for w in weights:
        at = np.einsum("k,ikj->ij", np.array(w), corners)
        got = scene.seen(at + n * 0.0008, n, DIRS)
        seen = np.maximum(seen, got)
        total += got / len(weights)

    keep = ((total > 0.0022) | (seen > 0.012)) & (area > 1e-9)
    lo, hi = m["p"][m["tri"]].reshape(-1, 3).min(0), m["p"][m["tri"]].reshape(-1, 3).max(0)
    _, hit = scene.front(*rays(lo, hi, 200000, 11, -0.5, 0.9))
    keep |= np.bincount(hit[hit >= 0], minlength=len(keep)) > 2
    inside = corners[keep].reshape(-1, 3)

    for axis in range(3):
        for bound, fn in ((lo, np.min), (hi, np.max)):
            if abs(fn(inside[:, axis]) - bound[axis]) > 1e-5:
                hit = np.flatnonzero((np.abs(corners[:, :, axis] - bound[axis]) < 1e-5).any(1))
                keep[hit[:1]] = True

    m["tri"] = m["tri"][keep]

    return int((~keep).sum())


def orient(m, extra, most):
    n, area = faces(m)
    scene = Scene(m["p"], m["tri"])
    corners = m["p"][m["tri"]]
    front = np.zeros(len(n))
    back = np.zeros(len(n))
    covered = np.zeros(len(n))
    weights = [(1 / 3, 1 / 3, 1 / 3), (0.8, 0.1, 0.1), (0.1, 0.8, 0.1), (0.1, 0.1, 0.8)]

    for w in weights:
        at = np.einsum("k,ikj->ij", np.array(w), corners)
        front += scene.visible(at + n * 0.0015, n, DIRS, 60.0, 1.0) / 4
        back += scene.visible(at - n * 0.0015, -n, DIRS, 60.0, 1.0) / 4
        near, hit = scene.cast(at, n, 0.07, 0.0008)
        covered += ((hit >= 0) & ((n[np.maximum(hit, 0)] * n).sum(1) < -0.7)) / 4

    open_side = (covered < 0.6) & (area > 1e-5)
    turn = np.flatnonzero((front < 0.004) & (back > 0.06) & open_side)
    both = np.flatnonzero((front >= 0.004) & (back > 0.3) & open_side & (np.abs(n[:, 1]) < 0.7) & (area > 0.03) & np.isin(m["layer"][m["tri"][:, 0]], (2, 4, 10, 26, 8, 34)))
    both = both[np.argsort(-area[both] * back[both])][:extra]
    turn = turn[np.argsort(-area[turn] * back[turn])][:most]
    turn = np.concatenate([turn, both])

    if not len(turn):
        return 0.0

    old = m["tri"][turn].ravel()
    base = len(m["p"])

    for key in ("p", "n", "uv", "rgb", "layer", "ao"):
        if m[key] is not None:
            m[key] = np.concatenate([m[key], m[key][old]])

    m["n"][base:] *= -1
    lit = np.repeat(np.clip(np.round(back[turn] * 15), 5, 15).astype(int), 3)
    m["ao"][base:] = (lit << 4).astype(m["ao"].dtype)
    fresh = (np.arange(len(old)).reshape(-1, 3) + base)[:, ::-1]
    m["tri"] = np.concatenate([m["tri"], fresh])

    return float(area[turn].sum())


def basis(n):
    if abs(n[1]) > 0.999:
        t = np.array([1.0, 0, 0]) - n * n[0]
        t /= np.linalg.norm(t)
        b = np.cross(t, n) * np.sign(n[1])

        return t, b

    t = np.cross([0, 1.0, 0], n)
    t /= np.linalg.norm(t)

    return t, np.cross(n, t)


class Region:
    pass


def regions(m, area_min, loose, merge=False):
    n, area = faces(m)
    tri = m["tri"]
    flat = (m["n"][tri] * n[:, None]).sum(2).min(1) > 0.96
    layer = m["layer"][tri]
    ok = flat & (np.ptp(layer, axis=1) == 0) & (area > 1e-7)
    _, spot = np.unique(np.round(m["p"] / max(loose * 0.3, 0.0005)).astype(int), axis=0, return_inverse=True)
    spot = spot.ravel()[tri]
    touch = {}

    for f in np.flatnonzero(ok):
        for v in spot[f]:
            touch.setdefault(int(v), []).append(int(f))

    rgb = m["rgb"][tri].mean(1)
    chroma = rgb / np.maximum(rgb.sum(1, keepdims=True), 0.05)
    lum = rgb.sum(1) + 0.05
    left = ok.copy()
    out = []
    wall = merge & np.isin(layer[:, 0], (2, 4, 10, 26)) & (np.abs(n[:, 1]) < 0.6)

    for seed in np.argsort(-area):
        if not left[seed]:
            continue

        normal = n[seed]
        base = m["p"][tri[seed, 0]]
        t, b = basis(normal)
        fit = None

        if m["uv"] is not None:
            q = m["p"][tri[seed]]

            try:
                fit = np.linalg.solve(np.stack([q @ t, q @ b, np.ones(3)], 1), m["uv"][tri[seed]])
            except np.linalg.LinAlgError:
                left[seed] = False
                continue

        take = [int(seed)]
        left[seed] = False
        walk = [int(seed)]

        while walk:
            f = walk.pop()

            for v in spot[f]:
                for g in touch[int(v)]:
                    if not left[g] or layer[g, 0] != layer[seed, 0] or n[g] @ normal < 0.999:
                        continue

                    p = m["p"][tri[g]]

                    if np.abs((p - base) @ normal).max() > loose or np.abs(chroma[g] - chroma[seed]).max() > (0.09 if wall[seed] else 0.04):
                        continue

                    if np.abs(rgb[g] - rgb[seed]).max() > 0.34 if wall[seed] else not 0.5 < lum[g] / lum[seed] < 2:
                        continue

                    if fit is not None:
                        want = (p @ t)[:, None] * fit[0] + (p @ b)[:, None] * fit[1] + fit[2]

                        if np.abs(want - m["uv"][tri[g]]).max() > 0.03:
                            continue

                    left[g] = False
                    take.append(g)
                    walk.append(g)

        take = np.array(take)

        if area[take].sum() < (area_min * 0.1 if wall[seed] else area_min):
            continue

        r = Region()
        w = area[take]
        r.faces = take
        r.normal = normal
        r.t, r.b = t, b
        r.d = float(base @ normal)
        r.layer = int(layer[seed, 0])
        r.fit = fit
        r.area = w.sum()
        r.rgb = np.average(rgb[take], axis=0, weights=w)
        r.vis = np.average((m["ao"][tri[take]] >> 4).mean(1) / 15, weights=w)
        out.append(r)

    return out


def inside(q, tris):
    hit = np.zeros(len(q), bool)

    for i in range(0, len(tris), 256):
        t = tris[i:i + 256]
        a, b, c = t[:, 0][None], t[:, 1][None], t[:, 2][None]
        p = q[:, None]

        def side(o, e):
            return (e[..., 0] - o[..., 0]) * (p[..., 1] - o[..., 1]) - (e[..., 1] - o[..., 1]) * (p[..., 0] - o[..., 0])

        s0, s1, s2 = side(a, b), side(b, c), side(c, a)
        hit |= ((s0 >= 0) & (s1 >= 0) & (s2 >= 0)).any(1)

    return hit


def outline(m, r, squash):
    p = m["p"][m["tri"][r.faces]]
    uv = np.stack([p @ r.t, p @ r.b], 2)
    r.origin = np.round((uv.reshape(-1, 2).min(0) + uv.reshape(-1, 2).max(0)) / 2 * 64) / 64
    r.scale = np.array([GRID, GRID * squash])
    q = np.round((uv - r.origin) * r.scale).astype(np.int64)
    s = (q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0])
    q[s < 0] = q[s < 0][:, ::-1]
    q = q[s != 0]

    if not len(q):
        return None

    r.polys = q
    raw = m["p"][m["tri"][r.faces]].reshape(-1, 3)
    r.known = {tuple(k): v for k, v in zip(np.round((np.stack([raw @ r.t, raw @ r.b], 1) - r.origin) * r.scale).astype(np.int64), raw)}
    pts, idx = np.unique(q.reshape(-1, 2), axis=0, return_inverse=True)
    idx = idx.reshape(-1, 3)
    seg = np.concatenate([idx[:, [0, 1]], idx[:, [1, 2]], idx[:, [2, 0]]])
    seg = np.unique(np.sort(seg, 1), axis=0)
    seg = seg[seg[:, 0] != seg[:, 1]]

    for _ in range(3):
        a, b = pts[seg[:, 0]].astype(float), pts[seg[:, 1]].astype(float)
        e = b - a
        extra = []

        if len(seg) < 1500:
            for i in range(len(seg)):
                den = e[i, 0] * e[:, 1] - e[i, 1] * e[:, 0]
                ok = np.abs(den) > 1e-6
                with np.errstate(all="ignore"):
                    w = a - a[i]
                    s0 = (w[:, 0] * e[:, 1] - w[:, 1] * e[:, 0]) / den
                    s1 = (w[:, 0] * e[i, 1] - w[:, 1] * e[i, 0]) / den

                li = np.hypot(*e[i])
                lj = np.hypot(e[:, 0], e[:, 1])
                ok &= (s0 * li > 1.5) & ((1 - s0) * li > 1.5) & (s1 * lj > 1.5) & ((1 - s1) * lj > 1.5)

                for j in np.flatnonzero(ok):
                    extra.append(np.round(a[i] + e[i] * s0[j]))

        if extra:
            pts = np.unique(np.concatenate([pts, np.array(extra).astype(np.int64)]), axis=0)
            old_a, old_b = a.astype(np.int64), b.astype(np.int64)
            index = {tuple(v): i for i, v in enumerate(pts)}
            seg = np.array([[index[tuple(x)], index[tuple(y)]] for x, y in zip(old_a, old_b)])

        fresh = []

        for i, j in seg:
            o = pts[i].astype(float)
            v = pts[j] - o
            size = np.hypot(*v)
            w = pts - o
            along = (w @ v) / size
            off = np.abs(w[:, 0] * v[1] - w[:, 1] * v[0]) / size
            mid = np.flatnonzero((off < 1.3) & (along > 0.5) & (along < size - 0.5))
            chain = [i, *mid[np.argsort(along[mid])], j]
            fresh += list(zip(chain[:-1], chain[1:]))

        seg = np.unique(np.sort(np.array(fresh), 1), axis=0)

        if not extra:
            break

    a, b = pts[seg[:, 0]].astype(float), pts[seg[:, 1]].astype(float)
    e = b - a
    side = np.stack([-e[:, 1], e[:, 0]], 1) / np.maximum(np.hypot(e[:, 0], e[:, 1]), 1e-9)[:, None] * 4
    mid = (a + b) / 2
    left, right = inside(mid + side, q.astype(float)), inside(mid - side, q.astype(float))
    seg = seg[left != right]

    if len(seg) < 3:
        return None

    links = {}

    for i, j in seg:
        links.setdefault(int(i), set()).add(int(j))
        links.setdefault(int(j), set()).add(int(i))

    for v in list(links):
        if len(links[v]) != 2:
            continue

        i, j = links[v]
        x, y, z = pts[i].astype(float), pts[v].astype(float), pts[j].astype(float)
        cross = abs((y[0] - x[0]) * (z[1] - x[1]) - (y[1] - x[1]) * (z[0] - x[0])) / max(np.hypot(*(z - x)), 1e-9)

        if cross < 0.6 and (y - x) @ (z - y) > 0 and j not in links[i]:
            links[i].discard(v)
            links[j].discard(v)
            links[i].add(j)
            links[j].add(i)
            del links[v]

    ids = sorted(links)
    remap = {v: k for k, v in enumerate(ids)}
    r.pts = pts[ids]
    r.segs = np.array([[remap[i], remap[j]] for i in ids for j in links[i] if i < j])

    return r


def mesh(r, extra=None):
    pts = r.pts if extra is None or not len(extra) else np.concatenate([r.pts, extra])
    tri = cdt(pts, r.segs)

    if tri is None or not len(tri):
        return pts, None

    p = pts[tri].astype(float)
    polys = r.polys.astype(float)
    votes = np.zeros(len(tri), int)
    spots = ((1, 1, 1), (4, 1, 1), (1, 4, 1), (1, 1, 4))

    for w in spots:
        votes += inside((p * np.array(w, float)[None, :, None]).sum(1) / sum(w), polys)

    size = np.abs((p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1]) - (p[:, 1, 1] - p[:, 0, 1]) * (p[:, 2, 0] - p[:, 0, 0])) / 2 / (r.scale[0] * r.scale[1])

    if (((votes > 0) & (votes < 4)) & (size > 0.002)).any():
        r.torn = True
        return pts, None

    keep = tri[votes > 1]

    return pts, keep if len(keep) else None


def area2(pts, tri):
    p = pts[tri].astype(float)

    return np.abs((p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1]) - (p[:, 1, 1] - p[:, 0, 1]) * (p[:, 2, 0] - p[:, 0, 0])).sum()
