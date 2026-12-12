import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "kit"))
sys.path.insert(0, os.path.join(HERE, "..", "maps"))

import bmesh
import bpy
import dfkit as k
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import pack

DETAIL, PLASTER, METAL, CONCRETE, SHUTTER, FABRIC, WINGLASS, PLAINGLASS, PRECAST, STONE, PAINT, CORR, STRATA, ROCK, RUSTPLATE, FLAT = 0, 1, 3, 5, 6, 7, 9, 10, 13, 14, 15, 19, 20, 24, 27, 32

PAL = [
    ("sf_white", "#d3d0c6", PAINT, 3.0, 0.7),
    ("sf_white_dark", "#aeaba2", PAINT, 3.0, 0.7),
    ("sf_grey", "#646c76", PAINT, 3.0, 0.72),
    ("sf_grey_dark", "#454b54", PAINT, 3.0, 0.74),
    ("sf_graphite", "#2f333a", PAINT, 2.0, 0.78),
    ("sf_steel", "#9b9d99", RUSTPLATE, 2.0, 0.62),
    ("sf_steel_dark", "#646869", RUSTPLATE, 2.0, 0.66),
    ("sf_corr", "#a5a8a2", CORR, 1.0, 0.62),
    ("sf_corr_dark", "#7b7f7c", CORR, 1.0, 0.66),
    ("sf_orange", "#c4622b", PAINT, 2.0, 0.72),
    ("sf_orange_dark", "#974a24", PAINT, 2.0, 0.74),
    ("sf_yellow", "#d6a224", PAINT, 1.5, 0.72),
    ("sf_black", "#2b2b2c", PAINT, 1.5, 0.9),
    ("sf_red", "#a3392d", PAINT, 2.0, 0.74),
    ("sf_blue", "#3f6180", CORR, 1.0, 0.7),
    ("sf_rust", "#8c4a32", CORR, 1.0, 0.7),
    ("sf_teal", "#3e7c78", PAINT, 2.0, 0.74),
    ("sf_green", "#5a7350", PAINT, 2.0, 0.74),
    ("sf_conc", "#a29d93", CONCRETE, 4.0, 0.68),
    ("sf_conc_dark", "#7e7a71", CONCRETE, 4.0, 0.7),
    ("sf_conc_light", "#bab5aa", PRECAST, 2.4, 0.68),
    ("sf_glass", "#2f4351", WINGLASS, 0.0, 0.62),
    ("sf_glass_light", "#5b7789", PLAINGLASS, 0.0, 0.62),
    ("sf_void", "#18171a", FLAT, 1.0, 0.43),
    ("sf_rubber", "#2c2c2e", DETAIL, 1.0, 0.9),
    ("sf_vent", "#6e7378", SHUTTER, 1.2, 0.66),
    ("sf_vent_dark", "#4b4f54", SHUTTER, 1.2, 0.7),
    ("sf_tarp", "#6c684c", FABRIC, 1.0, 0.76),
    ("sf_copper", "#9a6b48", PAINT, 2.0, 0.74),
    ("sf_pipe", "#8e908b", PAINT, 2.0, 0.72),
    ("sf_rock", "#9b6b50", STRATA, 4.0, 1.0),
    ("sf_rock_dark", "#76513f", ROCK, 3.0, 1.0),
    ("sf_rock_light", "#b88c6b", STRATA, 4.0, 1.0),
    ("sf_rock_pale", "#c6a888", STRATA, 4.0, 1.0),
    ("sf_basalt", "#5c4c45", ROCK, 2.0, 1.0),
    ("sf_glow_c", "#a6eef0", FLAT, 1.0, 1.0),
    ("sf_glow_a", "#ffcf7a", FLAT, 1.0, 1.0),
    ("sf_glow_r", "#ff6f5c", FLAT, 1.0, 1.0),
    ("sf_glow_g", "#a9f0a0", FLAT, 1.0, 1.0),
    ("sf_glow_m", "#ff86de", FLAT, 1.0, 1.0),
    ("sf_holo_line", "#2a6f86", FLAT, 1.0, 1.0),
    ("sf_crystal_v", "#7a52c2", PAINT, 1.0, 1.0),
    ("sf_crystal_t", "#2fa6b0", PAINT, 1.0, 1.0),
    ("sf_flora", "#b9a690", PAINT, 1.0, 1.0),
    ("sf_cap", "#663a78", PAINT, 1.0, 1.0),
]

GLOW = {"sf_glow_c", "sf_glow_a", "sf_glow_r", "sf_glow_g", "sf_glow_m"}
PANEL = {PAINT, METAL, CORR, RUSTPLATE}

for name, hexv, *_ in PAL:
    if name not in k._INDEX:
        k.PALETTE.append((name, hexv))
        k._INDEX[name] = len(k.PALETTE) - 1

INFO = {n: (layer, tile, value) for n, _, layer, tile, value in PAL}
LOD = 0
parts = []
shell = []
rng = random.Random(1)


def setup(seed=1):
    global parts, shell, rng

    k.reset()
    k.KEY = None
    parts = []
    shell = []
    rng = random.Random(seed)


def c(name):
    return k.c(name)


def add(items):
    if isinstance(items, (list, tuple)):
        parts.extend(i for i in items if i is not None)
    elif items is not None:
        parts.append(items)

    return items


def bx(size, at, color, bevel=0.03):
    return add(k.beveled_box("b", size, at, c(color), bevel))


def flat(size, at, color):
    return add(k.box("f", size, at, c(color)))


def cyl(r, h, at, color, n=12, top=None, rot=None):
    return add(k.prism("c", n, r, h, at, c(color), radius_top=top, rotate=(180 / n if rot is None else rot)))


def lathe(profile, at, color, n=12):
    return add(k.lathe("l", profile, n, at, c(color)))


def bar(a, b, r, color, sides=6):
    return add(k._bar("r", Vector(a), Vector(b), r, c(color), sides=sides))


def hcyl(r, length, at, color, n=12, axis="X"):
    x, y, z = at
    ob = k.prism("h", n, r, length, (0, 0, -length / 2), c(color), rotate=180 / n)

    if axis == "X":
        k.rotate(ob, 90, "Y")
    else:
        k.rotate(ob, 90, "X")

    k.move(ob, x, y, z)

    return add(ob)


def sweep(outline, depth, at, color, axis="y"):
    return add(k.sweep("s", outline, depth, at, c(color), axis=axis))


def turn(items, deg, about=(0, 0, 0)):
    for it in items if isinstance(items, (list, tuple)) else [items]:
        k.rotate(it, deg, "Z", about)

    return items


def shift(items, x=0.0, y=0.0, z=0.0):
    for it in items if isinstance(items, (list, tuple)) else [items]:
        k.move(it, x, y, z)

    return items


def group(fn):
    start = len(parts)
    fn()

    return parts[start:]


def clip(poly, x0, x1, z0, z1):
    def cut(pts, inside, inter):
        out = []

        for i, p in enumerate(pts):
            q = pts[i - 1]

            if inside(p):
                if not inside(q):
                    out.append(inter(q, p))

                out.append(p)
            elif inside(q):
                out.append(inter(q, p))

        return out

    def at_x(xv):
        return lambda a, b: (xv, a[1] + (b[1] - a[1]) * (xv - a[0]) / (b[0] - a[0]))

    def at_z(zv):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (zv - a[1]) / (b[1] - a[1]), zv)

    pts = list(poly)
    pts = cut(pts, lambda p: p[0] >= x0, at_x(x0)) if pts else pts
    pts = cut(pts, lambda p: p[0] <= x1, at_x(x1)) if pts else pts
    pts = cut(pts, lambda p: p[1] >= z0, at_z(z0)) if pts else pts
    pts = cut(pts, lambda p: p[1] <= z1, at_z(z1)) if pts else pts

    return pts


def hazard(w, h, at, depth=0.02, stripe=0.32, a="sf_yellow", b="sf_black"):
    x, y, z = at
    out = [k.box("hz", (w, depth, h), (x, y + depth * 0.5, z), c(b))]
    s = -w / 2 - h
    i = 0

    while s < w / 2:
        poly = clip([(s, 0), (s + stripe, 0), (s + stripe + h, h), (s + h, h)], -w / 2, w / 2, 0, h)

        if len(poly) >= 3:
            out.append(k.sweep("hs", poly, depth * 0.5, (x, y - depth * 0.25 + 0.0, z), c(a), axis="y"))

        s += stripe * 2
        i += 1

    return add(out)


def glow(size, at, color="sf_glow_c"):
    return flat(size, at, color)


def ladder(h, at, facing=0.0, color="sf_steel_dark", w=0.45):
    x, y, z = at
    out = []

    for sx in (-1, 1):
        out.append(k._bar("lr", Vector((sx * w / 2, 0, 0)), Vector((sx * w / 2, 0, h)), 0.025, c(color), sides=4))

    n = int(h / 0.3)

    for i in range(1, n + 1):
        out.append(k.box("lg", (w, 0.03, 0.03), (0, 0, i * 0.3 - 0.015), c(color)))

    for it in out:
        k.rotate(it, facing)
        k.move(it, x, y, z)

    return add(out)


def railing(length, at, facing=0.0, h=1.0, color="sf_yellow", posts=None):
    x, y, z = at
    out = [k._bar("rt", Vector((-length / 2, 0, h)), Vector((length / 2, 0, h)), 0.03, c(color), sides=4),
           k._bar("rm", Vector((-length / 2, 0, h * 0.5)), Vector((length / 2, 0, h * 0.5)), 0.022, c(color), sides=4)]
    n = posts or max(2, int(length / 1.5) + 1)

    for i in range(n):
        px = -length / 2 + length * i / (n - 1)
        out.append(k.box("rp", (0.05, 0.05, h), (px, 0, 0), c(color)))

    for it in out:
        k.rotate(it, facing)
        k.move(it, x, y, z)

    return add(out)


def grille(w, h, at, color="sf_vent", frame="sf_graphite"):
    x, y, z = at
    flat((w, 0.06, h), (x, y, z), color)
    flat((w + 0.1, 0.08, 0.06), (x, y - 0.01, z - 0.03), frame)
    flat((w + 0.1, 0.08, 0.06), (x, y - 0.01, z + h - 0.03), frame)

    for sx in (-1, 1):
        flat((0.06, 0.08, h), (x + sx * (w / 2 + 0.02), y - 0.01, z), frame)


def hexdoor(w, h, c):
    return [(-w / 2, 0.0), (w / 2, 0.0), (w / 2, h - c), (w / 2 - c, h), (-w / 2 + c, h), (-w / 2, h - c)]


def ring(outer, inner, depth, at, color, skip=(0,)):
    out = []

    for i in range(len(outer)):
        if i in skip:
            continue

        j = (i + 1) % len(outer)
        out.append(sweep([outer[i], outer[j], inner[j], inner[i]], depth, at, color))

    return out


def door(w, h, at, color="sf_grey_dark", frame="sf_graphite", light="sf_glow_c", stripe=True):
    x, y, z = at
    c = min(w, h) * 0.28
    f = 0.16
    inner = hexdoor(w, h, c)
    outer = hexdoor(w + 2 * f, h + f, c + f * 0.6)
    trim = hexdoor(w - 0.08, h - 0.04, c - 0.03)
    sweep(inner, 0.04, (x, y + 0.08, z), "sf_void")
    ring(outer, inner, 0.18, (x, y - 0.02, z), frame)
    ring(inner, [(u * 0.97, v * 0.985) for u, v in inner], 0.03, (x, y - 0.1, z), light or "sf_glow_c")
    lw = w / 2 - 0.05

    for sx in (-1, 1):
        leaf = [(sx * 0.01, 0.0), (sx * lw, 0.0), (sx * lw, h - c - 0.02), (sx * (lw - c + 0.06), h - 0.04), (sx * 0.01, h - 0.04)]
        sweep(leaf if sx > 0 else list(reversed(leaf)), 0.06, (x, y, z), color)
        flat((0.06, 0.07, h * 0.5), (x + sx * lw * 0.55, y - 0.005, z + h * 0.25), "sf_graphite")
        flat((0.03, 0.075, h * 0.3), (x + sx * lw * 0.55, y - 0.01, z + h * 0.35), light or "sf_glow_c")

    if stripe:
        hazard(w - 0.14, 0.14, (x, y - 0.035, z + 0.18), 0.02, 0.18)

    glow((0.22, 0.05, 0.1), (x, y - 0.14, z + h + f + 0.06), "sf_glow_a" if light != "sf_glow_a" else "sf_glow_c")


def window(w, h, at, frame="sf_graphite"):
    x, y, z = at
    c = min(w, h) * 0.22
    pane = [(-w / 2, 0.0), (w / 2, 0.0), (w / 2, h - c), (w / 2 - c, h), (-w / 2 + c, h), (-w / 2, h - c)]
    sweep(pane, 0.04, (x, y + 0.08, z), "sf_glass")
    flat((w * 0.4, 0.03, h * 0.3), (x - w * 0.16, y + 0.06, z + h * 0.45), "sf_glass_light")
    outer = [(u * (w + 0.2) / w, v * (h + 0.14) / h - 0.07) for u, v in pane]
    ring(outer, pane, 0.12, (x, y, z), frame, skip=())
    flat((w * 0.8, 0.05, 0.05), (x, y - 0.06, z - 0.16), "sf_glow_c")


def pipe_run(pts, r, color="sf_pipe", sides=8, flange=True):
    for a, b in zip(pts, pts[1:]):
        bar(a, b, r, color, sides)

    for p in pts[1:-1]:
        cyl(r * 1.15, r * 2.3, (p[0], p[1], p[2] - r * 1.15), color, sides)

    if flange:
        for a, b in zip(pts, pts[1:]):
            m = Vector(a).lerp(Vector(b), 0.5)
            d = (Vector(b) - Vector(a))

            if d.length > 2.5:
                ob = k._bar("fl", m - d.normalized() * 0.04, m + d.normalized() * 0.04, r * 1.35, c("sf_steel_dark"), sides=sides)
                add(ob)


def ribs(w, h, at, n, depth=0.12, width=0.18, color="sf_grey_dark"):
    x, y, z = at

    for i in range(n):
        px = x - w / 2 + w * (i + 0.5) / n
        bx((width, depth, h), (px, y - depth / 2, z), color, 0.02)


def bolt_ring(r, z, n, color="sf_steel_dark", at=(0, 0)):
    for i in range(n):
        a = 2 * math.pi * i / n
        flat((0.1, 0.1, 0.1), (at[0] + math.cos(a) * r, at[1] + math.sin(a) * r, z), color)


def srgb(x):
    x = max(0.0, min(1.0, x))

    return 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055


def ao(bm, dist, strength, sky=0.0):
    rays = []
    golden = math.pi * (3 - math.sqrt(5))

    for i in range(20):
        u = (i + 0.5) / 20
        r = math.sqrt(u)
        a = i * golden
        rays.append(Vector((r * math.cos(a), r * math.sin(a), math.sqrt(1 - u))))

    bm.normal_update()
    bm.verts.ensure_lookup_table()
    tree = BVHTree.FromBMesh(bm)
    col = bm.loops.layers.float_color["Col"]
    zs = [v.co.z for v in bm.verts]
    z0, z1 = min(zs), max(zs)
    height = max(z1 - z0, 0.01)
    cache = {}

    for f in bm.faces:
        n = f.normal

        if n.length < 0.5:
            continue

        t = n.orthogonal().normalized()
        b = n.cross(t)
        cen = f.calc_center_median()

        for l in f.loops:
            key = (l.vert.index, round(n.x, 2), round(n.y, 2), round(n.z, 2))
            kk = cache.get(key)

            if kk is None:
                p = l.vert.co + (cen - l.vert.co) * 0.06 + n * 0.02
                o = 0.0

                for d in rays:
                    w = t * d.x + b * d.y + n * d.z
                    hit = tree.ray_cast(p, w, dist)

                    if hit[0] is not None:
                        o += 1 - hit[3] / dist
                    elif w.z < -0.02:
                        tt = (z0 - p.z) / w.z

                        if 0 < tt < dist:
                            o += 1 - tt / dist

                kk = 1 - strength * min(1.0, o / len(rays) * 1.6)

                if sky:
                    kk *= 1 - sky + sky * min(1.0, max(0.0, (l.vert.co.z - z0) / height))

                cache[key] = kk

            cc = l[col]

            if cc[3] < 0.99:
                l[col] = (cc[0] * kk, cc[1] * kk, cc[2] * kk, cc[3])


def _keys():
    out = []

    for n, _, layer, tile, value in PAL:
        out.append((k._keyed(k.c(n)), n, layer, tile, value))

    return out


def layers(ob, building):
    me = ob.data
    col = me.color_attributes["Col"]
    table = _keys()
    uv = me.uv_layers.new(name="UV")
    seed = rng.random() * 100

    for poly in me.polygons:
        cc = col.data[poly.loop_indices[0]].color
        best = min(table, key=lambda t: sum((t[0][i] - cc[i]) ** 2 for i in range(3)))
        name, layer, tile, value = best[1:]
        glowing = name in GLOW
        nx, ny, nz = (abs(v) for v in poly.normal)
        fuv = []

        for li in poly.loop_indices:
            p = me.vertices[me.loops[li].vertex_index].co

            if nz >= nx and nz >= ny:
                fuv.append((p.x, p.y))
            elif nx >= ny:
                fuv.append((p.y, p.z))
            else:
                fuv.append((p.x, p.z))

        if tile == 0.0:
            us = [a for a, _ in fuv]
            vs = [b for _, b in fuv]
            du = max(max(us) - min(us), 1e-4)
            dv = max(max(vs) - min(vs), 1e-4)
            fuv = [((a - min(us)) / du, (b - min(vs)) / dv) for a, b in fuv]
            tile = 1.0

        vary = 1.0

        if layer in PANEL and not glowing:
            cx, cy, cz = poly.center
            h = math.sin(math.floor(cx / 1.4) * 12.9898 + math.floor(cy / 1.4) * 78.233 + math.floor(cz / 1.4) * 37.719 + seed) * 43758.5453
            vary = 1 + ((h - math.floor(h)) - 0.5) * 0.07

        for li, (u, v) in zip(poly.loop_indices, fuv):
            uv.data[li].uv = (u / tile, v / tile)
            q = col.data[li].color

            if glowing or layer == FLAT:
                a = 1.0
                rgb = (q[0], q[1], q[2]) if glowing else tuple(srgb(q[i] * value ** 2.2) for i in range(3))
            elif building:
                a = layer / 32.0
                rgb = tuple(q[i] * min(1.0, value + 0.26) * vary for i in range(3))
            else:
                a = layer / 32.0
                rgb = tuple(q[i] * vary for i in range(3))

            col.data[li].color = (min(rgb[0], 1), min(rgb[1], 1), min(rgb[2], 1), a)

    return ob


def grime(ob, height=1.0, dark=0.8):
    me = ob.data
    col = me.color_attributes["Col"]

    for poly in me.polygons:
        zc = min(me.vertices[v].co.z for v in poly.vertices)

        if zc > height:
            continue

        f = dark + (1 - dark) * (zc / height)

        for li in poly.loop_indices:
            q = col.data[li].color

            if q[3] < 0.99:
                col.data[li].color = (q[0] * f, q[1] * f, q[2] * f, q[3])


def glow_normals(ob):
    me = ob.data

    if "Col" not in me.color_attributes:
        return ob

    col = me.color_attributes["Col"]
    out = []

    for poly in me.polygons:
        q = col.data[poly.loop_indices[0]].color
        up = q[3] > 0.999 and max(q[0], q[1], q[2]) > 0.8
        n = (0.0, 0.0, 1.0) if up else tuple(poly.normal)
        out.extend([n] * poly.loop_total)

    me.normals_split_custom_set(out)

    return ob


def normalize(ob):
    me = ob.data
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    me.transform(Matrix.Translation(Vector((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs)))))
    me.update()


def finish(name, budget, building=False, ao_dist=2.0, ao_strength=0.5, sky=0.1, cull=True, dirt=True):
    ob = k.finish(name, parts, budget=budget, center=False)

    if cull:
        k.cull_hidden(ob)

    normalize(ob)
    layers(ob, building)

    if dirt:
        grime(ob, 1.2, 0.78)

    bm = bmesh.new()
    bm.from_mesh(ob.data)

    if ao_strength > 0:
        ao(bm, ao_dist, ao_strength, sky)

    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    glow_normals(ob)
    ob["group"] = "building" if building else "street"

    return ob


def tris(ob):
    ob.data.calc_loop_triangles()

    return len(ob.data.loop_triangles)


def export(ob, path):
    for o in bpy.context.scene.objects:
        o.select_set(o == ob)

    bpy.context.view_layer.objects.active = ob
    me = ob.data
    me.color_attributes.active_color = me.color_attributes["Col"]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_texcoords=True, export_normals=True, export_materials="EXPORT", export_yup=True, export_apply=True, export_vertex_color="ACTIVE")
    pack.pack(path)


def decimated(ob, ratio):
    dup = ob.copy()
    dup.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(dup)
    mod = dup.modifiers.new("lod", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio

    for o in bpy.context.scene.objects:
        o.select_set(o == dup)

    bpy.context.view_layer.objects.active = dup
    bpy.ops.object.modifier_apply(modifier=mod.name)

    for poly in dup.data.polygons:
        poly.use_smooth = False

    glow_normals(dup)

    return dup


def lod_error(src, low):
    bm = bmesh.new()
    bm.from_mesh(low.data)
    tree = BVHTree.FromBMesh(bm)
    ds = []

    vs = src.data.vertices
    step = max(1, len(vs) // 1500)

    for i in range(0, len(vs), step):
        hit = tree.find_nearest(vs[i].co)

        if hit[0] is not None:
            ds.append(hit[3])

    bm.free()
    ds.sort()

    return ds[int(len(ds) * 0.95)] if ds else 0.0


def write(ob, out, name, lods=(0.45, 0.18), far=0.07):
    os.makedirs(out, exist_ok=True)
    full = tris(ob)
    export(ob, os.path.join(out, name + ".glb"))
    counts = [full]
    errs = []

    for f in (".lods", ".lod1.glb", ".lod2.glb", ".lod.glb"):
        p = os.path.join(out, name + f)

        if os.path.exists(p):
            os.remove(p)

    if full >= 300 and ob.get("group") != "road":
        for i, r in enumerate(lods):
            low = decimated(ob, r)
            n = tris(low)

            if n > counts[-1] * 0.82:
                bpy.data.objects.remove(low)
                break

            errs.append(max(lod_error(ob, low), errs[-1] * 1.5 if errs else 0.004))
            export(low, os.path.join(out, name + ".lod%d.glb" % (i + 1)))
            counts.append(n)
            bpy.data.objects.remove(low)

        if errs:
            with open(os.path.join(out, name + ".lods"), "w") as f:
                f.write(" ".join("%.5f" % e for e in errs) + "\n")

        low = decimated(ob, far)
        export(low, os.path.join(out, name + ".lod.glb"))
        counts.append(tris(low))
        bpy.data.objects.remove(low)

    return counts


def bounds(ob):
    vs = [v.co for v in ob.data.vertices]

    return [min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)], [max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)]
