import io
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.environ.get("CHARS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))

import swat3_paint as base
import swat_paint as sp

Image.MAX_IMAGE_PIXELS = None
SRC, NORMAL, MODEL, OUT = sys.argv[1:5]
REF = sys.argv[5] if len(sys.argv) > 5 else ""
VMHANDS = sys.argv[6] if len(sys.argv) > 6 else ""
RES = 4096
NAVY = np.array((40, 47, 86), np.float32) / 255
CHARCOAL = 0.12
VISOR = np.array((0.62, 0.74, 1.0), np.float32)
L1 = np.array((0.35, 0.8, 0.5), np.float32) / np.linalg.norm((0.35, 0.8, 0.5))
L2 = np.array((-0.5, 0.3, -0.6), np.float32) / np.linalg.norm((-0.5, 0.3, -0.6))
DETAIL = float(os.environ.get("DETAIL", "0.9"))
FACET = float(os.environ.get("FACET", "0.7"))
os.makedirs(OUT, exist_ok=True)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-8)


def mesh(path):
    doc, blob = sp.read(path)
    prim = doc["meshes"][0]["primitives"][0]
    a = prim["attributes"]
    P = sp.accessor(doc, blob, a["POSITION"]).astype(np.float32)
    N = sp.accessor(doc, blob, a["NORMAL"]).astype(np.float32)
    uv = sp.accessor(doc, blob, a["TEXCOORD_0"]).astype(np.float64)
    J = sp.accessor(doc, blob, a["JOINTS_0"]).astype(np.int64)
    W = sp.accessor(doc, blob, a["WEIGHTS_0"])
    tris = sp.accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.int64)
    joints = [doc["nodes"][j]["name"] for j in doc["skins"][0]["joints"]]
    top = [joints[j] for j in J[np.arange(len(J)), W.argmax(1)]]

    return P, N, uv, tris, top


def kinds(P, tris, top):
    kind = np.zeros(len(P), np.int64)

    for i, t in enumerate(top):
        if t.startswith("DEF-head"):
            kind[i] = 1
        elif t.startswith(("DEF-hand", "DEF-f_", "DEF-thumb", "DEF-foot", "DEF-toe")) or (t.startswith("DEF-shin") and P[i, 1] < 0.27):
            kind[i] = 2

    return np.array([np.bincount(kind[t], minlength=3).argmax() for t in tris])


def frames(P, uv, tris):
    p0, p1, p2 = P[tris[:, 0]], P[tris[:, 1]], P[tris[:, 2]]
    t0, t1, t2 = uv[tris[:, 0]], uv[tris[:, 1]], uv[tris[:, 2]]
    e1, e2 = p1 - p0, p2 - p0
    d1, d2 = (t1 - t0).astype(np.float32), (t2 - t0).astype(np.float32)
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(np.abs(det) < 1e-12, 1e-12, det)[:, None]
    T = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det
    B = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det
    fn = unit(np.cross(e1, e2))

    return unit(T), unit(-B), fn


def patches(P, tris, fn, cloth, cap):
    key = np.round(P / 0.0005).astype(np.int64)
    _, vid = np.unique(key, axis=0, return_inverse=True)
    vid = vid.ravel()
    edges = {}

    for f, t in enumerate(tris):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            e = tuple(sorted((vid[t[a]], vid[t[b]])))
            edges.setdefault(e, []).append(f)

    nbr = [[] for _ in range(len(tris))]

    for fs in edges.values():
        for a in fs:
            for b in fs:
                if a != b:
                    nbr[a].append(b)

    q = P[tris]
    area = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) / 2
    lab = np.full(len(tris), -1, np.int64)
    rng = np.random.default_rng(7)
    order = rng.permutation(len(tris))
    k = 0

    for s in order:
        if lab[s] >= 0 or not cloth[s]:
            continue

        lab[s] = k
        grow = [s]
        total = area[s]
        i = 0

        while i < len(grow) and total < cap:
            for nb in nbr[grow[i]]:
                if lab[nb] < 0 and cloth[nb] and fn[nb] @ fn[s] > 0.75 and total < cap:
                    lab[nb] = k
                    grow.append(nb)
                    total += area[nb]

            i += 1

        k += 1

    pn = np.zeros((k, 3), np.float32)
    np.add.at(pn, lab[lab >= 0], fn[lab >= 0] * area[lab >= 0, None])
    pn = unit(pn)
    jitter = rng.uniform(-1, 1, k).astype(np.float32)

    return lab, pn, jitter


def back_projection(pos, nrm, ref):
    im = np.asarray(Image.open(ref).convert("RGB"), np.float32) / 255
    x0, x1, y0, y1 = 0.2, -0.2, 1.47, 1.14
    rx0, rx1, ry0, ry1 = 664, 1384, 600, 1290
    back = (nrm[:, 2] < -0.35) & (np.abs(pos[:, 0]) < 0.205) & (pos[:, 1] > y1 - 0.01) & (pos[:, 1] < y0 + 0.01)
    bx = np.clip(((pos[:, 0] + 0.2) / 0.01).astype(int), 0, 39)
    by = np.clip(((pos[:, 1] - 1.0) / 0.01).astype(int), 0, 59)
    depth = np.full((40, 60), 9.0, np.float32)
    np.minimum.at(depth, (bx[back], by[back]), pos[back, 2])
    outer = back & (pos[:, 2] < depth[bx, by] + 0.03)
    u = rx0 + (pos[:, 0] - x0) / (x1 - x0) * (rx1 - rx0)
    v = ry0 + (pos[:, 1] - y0) / (y1 - y0) * (ry1 - ry0)
    u = np.clip(u, 0, im.shape[1] - 2)
    v = np.clip(v, 0, im.shape[0] - 2)
    col = np.stack([sp.bilinear(im[..., c], np.stack((u / im.shape[1], v / im.shape[0]), 1)) for c in range(3)], 1)
    blue = (col[:, 2] - col[:, 0]) > 0.07
    gear = (~blue).astype(np.float32)
    edge = np.clip(np.minimum.reduce([(pos[:, 0] + 0.205) / 0.02, (0.205 - pos[:, 0]) / 0.02, (y0 + 0.01 - pos[:, 1]) / 0.02, (pos[:, 1] - y1 + 0.01) / 0.02]), 0, 1)

    return outer, col, gear * edge


def grade(c, tri_kind):
    mx, mn = c.max(1), c.min(1)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    lum = c @ np.array((0.3, 0.59, 0.11), np.float32)
    wb = np.clip((c[:, 2] - np.maximum(c[:, 0], c[:, 1]) - 0.08) / 0.08, 0, 1) * np.clip((sat - 0.3) / 0.15, 0, 1)
    wb *= tri_kind != 1
    mean = (c * wb[:, None]).sum(0) / max(wb.sum(), 1)
    c = c * (1 - wb[:, None]) + c * (NAVY / mean) * wb[:, None]
    grey = np.clip((0.2 - sat) / 0.08, 0, 1) * np.clip((lum - 0.26) / 0.08, 0, 1) * np.clip((0.78 - lum) / 0.08, 0, 1)
    grey *= tri_kind == 0
    target = CHARCOAL + (lum - 0.26) * 0.35
    k = np.minimum(target / np.maximum(lum, 1e-3), 1.0)
    c = c * (1 - grey[:, None]) + c * k[:, None] * grey[:, None]
    boot = (tri_kind == 2) * (1 - wb) * np.clip((0.35 - lum) / 0.1, 0, 1)
    grey_of = (c @ np.array((0.3, 0.59, 0.11), np.float32))[:, None] * np.array((1.0, 0.98, 1.06), np.float32)
    c = c * (1 - 0.75 * boot[:, None]) + grey_of * 0.75 * boot[:, None]
    cups = np.clip((0.2 - sat) / 0.08, 0, 1) * np.clip((lum - 0.42) / 0.08, 0, 1) * (tri_kind == 1)
    c = c * (1 - cups[:, None] * 0.4)
    cyan = np.clip((np.minimum(c[:, 1], c[:, 2]) - c[:, 0] - 0.1) / 0.1, 0, 1) * (tri_kind == 1)
    vis = lum[:, None] * VISOR[None] * 1.15
    c = c * (1 - cyan[:, None]) + vis * cyan[:, None]
    print("GRADE cloth mean", (mean * 255).round(1), "texels cloth", int(wb.sum()), "grey", int(grey.sum()), "visor", int(cyan.sum()))

    return c, wb


def body():
    P, N, uv, tris, top = mesh(os.path.join(MODEL, "swat.glb"))
    tri_kind = kinds(P, tris, top)
    src = np.asarray(Image.open(SRC).convert("RGB").resize((RES, RES), Image.LANCZOS), np.float32) / 255
    nmap = np.asarray(Image.open(NORMAL).convert("RGB").resize((RES, RES), Image.LANCZOS), np.float32) / 255 * 2 - 1
    tid, bary = sp.raster(uv, tris, RES)
    cov = np.flatnonzero(tid.ravel() >= 0)
    f = tid.ravel()[cov]
    b = bary.reshape(-1, 2)[cov]
    w = np.stack((1 - b[:, 0] - b[:, 1], b[:, 0], b[:, 1]), 1).astype(np.float32)
    pos = (P[tris[f]] * w[..., None]).sum(1)
    nrm = unit((N[tris[f]] * w[..., None]).sum(1))
    T, B, fn = frames(P, uv, tris)
    c = src.reshape(-1, 3)[cov].copy()
    tk = tri_kind[f]
    c, wb = grade(c, tk)
    centre = uv[tris].mean(1)
    cx = np.clip((centre[:, 0] * RES).astype(int), 0, RES - 1)
    cy = np.clip((centre[:, 1] * RES).astype(int), 0, RES - 1)
    sc = src[cy, cx]
    cloth_tri = ((sc[:, 2] - np.maximum(sc[:, 0], sc[:, 1])) > 0.08) & (tri_kind != 1)
    lab, pn, jitter = patches(P, tris, fn, cloth_tri, 0.0028)
    pl = lab[f]
    has = pl >= 0
    facet = np.ones(len(c), np.float32)
    facet[has] = 1 + FACET * ((pn[pl[has]] @ L1) - (nrm[has] @ L1)) + 0.06 * jitter[pl[has]]
    facet = np.clip(facet, 0.72, 1.28)
    c *= (1 + (facet - 1) * wb)[:, None]
    tn = nmap.reshape(-1, 3)[cov]
    t = unit(T[f] - nrm * (T[f] * nrm).sum(1, keepdims=True))
    bt = unit(B[f] - nrm * (B[f] * nrm).sum(1, keepdims=True))
    dn = unit(tn[:, :1] * t + tn[:, 1:2] * bt + tn[:, 2:3] * nrm)

    def light(n):
        return 0.55 + 0.45 * np.clip(n @ L1, 0, 1) + 0.2 * np.clip(n @ L2, 0, 1)

    ratio = np.clip(light(dn) / light(nrm), 0.6, 1.4)
    tilt = np.clip(1 - tn[:, 2] / np.maximum(np.linalg.norm(tn, axis=1), 1e-6), 0, 1)
    shade = (1 + (ratio - 1) * DETAIL) * (1 - np.clip(tilt * 0.5, 0, 0.2))
    c *= shade[:, None]

    if REF:
        outer, col, a = back_projection(pos, nrm, REF)
        a = a * outer
        c = c * (1 - a[:, None]) + col * a[:, None]
        print("BACK texels", int((a > 0.5).sum()))

    canvas = src.reshape(-1, 3).copy()
    canvas[cov] = c
    canvas = canvas.reshape(RES, RES, 3)
    cover = (tid >= 0).astype(np.float32)
    filled = sp.pull_push(canvas * cover[..., None], cover)
    canvas = canvas * cover[..., None] + filled * (1 - cover[..., None])
    img = Image.fromarray((np.clip(canvas, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")

    return img, wb.mean()


def mask(img, path):
    size = 2048
    P, N, uv, tris, top = mesh(os.path.join(OUT, "swat.glb"))
    tri_kind = kinds(P, tris, top)
    im = Image.new("L", (size, size), 0)
    pen = ImageDraw.Draw(im)

    for t, k in zip(tris, tri_kind):
        pen.polygon([(uv[i, 0] * size, uv[i, 1] * size) for i in t], fill=int(k) + 1)

    reg = np.asarray(im)
    c = np.asarray(img.resize((size, size), Image.BOX), np.float32) / 255
    mx, mn = c.max(2), c.min(2)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    lum = c @ np.array((0.3, 0.59, 0.11), np.float32)
    blue = (c[..., 2] > c[..., 0] + 0.06) & (sat > 0.25)
    orange = (c[..., 0] > c[..., 2] + 0.15) & (sat > 0.35)
    white = (lum > 0.62) & (sat < 0.18)
    R = blue & ((reg == 1) | (reg == 3)) & ~orange & ~white
    G = ~blue & (reg == 1) & ~orange & ~white
    B = (reg == 3) & ~blue & ~orange & ~white
    layers = [Image.fromarray((m * 255).astype(np.uint8)).resize((512, 512), Image.BOX) for m in (R, G, B)]
    out = Image.merge("RGB", layers)
    out.save(path + ".png", optimize=True)
    sp.etc(out, path + ".etc", 512)
    L = np.asarray(img.convert("RGB").resize((512, 512), Image.BOX), np.float32) @ np.array((0.3, 0.59, 0.11), np.float32)
    means = []

    for m in layers:
        w = np.asarray(m, np.float32) / 255
        means.append(float((L * w).sum() / w.sum() / 255) if w.sum() > 0 else 0.5)

    print("MASK cover", [round(float((np.asarray(m) > 127).mean()), 3) for m in layers])

    return means


def hands(src):
    im = np.asarray(Image.open(src + ".jpg").convert("RGB"), np.float32) / 255
    sat = (im.max(2) - im.min(2)) / np.maximum(im.max(2), 1e-6)
    wb = np.clip((im[..., 2] - np.maximum(im[..., 0], im[..., 1]) - 0.06) / 0.1, 0, 1) * np.clip((sat - 0.25) / 0.15, 0, 1)
    mean = (im * wb[..., None]).sum((0, 1)) / wb.sum()
    out = im * (1 - wb[..., None]) + im * (NAVY / mean) * wb[..., None]
    pic = Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    pic.save(os.path.join(OUT, "vmhands_swat.jpg"), quality=92, subsampling=0)
    sp.etc(pic, os.path.join(OUT, "vmhands_swat.etc"), pic.width)
    print("HANDS sleeve mean", (mean * 255).round(1), "->", (NAVY * 255).round(1))


def main():
    img, share = body()
    img.save(os.path.join(OUT, "swat_base.png"))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=int(os.environ.get("JQ", "95")), optimize=True, subsampling=0)
    data = buf.getvalue()
    sp.replace_image(os.path.join(MODEL, "swat.glb"), os.path.join(OUT, "swat.glb"), data)

    for suffix in (".lod1.glb", ".lod2.glb"):
        base.strip_image(os.path.join(MODEL, "swat" + suffix), os.path.join(OUT, "swat" + suffix))

    decoded = Image.open(io.BytesIO(data))
    sp.etc(decoded, os.path.join(OUT, "swat.m1.etc"), 2048)
    means = mask(decoded, os.path.join(OUT, "swat.mask"))
    open(os.path.join(OUT, "swat.parts"), "wb").write(struct.pack("<3f", *means))

    if VMHANDS:
        hands(VMHANDS)

    print("BODY jpeg", len(data), "means", [round(m, 4) for m in means])


main()
