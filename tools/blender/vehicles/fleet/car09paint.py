import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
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
T = json.load(open(os.environ.get("TUNE", os.path.join(here, "car09tune.json"))))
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

    if "ids_hi" in d:
        hi_id = np.rint(d["ids_hi"] * 255).astype(np.int32)
        hit = (hi_id > 0) & (hi_id == np.rint(d["ids"] * 255).astype(np.int32))

        for key in ("ids", "base", "gloss", "glow"):
            src = d[key + "_hi"]
            d[key] = np.where(hit if src.ndim == 2 else hit[..., None], src, d[key])

        print("HIGHIDS", label, round(float(hit.mean()), 3), flush=True)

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


def fill(arrays, valid, steps=12):
    arrays = [a.copy() for a in arrays]
    have = valid.copy()

    for _ in range(steps):
        grow = np.zeros(have.shape, np.float32)
        sums = [np.zeros(a.shape, np.float32) for a in arrays]

        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            src = np.roll(have, (dy, dx), (0, 1))
            grow += src

            for i, a in enumerate(arrays):
                w = src if a.ndim == 2 else src[..., None]
                sums[i] += np.roll(a, (dy, dx), (0, 1)) * w

        new = (~have) & (grow > 0)

        for i, a in enumerate(arrays):
            g = grow if a.ndim == 2 else grow[..., None]
            v = sums[i] / np.maximum(g, 1)
            arrays[i] = np.where(new if a.ndim == 2 else new[..., None], v, a)

        have = have | new

    return arrays


def even_paint(col, sel):
    lum = col @ LUMA
    ref = float(np.percentile(lum[sel], 90))
    top = sel & (lum > ref * 0.85)
    tint = np.median(col[top], 0) / max(ref, 1e-4)
    k = np.clip(lum / max(ref, 1e-4), 0, 1)
    floor = T["paint_floor"]
    print("EVEN ref", round(ref, 3), "tint", np.round(tint, 3), flush=True)

    return np.where(sel[..., None], tint * ref * (floor + (1 - floor) * k)[..., None], col)


def write_maps(label, col, rough, metal, occ, n, valid=None):
    if valid is not None:
        col, rough, metal, occ, n = fill([col, rough, metal, occ, n], valid)

    size = col.shape[0]
    k = 2
    nn = unit(down(n, k)) * 0.5 + 0.5
    save_png(nn, os.path.join(out, f"{label}.nrm.png"))
    save_png(np.stack([down(rough, k), down(metal, k), np.clip(down(occ, k), 0, 1)], -1), os.path.join(out, f"{label}.mat.png"))
    img = bpy.data.images.new(f"{label}_tex", size, size, alpha=False)
    px = np.ones((size, size, 4), np.float32)
    px[..., :3] = look.srgb(np.clip(col, 0, 1))
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()

    return img


def weave(p, face, tow):
    ax = np.argmax(np.abs(face), -1)
    a = np.where(ax == 0, p[..., 1], p[..., 0])
    b = np.where(ax == 2, p[..., 1], p[..., 2])
    u = a / tow
    v = b / tow
    cell = np.tanh(3.0 * np.sin(np.pi * u) * np.sin(np.pi * (v * 0.5 + u * 0.5)))

    return np.sin((u + v) * np.pi) * 0.5 * cell


def texel_size(pos, sel):
    dx = np.linalg.norm(pos[:, 1:] - pos[:, :-1], axis=-1)
    ok = sel[:, 1:] & sel[:, :-1] & (dx < 0.02)

    return float(np.median(dx[ok])) if ok.any() else 0.0


def export(ob, path, images):
    if not images:
        return look.export(ob, path, images=False)

    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_yup=True, export_apply=True, export_normals=True, export_texcoords=True, export_materials="EXPORT", export_image_format="AUTO", export_vertex_color="ACTIVE")


def calm(col, sel, pos, sigma, reach=0.015):
    r = int(math.ceil(sigma * 2.5))
    h, w = sel.shape
    cp = np.pad(col, [(r, r), (r, r), (0, 0)])
    mp = np.pad(sel, r)
    pp = np.pad(pos, [(r, r), (r, r), (0, 0)], constant_values=1e3)
    total = np.zeros_like(col)
    count = np.zeros((h, w), np.float32)

    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            k = math.exp(-(dx * dx + dy * dy) / (2 * sigma * sigma))
            q = pp[r + dy : r + dy + h, r + dx : r + dx + w]
            ok = mp[r + dy : r + dy + h, r + dx : r + dx + w] & (np.linalg.norm(q - pos, axis=-1) < reach)
            total += cp[r + dy : r + dy + h, r + dx : r + dx + w] * (k * ok)[..., None]
            count += k * ok

    print("CALM", sigma, int(sel.sum()), flush=True)

    return total / np.maximum(count, 1e-6)[..., None]


def shaded(col, occ, cat, keep):
    kk = np.zeros(cat.shape, np.float32)

    for key, value in keep.items():
        kk = np.where(cat == key, value, kk)

    shade = smooth(0.0, 0.85, occ)

    return col * (1 - kk + kk * shade)[..., None]


def paint_body():
    d, meta, index, mask, cat = load("body")
    p = d["pos"]
    face = d["face"]
    col = d["base"].copy()
    occ = np.clip(d["ao"], 0, 1)
    rough = np.full(cat.shape, 0.5, np.float32)
    metal = np.zeros(cat.shape, np.float32)
    of = lambda *ks: np.isin(cat, ks)
    mid = look.fbm(p, 6.0, 3, 41) - 0.5
    n = pick_normal(d, cat, mask, ["PAINT", "CARBON", "SRC", "WINDOW", "LAMP", "LENS", "CALIPER", "BLACK", "UNDER"])
    paint = of("PAINT")
    print("TEXEL paint mm", round(texel_size(p, paint) * 1000, 2), flush=True)

    lay = weave(p, face, T["tow"])
    col = np.where(paint[..., None], calm(col, paint, p, T["calm"]), col)
    col = even_paint(col, paint)
    light = (col @ LUMA)[..., None]
    col = np.where(paint[..., None], col * T["paint_gain"] * (1 + T["twill"] * lay * smooth(0.05, 0.2, light[..., 0]))[..., None], col)
    col = np.where(of("CARBON")[..., None], col * T["carbon_gain"], col)

    sel = of("WINDOW")
    col = np.where(sel[..., None], lin(T["glass"]), col)
    occ = np.where(sel, 1.0, occ)

    sel = of("LAMP")
    lamp = np.nan_to_num(d.get("lamp", np.zeros_like(col)))
    ld = np.linalg.norm(d.get("lamp_pos", p) - p, axis=-1)
    seen = sel & (lamp.max(-1) > 0.0005) & (ld < 0.34)
    lum = lamp @ LUMA
    top = float(np.percentile(lum[seen], T["head_pct"])) if seen.any() else 1.0
    head = np.clip(lamp / max(top, 1e-4) * T["head_gain"], 0, T["head_cap"])
    head = head + ((head @ LUMA)[..., None] - head) * T["head_desat"]
    lampc = np.where(seen[..., None], head, lin(T["lamp_void"]))
    col = np.where(sel[..., None], lampc, col)
    occ = np.where(sel, np.maximum(occ, 0.85), occ)
    print("LAMP texels", int(sel.sum()), "seen", int(seen.sum()), "top", round(top, 4), flush=True)

    decal = np.zeros(cat.shape, np.float32)

    if "decal_a" in d:
        decal = np.clip(np.nan_to_num(d["decal_a"]) * 2.0, 0, 1) * mask * ~of("WINDOW", "LAMP")
        col = col * (1 - decal[..., None]) + np.nan_to_num(d["decal"]) * decal[..., None]
        print("DECAL texels", int((decal > 0.5).sum()), flush=True)

    col = shaded(col, occ, cat, {"PAINT": T["paint_ao"], "CARBON": 0.5, "SRC": 0.5, "LENS": 0.2, "CALIPER": 0.5, "BLACK": 0.5, "UNDER": 0.7, "LAMP": 0.1})

    fixed = {
        "PAINT": (T["paint_rough"], T["paint_metal"]),
        "CARBON": (T["carbon_rough"], 0.12),
        "SRC": (T["src_rough"], 0.1),
        "WINDOW": (T["glass_rough"], 0.0),
        "LAMP": (0.06, 0.0),
        "LENS": (0.1, 0.0),
        "CALIPER": (0.35, 0.3),
        "BLACK": (0.5, 0.0),
        "UNDER": (0.85, 0.05),
    }

    for key, (r_value, m_value) in fixed.items():
        rough = np.where(cat == key, r_value, rough)
        metal = np.where(cat == key, m_value, metal)

    bright = smooth(0.25, 0.6, col @ LUMA)
    metal = np.where(of("SRC"), 0.1 + 0.6 * bright, metal)
    rough = np.where(of("SRC"), T["src_rough"] - 0.2 * bright + 0.05 * mid, rough)
    rough = np.where(paint, np.clip(rough + 0.008 * mid + 0.02 * lay, 0.055, 1), rough)
    metal = np.where(paint, np.clip(metal + T["twill_metal"] * lay, 0, 1), metal)
    rough = np.where(of("CARBON"), np.clip(rough + 0.04 * mid, 0.1, 1), rough)
    rough = rough + (T["decal_rough"] - rough) * smooth(0.3, 0.7, decal)
    metal = metal * (1 - smooth(0.3, 0.7, decal))

    occ = np.where(paint, T["paint_occ_floor"] + (1 - T["paint_occ_floor"]) * occ, occ)
    print("PAINT occ mean", round(float(occ[paint].mean()), 3), flush=True)

    return write_maps("body", np.clip(col, 0, 1), np.clip(rough, 0, 1), np.clip(metal, 0, 1), occ, n, mask)


def paint_wheel(label):
    d, meta, index, mask, cat = load(label)
    p = d["pos"]
    col = d["base"].copy()
    occ = np.clip(d["ao"], 0, 1)
    of = lambda *ks: np.isin(cat, ks)
    mid = look.fbm(p, 8.0, 3, 41) - 0.5
    n = pick_normal(d, cat, mask, ["WHEEL", "RUBBER", "SRC"])
    rim = of("WHEEL")
    tyre = of("RUBBER")
    light = col @ LUMA
    bright = smooth(0.15, 0.45, light)
    col = np.where(rim[..., None], col * T["rim_gain"], col)
    col = np.where(tyre[..., None], col * T["tyre_gain"], col)
    col = shaded(col, occ, cat, {"WHEEL": 0.55, "RUBBER": 0.45, "SRC": 0.5})
    rough = np.where(rim, T["rim_rough"] + 0.25 * (1 - bright) + 0.04 * mid, 0.5)
    metal = np.where(rim, T["rim_metal"] * bright, 0.0)
    rough = np.where(tyre, 0.78 + 0.05 * mid, rough)
    metal = np.where(tyre, 0.0, metal)

    return write_maps(label, np.clip(col, 0, 1), np.clip(rough, 0, 1), np.clip(metal, 0, 1), occ, n, mask)


body = bpy.data.objects["body"]
parts = {"body": body, "wheel": bpy.data.objects["wheel"], "wheelR": bpy.data.objects["wheelR"]}
images = {"body": paint_body(), "wheel": paint_wheel("wheel"), "wheelR": paint_wheel("wheelR")}

def dark_uv(ob):
    me = ob.data
    uv = me.uv_layers["Atlas"].data
    best = None

    for want in ("UNDER", "BLACK", "INSIDE"):
        for p in me.polygons:
            if me.materials[p.material_index]["cat"] == want and (best is None or p.area > best.area):
                best = p

        if best is not None:
            break

    return sum((uv[li].uv for li in best.loop_indices), Vector((0, 0))) / best.loop_total


def with_wheels(ob, spot_uv):
    hero = info["hero"]
    copies = [ob.copy()]
    copies[0].data = ob.data.copy()

    for label, hub in (("wheel", hero["front"]), ("wheelR", hero["rear"])):
        for side in (1, -1):
            c = parts[label].copy()
            c.data = parts[label].data.copy()
            turn = Matrix.Rotation(math.pi, 4, "Z") if side < 0 else Matrix.Identity(4)
            c.data.transform(Matrix.Translation(Vector((hub[0] * side, -hub[2], hub[1]))) @ turn)
            c.data.uv_layers["UVMap"].data.foreach_set("uv", np.tile(np.array(spot_uv, np.float32), len(c.data.loops)))
            c.data.materials.clear()
            c.data.materials.append(ob.data.materials[0])
            copies.append(c)

    for c in copies:
        scene.collection.objects.link(c)

    bpy.ops.object.select_all(action="DESELECT")

    for c in copies:
        c.select_set(True)

    bpy.context.view_layer.objects.active = copies[0]
    bpy.ops.object.join()
    far = bpy.context.view_layer.objects.active
    far.name = "far_src"

    return far


spot = dark_uv(body)

for label, ob in parts.items():
    look.finish(ob, images[label], label)

far_src = with_wheels(body, spot)
limits = {"lod1": int(os.environ.get("LOD1", "7600")), "lod2": int(os.environ.get("LOD2", "4500")), "lod3": int(os.environ.get("LOD3", "1500"))}
stats = {}

for lod, cap in limits.items():
    src = far_src if lod == "lod3" else body
    ratio = cap * 0.98 / len(src.data.polygons)

    best = None

    for attempt in range(10):
        low = look.decimate_copy(src, ratio, f"body.{lod}")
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

look.export(body, os.path.join(out, "body.bare.glb"), images=False)

for label, ob in parts.items():
    export(ob, os.path.join(out, f"{label}.glb"), images=True)
    stats[label] = len(ob.data.polygons)

stats["total"] = stats["body"] + 2 * stats["wheel"] + 2 * stats["wheelR"]
print("STATS", json.dumps(stats))
json.dump(stats, open(os.path.join(out, "stats.json"), "w"))
