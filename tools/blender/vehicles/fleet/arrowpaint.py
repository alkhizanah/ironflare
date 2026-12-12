import json
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils.kdtree import KDTree

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)

import look

args = sys.argv[sys.argv.index("--") + 1 :]
work, out = args[0], args[1]
os.makedirs(out, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=os.path.join(work, "bake.blend"))
scene = bpy.context.scene
info = json.load(open(os.path.join(work, "info.json")))
T = json.load(open(os.environ.get("TUNE", os.path.join(here, "arrowtune.json"))))
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)
lin = look.lin
smooth = look.smooth


def gl(v):
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)


def load(label):
    d = dict(np.load(os.path.join(work, f"{label}.npz")))
    d = {k: v.astype(np.float32) for k, v in d.items()}
    meta = json.load(open(os.path.join(work, f"{label}.json")))
    index = np.rint(d["ids"] * 255).astype(np.int32) - 1
    mask = index >= 0
    index = np.clip(index, 0, len(meta["cats"]) - 1)
    cat = np.array(meta["cats"])[index]
    cat[~mask] = "NONE"

    return d, meta, index, mask, cat


def nearest(points, query, sel):
    tree = KDTree(len(points))

    for i, p in enumerate(points):
        tree.insert(p, i)

    tree.balance()
    dist = np.full(query.shape[:2], 9.0, np.float32)
    vec = np.zeros(query.shape, np.float32)
    ys, xs = np.nonzero(sel)

    for y, x in zip(ys.tolist(), xs.tolist()):
        p = query[y, x]
        co, i, dd = tree.find(p)
        dist[y, x] = dd
        vec[y, x] = (p[0] - co[0], p[1] - co[1], p[2] - co[2])

    return dist, vec


def boundary_points(ob, cats, step=0.003):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    keep = {i for i, m in enumerate(me.materials) if m["cat"] in cats}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in keep], context="FACES")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
    pts = []

    for e in bm.edges:
        if e.is_boundary:
            a, b = e.verts[0].co, e.verts[1].co
            n = max(1, int((a - b).length / step))
            pts += [tuple(a + (b - a) * (k / n)) for k in range(n + 1)]

    bm.free()

    return np.array(pts, np.float32)


def pick_normal(d, cat, mask, cats):
    n = unit(d["nrm"] * 2 - 1)
    h = d["nrm_high"] * 2 - 1
    hl = np.linalg.norm(h, axis=-1)
    h = unit(h)
    w = smooth(T["high_agree"], T["high_full"], np.sum(n * h, -1)) * (hl > 0.5) * np.isin(cat, cats) * mask

    return unit(n + (h - n) * w[..., None])


def save_png(px, path):
    size = px.shape[0]
    img = bpy.data.images.new(os.path.basename(path), size, size, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    full = np.ones((size, size, 4), np.float32)
    full[..., :3] = np.clip(px[..., :3], 0, 1)
    img.pixels.foreach_set(full.ravel())
    img.update()
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def down(a, k):
    s = a.shape[0] // k

    return a.reshape(s, k, s, k, *a.shape[2:]).mean((1, 3))


def write_maps(label, col, rough, metal, occ, n):
    size = col.shape[0]
    k = 2
    nn = unit(down(n, k)) * 0.5 + 0.5
    save_png(nn, os.path.join(out, f"{label}.nrm.png"))
    save_png(np.stack([down(rough, k), down(metal, k), np.clip(down(occ, k), 0, 1)], -1), os.path.join(out, f"{label}.mat.png"))
    img = bpy.data.images.new(f"{label}_tex", size, size, alpha=False)
    px = np.ones((size, size, 4), np.float32)
    px[..., :3] = look.srgb(np.clip(col, 0, 1))
    img.pixels.foreach_set(px.ravel())
    img.file_format = "JPEG"
    img.pack()

    return img


def texel_size(pos, sel):
    dx = np.linalg.norm(pos[:, 1:] - pos[:, :-1], axis=-1)
    ok = sel[:, 1:] & sel[:, :-1] & (dx < 0.02)

    return float(np.median(dx[ok])) if ok.any() else 0.0


def paint_body():
    d, meta, index, mask, cat = load("body")
    p = d["pos"]
    face = d["face"]
    lo, hi = np.array(meta["lo"]), np.array(meta["hi"])
    col = d["base"].copy()
    occ = np.clip(d["ao"], 0, 1)
    gloss = d["gloss"]
    rough = np.clip(gloss[..., 0], 0, 1)
    metal = np.clip(gloss[..., 1], 0, 1)
    glow = np.clip(d["glow"], 0, 1)
    of = lambda *ks: np.isin(cat, ks)
    fine = look.fbm(p, 60.0, 2, 23) - 0.5
    mid = look.fbm(p, 6.0, 3, 41) - 0.5
    broad = look.fbm(p, 1.2, 3, 11) - 0.5
    paint = of("PAINT")
    print("TEXEL paint mm", round(texel_size(p, paint) * 1000, 2), flush=True)
    n = pick_normal(d, cat, mask, ["PAINT", "BLACK", "CARBON", "CHROME", "WINDOW", "HEAD", "TAIL", "SRC", "CALIPER"])

    g = np.load(os.path.join(work, "gaps.npz"))
    near = paint | of("BLACK", "CARBON")
    gd, gv = nearest(g["pts"], p, near)
    gw = T["gap_half"]
    core = 1 - smooth(gw * 0.6, gw * 1.25, gd)
    lip = (1 - smooth(gw, gw + T["gap_lip"], gd)) * smooth(gw * 0.5, gw * 1.1, gd)
    fn = unit(gl(face))
    t = gl(gv)
    t = unit(t - fn * np.sum(t * fn, -1, keepdims=True))
    bend = (lip * T["gap_bend"] * near)[..., None]
    n = unit(n - t * bend)
    groove = 1 - smooth(gw, gw + T["gap_ao"], gd)

    want = lin(T["paint"])
    lum = col[paint] @ LUMA
    col[paint] = want
    col = np.where(paint[..., None], col * (1 + T["paint_var"] * broad + 0.01 * fine)[..., None], col)
    height = float(hi[2] - lo[2])
    low = smooth(height * 0.32, height * 0.06, p[..., 2]) * np.clip(0.5 + 1.3 * mid, 0, 1)
    dust = lin((0.42, 0.38, 0.32))
    grime = (low * T["grime"])[..., None]
    col = np.where(of("PAINT", "BLACK", "UNDER", "CARBON")[..., None], col + (dust - col) * grime, col)

    sel = of("BLACK")
    col = np.where(sel[..., None], lin(T["black"]) * (1 + 0.18 * mid + 0.12 * fine)[..., None], col)
    sel = of("CARBON")
    w = np.where(np.abs(face[..., 2]) > 0.6, p[..., 1], p[..., 2])
    u = p[..., 0] / T["tow"]
    v = w / T["tow"]
    weave = np.where(np.mod(np.floor(u) + np.floor(v * 0.5 + u * 0.5), 2) < 1, 1.0, -1.0)
    twill = np.sin((u + v) * np.pi) * 0.5 * weave
    col = np.where(sel[..., None], lin(T["carbon"]) * (1 + T["twill"] * twill + 0.12 * broad)[..., None], col)
    sel = of("UNDER")
    col = np.where(sel[..., None], np.maximum(col, 0.008) * (1 + 0.2 * mid)[..., None] * 0.8, col)
    sel = of("CHROME")
    col = np.where(sel[..., None], np.clip(col * 1.1 + 0.15, 0, 0.85), col)
    sel = of("CALIPER")
    col = np.where(sel[..., None], lin(T["caliper"]) * (1 + 0.08 * mid)[..., None], col)
    sel = of("HEAD")
    clear = col + ((col @ LUMA)[..., None] - col) * np.where(col @ LUMA < 0.06, 0.85, 0.15)[..., None]
    col = np.where(sel[..., None], np.maximum(np.clip(clear * 2.0 + 0.04, 0, 0.92), glow * 0.92), col)
    sel = of("LENS")
    col = np.where(sel[..., None], np.maximum(np.clip(col * 1.5 + 0.008, 0, 0.9), glow * 0.8), col)
    sel = of("TAIL")
    lamp = np.maximum(np.clip(col * 1.8, 0, 0.8), glow * 0.85)
    red = (lamp[..., 0] > lamp[..., 2] * 1.4) & (lamp[..., 0] > 0.03)
    lamp[..., 0] = np.where(red, np.clip(lamp[..., 0] * 1.35 + 0.03, 0, 0.85), lamp[..., 0])
    col = np.where(sel[..., None], lamp, col)

    sel = of("WINDOW", "GLASS")
    hit = d["inside"]
    hp = d["inside_pos"]
    depth = np.linalg.norm(hp - p, axis=-1)
    good = sel & (depth > 0.05) & (depth < 1.65) & (hit.max(-1) > 0.002)
    shade = (T["in_ao0"] + (1 - T["in_ao0"]) * np.clip(d["inside_ao"], 0, 1)) * np.exp(-depth * T["in_fall"]) * T["in_gain"]
    inner = np.where(good[..., None], hit * shade[..., None], lin(T["in_void"]))
    wp = boundary_points(bpy.data.objects["body"], ("WINDOW", "GLASS"))
    fd, _ = nearest(wp, p, sel)
    frit = smooth(T["frit"] + 0.004, T["frit"], fd)
    dots = smooth(T["frit"] + 0.025, T["frit"] + 0.004, fd) * (np.mod(np.floor(p[..., 0] / 0.006) + np.floor((p[..., 1] + p[..., 2]) / 0.006), 2) < 1)
    frit = np.maximum(frit, dots)
    glass = inner * np.array(T["glass_tint"], np.float32)
    glass = glass * (1 - frit[..., None]) + lin((0.012, 0.012, 0.013)) * frit[..., None]
    col = np.where(sel[..., None], glass, col)
    occ = np.where(sel, np.maximum(occ, 0.75), occ)

    sel = of("PLATE")

    for front in (True, False):
        part = sel & ((p[..., 1] < 0) == front)

        if not part.any():
            continue

        x, z = p[..., 0][part], p[..., 2][part]
        x0, x1, z0, z1 = np.percentile(x, 0.3), np.percentile(x, 99.7), np.percentile(z, 0.3), np.percentile(z, 99.7)
        inset = np.minimum(np.minimum(p[..., 0] - x0, x1 - p[..., 0]), np.minimum(p[..., 2] - z0, z1 - p[..., 2]))
        plate = lin((0.82, 0.82, 0.78))[None, None, :] * (1 + 0.04 * mid + 0.03 * fine)[..., None]
        plate = np.where((inset < 0.012)[..., None], lin((0.12, 0.12, 0.13)), plate)
        col = np.where(part[..., None], plate, col)

    dec = bpy.data.images.load(os.environ.get("DECAL", os.path.join(here, "arrowdecal.png")))
    dw, dh = dec.size
    da = np.empty(dw * dh * 4, np.float32)
    dec.pixels.foreach_get(da)
    da = da.reshape(dh, dw, 4)
    decal_on = np.zeros(p.shape[:2], bool)

    for side, (dlo, dhi) in info["doors"].items():
        dlo, dhi = np.array(dlo), np.array(dhi)
        sx = 1 if dlo[0] > 0 else -1
        cy = dlo[1] + (dhi[1] - dlo[1]) * T["decal_y"]
        band = paint & (face[..., 0] * sx > 0.7) & (np.abs(p[..., 1] - cy) < 0.08) & (p[..., 0] * sx > 0.3)
        zs = p[..., 2][band]
        z0, z1 = np.percentile(zs, 2), np.percentile(zs, 98)
        cz = (z0 + z1) / 2 + T["decal_dz"]
        r = min(T["decal_r"], (z1 - z0) * 0.42)
        print("DECAL", side, round(float(cy), 3), round(float(z0), 3), round(float(z1), 3), round(float(r), 3), flush=True)
        su = (p[..., 1] - cy) / (2 * r) * sx + 0.5
        sv = (p[..., 2] - cz) / (2 * r) + 0.5
        inside = paint & (face[..., 0] * sx > 0.45) & (p[..., 0] * sx > 0.3) & (su >= 0) & (su < 1) & (sv >= 0) & (sv < 1)
        ix = np.clip((su * (dw - 1)).astype(np.int32), 0, dw - 1)
        iy = np.clip((sv * (dh - 1)).astype(np.int32), 0, dh - 1)
        s = da[iy, ix]
        a = (s[..., 3] * inside * (1 - core))[..., None]
        wear = np.clip(1 - 0.35 * smooth(0.25, 0.5, look.fbm(p, 90.0, 2, 77)), 0, 1)[..., None]
        col = col * (1 - a * wear) + s[..., :3] * 0.92 * a * wear
        decal_on |= (a[..., 0] > 0.5)

    col = np.where((paint | of("BLACK", "CARBON"))[..., None], col * (1 - core * T["gap_dark"])[..., None], col)
    occ = np.where(near, occ * (1 - groove * T["gap_occ"]), occ)

    keep = {"PAINT": 0.5, "BLACK": 0.55, "CARBON": 0.5, "WINDOW": 0.0, "GLASS": 0.0, "HEAD": 0.25, "LENS": 0.25, "TAIL": 0.25, "CHROME": 0.4, "PLATE": 0.3, "UNDER": 0.75, "SRC": 0.6, "CALIPER": 0.5, "INSIDE": 0.6}
    kk = np.zeros(cat.shape, np.float32)

    for key, value in keep.items():
        kk = np.where(cat == key, value, kk)

    shade = smooth(0.0, 0.85, occ)
    col = col * (1 - kk + kk * shade)[..., None]

    fixed = {
        "PAINT": (T["paint_rough"], T["paint_metal"]),
        "WINDOW": (0.012, 0.0),
        "GLASS": (0.012, 0.0),
        "HEAD": (0.07, 0.45),
        "LENS": (0.08, 0.12),
        "TAIL": (0.07, 0.1),
        "CHROME": (0.1, 0.95),
        "CARBON": (T["carbon_rough"], 0.15),
        "PLATE": (0.35, 0.0),
        "CALIPER": (0.3, 0.75),
    }

    for key, (r_value, m_value) in fixed.items():
        rough = np.where(cat == key, r_value, rough)
        metal = np.where(cat == key, m_value, metal)

    rough = np.where(paint, np.clip(rough + low * 0.2 + core * 0.5 + decal_on * 0.06, 0.06, 1), rough)
    rough = np.where(of("BLACK"), np.clip(T["black_rough"] + 0.1 * mid, 0.3, 1), rough)
    metal = np.where(of("BLACK"), 0.05, metal)
    rough = np.where(of("CARBON"), np.clip(rough + 0.05 * twill, 0.06, 1), rough)
    rough = np.where(of("UNDER"), np.clip(rough, 0.6, 1), rough)
    metal = np.where(of("UNDER"), np.minimum(metal, 0.2), metal)
    rough = np.where(of("SRC", "INSIDE"), np.clip(rough, 0.2, 1), rough)

    return write_maps("body", np.clip(col, 0, 1), np.clip(rough, 0, 1), np.clip(metal, 0, 1), occ, n)


def paint_wheel():
    d, meta, index, mask, cat = load("wheel")
    p = d["pos"]
    face = d["face"]
    col = d["base"].copy()
    occ = np.clip(d["ao"], 0, 1)
    rough = np.clip(d["gloss"][..., 0], 0, 1)
    metal = np.clip(d["gloss"][..., 1], 0, 1)
    of = lambda *ks: np.isin(cat, ks)
    mid = look.fbm(p, 8.0, 3, 41) - 0.5
    fine = look.fbm(p, 70.0, 2, 23) - 0.5
    r = np.sqrt(p[..., 1] ** 2 + p[..., 2] ** 2)
    ang = np.arctan2(p[..., 2], p[..., 1])
    radial = unit(np.stack([np.zeros_like(r), p[..., 1], p[..., 2]], -1))
    fr = np.sum(face * radial, -1)
    out_face = face[..., 0] < -0.5
    n = pick_normal(d, cat, mask, ["WHEEL", "RUBBER", "DISC"])
    rmax = float(np.percentile(r[of("WHEEL")], 99.5))
    print("RIM radius", rmax, "tyre", float(r[of("RUBBER")].max()), flush=True)

    rim = of("WHEEL")
    base = lin(T["rim"]) * (1 + 0.06 * mid + 0.03 * fine)[..., None]
    lipz = rim & (r > rmax * T["lip_in"]) & out_face
    barrel = rim & (fr < -0.5)
    col = np.where(rim[..., None], base, col)
    col = np.where(lipz[..., None], lin(T["lip"]) * (1 + 0.04 * np.sin(r * 2400))[..., None], col)
    col = np.where(barrel[..., None], lin(T["rim"]) * 0.6, col)
    dust = lin((0.22, 0.17, 0.12))
    dk = (smooth(rmax * 0.95, rmax * 0.4, r) * T["brake_dust"] * np.clip(0.6 + mid, 0, 1))[..., None]
    col = np.where(rim[..., None], col + (dust - col) * dk, col)
    cap = rim & (r < 0.045) & out_face
    col = np.where(cap[..., None], lin((0.03, 0.03, 0.033)), col)

    disc = of("DISC")
    holes_r = [0.15, 0.17, 0.19]
    hole = np.zeros(r.shape, bool)

    for k_, rr in enumerate(holes_r):
        a = np.mod(ang / (2 * np.pi) * 24 + k_ * 0.33, 1)
        hole |= (np.abs(r - rr) < 0.0055) & (np.abs(a - 0.5) < 0.12)

    rings = 1 + 0.07 * np.sin(r * 900) + 0.05 * fine
    dcol = lin(T["disc"]) * rings[..., None]
    heat = smooth(0.12, 0.2, r)
    dcol = dcol * (1 + np.array([0.06, -0.02, -0.08], np.float32) * heat[..., None])
    dcol = np.where(hole[..., None], lin((0.01, 0.01, 0.01)), dcol)
    col = np.where(disc[..., None], dcol, col)

    tyre = of("RUBBER")
    rt = float(r[tyre].max()) if tyre.any() else 0.35
    side = np.abs(face[..., 0]) > 0.55
    ring = (np.abs(r - rt * 0.885) < 0.0018) | (np.abs(r - rt * 0.94) < 0.0012)
    bead = smooth(rt * 0.86, rt * 0.84, r)
    wall = lin((T["tyre"],) * 3) * (1 + 0.15 * mid + 0.08 * fine)[..., None]
    wall = wall * (1 + 0.35 * ring)[..., None] * (1 - 0.25 * bead)[..., None]
    x = np.abs(p[..., 0])
    groove = np.zeros(r.shape, bool)
    width = float(x[tyre].max()) if tyre.any() else 0.15
    xc = p[..., 0] - float((p[..., 0][tyre].max() + p[..., 0][tyre].min()) / 2) if tyre.any() else p[..., 0]

    for gx in (-0.35, -0.12, 0.12, 0.35):
        groove |= np.abs(xc - gx * width) < 0.005

    tread = lin((T["tyre"] * 0.85,) * 3) * (1 + 0.2 * mid)[..., None]
    tread = np.where(groove[..., None], lin((0.006,) * 3), tread)
    tcol = np.where(side[..., None], wall, tread)
    col = np.where(tyre[..., None], tcol, col)

    keep = np.where(tyre, 0.45, np.where(disc, 0.5, 0.55))
    shade = smooth(0.0, 0.85, occ)
    col = col * (1 - keep + keep * shade)[..., None]
    inner = smooth(-0.02, width * 0.7, p[..., 0])
    col = col * (1 - 0.35 * inner * (~tyre))[..., None]

    rough = np.where(rim, T["rim_rough"] + 0.05 * mid, rough)
    metal = np.where(rim, T["rim_metal"], metal)
    rough = np.where(lipz, 0.16, rough)
    metal = np.where(lipz, 0.95, metal)
    rough = np.where(barrel, 0.5, rough)
    rough = np.where(cap, 0.25, rough)
    rough = np.where(disc, np.where(hole, 0.9, 0.38 + 0.05 * fine), rough)
    metal = np.where(disc, np.where(hole, 0.0, 0.85), metal)
    rough = np.where(tyre, np.where(side, 0.72, 0.88) + 0.05 * mid, rough)
    metal = np.where(tyre, 0.0, metal)

    return write_maps("wheel", np.clip(col, 0, 1), np.clip(rough, 0, 1), np.clip(metal, 0, 1), occ, n)


body = bpy.data.objects["body"]
wheel = bpy.data.objects["wheel"]
images = {"body": paint_body(), "wheel": paint_wheel()}

for label, ob in (("body", body), ("wheel", wheel)):
    look.finish(ob, images[label], label)

limits = {"lod1": int(os.environ.get("LOD1", "4203")), "lod2": int(os.environ.get("LOD2", "2221"))}
stats = {}

for lod, cap in limits.items():
    ratio = cap * 0.98 / len(body.data.polygons)

    best = None

    for attempt in range(10):
        low = look.decimate_copy(body, ratio, f"body.{lod}")
        got = len(low.data.polygons)

        if got <= cap and (best is None or got > best[1]):
            if best:
                bpy.data.objects.remove(best[0])

            best = (low, got)
        else:
            bpy.data.objects.remove(low)

        if best and best[1] > cap * 0.96:
            break

        ratio *= min(1.6, max(0.6, (cap * 0.985) / max(got, 1)))

    low, got = best

    look.export(low, os.path.join(out, f"body.{lod}.glb"), images=False)
    stats[lod] = got

for label, ob in (("body", body), ("wheel", wheel)):
    look.export(ob, os.path.join(out, f"{label}.glb"), images=True)
    stats[label] = len(ob.data.polygons)

stats["total"] = stats["body"] + 4 * stats["wheel"]
print("STATS", json.dumps(stats))
json.dump(stats, open(os.path.join(out, "stats.json"), "w"))
