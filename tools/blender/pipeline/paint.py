import io
import json
import math
import os
import struct
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "characters"))

import etcpak
import swat3_paint as base
import swat_paint as sp

Image.MAX_IMAGE_PIXELS = None
NAME, WORK, OUT, HANDS = sys.argv[1:5]
VIEWS = sys.argv[5:]
SHARP = float(os.environ.get("SHARP", "10"))
CLASS = os.environ.get("CLASS", "character")
BUDGET = json.load(open(os.path.join(HERE, "classes.json")))[CLASS]
ALBEDO = int(os.environ.get("ALBEDO_RES", BUDGET["albedo"]))
RES = int(os.environ.get("PAINT_RES", ALBEDO if os.path.exists(os.path.join(WORK, "source_colour.png")) else min(2048, ALBEDO)))
ETC_RES = int(os.environ.get("ETC_RES", BUDGET["normal_etc"]))
SKINNED = BUDGET["skinned"]
SNAP = float(os.environ.get("SNAP", "0.3"))
AO = float(os.environ.get("AO", "0.45"))
CURVE = float(os.environ.get("CURVE", "0.25"))
NOMINAL = {"front": 0.0, "left": 90.0, "back": 180.0, "right": -90.0}
LUMA = np.array((0.3, 0.59, 0.11), np.float32)
CLOCK = [time.time()]
REPORT = {}
os.makedirs(OUT, exist_ok=True)


def stage(name):
    now = time.time()
    print(f"STAGE {name} {now - CLOCK[0]:.1f}", flush=True)
    CLOCK[0] = now


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-8)


def zup(a):
    return np.stack((a[:, 0], -a[:, 2], a[:, 1]), 1)


def read_mesh(path, skinned):
    doc, blob = sp.read(path)
    prim = doc["meshes"][0]["primitives"][0]
    a = prim["attributes"]
    P = zup(sp.accessor(doc, blob, a["POSITION"]).astype(np.float32))
    N = zup(sp.accessor(doc, blob, a["NORMAL"]).astype(np.float32))
    uv = sp.accessor(doc, blob, a["TEXCOORD_0"]).astype(np.float64)
    tris = sp.accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.int64)
    top = None

    if skinned:
        J = sp.accessor(doc, blob, a["JOINTS_0"]).astype(np.int64)
        W = sp.accessor(doc, blob, a["WEIGHTS_0"]).astype(np.float32)

        if W.dtype != np.float32 or W.max() > 1.5:
            W = W / W.max()

        joints = [doc["nodes"][j]["name"] for j in doc["skins"][0]["joints"]]
        top = [joints[j] for j in J[np.arange(len(J)), W.argmax(1)]]

    return P, N, uv, tris, top


def texels(uv, tris, res):
    tid, bary = sp.raster(uv, tris, res)
    cov = np.flatnonzero(tid.ravel() >= 0)
    f = tid.ravel()[cov]
    b = bary.reshape(-1, 2)[cov]
    w = np.stack((1 - b[:, 0] - b[:, 1], b[:, 0], b[:, 1]), 1).astype(np.float32)

    return cov, f, w


def flood(free, seeds):
    out = seeds & free

    while True:
        g = out.copy()
        g[1:] |= out[:-1]
        g[:-1] |= out[1:]
        g[:, 1:] |= out[:, :-1]
        g[:, :-1] |= out[:, 1:]
        g &= free

        if (g == out).all():
            return out

        out = g


def ref_mask(im):
    a = np.asarray(im, np.float32)
    h, w = a.shape[:2]
    e = max(4, w // 25)
    left, right = a[:, e : e + 10], a[:, w - e - 10 : w - e]
    side = np.concatenate((left, right), 1)
    glob = np.median(side.reshape(-1, 3), 0)
    lm, rm = np.median(left, 1), np.median(right, 1)
    ld, rd = np.abs(lm - glob).max(1), np.abs(rm - glob).max(1)
    rows = np.where((ld < rd)[:, None], lm, rm)
    k = max(3, h // 20)
    pad = np.pad(rows, ((k, k), (0, 0)), mode="edge")
    bg = np.stack([np.median(pad[i : i + 2 * k + 1], 0) for i in range(h)])
    def blue(x):
        return x[..., 2] - (x[..., 0] + x[..., 1]) / 2

    def metric(x):
        return np.maximum(np.abs(x - bg[:, None, :]).max(-1), 2.0 * np.abs(blue(x) - blue(bg)[:, None]))

    dist = metric(a)
    noise = np.median(metric(side)) * 1.5 + 2
    thr = max(14.0, 3.0 * noise)
    m = dist > thr

    if m.mean() < 0.04:
        thr = np.percentile(dist, 70)
        m = dist > thr

    m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5))) > 127
    sw, sh = max(1, w // 4), max(1, h // 4)
    small = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((sw, sh), Image.BOX)) > 90
    seeds = np.zeros_like(small)
    seeds[:, 0] = seeds[:, -1] = True
    seeds[0] = seeds[-1] = True
    outside = flood(~small, seeds)
    body = np.asarray(Image.fromarray(((~outside) * 255).astype(np.uint8)).resize((w, h), Image.NEAREST)) > 127
    closed = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    m = (np.asarray(closed) > 127) & body
    m[:, :e] = False
    m[:, w - e :] = False
    REPORT.setdefault("masks", []).append({"thr": round(float(thr), 1), "noise": round(float(noise), 1), "cover": round(float(m.mean()), 3)})
    print("MASK thr", round(float(thr), 1), "noise", round(float(noise), 1), "cover", round(float(m.mean()), 3), flush=True)

    return m, bg


def split_sheet(path, panels, order):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    out = []
    os.makedirs(os.path.join(WORK, "views"), exist_ok=True)

    for i, kind in enumerate(order[:panels]):
        x0, x1 = w * i // panels, w * (i + 1) // panels
        trim = max(2, (x1 - x0) // 60)
        p = os.path.join(WORK, "views", kind + ".png")
        im.crop((x0 + trim, 0, x1 - trim, h)).save(p)
        out.append(f"{kind}={p}")

    return out


def expand(specs):
    out = []
    panels = int(os.environ.get("PANELS", "4"))
    order = os.environ.get("ORDER", "front,left,back,right").split(",")

    for spec in specs:
        kind, path = spec.split("=", 1)

        if kind == "sheet":
            out.extend(split_sheet(path, panels, order))
        else:
            out.append(spec)

    return out


def feather(mask, steps=6, size=5):
    m = Image.fromarray((mask * 255).astype(np.uint8))
    acc = np.zeros(mask.shape, np.float32)

    for _ in range(steps):
        m = m.filter(ImageFilter.MinFilter(size))
        acc += np.asarray(m, np.float32) / 255

    return acc / steps


def bbox(m):
    ys, xs = np.nonzero(m)

    return xs.min(), xs.max(), ys.min(), ys.max()


def camera(yaw, pitch):
    y, p = math.radians(yaw), math.radians(pitch)
    fwd = np.array((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)))
    right = np.array((math.cos(y), math.sin(y), 0.0))
    up = np.cross(fwd, right)

    return right, up, fwd


def project(P, cam, fit):
    right, up, toward = cam
    s, ox, oy = fit

    return np.stack((ox + s * (P @ right), oy - s * (P @ up)), 1), P @ toward


def silhouette(xy, tris, size):
    im = Image.new("L", size, 0)
    pen = ImageDraw.Draw(im)

    for t in tris:
        pen.polygon([tuple(p) for p in xy[t]], fill=255)

    return np.asarray(im) > 0


def fit_view(P, tris, mask, yaw0, span, step=4, pitches=(-8, 0, 8)):
    small = 256 / mask.shape[0]
    m = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).resize((int(mask.shape[1] * small), 256), Image.BOX)) > 127
    x0, x1, y0, y1 = bbox(m)
    sub = tris[:: max(1, len(tris) // 4000)]

    def score(yaw, pitch, k=1.0, dx=0.0, dy=0.0):
        cam = camera(yaw, pitch)
        q, _ = project(P, cam, (1.0, 0.0, 0.0))
        h = q[:, 1].max() - q[:, 1].min()
        s = (y1 - y0) / h * k
        q = q * s
        ox = (x0 + x1) / 2 - (q[:, 0].min() + q[:, 0].max()) / 2 + dx
        oy = y1 - q[:, 1].max() + dy
        sil = silhouette(q + (ox, oy), sub, (m.shape[1], m.shape[0]))
        iou = (sil & m).sum() / max((sil | m).sum(), 1)

        return iou, (s / small, ox / small, oy / small)

    best = None

    for yaw in np.arange(yaw0 - span, yaw0 + span + 0.1, step):
        for pitch in pitches:
            iou, fit = score(yaw, pitch)

            if best is None or iou > best[0]:
                best = (iou, yaw, pitch, fit, 1.0, 0.0, 0.0)

    for _ in range(2):
        iou, yaw, pitch, fit, k, dx, dy = best

        for kk in np.arange(k - 0.08, k + 0.081, 0.02):
            r = score(yaw, pitch, kk, dx, dy)

            if r[0] > best[0]:
                best = (r[0], yaw, pitch, r[1], kk, dx, dy)

        iou, yaw, pitch, fit, k, dx, dy = best

        for ddx in np.arange(-8, 8.1, 2):
            for ddy in np.arange(-6, 6.1, 2):
                r = score(yaw, pitch, k, dx + ddx, dy + ddy)

                if r[0] > best[0]:
                    best = (r[0], yaw, pitch, r[1], k, dx + ddx, dy + ddy)

        iou, yaw, pitch, fit, k, dx, dy = best

        for yy in np.arange(yaw - 4, yaw + 4.1, 2):
            for pp in np.arange(pitch - 4, pitch + 4.1, 2):
                r = score(yy, pp, k, dx, dy)

                if r[0] > best[0]:
                    best = (r[0], yy, pp, r[1], k, dx, dy)

    return best[:4]


def depth_buffer(xy, depth, tris, w, h):
    zb = np.full((h, w), -1e9, np.float32)

    for t in tris:
        p = xy[t]
        lo = np.maximum(np.floor(p.min(0)).astype(int), 0)
        hi = np.minimum(np.ceil(p.max(0)).astype(int), (w - 1, h - 1))

        if (hi < lo).any():
            continue

        d = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (p[1, 1] - p[0, 1])

        if abs(d) < 1e-9:
            continue

        ys, xs = np.mgrid[lo[1] : hi[1] + 1, lo[0] : hi[0] + 1]
        b1 = ((xs - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (ys - p[0, 1])) / d
        b2 = ((p[1, 0] - p[0, 0]) * (ys - p[0, 1]) - (xs - p[0, 0]) * (p[1, 1] - p[0, 1])) / d
        b0 = 1 - b1 - b2
        inside = (b0 >= -0.01) & (b1 >= -0.01) & (b2 >= -0.01)
        z = b0 * depth[t[0]] + b1 * depth[t[1]] + b2 * depth[t[2]]
        sl = zb[lo[1] : hi[1] + 1, lo[0] : hi[0] + 1]
        np.maximum(sl, np.where(inside, z, -1e9), out=sl)

    return zb


def bilinear3(img, x, y):
    h, w = img.shape[:2]
    x = np.clip(x, 0, w - 1.001)
    y = np.clip(y, 0, h - 1.001)
    i, j = x.astype(int), y.astype(int)
    fx, fy = (x - i)[:, None], (y - j)[:, None]

    return img[j, i] * (1 - fx) * (1 - fy) + img[j, i + 1] * fx * (1 - fy) + img[j + 1, i] * (1 - fx) * fy + img[j + 1, i + 1] * fx * fy


def views(P, N, tris, pos, nrm):
    acc = np.zeros((len(pos), 3), np.float32)
    wsum = np.zeros(len(pos), np.float32)
    macc = np.zeros((len(pos), 3), np.float32)
    msum = np.zeros(len(pos), np.float32)
    fg = []
    report = []

    specs = expand(VIEWS)
    many = len(specs) >= 3

    for spec in specs:
        kind, path = spec.split("=", 1)
        im = Image.open(path).convert("RGB")
        img = np.asarray(im, np.float32) / 255
        mask, bg = ref_mask(im)

        if mask.sum() < 100:
            print("WARN view", kind, "has no foreground, skipped", flush=True)
            continue

        span = 75 if kind == "front" and not many else 8
        iou, yaw, pitch, fit = fit_view(P, tris, mask, NOMINAL[kind], span, 4 if span > 8 else 2, (-8, 0, 8) if span > 8 else (0,))
        swapped = False

        if kind in ("left", "right"):
            other = fit_view(P, tris, mask, -NOMINAL[kind], span, 2, (0,))

            if other[0] > iou + 0.01:
                iou, yaw, pitch, fit = other
                swapped = True

        cam = camera(yaw, pitch)
        shown = {"left": "right", "right": "left"}[kind] if swapped else kind
        report.append({"view": kind, "shows": shown, "path": path, "yaw": float(yaw), "pitch": float(pitch), "iou": round(float(iou), 3), "swapped": swapped})
        print("VIEW", kind, "yaw", yaw, "pitch", pitch, "iou", round(float(iou), 3), "swapped" if swapped else "", flush=True)
        h, w = mask.shape
        vxy, vdepth = project(P, cam, fit)
        zb = depth_buffer(vxy, vdepth, tris, w, h)
        inner = feather(mask)
        fg.append(img[mask][:: 7])
        eps = 0.012

        for mirror in ((False,) if many else (False, True)):
            p = pos * np.array((-1, 1, 1), np.float32) if mirror else pos
            n = nrm * np.array((-1, 1, 1), np.float32) if mirror else nrm
            xy, d = project(p, cam, fit)
            facing = np.clip(n @ cam[2], 0, 1)
            x, y = xy[:, 0], xy[:, 1]
            ok = (x >= 0) & (x < w - 1) & (y >= 0) & (y < h - 1)
            xi, yi = np.clip(x.astype(int), 0, w - 1), np.clip(y.astype(int), 0, h - 1)
            near = zb[yi, xi]

            for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                near = np.maximum(near, zb[np.clip(yi + dy, 0, h - 1), np.clip(xi + dx, 0, w - 1)])

            vis = ok & (d > near - eps)
            wt = vis * facing**SHARP * inner[yi, xi]
            col = bilinear3(img, x, y)

            if mirror:
                macc += col * wt[:, None]
                msum += wt
            else:
                acc += col * wt[:, None]
                wsum += wt

    REPORT["views"] = report
    seen = wsum > 0.05
    use_m = ~seen & (msum > 0.05)
    c = np.zeros((len(pos), 3), np.float32)
    c[seen] = acc[seen] / wsum[seen, None]
    c[use_m] = macc[use_m] / msum[use_m, None]
    known = seen | use_m
    REPORT["seen"] = round(float(seen.mean()), 3)
    REPORT["mirrored"] = round(float(use_m.mean()), 3)
    print("PROJECT seen", REPORT["seen"], "mirrored", REPORT["mirrored"], flush=True)

    return c, known, np.concatenate(fg)


def push3(total, count):
    if min(count.shape) <= 2:
        w = count.sum()

        return np.broadcast_to(total.sum((0, 1, 2)) / max(w, 1e-6), total.shape).copy()

    sh = tuple((d + 1) // 2 * 2 for d in count.shape)
    t = np.zeros(sh + (3,), np.float32)
    n = np.zeros(sh, np.float32)
    t[: count.shape[0], : count.shape[1], : count.shape[2]] = total
    n[: count.shape[0], : count.shape[1], : count.shape[2]] = count
    half = tuple(d // 2 for d in sh)
    tc = t.reshape(half[0], 2, half[1], 2, half[2], 2, 3).sum((1, 3, 5))
    nc = n.reshape(half[0], 2, half[1], 2, half[2], 2).sum((1, 3, 5))
    low = push3(tc, nc)
    up = low.repeat(2, 0).repeat(2, 1).repeat(2, 2)[: count.shape[0], : count.shape[1], : count.shape[2]]
    a = np.clip(count, 0, 1)[..., None]

    return total / np.maximum(count, 1e-6)[..., None] * a + up * (1 - a)


def trilinear(grid, f):
    i = np.floor(f).astype(int)
    t = (f - i).astype(np.float32)
    out = np.zeros((len(f), 3), np.float32)

    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
                idx = np.minimum(i + (dx, dy, dz), np.array(grid.shape[:3]) - 1)
                out += grid[idx[:, 0], idx[:, 1], idx[:, 2]] * w[:, None]

    return out


def diffuse(pos, c, known):
    vox = 0.01
    lo = pos.min(0) - vox * 2
    f = (pos - lo) / vox
    idx = f.astype(int)
    shape = tuple(idx.max(0) + 3)
    total = np.zeros(shape + (3,), np.float32)
    count = np.zeros(shape, np.float32)
    np.add.at(total, tuple(idx[known].T), c[known])
    np.add.at(count, tuple(idx[known].T), 1)
    grid = push3(total, count)
    out = c.copy()
    out[~known] = trilinear(grid, f[~known] - 0.5)
    print("DIFFUSE texels", int((~known).sum()), flush=True)

    return out


def kmeans(X, k, seed=3):
    rng = np.random.default_rng(seed)
    C = X[rng.choice(len(X), k, replace=False)]

    for _ in range(20):
        lab = ((X[:, None] - C[None]) ** 2).sum(-1).argmin(1)

        for i in range(k):
            if (lab == i).any():
                C[i] = X[lab == i].mean(0)

    lab = ((X[:, None] - C[None]) ** 2).sum(-1).argmin(1)

    return C, np.bincount(lab, minlength=k) / len(X)


def regrade(own, proj, known):
    amount = float(os.environ.get("REGRADE", "0.5"))
    C, _ = kmeans(own[:: max(1, len(own) // 30000)].copy(), 8)
    lab = np.zeros(len(own), np.int64)

    for a in range(0, len(own), 1 << 18):
        lab[a : a + (1 << 18)] = ((own[a : a + (1 << 18), None] - C[None]) ** 2).sum(-1).argmin(1)

    out = own.copy()
    gains = []

    for i in range(len(C)):
        sel = (lab == i) & known

        if sel.sum() < 500:
            gains.append(None)
            continue

        gain = np.clip(proj[sel].mean(0) / np.maximum(own[sel].mean(0), 0.02), 0.7, 1.4)
        part = lab == i
        out[part] = np.clip(own[part] * (1 - amount + amount * gain), 0, 1)
        gains.append([round(float(g), 2) for g in gain])

    REPORT["regrade"] = gains
    print("REGRADE gains", gains, flush=True)

    return out


def palette(c, fg, snap=None):
    snap = SNAP if snap is None else snap
    X = fg[np.random.default_rng(1).choice(len(fg), min(len(fg), 30000), replace=False)]
    C, share = kmeans(X, 10)
    lab = np.zeros(len(c), np.int64)

    for a in range(0, len(c), 1 << 18):
        lab[a : a + (1 << 18)] = ((c[a : a + (1 << 18), None] - C[None]) ** 2).sum(-1).argmin(1)

    snapped = c * (1 - snap) + C[lab] * snap
    REPORT["palette"] = [[int(v * 255) for v in col] + [round(float(s), 3)] for col, s in zip(C, share)]

    return snapped, C, share, lab


def curvature(n, cover):
    x, y = n[..., 0], n[..., 1]
    dx = np.zeros_like(x)
    dy = np.zeros_like(y)
    dx[:, 1:-1] = (x[:, 2:] - x[:, :-2]) * 0.5
    dy[1:-1, :] = (y[:-2, :] - y[2:, :]) * 0.5
    k = (dx + dy) * cover

    for axis in (0, 1, 0, 1):
        k = (np.roll(k, 1, axis) + 2 * k + np.roll(k, -1, axis)) * 0.25

    return np.clip(k * 6, -1, 1)


def shrink(n, size):
    k = n.shape[0] // size

    return unit(n.reshape(size, k, size, k, 3).mean((1, 3)))


def normals():
    size = int(BUDGET["normal"])
    raw = np.asarray(Image.open(os.path.join(WORK, "normal.png")).convert("RGB").resize((size, size), Image.LANCZOS), np.float32) / 255 * 2 - 1
    n = unit(raw)
    bad = n[..., 2] < 0.35
    n[bad] = (0.0, 0.0, 1.0)
    REPORT["normal_flattened"] = round(float(bad.mean()), 4)
    print("NORMAL flattened texels", REPORT["normal_flattened"], flush=True)
    n = unit(n)
    rgb = (np.clip(n * 0.5 + 0.5, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(rgb, "RGB").save(os.path.join(OUT, NAME + ".normal.png"), optimize=True)
    chain = [shrink(n, ETC_RES)]

    while chain[-1].shape[0] > 4:
        chain.append(shrink(chain[-1], chain[-1].shape[0] // 2))

    out = bytearray(b"DFE2")
    out += struct.pack("<HHBB", ETC_RES, ETC_RES, len(chain), 2)

    for level in chain:
        h = level.shape[0]
        rg = np.zeros((h, h, 4), np.uint8)
        rg[..., :2] = (np.clip(level[..., :2] * 0.5 + 0.5, 0, 1) * 255 + 0.5).astype(np.uint8)
        rg[..., 3] = 255
        data = etcpak.compress_eac_rg(rg.tobytes(), h, h)
        out += struct.pack("<I", len(data)) + data

    open(os.path.join(OUT, NAME + ".normal.etc"), "wb").write(out)

    return n


def kinds(P, tris, top):
    kind = np.zeros(len(P), np.int64)

    for i, t in enumerate(top):
        if t.startswith("DEF-head"):
            kind[i] = 1
        elif t.startswith(("DEF-hand", "DEF-f_", "DEF-thumb", "DEF-foot", "DEF-toe")) or (t.startswith("DEF-shin") and P[i, 2] < 0.27):
            kind[i] = 2

    return np.array([np.bincount(kind[t], minlength=3).argmax() for t in tris])


def albedo():
    P, N, uv, tris, _ = read_mesh(os.path.join(WORK, "low_src.glb"), False)
    cov, f, w = texels(uv, tris, RES)
    pos = (P[tris[f]] * w[..., None]).sum(1)
    nrm = unit((N[tris[f]] * w[..., None]).sum(1))
    stage("raster")
    src = os.path.join(WORK, "source_colour.png")
    own = None

    if os.path.exists(src):
        own = np.asarray(Image.open(src).convert("RGB").resize((RES, RES), Image.LANCZOS), np.float32).reshape(-1, 3)[cov] / 255

    if VIEWS:
        c, known, fg = views(P, N, tris, pos, nrm)
        stage("project")

        fits = [v["iou"] for v in REPORT.get("views", [])]

        if own is not None and fits and min(fits) >= float(os.environ.get("REGRADE_IOU", "0.72")):
            c = regrade(own, c, known)
            stage("regrade")
        elif own is not None:
            print("REGRADE skipped, view fit", fits, flush=True)
            c = own
        else:
            c = diffuse(pos, c, known)

        c, C, share, lab = palette(c, fg, 0.12 if own is not None else SNAP)
    elif own is not None:
        c = own
        C, share = kmeans(c[:: max(1, len(c) // 30000)].copy(), 10)
    else:
        c = np.full((len(pos), 3), 0.6, np.float32)
        C, share = c[:10].copy(), np.full(10, 0.1)
        print("WARN no reference and no source texture, grey albedo", flush=True)

    stage("fill_palette")
    n = normals()
    cover = np.zeros(RES * RES, np.float32)
    cover[cov] = 1
    cover = cover.reshape(RES, RES)
    if n.shape[0] > RES:
        nr = shrink(n, RES)
    elif n.shape[0] < RES:
        k = RES // n.shape[0]
        nr = n.repeat(k, 0).repeat(k, 1)
    else:
        nr = n
    bend = curvature(nr, cover).ravel()[cov]
    ao = np.asarray(Image.open(os.path.join(WORK, "ao.png")).convert("L").filter(ImageFilter.GaussianBlur(1.5)).resize((RES, RES), Image.BILINEAR), np.float32).ravel()[cov] / 255
    shade = (1 - AO + AO * ao) * (1 + CURVE * bend)
    c *= (shade / max(shade.mean(), 1e-3))[:, None]
    canvas = np.zeros((RES * RES, 3), np.float32)
    canvas[cov] = np.clip(c, 0, 1)
    canvas = canvas.reshape(RES, RES, 3)
    filled = sp.pull_push(canvas * cover[..., None], cover)
    canvas = canvas * cover[..., None] + filled * (1 - cover[..., None])
    img = Image.fromarray((np.clip(canvas, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    stage("shade_normals")

    return img.resize((ALBEDO, ALBEDO), Image.LANCZOS), C, share


def mask(img, C, share):
    size = 2048
    P, N, uv, tris, top = read_mesh(os.path.join(OUT, NAME + ".glb"), True)
    tri_kind = kinds(P, tris, top)
    im = Image.new("L", (size, size), 0)
    pen = ImageDraw.Draw(im)

    for t, k in zip(tris, tri_kind):
        pen.polygon([(uv[i, 0] * size, uv[i, 1] * size) for i in t], fill=int(k) + 1)

    reg = np.asarray(im)
    c = np.asarray(img.resize((size, size), Image.BOX), np.float32) / 255
    sat = (C.max(1) - C.min(1)) / np.maximum(C.max(1), 1e-6)
    lumC = C @ LUMA
    team = int(np.argmax(share * (sat > 0.22) * (lumC > 0.12)))
    tc = C[team]
    dist = np.abs(c - tc).sum(2)
    others = np.min([np.abs(c - C[i]).sum(2) for i in range(len(C)) if i != team], axis=0)
    mx, mn = c.max(2), c.min(2)
    s = (mx - mn) / np.maximum(mx, 1e-6)
    lum = c @ LUMA
    tsat = sat[team]
    accent = (s > max(tsat + 0.2, 0.45)) & (lum > 0.25)
    white = (lum > 0.62) & (s < 0.18)
    teamed = (dist < others) & (dist < 0.35)
    R = teamed & (reg >= 1) & ~accent & ~white
    G = ~teamed & (reg == 2) & ~accent & ~white
    B = (reg == 3) & ~teamed & ~accent & ~white
    layers = [Image.fromarray((m * 255).astype(np.uint8)).resize((512, 512), Image.BOX) for m in (R, G, B)]
    out = Image.merge("RGB", layers)
    out.save(os.path.join(OUT, NAME + ".mask.png"), optimize=True)
    sp.etc(out, os.path.join(OUT, NAME + ".mask.etc"), 512)
    L = np.asarray(img.convert("RGB").resize((512, 512), Image.BOX), np.float32) @ LUMA
    means = []

    for m in layers:
        wm = np.asarray(m, np.float32) / 255
        means.append(float((L * wm).sum() / wm.sum() / 255) if wm.sum() > 0 else 0.5)

    REPORT["team_colour"] = [int(v * 255) for v in tc]
    REPORT["mask_cover"] = [round(float((np.asarray(m) > 127).mean()), 3) for m in layers]
    print("MASK team", REPORT["team_colour"], "cover", REPORT["mask_cover"], flush=True)

    return means, reg, c


def hands(reg, c):
    if not os.path.exists(HANDS):
        return

    im = np.asarray(Image.open(HANDS).convert("RGB"), np.float32) / 255
    sat = (im.max(2) - im.min(2)) / np.maximum(im.max(2), 1e-6)
    sleeve = np.clip((im[..., 2] - np.maximum(im[..., 0], im[..., 1]) - 0.06) / 0.1, 0, 1) * np.clip((sat - 0.25) / 0.15, 0, 1)
    glove = 1 - sleeve
    P, N, uv, tris, top = read_mesh(os.path.join(OUT, NAME + ".glb"), True)
    size = c.shape[0]
    lab = Image.new("L", (size, size), 0)
    pen = ImageDraw.Draw(lab)
    fore = np.array([t.startswith("DEF-forearm") for t in top])
    hand = np.array([t.startswith(("DEF-hand", "DEF-f_", "DEF-thumb")) for t in top])

    for t in tris:
        v = 1 if fore[t].sum() >= 2 else 2 if hand[t].sum() >= 2 else 0

        if v:
            pen.polygon([(uv[i, 0] * size, uv[i, 1] * size) for i in t], fill=v)

    lab = np.asarray(lab)
    targets = []

    for v in (1, 2):
        sel = c[lab == v]

        if len(sel) > 50 and v == 1:
            lum = sel @ LUMA
            sel = sel[lum >= np.percentile(lum, 60)]

        targets.append(np.median(sel, 0) if len(sel) > 50 else np.array((0.5, 0.5, 0.5), np.float32))

    out = im.copy()

    for wm, tgt in ((sleeve, targets[0]), (glove, targets[1])):
        mean = (im * wm[..., None]).sum((0, 1)) / max(wm.sum(), 1)
        lum = (im @ LUMA) / max(mean @ LUMA, 1e-3)
        out = out * (1 - wm[..., None]) + np.clip(lum[..., None] * tgt, 0, 1) * wm[..., None]

    pic = Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    pic.save(os.path.join(OUT, f"vmhands_{NAME}.jpg"), quality=92, subsampling=0)
    sp.etc(pic, os.path.join(OUT, f"vmhands_{NAME}.etc"), pic.width)
    REPORT["hands"] = [[int(x * 255) for x in t] for t in targets]


def main():
    img, C, share = albedo()
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=int(os.environ.get("JQ", "92")), optimize=True, subsampling=0)
    data = buf.getvalue()
    model = os.path.join(WORK, "model")
    sp.replace_image(os.path.join(model, NAME + ".glb"), os.path.join(OUT, NAME + ".glb"), data)

    for suffix in (".lod1.glb", ".lod2.glb"):
        base.strip_image(os.path.join(model, NAME + suffix), os.path.join(OUT, NAME + suffix))

    decoded = Image.open(io.BytesIO(data))
    sp.etc(decoded, os.path.join(OUT, NAME + ".m1.etc"), BUDGET["etc"])

    if SKINNED:
        means, reg, c = mask(decoded, C, share)
        open(os.path.join(OUT, NAME + ".parts"), "wb").write(struct.pack("<3f", *means))
        hands(reg, c)
    REPORT["albedo_jpeg"] = len(data)
    json.dump(REPORT, open(os.path.join(WORK, "paint.json"), "w"), indent=1)
    stage("pack")


main()
