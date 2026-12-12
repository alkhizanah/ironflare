import math

import numpy as np
from mathutils import Vector


def chunk_islands(groups, layer, frac):
    areas = []

    for group in groups:
        loops = [l for f in group for l in f.loops]
        uv = np.array([tuple(l[layer].uv) for l in loops])
        tri = sum(abs((f.loops[1][layer].uv - f.loops[0][layer].uv).cross(f.loops[2][layer].uv - f.loops[0][layer].uv)) / 2 for f in group)
        areas.append(tri)

    limit = frac * math.sqrt(sum(areas))
    made = 0
    shift = 0.0

    for group in groups:
        uv = np.array([tuple(l[layer].uv) for f in group for l in f.loops])
        centre = uv.mean(0)
        w, v = np.linalg.eigh(np.cov((uv - centre).T) + np.eye(2) * 1e-12)
        axis = v[:, 1]
        proj = (uv - centre) @ axis
        span = proj.max() - proj.min()

        if span <= limit:
            continue

        bins = int(math.ceil(span / limit))
        step = span / bins
        lo = proj.min()

        for f in group:
            c = np.mean([tuple(l[layer].uv) for l in f.loops], 0)
            k = min(bins - 1, int(((c - centre) @ axis - lo) / step))

            if k:
                off = Vector((10.0 + shift + k * 3.0, 0.0))

                for l in f.loops:
                    l[layer].uv = l[layer].uv + off

        shift += bins * 3.0 + 3.0
        made += bins - 1

    print("CHUNKS", made, "limit", round(limit, 4), flush=True)


def shelf(boxes, s, m, keys=None):
    order = sorted(range(len(boxes)), key=lambda i: (keys[i] if keys else 0, -boxes[i][1]))
    x = y = row = 0.0
    spots = {}

    for i in order:
        w, h = boxes[i][0] * s, boxes[i][1] * s

        if w + m > 1:
            return None

        if x + w + m > 1:
            y += row + m
            x = 0.0
            row = 0.0

        row = max(row, h)

        spots[i] = (x + m, y + m)
        x += w + m

    if y + row + m > 1:
        return None

    return spots


def pack_shelf(groups, layer, margin, key=None):
    items = []

    for group in groups:
        loops = [l for f in group for l in f.loops]
        uv = np.array([tuple(l[layer].uv) for l in loops])
        centre = uv.mean(0)
        best = None

        for a in np.linspace(0, math.pi / 2, 19, endpoint=False):
            c, s = math.cos(a), math.sin(a)
            r = (uv - centre) @ np.array([[c, -s], [s, c]])
            size = r.max(0) - r.min(0)

            if best is None or size[0] * size[1] < best[0]:
                best = (size[0] * size[1], a)

        a = best[1]
        c, s = math.cos(a), math.sin(a)
        r = (uv - centre) @ np.array([[c, -s], [s, c]])

        if np.ptp(r[:, 1]) > np.ptp(r[:, 0]):
            r = r[:, ::-1] * np.array([1, -1])

        r -= r.min(0)
        items.append((loops, r, np.ptp(r[:, 0]), np.ptp(r[:, 1])))

    boxes = [(it[2], it[3]) for it in items]
    keys = [key(g) for g in groups] if key else None
    area = sum(w * h for w, h in boxes)
    lo, hi = 0.0, math.sqrt(1.0 / max(area, 1e-12))
    spots = None

    for k in range(40):
        mid = (lo + hi) / 2
        got = shelf(boxes, mid, margin, keys)

        if got is None:
            hi = mid
        else:
            lo, spots = mid, got

    for i, (loops, r, w, h) in enumerate(items):
        x, y = spots[i]

        for l, q in zip(loops, r):
            l[layer].uv = Vector((x + q[0] * lo, y + q[1] * lo))

    print("SHELF", len(items), "scale", round(lo, 4), flush=True)
