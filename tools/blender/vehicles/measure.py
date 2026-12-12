import colorsys
import json
import sys

from PIL import Image


def is_car(p):
    h, s, v = colorsys.rgb_to_hsv(*[x / 255 for x in p])

    return s > 0.28 or v < 0.55


def is_dark(p):
    return colorsys.rgb_to_hsv(*[x / 255 for x in p])[2] < 0.33


def panel_mask(im, box):
    x0, y0, x1, y1 = box
    px = im.load()

    return [[is_car(px[x, y]) for x in range(x0, x1)] for y in range(y0, y1)]


def label(p):
    h, s, v = colorsys.rgb_to_hsv(*[x / 255 for x in p])

    if v < 0.36:
        return 1

    if v > 0.82 and s < 0.22:
        return 2

    if s > 0.5 and (h * 360 < 12 or h * 360 > 340) and v > 0.35:
        return 3

    if s > 0.28:
        return 0

    return -1


def mode_filter(grid, r):
    h, w = len(grid), len(grid[0])
    out = [[-1] * w for _ in range(h)]

    for y in range(h):
        for x in range(w):
            votes = {}

            for yy in range(max(0, y - r), min(h, y + r + 1)):
                for xx in range(max(0, x - r), min(w, x + r + 1)):
                    lab = grid[yy][xx]

                    if lab >= 0:
                        votes[lab] = votes.get(lab, 0) + 1

            out[y][x] = max(votes, key=votes.get) if votes else -1

    return out


def simplify(pts, tol):
    if len(pts) < 3:
        return pts

    a, b = pts[0], pts[-1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = (dx * dx + dy * dy) ** 0.5 or 1e-9
    far, idx = 0, 0

    for i, p in enumerate(pts[1:-1], 1):
        d = abs(dy * p[0] - dx * p[1] + b[0] * a[1] - b[1] * a[0]) / n

        if d > far:
            far, idx = d, i

    if far <= tol:
        return [a, b]

    return simplify(pts[: idx + 1], tol)[:-1] + simplify(pts[idx:], tol)


def regions(grid, want, min_cols, to_m, tol):
    h, w = len(grid), len(grid[0])
    open_ = []
    done = []

    for x in range(w):
        runs = []
        start = None

        for y in range(h + 1):
            on = y < h and grid[y][x] == want

            if on and start is None:
                start = y

            if not on and start is not None:
                if y - start > 1:
                    runs.append((start, y - 1))

                start = None

        nxt = []

        for r in runs:
            owner = None

            for reg in open_:
                last = reg["cols"][-1]

                if last[0] == x - 1 and not (r[1] < last[1] or r[0] > last[2]) and reg not in [n_ for n_, _ in nxt]:
                    owner = reg
                    break

            if owner is None:
                owner = {"cols": []}

            owner["cols"].append((x, r[0], r[1]))
            nxt.append((owner, r))

        alive = [n_ for n_, _ in nxt]

        for reg in open_:
            if reg not in alive:
                done.append(reg)

        open_ = alive

    done += open_
    out = []

    for reg in done:
        cols = reg["cols"]

        if len(cols) < min_cols:
            continue

        upper = [to_m(x, a) for x, a, b in cols]
        lower = [to_m(x, b + 1) for x, a, b in reversed(cols)]
        out.append(simplify(upper, tol) + simplify(lower, tol))

    return out


def median(a, k):
    out = []

    for i in range(len(a)):
        w = sorted(a[max(0, i - k): i + k + 1])
        out.append(w[len(w) // 2])

    return out


def main(path, length, side, top, front, rear, out):
    im = Image.open(path).convert("RGB")
    px = im.load()
    sm = panel_mask(im, side)
    sh, sw = len(sm), len(sm[0])
    m_per_px = length / sw
    ground = max(y for y in range(sh) for x in range(sw) if sm[y][x])
    roof, belly = [], []

    for x in range(sw):
        ys = [y for y in range(sh) if sm[y][x]]
        roof.append((ground - min(ys)) * m_per_px if ys else 0)
        belly.append((ground - max(ys)) * m_per_px if ys else 0)

    dark_cols = []
    band = int(sh * 0.12)

    for x in range(sw):
        dark = sum(1 for y in range(sh - band, sh) if is_dark(px[side[0] + x, side[1] + y]))
        dark_cols.append(dark)

    th = max(dark_cols) * 0.55
    wheels = []
    start = None

    for x, v in enumerate(dark_cols + [0]):
        if v > th and start is None:
            start = x

        if v <= th and start is not None:
            if x - start > sw * 0.06:
                wheels.append((start, x))

            start = None

    centres = [((a + b) / 2) * m_per_px for a, b in wheels]
    radius = 0.34

    if wheels:
        a, b = wheels[0]
        cx = (a + b) // 2
        tyre = [y for y in range(sh) if is_dark(px[side[0] + cx, side[1] + y])]
        top_y = min(y for y in tyre if y > sh * 0.35)
        radius = (ground - top_y) / 2 * m_per_px
    tm = panel_mask(im, top)
    th_, tw = len(tm), len(tm[0])
    t_per_px = length / tw
    half = []

    for x in range(tw):
        ys = [y for y in range(th_) if tm[y][x]]
        half.append((max(ys) - min(ys)) / 2 * t_per_px if ys else 0)

    half = median(half, max(2, tw // 40))
    body_half = sorted(half)[int(len(half) * 0.92)]
    fm = panel_mask(im, front)
    fh, fw = len(fm), len(fm[0])
    f_ground = max(y for y in range(fh) for x in range(fw) if fm[y][x])
    f_per_px = m_per_px
    front_half = []

    for y in range(fh):
        xs = [x for x in range(fw) if fm[y][x]]

        if xs:
            front_half.append(((f_ground - y) * f_per_px, (max(xs) - min(xs)) / 2 * f_per_px))

    rm = panel_mask(im, rear)
    side_labels = mode_filter([[label(px[side[0] + x, side[1] + y]) for x in range(sw)] for y in range(sh)], 2)
    side_dark = regions(side_labels, 1, int(sw * 0.04), lambda x, y: (x * m_per_px, (ground - y) * m_per_px), 0.012)
    top_labels = mode_filter([[label(px[top[0] + x, top[1] + y]) for x in range(tw)] for y in range(th_)], 2)
    t_mid = th_ / 2
    top_dark = regions(top_labels, 1, int(tw * 0.04), lambda x, y: (x * t_per_px, (y - t_mid) * t_per_px), 0.012)
    f_top = min(y for y in range(fh) for x in range(fw) if fm[y][x])
    front_mpp = max(roof) / max(1, f_ground - f_top)
    front_half = [(z / f_per_px * front_mpp, w / f_per_px * front_mpp) for z, w in front_half]
    data = {
        "length": length,
        "roof": [(i * m_per_px, z) for i, z in enumerate(roof)],
        "belly": [(i * m_per_px, z) for i, z in enumerate(belly)],
        "half": [(i * t_per_px, w) for i, w in enumerate(half)],
        "body_half": body_half,
        "front": front_half,
        "axles": centres,
        "wheel_r": radius,
        "height": max(roof),
        "side_ground_px": ground,
        "front_ground_px": f_ground,
        "rear_ground_px": max(y for y in range(len(rm)) for x in range(len(rm[0])) if rm[y][x]),
        "front_mpp": front_mpp,
        "rear_mpp": max(roof) / max(1, max(y for y in range(len(rm)) for x in range(len(rm[0])) if rm[y][x]) - min(y for y in range(len(rm)) for x in range(len(rm[0])) if rm[y][x])),
        "side_dark": side_dark,
        "top_dark": top_dark,
    }
    json.dump(data, open(out, "w"))
    print("MEASURE", json.dumps({"axles": [round(c, 3) for c in centres], "wheel_r": round(radius, 3), "height": round(max(roof), 3), "body_half": round(body_half, 3), "front_max_half": round(max(w for _, w in front_half), 3), "front_mpp": round(front_mpp, 5), "side_regions": len(side_dark), "top_regions": len(top_dark)}))


if __name__ == "__main__":
    a = sys.argv
    box = lambda s: tuple(int(v) for v in s.split(","))
    main(a[1], float(a[2]), box(a[3]), box(a[4]), box(a[5]), box(a[6]), a[7])
