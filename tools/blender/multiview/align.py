import numpy as np

import core

EXTENT = {"front": ("X", "Z"), "back": ("X", "Z"), "right": ("Y", "Z"), "left": ("Y", "Z"), "top": ("X", "Y"), "bottom": ("X", "Y")}


def solve_boxes(views):
    named = [v for v in views if v.name in EXTENT]
    keys = ["X", "Y", "Z"]
    rows, rhs = [], []

    for v in named:
        v.solid = v.body()

    for i, v in enumerate(named):
        x0, y0, x1, y1 = v.solid

        for k, size in zip(EXTENT[v.name], (x1 - x0, y1 - y0)):
            row = np.zeros(3 + len(named))
            row[keys.index(k)] = 1
            row[3 + i] = 1
            rows.append(row)
            rhs.append(np.log(size))

    seen = {k for v in named for k in EXTENT[v.name]}

    if seen != set(keys):
        missing = (set(keys) - seen).pop() if seen else "every size"
        raise SystemExit(f"cannot find the size along {missing}: give a front or back view and a left or right view")

    gauge = np.zeros(3 + len(named))
    gauge[2] = 1
    rows.append(gauge)
    rhs.append(0.0)
    fit, *_ = np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=None)
    size = dict(zip(keys, np.exp(fit[:3])))
    error = {}

    for i, v in enumerate(named):
        x0, y0, x1, y1 = v.solid
        wide, high = (size[k] for k in EXTENT[v.name])
        v.sx, v.sy = (x1 - x0) / wide, (y1 - y0) / high
        v.ox, v.oy = (x0 + x1 - 1) / 2, (y0 + y1 - 1) / 2
        v.centre = np.array([0, 0, size["Z"] / 2])
        error[v.name] = float(v.sx / v.sy - 1)

    return size, error


def rim(view, count, rng):
    ys, xs = np.nonzero((view.sdf < -1.0) & (view.sdf > -2.2))
    pick = rng.permutation(len(xs))[:count]

    return xs[pick], ys[pick]


def violations(views, spots, reach, steps=96):
    packed = core.pack(views)
    p, d = zip(*(v.rays(*s) for v, s in zip(views, spots)))
    best, _ = core.ray_violation(packed, np.concatenate(p), np.concatenate(d), reach, steps)

    return np.maximum(best, 0)


def place_oblique(view, anchors, size, reach):
    grid = core.Grid([-size["X"] / 2, -size["Y"] / 2, 0], [size["X"] / 2, size["Y"] / 2, size["Z"]], 72, pad=1)
    field, _ = core.hull(core.pack(anchors), grid)
    k, j, i = np.nonzero(field < 0)
    p = np.stack([grid.axis(0)[i], grid.axis(1)[j], grid.axis(2)[k]], -1)
    view.centre = np.array([0, 0, size["Z"] / 2])
    right, up, _ = view.axes()
    a, b = (p - view.centre) @ right, (p - view.centre) @ up
    x0, y0, x1, y1 = view.box()
    trim = 0.5 * grid.h
    scale = np.sqrt((x1 - x0) * (y1 - y0) / ((np.ptp(a) + trim) * (np.ptp(b) + trim)))
    view.sx = view.sy = scale
    view.ox = (x0 + x1 - 1) / 2 - scale * (a.min() + a.max()) / 2
    view.oy = (y0 + y1 - 1) / 2 + scale * (b.min() + b.max()) / 2


def edge_profile(view, side, bins=48):
    x0, y0, x1, y1 = view.box()
    img, on = view.rgb[y0:y1, x0:x1], view.sdf[y0:y1, x0:x1] < -2

    if side in ("left", "right"):
        img, on = img.transpose(1, 0, 2), on.T

    if side in ("bottom", "right"):
        img, on = img[::-1], on[::-1]

    depth = np.cumsum(on, 0)
    near = on & (depth <= max(4, 0.06 * len(on)))
    total = near.sum(0)
    line = (img * near[..., None]).sum(0) / np.maximum(total, 1)[:, None]
    slots = np.linspace(0, len(line), bins + 1).astype(int)

    return np.array([line[a:b][total[a:b] > 0].mean(0) if (total[a:b] > 0).any() else [np.nan] * 3 for a, b in zip(slots, slots[1:])])


def likeness(a, b):
    ok = np.isfinite(a).all(1) & np.isfinite(b).all(1)

    if ok.sum() < 8:
        return 0.0

    a, b = a[ok], b[ok]
    base = -np.abs(a.mean(0) - b.mean(0)).mean()
    a, b = a - a.mean(0), b - b.mean(0)

    return float(base + 0.5 * (a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum() + 1e-3))


TOUCH = {
    "top": {"front": ("bottom", "top", 1), "back": ("top", "top", -1), "right": ("right", "top", -1), "left": ("left", "top", 1)},
    "bottom": {"front": ("top", "bottom", 1), "back": ("bottom", "bottom", -1), "right": ("right", "bottom", 1), "left": ("left", "bottom", -1)},
}


def touch_score(cap, sides):
    scores = []

    for name, (mine, theirs, way) in TOUCH[cap.name].items():
        if name in sides:
            scores.append(likeness(edge_profile(cap, mine), edge_profile(sides[name], theirs)[::way]))

    return float(np.mean(scores)) if scores else 0.0


def agreement(cap, sides, size):
    group = [*sides, cap]
    grid = core.Grid([-size["X"] / 2, -size["Y"] / 2, 0], [size["X"] / 2, size["Y"] / 2, size["Z"]], 110, pad=3)
    packed = core.pack(group)
    field, active = core.hull(packed, grid)
    v, f = core.contour(field, active, packed, grid)

    if not len(f):
        return 0.0, 0

    normal = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-20)
    p, scene = v[f].mean(1), core.Scene(v, f)

    def look(view, pick):
        back = view.axes()[2]
        q = p[pick] + normal[pick] * grid.h
        tri, _, _ = scene.cast(q, np.broadcast_to(back, q.shape))
        x, y, _ = view.project(p[pick])

        return tri < 0, core.bilinear(core.blur(view.colour, 3.0), x, y)

    total, count = 0.0, 0

    for side in sides:
        pick = np.flatnonzero((normal @ cap.axes()[2] > 0.25) & (normal @ side.axes()[2] > 0.25))

        if len(pick) < 30:
            continue

        (one, a), (two, b) = look(cap, pick), look(side, pick)
        ok = one & two

        if ok.sum() < 30:
            continue

        a, b = a[ok] - a[ok].mean(0), b[ok] - b[ok].mean(0)
        total += float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum() + 1e-6)) * ok.sum()
        count += int(ok.sum())

    return (total / count if count else 0.0), count


def cap_score(cap, sides):
    size, error = solve_boxes([*sides.values(), cap])
    colour, _ = agreement(cap, list(sides.values()), size)

    return colour + 0.5 * touch_score(cap, sides) - max(0.0, abs(error[cap.name]) - 0.04)


def turns(caps, sides):
    table = []

    for cap in caps:
        row = []

        for _ in range(4):
            row.append(cap_score(cap, sides))
            cap.turn(1)

        table.append(row)

    return np.array(table)


def orient(views, notes, margin=0.08):
    sides = {v.name: v for v in views if v.name in EXTENT and v.name not in ("top", "bottom")}
    caps = [v for v in views if v.name in ("top", "bottom")]

    if not caps or not sides:
        return

    def swap():
        a, b = sides["left"], sides["right"]
        a.name, b.name, a.az, b.az = b.name, a.name, b.az, a.az
        sides["left"], sides["right"] = b, a

    def settle(table):
        price = np.array([0, margin, margin, margin])
        best = (table - price).argmax(1)

        return best, float((table - price)[np.arange(len(table)), best].sum())

    table = turns(caps, sides)
    best, total = settle(table)

    if "left" in sides and "right" in sides:
        swap()
        other = turns(caps, sides)
        other_best, other_total = settle(other)

        if other_total > total + margin / 2:
            notes.append(f"left and right views were swapped because they match the top and bottom better that way (score {other_total:.2f} against {total:.2f}); right.png must show the side on the viewer's right when looking at the front")
            table, best = other, other_best
        else:
            swap()

    for cap, row, k in zip(caps, table, best):
        if k:
            cap.turn(int(k))
            notes.append(f"{cap.name} view was turned by {k * 90} degrees because it matches the other views better that way (score {row[k]:.2f} against {row[0]:.2f})")


def get(views):
    return np.array([[np.log(v.sx), np.log(v.sy), v.ox / v.scale, v.oy / v.scale, v.roll, v.daz, v.del_] for v in views])


def put(views, table, start):
    for v, row in zip(views, table):
        v.sx, v.sy = np.exp(row[0]), np.exp(row[1])
        k = start[v.name]
        v.ox, v.oy, v.roll, v.daz, v.del_ = row[2] * k, row[3] * k, row[4], row[5], row[6]


def refine(views, size, rounds=8, turning=True):
    rng = np.random.default_rng(3)
    reach = 0.75 * float(np.linalg.norm(list(size.values())))
    spots = [rim(v, 220, rng) for v in views]
    first = get(views)
    start = {v.name: v.scale for v in views}
    unit = np.array([0.01, 0.01, 0.01 * reach, 0.01 * reach, 0.5, 1.0, 1.0])
    allow = np.array([2.0, 2.0, 3.0, 3.0, 1.5, 1.5 if turning else 1e-3, 1.0 if turning else 1e-3])
    x = np.zeros((len(views), 7))
    gain = 12.0 / np.sqrt(sum(len(s[0]) for s in spots)) / (0.004 * reach)

    def residual(x):
        put(views, first + x * unit, start)
        far = violations(views, spots, reach) * gain
        held = (x / allow * 0.35).ravel()
        skew = (x[:, 0] - x[:, 1]) / 1.5
        gauge = [3.0 * x[0, k] for k in (0, 1, 2, 3, 4, 5, 6)]

        return np.concatenate([far, held, skew, gauge])

    r = residual(x)
    before, damp = float(r @ r), 0.1
    begin = before

    for _ in range(rounds):
        jac = np.empty((len(r), x.size))
        base = x.copy()

        for i in range(x.size):
            y = base.copy()
            y.flat[i] += 0.25
            jac[:, i] = (residual(y) - r) / 0.25

        better = False

        for _ in range(5):
            step = np.linalg.solve(jac.T @ jac + damp * np.diag((jac * jac).sum(0) + 1e-3), -jac.T @ r)
            trial = base + np.clip(step, -3, 3).reshape(x.shape)
            s = residual(trial)

            if s @ s < before:
                gained = before - s @ s
                x, r, before, damp, better = trial, s, float(s @ s), damp * 0.3, True
                break

            damp *= 4

        if not better or gained < 1e-3 * before:
            break

    residual(x)

    return begin, before


def tighten(views, size):
    rng = np.random.default_rng(4)
    reach = 0.75 * float(np.linalg.norm(list(size.values())))
    spots = [rim(v, 220, rng) for v in views]

    for v in views:
        if v.name in EXTENT:
            continue

        keep = (v.sx, v.sy, v.ox, v.oy)
        base = violations(views, spots, reach).mean()
        chosen = keep

        for shrink in np.arange(0.0025, 0.0301, 0.0025):
            k = 1 - shrink
            x0, y0, x1, y1 = v.box()
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            v.sx, v.sy, v.ox, v.oy = keep[0] * k, keep[1] * k, cx + (keep[2] - cx) * k, cy + (keep[3] - cy) * k

            if violations(views, spots, reach).mean() > base + 0.00012 * reach:
                break

            chosen = (v.sx, v.sy, v.ox, v.oy)

        v.sx, v.sy, v.ox, v.oy = chosen


def full_size(views, size):
    lo, hi = {k: [] for k in "XYZ"}, {k: [] for k in "XYZ"}

    for v in views:
        if v.name not in EXTENT:
            continue

        x0, y0, x1, y1 = v.box()
        p, _ = v.rays(np.array([x0 - 0.5, x1 - 0.5]), np.array([y0 - 0.5, y1 - 0.5]))

        for axis in EXTENT[v.name]:
            line = p[:, "XYZ".index(axis)]
            lo[axis].append(line.min())
            hi[axis].append(line.max())

    return {k: (max(lo[k]), min(hi[k])) if len(lo[k]) < 3 else (np.median(lo[k]), np.median(hi[k])) for k in "XYZ"}


def run(views, known, turning=True):
    notes = []
    orient(views, notes)
    size, error = solve_boxes(views)

    for v in views:
        if v.name in error and abs(error[v.name]) > 0.015:
            v.notes.append(f"proportions differ from the other views by {error[v.name]:+.1%} (width against height); it was stretched to agree")

    reach = 0.75 * float(np.linalg.norm(list(size.values())))
    anchors = [v for v in views if v.name in EXTENT]

    for v in views:
        if v.name not in EXTENT:
            place_oblique(v, anchors, size, reach)

    begin, end = refine(views, size, turning=turning)
    tighten(views, size)
    axis, value = known
    span = full_size(views, size)
    k = value / (span[axis][1] - span[axis][0])
    base = np.array([sum(span["X"]) / 2, sum(span["Y"]) / 2, span["Z"][0]])

    for v in views:
        v.sx, v.sy = v.sx / k, v.sy / k
        v.centre = (v.centre - base) * k

    size = {a: float(s[1] - s[0]) * k for a, s in span.items()}
    big = max(size.values())

    for v in views:
        spot = rim(v, 600, np.random.default_rng(5))
        far = violations(views, [spot if w is v else (np.zeros(0, int), np.zeros(0, int)) for w in views], reach * k)
        v.miss = float(np.percentile(far, 95) / big)
        v.miss_share = float((far > 0.01 * big).mean())

        if v.miss > 0.015:
            v.notes.append(f"outline contradicts the other views: {v.miss_share:.0%} of its edge is more than 1% of the object size outside what they allow (95th percentile {v.miss:.1%})")

    return size, notes
