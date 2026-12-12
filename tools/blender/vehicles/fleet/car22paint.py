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
T = json.load(open(os.environ.get("TUNE", os.path.join(here, "car22tune.json"))))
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


def near_grow(sel, pos, reach=0.006):
    out = sel.copy()

    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        src = np.roll(np.roll(sel, dy, 0), dx, 1)
        q = np.roll(np.roll(pos, dy, 0), dx, 1)
        out |= src & (np.linalg.norm(q - pos, axis=-1) < reach)

    return out


def grow(sel, r):
    out = sel.copy()

    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                out |= np.roll(np.roll(sel, dy, 0), dx, 1)

    return out


def shaded(col, occ, cat, keep):
    kk = np.zeros(cat.shape, np.float32)

    for key, value in keep.items():
        kk = np.where(cat == key, value, kk)

    shade = smooth(0.0, 0.85, occ)

    return col * (1 - kk + kk * shade)[..., None]


def paint_body():
    d, meta, index, mask, cat = load("body")
    p = d["pos"]
    col = d["base"].copy()
    occ = np.clip(d["ao"], 0, 1)
    of = lambda *ks: np.isin(cat, ks)
    base = np.array(meta["bases"])[index]
    mid = look.fbm(p, 6.0, 3, 41) - 0.5
    fine = look.fbm(p, 60.0, 2, 9) - 0.5
    n = pick_normal(d, cat, mask, ["PAINT", "UNDER"])
    src_r = np.clip(d["gloss"][..., 0], 0, 1)
    src_m = np.clip(d["gloss"][..., 1], 0, 1)
    tone = look.srgb(np.clip(col, 0, 1))
    s = tone @ LUMA
    sat = (tone.max(-1) - tone.min(-1)) / np.maximum(tone.max(-1), 1e-3)
    shell = of("PAINT")
    shiny = shell & (src_r < T["shiny_rough"]) & (src_m > T["shiny_metal"])
    glass = shiny & (base == "blinn4") & (p[..., 2] > T["glass_z"])
    pane = shell & (base == "blinn4") & (p[..., 2] > T["glass_z"]) & (sat < T["pane_sat"]) & (s > T["pane_lo"]) & (s < T["pane_hi"])

    for step in range(T["pane_grow"]):
        glass = glass | (near_grow(glass, p) & pane)

    zone = np.zeros(cat.shape, bool)

    for x0, x1, y0, y1, z0, z1 in T["glass_zones"]:
        ax = np.abs(p[..., 0])
        zone |= (ax >= x0) & (ax <= x1) & (p[..., 1] >= y0) & (p[..., 1] <= y1) & (p[..., 2] >= z0) & (p[..., 2] <= z1)

    glass = glass & zone
    x0, x1, y0, y1, z0, z1 = T["glass_zones"][0]
    face = d["face"]
    shield = shell & (np.abs(p[..., 0]) <= x1) & (p[..., 1] >= y0) & (p[..., 1] <= y1) & (p[..., 2] >= z0) & (p[..., 2] <= z1) & (face[..., 1] < -0.5) & (face[..., 2] > 0.45) & (sat < T["pane_sat"]) & (s < T["shield_hi"]) & (p[..., 2] > T["shield_z"]) & (p[..., 2] < T["shield_top"])
    glass = glass | shield

    lens = shell & ~glass & (((base == "blinn3") & shiny & (sat > 0.15)) | ((sat > T["tail_sat"]) & (tone[..., 0] > 0.45) & (tone[..., 0] > tone[..., 1] * 2.0)))
    chrome = shiny & ~glass & ~lens
    paint = shell & ~shiny & ~lens
    save_png(np.stack([glass, lens, chrome], -1).astype(np.float32), os.path.join(work, "masks.png"))
    print("MASKS glass", int(glass.sum()), "lens", int(lens.sum()), "chrome", int(chrome.sum()), "paint", int(paint.sum()), flush=True)

    col = np.where(shell[..., None], col * T["paint_gain"], col)
    col = np.where(glass[..., None], lin(T["glass"]) * (1 + 0.15 * fine)[..., None], col)
    head = lens & (p[..., 1] < T["head_y"])
    pale = col + ((col @ LUMA)[..., None] - col) * T["head_desat"]
    col = np.where(head[..., None], pale * T["head_gain"], col)
    col = np.where((lens & ~head)[..., None], col * T["lens_gain"], col)
    occ = np.where(glass, 1.0, occ)
    col = shaded(col, occ, cat, {"PAINT": T["paint_ao"], "UNDER": 0.7})

    clean = smooth(T["clean_lo"], T["clean_hi"], s)
    dirt = 1 - smooth(T["dirt_lo"], T["dirt_hi"], s)
    rough = np.full(cat.shape, 0.6, np.float32)
    metal = np.zeros(cat.shape, np.float32)
    paint_r = T["paint_rough"] + (T["grime_rough"] - T["paint_rough"]) * (1 - clean) + (T["rust_rough"] - T["grime_rough"]) * dirt + 0.04 * mid + 0.03 * fine
    rough = np.where(paint, paint_r, rough)
    metal = np.where(paint, T["paint_metal"] * clean, metal)
    rough = np.where(glass, T["glass_rough"], rough)
    rough = np.where(lens, T["lens_rough"], rough)
    rough = np.where(chrome, np.maximum(T["chrome_rough"], src_r), rough)
    metal = np.where(chrome, src_m * T["chrome_metal"], metal)
    under = of("UNDER")
    rough = np.where(under, np.clip(0.55 + 0.35 * src_r, 0.5, 0.9) + 0.04 * mid, rough)
    metal = np.where(under, src_m * 0.35, metal)

    return write_maps("body", np.clip(col, 0, 1), np.clip(rough, 0, 1), np.clip(metal, 0, 1), occ, n)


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
    rough = np.where(tyre, T["tyre_rough"] + 0.05 * mid, rough)
    metal = np.where(tyre, 0.0, metal)

    return write_maps(label, np.clip(col, 0, 1), np.clip(rough, 0, 1), np.clip(metal, 0, 1), occ, n)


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
