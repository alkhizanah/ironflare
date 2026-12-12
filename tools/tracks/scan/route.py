import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import grid


def catmull(points, step):
    p = np.asarray(points, np.float64)
    n = len(p)
    out = []

    for i in range(n):
        p0, p1, p2, p3 = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
        seg = np.linalg.norm(p2 - p1)
        k = max(2, int(seg / step * 4))

        for t in np.arange(k) / k:
            t2, t3 = t * t, t * t * t
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))

    return resample(np.array(out), step)


def resample(pts, step):
    closed = np.vstack([pts, pts[:1]])
    seg = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    total = cum[-1]
    n = int(round(total / step))
    s = np.arange(n) * total / n
    x = np.interp(s, cum, closed[:, 0])
    z = np.interp(s, cum, closed[:, 1])

    return np.stack([x, z], 1)


def smooth_loop(v, radius):
    if radius < 1:
        return v

    k = 2 * radius + 1
    pad = np.concatenate([v[-radius:], v, v[:radius]])
    c = np.cumsum(np.concatenate([np.zeros((1,) + v.shape[1:]), pad]), axis=0)

    return (c[k:] - c[:-k]) / k


def normals(pts):
    t = np.roll(pts, -1, 0) - np.roll(pts, 1, 0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)

    return t, np.stack([t[:, 1], -t[:, 0]], 1)


def asphalt_mask(ortho, objects, ocell, x0, z0):
    rgb = ortho[..., :3].astype(np.int16)
    mx = rgb.max(-1)
    mn = rgb.min(-1)
    mean = rgb.mean(-1)
    blue = (rgb[..., 2] - rgb[..., 0] > 40) & (rgb[..., 2] > 120)
    white = (mn > 200)
    grey = (rgb[..., 2] - rgb[..., 0] > -6) & (mx - mn < 24) & (mean > 85) & (mean < 205)
    m = (grey | blue | white) & (ortho[..., 3] > 128)

    return m, blue


def main():
    work = Path(sys.argv[1])
    cfg = json.loads(Path(sys.argv[2]).read_text())
    step = cfg["spacing"]
    om = json.loads((work / "ortho" / "tiles.json").read_text())
    full = np.load(work / "ortho.npy", mmap_mode="r")
    k = 4
    ortho = np.array(full[::k, ::k])
    ocell = om["px"] * k
    ox0, oz0 = om["x0"], om["z0"]
    dm = json.loads((work / "dsm.json").read_text())
    objects = np.load(work / "objects.npy")
    mask, blue = asphalt_mask(ortho, None, ocell, ox0, oz0)
    obj_s = grid.sample(objects.astype(np.float32), dm["x0"], dm["z0"], dm["cell"], *np.meshgrid(ox0 + (np.arange(ortho.shape[1]) + 0.5) * ocell, oz0 + (np.arange(ortho.shape[0]) + 0.5) * ocell))
    mask &= obj_s < 0.5
    pts = catmull(cfg["points"], step)
    search = cfg["search"]
    max_half = cfg["max_half"]
    offs = np.arange(-search, search + 1e-6, ocell)
    zero = len(offs) // 2

    def profile(pts):
        _, nrm = normals(pts)
        px = pts[:, None, 0] + nrm[:, None, 0] * offs[None]
        pz = pts[:, None, 1] + nrm[:, None, 1] * offs[None]
        ci = np.clip(((px - ox0) / ocell).astype(int), 0, mask.shape[1] - 1)
        ri = np.clip(((pz - oz0) / ocell).astype(int), 0, mask.shape[0] - 1)

        return mask[ri, ci], blue[ri, ci], nrm

    for it in range(6):
        prof, _, nrm = profile(pts)
        left = np.full(len(pts), np.nan)
        right = np.full(len(pts), np.nan)

        for i in range(len(pts)):
            row = prof[i]
            c = zero

            if not row[c]:
                near = np.nonzero(row)[0]

                if len(near) == 0 or abs(near - zero).min() * ocell > 3:
                    continue

                c = near[np.argmin(abs(near - zero))]

            a = c
            while a > 0 and row[a - 1]:
                a -= 1
            b = c
            while b < len(row) - 1 and row[b + 1]:
                b += 1
            lo = offs[a]
            hi = offs[b]

            if -lo < max_half and hi < max_half:
                left[i] = -lo
                right[i] = hi
            elif -lo < max_half:
                left[i] = -lo
            elif hi < max_half:
                right[i] = hi

        both = ~np.isnan(left) & ~np.isnan(right)
        typical = np.median((left + right)[both]) / 2
        shift = np.zeros(len(pts))
        shift[both] = (right[both] - left[both]) / 2
        only_l = ~np.isnan(left) & np.isnan(right)
        only_r = np.isnan(left) & ~np.isnan(right)
        shift[only_l] = typical - left[only_l]
        shift[only_r] = right[only_r] - typical
        known = both | only_l | only_r
        w = smooth_loop(known.astype(float), 12)
        shift = smooth_loop(shift * known, 12) / np.maximum(w, 1e-3)
        pts = pts + nrm * shift[:, None] * 0.8
        pts = resample(smooth_loop(pts, 3), step)
        print("iter", it, "known", known.mean(), "mean |shift|", np.abs(shift).mean(), "half", typical, "len", len(pts) * step)

    prof, bl, nrm = profile(pts)
    halfs = np.zeros((len(pts), 2))

    for i in range(len(pts)):
        row = prof[i]
        a = zero
        while a > 0 and row[a - 1] and -offs[a - 1] < max_half:
            a -= 1
        b = zero
        while b < len(row) - 1 and row[b + 1] and offs[b + 1] < max_half:
            b += 1
        halfs[i] = (-offs[a], offs[b])

    halfs = np.minimum(halfs, max_half)
    halfs = smooth_loop(np.minimum(halfs, np.median(halfs, 0) + 2.5), 6)
    kerb = np.zeros((len(pts), 2))

    for i in range(len(pts)):
        for side, sign in ((0, -1), (1, 1)):
            edge = halfs[i, side]
            sel = (sign * offs > edge - 1.6) & (sign * offs < edge + 1.2)
            kerb[i, side] = bl[i][sel].mean() if sel.any() else 0

    kerb = smooth_loop(kerb, 2) > 0.12
    out = {"points": pts.round(3).tolist(), "halfs": halfs.round(3).tolist(), "kerb": kerb.astype(int).tolist(), "spacing": step, "length": len(pts) * step}
    (work / "route.json").write_text(json.dumps(out))
    small = Image.fromarray(ortho[..., :3])
    draw = ImageDraw.Draw(small)

    def px(p):
        return ((p[0] - ox0) / ocell, (p[1] - oz0) / ocell)

    _, nrm = normals(pts)

    for i in range(len(pts)):
        l = pts[i] - nrm[i] * halfs[i, 0]
        r = pts[i] + nrm[i] * halfs[i, 1]
        draw.point(px(l), fill=(255, 0, 255) if kerb[i, 0] else (255, 255, 0))
        draw.point(px(r), fill=(255, 0, 255) if kerb[i, 1] else (0, 255, 255))
        draw.point(px(pts[i]), fill=(255, 40, 40))

    for i in range(0, len(pts), 50):
        draw.text(px(pts[i]), str(i), fill=(255, 255, 255))

    small.save(work / "route_view.png")
    Image.fromarray((mask * 255).astype(np.uint8)).save(work / "asphalt_mask.png")
    print("length", len(pts) * step)


if __name__ == "__main__":
    main()
