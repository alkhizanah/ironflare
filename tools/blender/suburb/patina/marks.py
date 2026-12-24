import numpy as np

from core import hash2


class Mark:
    def __init__(self, pts, segs, tone, blend, weight):
        self.pts = np.array(pts, float)
        self.segs = segs
        self.tone = np.array(tone, float)
        self.blend = np.array(blend, float)
        self.weight = weight


def rand(a, b, k):
    return float(hash2(a * 97 + 13, b * 89 + 5, 200 + k)[0])


def runs(row):
    edge = np.flatnonzero(np.diff(np.concatenate([[0], row.astype(int), [0]])))

    return list(zip(edge[::2], edge[1::2]))


def streak(x, top, wide, long, dark, tint, weight, cap=0.0):
    a = wide / 2
    k = 0.30 + 0.2 * rand(x, top, 3)
    c = (rand(x, top, 4) - 0.5) * a * 0.7
    pts = [(x - a, top), (x + c, top), (x + a, top), (x - a * 0.8, top - long * k), (x + c, top - long * k), (x + a * 0.8, top - long * k), (x + c, top - long)]
    segs = [(0, 3), (3, 6), (2, 5), (5, 6), (1, 4), (4, 6), (3, 4), (4, 5)]

    blend = [0, dark, 0, 0, dark * 0.6, 0, 0]

    if cap:
        pts.append((x + c, top + cap))
        segs += [(0, 7), (7, 2)]
        blend.append(0)

    return Mark(pts, segs, [tint] * len(pts), blend, weight)


def plan(r, mask, p, ledge, vis, cfg, level):
    n = r.normal

    if abs(n[1]) > 0.3 or not cfg["marks"] or level > cfg["marks"]:
        return []

    h, w = mask.shape
    s = cfg["size"]
    cu, cv = r.cell
    base = r.rgb
    soot = base * [0.33, 0.32, 0.30]
    rust = np.array([0.40, 0.215, 0.11]) * max(0.45, min(1, base.mean() * 1.5))
    out = []
    ox, oy = r.origin
    yb = p[..., 1]

    def at(ix, iy):
        return r.lo[0] + ix * cu, r.lo[1] + iy * cv

    for y in range(h):
        row = ledge[y] > 0
        above = ledge[y + 1] > 0 if y + 1 < h else np.zeros(w, bool)
        first = row & ~above & mask[y]

        for a, b in runs(first):
            size = (b - a) * cu

            if size < 0.10 * s:
                continue

            metal = np.median(ledge[y, a:b]) == 2
            x0, top = at(a, y + 1)
            top -= 0.002
            x1 = x0 + size
            cap = 0.02 * s if y + 1 < h and mask[y + 1, a:b].any() else 0.0
            k = int((oy + top) * 31) + int((ox + x0) * 7)
            spots = [(x0 + 0.055 * s, 1.0), (x1 - 0.055 * s, 1.0)]
            gap = 0.17 * s

            for i in range(1, int(size / gap)):
                spots.append((x0 + gap * (i + 0.7 * (rand(i, k, 1) - 0.5)), 0.6))

            for i, (x, power) in enumerate(spots):
                chance = rand(x * 9, k, 2)

                if chance > 0.55 + 0.4 * power:
                    continue

                wide = s * (0.045 + 0.055 * rand(k, i, 5)) * (0.8 + 0.4 * power)
                long = s * (0.30 + 1.05 * rand(k, i, 6) ** 1.4) * power
                red = metal and rand(k, i, 7) < 0.35
                out.append(streak(x, top, wide, long, (0.62 if red else 0.70) * cfg["streak"] * (0.7 + 0.3 * power), rust if red else soot, 1.6 + power * long / s * 2, cap))

    lip = np.vstack([mask[1:], np.zeros((1, w), bool)])

    for y in range(h):
        first = mask[y] & ~lip[y] & (ledge[y] == 0)

        for a, b in runs(first):
            size = (b - a) * cu

            if size < 0.35 * s:
                continue

            x0, top = at(a, y + 1)
            top -= 0.002
            k = int((oy + top) * 37) + int((ox + x0) * 5)
            gap = 0.24 * s

            for i in range(int(size / gap)):
                x = x0 + gap * (i + 0.5 + 0.8 * (rand(i, k, 11) - 0.5))

                if rand(i, k, 12) < 0.42:
                    continue

                long = s * (0.12 + 0.75 * rand(k, i, 13) ** 2)
                out.append(streak(x, top, s * (0.05 + 0.09 * rand(k, i, 14)), long, 0.55 * cfg["streak"], soot, 0.7 * long / s))

    return out


def settle(rs, room, front):
    pool = []

    for k, r in enumerate(rs):
        r.used = np.zeros(r.mask.shape, bool)
        r.picked = []

        for m in r.marks:
            pool.append((-m.weight * front(r), k, m))

    pool.sort(key=lambda c: c[0])
    spent = 0

    for _, k, m in pool:
        r = rs[k]
        cost = int(len(m.pts) * 2.1)

        if spent + cost > room:
            continue

        h, w = r.mask.shape
        cell = (m.pts - r.lo) / r.cell
        lo = np.floor(cell.min(0) - 0.35).astype(int)
        hi = np.floor(cell.max(0) + 0.35).astype(int)
        cut = min(hi[1], h - 1)

        if lo[0] < 0 or lo[1] < 0 or hi[0] >= w or hi[1] > h:
            continue

        box = (slice(lo[1], cut + 1), slice(lo[0], hi[0] + 1))
        under = r.mask[slice(lo[1], max(cut, lo[1] + 1)), box[1]]

        if not under.all() or r.used[box].any():
            continue

        r.used[box] = True
        r.picked.append(m)
        spent += cost

    return spent
