import json
import sys

import numpy as np
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None
mesh_path, tex_path, regions_path, out_path = sys.argv[1:5]
data = np.load(mesh_path)
pos = data["pos"].astype(np.float64)
uv = data["uv"].astype(np.float64)
tex = np.asarray(Image.open(tex_path).convert("RGB")).copy()
original = tex.copy()
H, W = tex.shape[:2]
RES = 800
rng = np.random.default_rng(1)


def project(view, c, size, p):
    s = size / RES
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    u, v = c

    if view == "left":
        return np.stack([400 - (y - u) / s, 400 - (z - v) / s, x + 5], -1)

    if view == "right":
        return np.stack([400 + (y - u) / s, 400 - (z - v) / s, 5 - x], -1)

    if view == "rear":
        return np.stack([400 - (x - u) / s, 400 - (z - v) / s, 6 - y], -1)

    return np.stack([400 + (y - v) / s, 400 + (x - u) / s, 6 - z], -1)


def raster(tri, w, h, slack):
    (x0, y0), (x1, y1), (x2, y2) = tri
    area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)

    if abs(area) < 1e-9:
        return None

    lo = np.floor(tri.min(0) - slack).astype(int)
    hi = np.ceil(tri.max(0) + slack).astype(int)
    lo = np.maximum(lo, 0)
    hi = np.minimum(hi, [w - 1, h - 1])

    if (hi < lo).any():
        return None

    xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
    px, py = xs + 0.5, ys + 0.5
    b1 = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / area
    b2 = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / area
    b0 = 1 - b1 - b2
    e0 = abs(area) / max(np.hypot(x2 - x1, y2 - y1), 1e-9)
    e1 = abs(area) / max(np.hypot(x2 - x0, y2 - y0), 1e-9)
    e2 = abs(area) / max(np.hypot(x1 - x0, y1 - y0), 1e-9)
    inside = (b0 * e0 >= -slack) & (b1 * e1 >= -slack) & (b2 * e2 >= -slack)

    if not inside.any():
        return None

    bary = np.stack([b0, b1, b2], -1)[inside]
    strict = (bary >= -1e-6).all(1)

    return xs[inside], ys[inside], bary, strict


def mask_of(poly, grow=0):
    im = Image.new("L", (RES, RES), 0)
    d = ImageDraw.Draw(im)
    pts = [tuple(p) for p in poly]
    d.polygon(pts, fill=255)

    if grow > 0:
        d.line(pts + [pts[0]], fill=255, width=grow * 2, joint="curve")

    return np.asarray(im) > 0


def basis(xy, degree):
    x = (xy[:, 0] - 400) / 400
    y = (xy[:, 1] - 400) / 400
    cols = [x**i * y**j for i in range(degree + 1) for j in range(degree + 1 - i)]

    return np.stack(cols, 1)


def harmonic(sxy, sc, txy, start):
    lo = np.floor(np.minimum(txy.min(0), sxy.min(0))).astype(int) - 2
    hi = np.ceil(np.maximum(txy.max(0), sxy.max(0))).astype(int) + 2
    w, h = hi - lo + 1
    ti = (txy - lo).astype(int)
    si = (sxy - lo).astype(int)
    acc = np.zeros((h, w, 3))
    count = np.zeros((h, w))
    np.add.at(acc, (si[:, 1], si[:, 0]), sc)
    np.add.at(count, (si[:, 1], si[:, 0]), 1)
    domain = np.zeros((h, w), bool)
    domain[ti[:, 1], ti[:, 0]] = True

    for _ in range(3):
        g = domain.copy()
        g[1:] |= domain[:-1]
        g[:-1] |= domain[1:]
        g[:, 1:] |= domain[:, :-1]
        g[:, :-1] |= domain[:, 1:]
        domain = g & ((count == 0) | domain)

    fixed = (count > 0) & ~domain
    value = np.zeros((h, w, 3))
    value[fixed] = acc[fixed] / count[fixed, None]
    value[domain] = sc.mean(0)
    sum_start = np.zeros((h, w, 3))
    n_start = np.zeros((h, w))
    np.add.at(sum_start, (ti[:, 1], ti[:, 0]), start)
    np.add.at(n_start, (ti[:, 1], ti[:, 0]), 1)
    value[n_start > 0] = sum_start[n_start > 0] / n_start[n_start > 0, None]
    use = (domain | fixed).astype(float)

    for _ in range(6000):
        total = np.zeros_like(value)
        n = np.zeros((h, w))

        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            total += np.roll(value * use[..., None], step, axis)
            n += np.roll(use, step, axis)

        update = domain & (n > 0)
        value[update] = total[update] / n[update, None]

    x = np.clip(txy[:, 0] - lo[0] - 0.5, 0, w - 2)
    y = np.clip(txy[:, 1] - lo[1] - 0.5, 0, h - 2)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    weight = (domain | fixed)[..., None].astype(float)
    top = value * weight
    acc_v = np.zeros((len(txy), 3))
    acc_w = np.zeros((len(txy), 1))

    for dx, dy, k in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        acc_v += top[y0 + dy, x0 + dx] * k
        acc_w += weight[y0 + dy, x0 + dx] * k

    return np.where(acc_w > 1e-6, acc_v / np.maximum(acc_w, 1e-6), start)


def fit(sxy, sc, txy, degree):
    A = basis(sxy, degree)
    keep = np.ones(len(sc), bool)

    for _ in range(6):
        coef = np.linalg.lstsq(A[keep], sc[keep], rcond=None)[0]
        err = np.linalg.norm(A @ coef - sc, axis=1)
        limit = max(np.median(err[keep]) * 2.5, 4.0)
        keep = err < limit

    resid = (sc - A @ coef)[keep]
    out = basis(txy, degree) @ coef
    lo = np.percentile(sc[keep], 2, axis=0)
    hi = np.percentile(sc[keep], 98, axis=0)

    return np.clip(out, lo, hi), float(np.median(np.abs(resid)))


texpos = np.stack([uv[..., 0] * W, (1 - uv[..., 1]) * H], -1)
edge = np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0])
normal = edge / np.maximum(np.linalg.norm(edge, axis=1, keepdims=True), 1e-12)
towards = {"left": np.array([-1.0, 0, 0]), "right": np.array([1.0, 0, 0]), "rear": np.array([0, 1.0, 0]), "top": np.array([0, 0, 1.0])}

for reg in json.load(open(regions_path)):
    view, c, size = reg["view"], reg["centre"], reg["size"]
    poly = reg["poly"]
    ring = reg.get("ring", 28)
    tol = reg.get("tol", 0.025)
    pr = project(view, c, size, pos)
    pts = np.array(poly, float)
    lo, hi = pts.min(0) - ring - 4, pts.max(0) + ring + 4
    near = np.where((pr[..., 0].max(1) >= lo[0]) & (pr[..., 0].min(1) <= hi[0]) & (pr[..., 1].max(1) >= lo[1]) & (pr[..., 1].min(1) <= hi[1]))[0]
    zbuf = np.full((RES, RES), np.inf)

    for t in near:
        r = raster(pr[t, :, :2], RES, RES, 0.6)

        if r is None:
            continue

        xs, ys, bary, _ = r
        d = bary @ pr[t, :, 2]
        np.minimum.at(zbuf, (ys, xs), d)

    inner = mask_of(poly)
    outer = mask_of(poly, ring) & ~mask_of(poly, 3)

    if "within" in reg:
        outer &= mask_of(reg["within"])

    facing = normal @ towards[view]
    target_i, target_s, target_xy, src_xy, src_c = [], [], [], [], []

    for t in near:
        if facing[t] < reg.get("facing", 0.05):
            continue

        r = raster(texpos[t], W, H, 1.5)

        if r is None:
            continue

        tx, ty, bary, strict = r
        p = bary @ pr[t]
        X = np.clip(p[:, 0].astype(int), 0, RES - 1)
        Y = np.clip(p[:, 1].astype(int), 0, RES - 1)
        inside = (p[:, 0] >= 0) & (p[:, 0] < RES) & (p[:, 1] >= 0) & (p[:, 1] < RES)
        seen = inside & (p[:, 2] <= zbuf[Y, X] + tol)
        sel = seen & inner[Y, X]

        if sel.any():
            target_i.append(ty[sel] * W + tx[sel])
            target_s.append(strict[sel])
            target_xy.append(p[sel, :2])

        sel = seen & outer[Y, X] & strict

        if sel.any():
            src_xy.append(p[sel, :2])
            src_c.append(original[ty[sel], tx[sel]])

    if not target_i:
        print("EMPTY", reg["name"])
        continue

    ti = np.concatenate(target_i)
    ts = np.concatenate(target_s)
    txy = np.concatenate(target_xy)
    order = np.argsort(~ts, kind="stable")
    ti, txy = ti[order], txy[order]
    ti, first = np.unique(ti, return_index=True)
    txy = txy[first]
    sxy = np.concatenate(src_xy)
    sc = np.concatenate(src_c).astype(np.float64)

    if len(sc) > 60000:
        pick = rng.choice(len(sc), 60000, replace=False)
        sxy, sc = sxy[pick], sc[pick]

    lum = sc @ np.array([0.2126, 0.7152, 0.0722])
    lo_l, hi_l = reg.get("lum", [0, 256])
    ok = (lum >= lo_l) & (lum <= hi_l)

    if "atlas" in reg:
        ok &= sc[:, 0] - sc[:, 1] > 150
    sxy, sc = sxy[ok], sc[ok]
    if "atlas" in reg:
        x0, y0, x1, y1 = reg["atlas"]
        px, py = ti % W, ti // W
        old = original.reshape(-1, 3)[ti].astype(int)
        keep = (px >= x0) & (px < x1) & (py >= y0) & (py < y1) & (old[:, 0] - old[:, 1] < 100)
        ti, txy = ti[keep], txy[keep]

    out = np.zeros((len(ti), 3))
    groups = [(np.ones(len(sc), bool), np.ones(len(ti), bool))]

    if "split" in reg:
        line = np.array(reg["split"], float)
        sy = sxy[:, 1] - np.interp(sxy[:, 0], line[:, 0], line[:, 1])
        tyy = txy[:, 1] - np.interp(txy[:, 0], line[:, 0], line[:, 1])
        sat = sc.max(1) - sc.min(1)
        blue = (sc[:, 2] > sc[:, 0] + 50) & (sat > 60)
        white = (sc.min(1) > 90) & (sat < 60)
        groups = [((sy < -4) & blue, tyy < 0), ((sy > 4) & white, tyy >= 0)]

    if "angular" in reg:
        cx, cy = reg["angular"]
        sa = np.arctan2(sxy[:, 1] - cy, sxy[:, 0] - cx)
        ta = np.arctan2(txy[:, 1] - cy, txy[:, 0] - cx)
        bins = 48
        sb = ((sa + np.pi) / (2 * np.pi) * bins).astype(int) % bins
        table = np.array([np.median(sc[sb == b], 0) if (sb == b).sum() > 2 else np.full(3, np.nan) for b in range(bins)])
        have = np.where(~np.isnan(table[:, 0]))[0]
        full = np.stack([np.interp(np.arange(bins), have, table[have, k], period=bins) for k in range(3)], 1)
        at = (ta + np.pi) / (2 * np.pi) * bins - 0.5
        out = np.stack([np.interp(at, np.arange(bins), full[:, k], period=bins) for k in range(3)], 1) + rng.normal(0, 2, (len(ti), 1))
        print(reg["name"], "texels", len(ti), "angular", len(have))
        groups = []

    if reg.get("median"):
        out[:] = np.median(sc, 0) + rng.normal(0, 1.5, (len(ti), 1))
        print(reg["name"], "texels", len(ti), "median", np.median(sc, 0))
        groups = []

    if "colour" in reg:
        out[:] = np.array(reg["colour"], float) + rng.normal(0, 2, (len(ti), 1))
        print(reg["name"], "texels", len(ti), "solid")
        groups = []

    for sm, tm in groups:
        if not tm.any():
            continue

        value, noise = fit(sxy[sm], sc[sm], txy[tm], reg.get("degree", 2))

        if reg.get("harmonic", True):
            pick = sm.copy()
            fitted_s, _ = fit(sxy[sm], sc[sm], sxy[sm], reg.get("degree", 2))
            err = np.linalg.norm(fitted_s - sc[sm], axis=1)
            pick[np.where(sm)[0][err > max(np.percentile(err, 85), 10)]] = False
            value = harmonic(sxy[pick], sc[pick], txy[tm], value)
        grain = rng.normal(0, min(noise, 4) * 0.5, (len(value), 1))
        out[tm] = value + grain
        print(reg["name"], "texels", int(tm.sum()), "samples", int(sm.sum()), "mean", np.round(value.mean(0)).astype(int).tolist(), "noise", round(noise, 1))

    if "split" in reg and reg.get("stripe"):
        line = np.array(reg["split"], float)
        tyy = txy[:, 1] - np.interp(txy[:, 0], line[:, 0], line[:, 1])
        k = np.clip(1.5 - np.abs(tyy) / reg.get("stripe_width", 3), 0, 1)[:, None]
        out = out * (1 - k) + np.array(reg["stripe"], float) * k

    if reg.get("feather"):
        m = Image.new("L", (RES, RES), 0)
        ImageDraw.Draw(m).polygon([tuple(p) for p in poly], fill=255)
        from PIL import ImageFilter

        soft = np.asarray(m.filter(ImageFilter.GaussianBlur(reg["feather"]))).astype(float) / 255
        a = np.clip(soft[np.clip(txy[:, 1].astype(int), 0, RES - 1), np.clip(txy[:, 0].astype(int), 0, RES - 1)] * 2 - 1, 0, 1)[:, None]
        old = original.reshape(-1, 3)[ti].astype(float)
        out = old * (1 - a) + out * a

    tex.reshape(-1, 3)[ti] = np.clip(out, 0, 255).astype(np.uint8)

Image.fromarray(tex).save(out_path, quality=95)
print("saved", out_path)
