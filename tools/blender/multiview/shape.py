import copy

import numpy as np

import core

AXIAL = ("front", "back", "left", "right", "top", "bottom")


def runs(line):
    n, m = line.shape
    on = line < 0
    low = np.full((n, m), np.nan, np.float32)
    high = np.full((n, m), np.nan, np.float32)
    start = np.zeros(m, np.float32)
    prev = np.zeros(m, bool)

    for i in range(n):
        begin = on[i] & ~prev

        if i:
            cut = line[i - 1] / np.where(line[i - 1] - line[i] == 0, 1, line[i - 1] - line[i])
            start = np.where(begin, i - 1 + cut, start)

        low[i] = np.where(on[i], start, np.nan)
        prev = on[i]

    stop = np.zeros(m, np.float32)
    prev = np.zeros(m, bool)

    for i in range(n - 1, -1, -1):
        begin = on[i] & ~prev

        if i + 1 < n:
            cut = line[i + 1] / np.where(line[i + 1] - line[i] == 0, 1, line[i + 1] - line[i])
            stop = np.where(begin, i + 1 - cut, stop)

        high[i] = np.where(on[i], stop, np.nan)
        prev = on[i]

    return low, high


def across(sheet, axis):
    line = np.moveaxis(sheet, axis, 0)
    low, high = runs(line)
    at = np.arange(line.shape[0], dtype=np.float32)[:, None]
    half = np.maximum((high - low) / 2, 0.5)
    off = at - (low + high) / 2
    end = np.where(off < 0, low, high)

    return [np.moveaxis(np.nan_to_num(x, nan=fill), 0, axis) for x, fill in ((np.abs(off), 1e6), (half, 0.5), (end, 0))]


def closed(view, radius):
    out = copy.copy(view)
    margin = int(radius) + 8
    wide = np.pad(view.mask, margin)
    grown = np.where(wide, 0, core.edt(wide)) < radius
    out.ox, out.oy = view.ox + margin, view.oy + margin
    out.sdf = np.where(grown, 0.5 - core.edt(~grown), core.edt(grown) - 0.5)
    out.sdf = (out.sdf + radius).astype(np.float32)

    return out


def squareness(sheet, h, reach):
    pad = int(reach * 4)
    wide = np.pad(sheet, pad, mode="edge") / h
    gy, gx = np.gradient(core.blur(wide, 1.0))
    long = np.maximum(np.hypot(gx, gy), 1e-6)
    gx, gy = gx / long, gy / long
    rim = np.clip(1.5 - np.abs(wide), 0, 1).astype(np.float32)
    total = np.maximum(core.blur(rim, reach), 1e-9)
    flow = [core.blur(rim * g.astype(np.float32), reach) / total for g in (gx, gy)]
    best = np.maximum(np.abs(flow[0]), np.abs(flow[1])).astype(np.float32)
    y, x = np.mgrid[0 : wide.shape[0], 0 : wide.shape[1]].astype(np.float32)
    out = best

    for side in (-1.8, 1.8):
        for dx, dy in ((1, 0), (0, 1)):
            moved = core.bilinear(best, x + dx * reach * side, y + dy * reach * side)
            near = core.bilinear(total, x + dx * reach * side, y + dy * reach * side)
            out = np.maximum(out, np.where(near > 0.3 * total, moved, 0))

    return np.clip(out, 0, 1)[pad:-pad, pad:-pad]


def straight_share(views):
    shares = []

    for v in views:
        if v.name not in ("front", "right", "left", "top"):
            continue

        gy, gx = np.gradient(core.blur(v.sdf, 3.0))
        long = np.hypot(gx, gy) + 1e-6
        rim = np.clip(1.5 - np.abs(v.sdf), 0, 1).astype(np.float32)
        reach = 0.02 * max(np.ptp(np.nonzero(v.mask), axis=1))
        total = core.blur(rim, reach) + 1e-9
        flow = [np.abs(core.blur((rim * g / long).astype(np.float32), reach)) / total for g in (gx, gy)]
        shares.append(float((rim * (np.maximum(*flow) > 0.98)).sum() / rim.sum()))

    return float(np.mean(shares))


def at_end(quality, axis, end):
    line = np.moveaxis(quality, axis, 0)
    near = np.clip(np.rint(np.moveaxis(end, axis, 0)), 0, len(line) - 1).astype(np.int32)

    return np.moveaxis(np.take_along_axis(line, near, 0), 0, axis)


def inset(sheet, axis, half, end):
    line = np.moveaxis(sheet, axis, 0)
    low, high = runs(line.min(1, keepdims=True))
    at = np.moveaxis(end, axis, 0)
    near = np.clip(np.rint(at), 0, len(line) - 1).astype(np.int32)
    low, high = low[:, 0][near], high[:, 0][near]
    goal = np.where(np.abs(at - low) < np.abs(at - high), low, high)
    shift = np.nan_to_num(goal - at, nan=0.0)
    ratio = np.abs(shift) / np.moveaxis(half, axis, 0)
    t = np.clip((0.22 - ratio) / 0.1, 0, 1)


    return np.moveaxis(shift, 0, axis).astype(np.float32), np.moveaxis(t * t * (3 - 2 * t), 0, axis).astype(np.float32)


def shaped(field, grid, views, soft, stretch=1.5):
    front, side, top = field.min(1), field.min(2), field.min(0)
    plans = [
        ((front, 1), (side, 1), lambda a: a[:, None, :], lambda b: b[:, :, None], lambda k, j, i, a, b: (k, b, a), ("front", "back", "left", "right")),
        ((front, 0), (top, 0), lambda a: a[:, None, :], lambda b: b[None, :, :], lambda k, j, i, a, b: (a, b, i), ("front", "back", "top", "bottom")),
        ((side, 0), (top, 1), lambda a: a[:, :, None], lambda b: b[None, :, :], lambda k, j, i, a, b: (a, j, b), ("left", "right", "top", "bottom")),
    ]
    k, j, i = np.ogrid[tuple(slice(0, n) for n in field.shape)]
    inside = field < 2 * grid.h
    out = field

    where = [np.broadcast_to(a, field.shape)[inside] for a in (i, j, k)]

    for axis, (one, two, fa, fb, corner, pair) in zip((2, 0, 1), plans):
        others = [v for v in views if v.name not in pair]
        caps = [v for v in others if v.name in AXIAL]
        (xa, ha, ea), (xb, hb, eb) = across(*one), across(*two)
        one_end, two_end = ea, eb

        if caps and axis == 2:
            plain = [closed(v, 0.05 * max(np.ptp(np.nonzero(field < 0), axis=1)) * grid.h * v.scale) for v in caps]
            rest, _ = core.hull(core.pack(plain), grid)
            shift, trust = zip(*(inset(*sheet, half, end) for sheet, half, end in ((one, ha, ea), (two, hb, eb))))
            move = [fa(shift[0]), fb(shift[1])]
            sure = (fa(trust[0]) * fb(trust[1]))
            sure = np.broadcast_to(sure, field.shape)[inside]
            spot = [w.astype(np.float32) for w in where]
            order = {2: (0, 1), 0: (2, 1), 1: (2, 0)}[axis]

            for lane, m in zip(order, move):
                spot[lane] = spot[lane] + np.broadcast_to(m, field.shape)[inside]

            pts = np.stack(spot, -1) * grid.h + grid.origin
            twin = core.sample(rest, grid, pts)
            now = out[inside]
            out = out.copy()
            out[inside] = np.where((twin > now) & (sure > 0), now + (twin - now) * sure, now)

        if soft == "hard":
            continue

        xa, ha, ea, xb, hb, eb = fa(xa), fa(ha), fa(ea), fb(xb), fb(hb), fb(eb)
        ra, rb = np.minimum(ha, stretch * hb), np.minimum(hb, stretch * ha)
        ua, ub = np.maximum(xa - (ha - ra), 0) / ra, np.maximum(xb - (hb - rb), 0) / rb
        small = np.minimum(ra, rb)
        cut = (np.sqrt(ua * ua + ub * ub) - 1) * small * grid.h
        free = np.ones(field.shape, np.float32)

        if others:
            rest, _ = core.hull(core.pack(others), grid)
            at = np.broadcast_arrays(*corner(k, j, i, np.rint(ea).astype(np.int32), np.rint(eb).astype(np.int32)))
            margin = -rest[tuple(at)] / (small * grid.h)
            free = np.clip(margin / 0.4, 0, 1)
            free = free * free * (3 - 2 * free)

        if soft == "auto":
            reach = 0.05 * max(np.ptp(np.nonzero(field < 0), axis=1))
            loose = []

            for spread, (sheet, way), end in ((fa, one, one_end), (fb, two, two_end)):
                t = np.clip((0.9 - at_end(squareness(sheet, grid.h, reach), way, end)) / 0.05, 0, 1)
                loose.append(spread(core.blur(t.astype(np.float32), 5.0)))

            t = np.maximum(*loose)
            free = free * t * t * (3 - 2 * t)

        out = np.where(inside & (cut > out) & (free > 0), out + (cut - out) * free, out)

    return out.astype(np.float32)


def uncovered(field, grid, views, step=3):
    maps = []
    reach = 0.6 * float(np.linalg.norm(grid.n)) * grid.h

    for v in views:
        ys, xs = np.mgrid[0 : v.sdf.shape[0] : step, 0 : v.sdf.shape[1] : step]
        want = v.sdf[ys, xs] < -1.0
        py, px = ys[want], xs[want]
        p, d = v.rays(px, py)
        low, _ = core.field_rays(field, grid, p, d, reach, grid.h * 0.6)
        gap = np.zeros(want.shape, np.float32)
        gap[want] = np.clip(low / grid.h + 0.5, 0, 1)
        maps.append(gap)

    return maps


def restore(field, base, grid, views, step=3, rounds=3):
    x, y, z = np.meshgrid(*(grid.axis(k).astype(np.float32) for k in range(3)), indexing="ij")

    for _ in range(rounds):
        gaps = uncovered(field, grid, views, step)
        near = base < 2 * grid.h
        pts = np.stack([a.transpose(2, 1, 0)[near] for a in (x, y, z)], -1)
        need = np.zeros(len(pts), np.float32)

        for v, gap in zip(views, gaps):
            sigma = 2.0 * grid.h * v.scale / step
            soft = np.clip(core.blur(gap, sigma) * 4, 0, 1)
            px, py, _ = v.project(pts)
            need = np.maximum(need, core.bilinear(soft, px / step, py / step))

        if need.max() < 0.05:
            break

        out = field.copy()
        out[near] = field[near] * (1 - need) + base[near] * need
        field = out

    return field


def soften(field, sigma):
    if sigma <= 0:
        return field

    r = int(np.ceil(3 * sigma))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k = (k / k.sum()).astype(np.float32)

    for axis in range(3):
        pad = [(0, 0)] * 3
        pad[axis] = (r, r)
        wide = np.pad(field, pad, mode="edge")
        out = np.zeros_like(field)

        for i, w in enumerate(k):
            cut = [slice(None)] * 3
            cut[axis] = slice(i, i + field.shape[axis])
            out += w * wide[tuple(cut)]

        field = out

    return field


def carve(views, size, cells):
    lo = [-size["X"] / 2, -size["Y"] / 2, 0]
    hi = [size["X"] / 2, size["Y"] / 2, size["Z"]]
    grid = core.Grid(lo, hi, cells)
    packed = core.pack(views)
    field, active = core.hull(packed, grid)

    return grid, packed, field, active


def build(views, size, cells, soft, blend=1.2):
    grid, packed, base, active = carve(views, size, cells)

    if soft is None:
        return grid, packed, base, active, base

    field = shaped(base, grid, views, soft)
    extra = soften(np.clip(field - base, 0, 12 * grid.h), blend)
    ramp = np.clip((extra / grid.h - 0.1) / 0.5, 0, 1)
    field = base + extra * ramp
    field = restore(field, base, grid, views)
    active = np.where(field > base + 0.05 * grid.h, 255, active).astype(np.uint8)

    return grid, packed, field, active, base
