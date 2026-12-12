import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy
import hskit as h
from mathutils import Vector

OUT = os.environ.get("OUT", "/tmp/supercar")
STAGE = os.environ.get("STAGE", "blockout")
REF = os.environ.get("REF", "")
TEX = int(os.environ.get("TEX", "1024"))
WHEEL_TEX = int(os.environ.get("WHEEL_TEX", "512"))
BEVEL = float(os.environ.get("BEVEL", "0.010"))
DUST_AMOUNT = float(os.environ.get("DUST", "0.3"))
PAINTS = {
    "steel_blue": (0.19, 0.26, 0.33),
    "verde": (0.10, 0.42, 0.03),
    "arancio": (0.80, 0.20, 0.02),
    "bianco": (0.62, 0.62, 0.60),
    "giallo": (0.78, 0.52, 0.02),
}
DEFAULT_PAINT = os.environ.get("PAINT", "steel_blue")
VARIANTS = ("verde", "arancio", "bianco", "giallo")
cv = h.curve

R_F, W_F = 0.34, 0.27
R_R, W_R = 0.37, 0.33
RIM_F, RIM_R = 0.254, 0.267
AXLE_F = -1.355
AXLE_R = 1.425
TRACK_F = 0.86
TRACK_R = 0.83

W = cv([(-2.475, 0.90), (-2.40, 0.965), (-2.2, 0.995), (-1.8, 1.005), (-1.355, 1.015), (-0.9, 1.0), (-0.4, 0.965), (0.3, 0.975), (0.9, 1.005), (1.425, 1.015), (2.0, 1.0), (2.35, 0.97), (2.475, 0.92)])
ZF = cv([(-2.475, 0.14), (-2.3, 0.11), (1.7, 0.11), (2.2, 0.22), (2.475, 0.30)])
ZL = cv([(-2.475, 0.18), (-2.2, 0.22), (-1.355, 0.25), (0.0, 0.24), (1.425, 0.28), (2.475, 0.38)])
ZS = cv([(-2.475, 0.40), (-2.3, 0.47), (-1.9, 0.56), (-1.355, 0.62), (-0.9, 0.62), (0.0, 0.63), (0.8, 0.68), (1.425, 0.73), (2.0, 0.76), (2.475, 0.74)])
ZT = cv([(-2.475, 0.50), (-2.3, 0.60), (-2.0, 0.70), (-1.6, 0.785), (-1.355, 0.815), (-1.0, 0.81), (-0.6, 0.80), (0.0, 0.80), (0.6, 0.845), (1.0, 0.90), (1.425, 0.94), (1.9, 0.96), (2.475, 0.94)])
TI = cv([(-2.475, 0.08), (-1.355, 0.07), (0.0, 0.12), (1.425, 0.08), (2.475, 0.08)])
XV = cv([(-2.475, 0.64), (-2.2, 0.68), (-1.6, 0.68), (-1.0, 0.62), (0.0, 0.62), (1.0, 0.64), (1.425, 0.62), (2.475, 0.56)])
ZV = cv([(-2.475, 0.49), (-2.3, 0.575), (-2.0, 0.665), (-1.6, 0.74), (-1.2, 0.775), (-0.95, 0.785), (-0.6, 0.80), (0.0, 0.81), (0.8, 0.88), (1.425, 0.92), (2.0, 0.945), (2.475, 0.92)])
CROWN = cv([(-2.475, 0.03), (-2.2, 0.08), (-1.6, 0.10), (-1.1, 0.07), (-0.85, 0.03), (0.0, 0.02), (2.475, 0.015)])
TUCK = cv([(-2.475, 0.03), (-1.355, 0.04), (-0.8, 0.09), (0.0, 0.12), (0.9, 0.10), (1.425, 0.05), (2.475, 0.03)])

YS = [-2.475, -2.43, -2.36, -2.26, -2.13, -1.98, -1.82, -1.64, -1.46, -1.28, -1.04, -0.78, -0.42, -0.06, 0.34, 0.72, 1.0, 1.22, 1.46, 1.72, 1.94, 2.12, 2.28, 2.40, 2.475]


def section(y):
    w = W(y)
    zf, zl, zs, zt, zv = ZF(y), ZL(y), ZS(y), ZT(y), ZV(y)
    zsill = min(zf + 0.05, zl - 0.03)

    return [
        (0.0, zf),
        (w - 0.11, zf),
        (w - 0.07, zsill),
        (w - 0.035, zl),
        (w - TUCK(y), zl + (zs - zl) * 0.45),
        (w, zs),
        (w - TI(y), zt),
        (XV(y), zv),
        (XV(y) * 0.5, zv + CROWN(y) * 0.8),
        (0.0, zv + CROWN(y)),
    ]


BODY = h.Loft(section, YS)

CANOPY = [
    (-1.05, 0.60, 0.79, 0.54, 0.83),
    (-0.80, 0.70, 0.80, 0.58, 0.96),
    (-0.50, 0.76, 0.83, 0.58, 1.06),
    (-0.20, 0.79, 0.85, 0.56, 1.115),
    (0.10, 0.80, 0.86, 0.55, 1.135),
    (0.40, 0.80, 0.88, 0.53, 1.125),
    (0.75, 0.76, 0.91, 0.49, 1.10),
    (1.10, 0.68, 0.93, 0.42, 1.05),
    (1.45, 0.58, 0.96, 0.34, 1.01),
    (1.80, 0.46, 0.97, 0.26, 0.985),
]
CXB = cv([(r[0], r[1]) for r in CANOPY])
CZB = cv([(r[0], r[2]) for r in CANOPY])
CXR = cv([(r[0], r[3]) for r in CANOPY])
CZR = cv([(r[0], r[4]) for r in CANOPY])


def canopy_section(y):
    xb, zbelt, xr, zr = CXB(y), CZB(y), CXR(y), CZR(y)

    return [(0.0, 0.62), (xb, 0.62), (xb, zbelt), (xr, zr), (xr * 0.55, zr + 0.02), (0.0, zr + 0.025)]


CAB = h.Loft(canopy_section, [-1.05, -0.9, -0.72, -0.5, -0.26, 0.0, 0.3, 0.6, 0.9, 1.2, 1.5, 1.8])


def body_cutters():
    b = BODY
    cut = []

    for y, r in ((AXLE_F, R_F + 0.04), (AXLE_R, R_R + 0.04)):
        cut.append(h.cyl("arch", r, 0.62, 40, (1.02, y, (R_F if y < 0 else R_R) + 0.005), "X", "void"))

    lamp_cut, LAMP[:] = headlamp()
    cut.append(lamp_cut)
    y, s = -2.43, 4.1
    cut.append(h.planar_cut("corner_intake", b.point(y, s), h.frame_at(b, y, s, (-2.47, 6.0)), [(0.14, -0.02), (0.02, 0.10), (-0.16, 0.06), (-0.12, -0.14), (0.12, -0.16)], 0.12, "void"))
    cut.append(h.pocket("exit_vent", b, [(-0.95, 3.3), (-0.72, 3.2), (-0.62, 5.95), (-0.86, 6.15)], 0.09, "void"))
    cut.append(h.pocket("door_scoop", b, [(-0.52, 4.35), (0.36, 3.45), (0.40, 5.25)], 0.045, "paint"))
    cut.append(h.pocket("side_intake", b, [(0.42, 3.25), (1.01, 3.2), (1.02, 5.6), (0.46, 5.35)], 0.13, "void"))
    cut.append(h.pocket("fuel", b, [(1.12, 5.35), (1.12, 5.8), (1.24, 5.8), (1.24, 5.35)], 0.004, "paint"))

    for i in range(4):
        y = 1.88 + i * 0.1
        cut.append(h.pocket("deck_louvre", b, [(y, 7.2), (y, 8.75), (y + 0.035, 8.75), (y + 0.035, 7.2)], 0.045, "void"))

    cut.append(h.prism("nose_mid", [(-0.48, 0.15), (0.48, 0.15), (0.40, 0.31), (-0.40, 0.31)], -2.65, -2.32, "Y", "void"))
    cut.append(h.prism("tail_y", [(0.56, 0.80), (0.88, 0.82), (0.88, 0.85), (0.56, 0.835)], 2.36, 2.65, "Y", "gloss"))
    cut.append(h.prism("tail_y2", [(0.66, 0.66), (0.88, 0.80), (0.88, 0.835), (0.64, 0.70)], 2.36, 2.65, "Y", "gloss"))
    cut.append(h.prism("tail_mesh", [(-0.70, 0.40), (0.70, 0.40), (0.62, 0.74), (-0.62, 0.74)], 2.22, 2.65, "Y", "void"))
    cut.append(h.prism("exhaust_hole", [(0.18 * math.cos(math.radians(30 + 60 * i)), 0.66 + 0.12 * math.sin(math.radians(30 + 60 * i))) for i in range(6)], 2.2, 2.65, "Y", "steel"))

    return cut


def seams():
    b = BODY

    return [
        h.seam("door_seam", b, [(-0.88, 6.9), (-0.88, 3.12), (0.38, 3.12), (0.42, 6.9)]),
        h.seam("bumper_seam", b, [(-2.2, 6.9), (-2.12, 5.15), (-2.16, 3.0)]),
        h.seam("deck_seam", b, [(1.80, 8.999), (1.80, 7.1), (2.36, 7.1), (2.36, 8.999)], extend=0.03),
    ]


def canopy():
    cab = CAB.build("canopy", "gloss")
    side = lambda lo, hi: (lambda c, n: lo < c.y < hi and n.x > 0.5 and c.z > CZB(c.y) + 0.005)
    h.inset(cab, lambda c, n: c.y < -0.15 and n.z > 0.35, 0.028, -0.008, "glass", "gloss")
    h.inset(cab, side(-0.84, 0.46), 0.022, -0.008, "glass", "gloss")
    h.inset(cab, side(0.55, 1.05), 0.022, -0.008, "glass", "gloss")

    return cab


def stripe(name, surf, path, width=0.012):
    return h.ribbon(name, surf, path, width, 0.0035, -0.004, "stripe", step=0.16)


LAMP = []


def headlamp():
    b = BODY
    y, s = -2.40, 5.9
    frame = h.frame_at(b, y, s, (-2.47, 7.6))
    tri = [(0.34, 0.05), (-0.17, 0.12), (-0.09, -0.19)]

    return h.y_lamp("headlamp", b.point(y, s), frame, tri, (0.0, 0.0), 0.05, 0.018, dots=((0.09, 0.045), (0.16, 0.05), (0.23, 0.055)))


def lamp_parts():
    b = BODY
    p = []
    p += LAMP

    p.append(h.ribbon("marker", b, [(-2.0, 4.7), (-1.9, 4.75)], 0.022, 0.005, -0.004, "amber"))

    return p


def livery(body):
    b = BODY
    hood = lambda c: abs(c.x) < XV(c.y) - 0.004 and c.y < -0.95
    h.paint_where(body, "gloss", lambda c, n, i: i == h.mi("paint") and hood(c) and n.z > 0.05)
    h.paint_where(body, "gloss", lambda c, n, i: i == h.mi("paint") and c.y < -2.38 and abs(c.x) < 0.62 and c.z < 0.42)
    h.paint_where(body, "carbon", lambda c, n, i: i == h.mi("paint") and c.z < ZL(c.y) + 0.012)
    h.paint_where(body, "gloss", lambda c, n, i: i == h.mi("paint") and c.y > 1.78 and abs(c.x) < XV(c.y) - 0.01 and n.z > 0.3)
    h.paint_where(body, "gloss", lambda c, n, i: i == h.mi("paint") and c.y > 2.4 and abs(c.x) < 0.75 and c.z < 0.78)

    return body


def body_parts():
    b = BODY
    p = []
    p.append(stripe("hood_line", b, [(-1.02, 7.0), (-1.6, 7.0), (-2.05, 7.0), (-2.36, 7.0)]))
    p.append(stripe("skirt_line", b, [(-0.86, 2.75), (0.3, 2.72), (1.0, 2.75)]))
    p.append(h.ribbon("a_line", CAB, [(-1.03, 3.0), (-0.6, 3.0), (-0.2, 3.0)], 0.012, 0.0035, -0.004, "stripe"))

    for i in range(4):
        y = 0.52 + i * 0.12
        p.append(h.ribbon("intake_vane", b, [(y, 3.25), (y + 0.02, 5.45)], 0.016, -0.015, -0.13, "gloss", step=0.5))

    for i in range(2):
        y = -0.88 + i * 0.08
        p.append(h.ribbon("exit_vane", b, [(y, 3.4), (y + 0.1, 5.9)], 0.012, -0.01, -0.09, "gloss", step=0.5))

    for i in range(3):
        z = 0.18 + i * 0.045
        p.append(h.box("nose_slat", (0.86, 0.03, 0.012), (0, -2.38, z), "trim"))

    p.append(h.box("plate", (0.40, 0.012, 0.10), (0, -2.482, 0.36), "metal", bevel=0.004))
    corner = [b.point(y, s) for y, s in ((-2.45, 3.1), (-2.30, 3.4), (-2.24, 4.2))]

    for sx in (1,):
        fin = h.prism("fork_fin", [(-2.60, 0.09), (-2.36, 0.10), (-2.33, 0.36), (-2.42, 0.42), (-2.52, 0.22)], 0.60, 0.66, "X", "paint", bevel=0.008)
        p.append(fin)
        p.append(h.prism("fork_line", [(-2.607, 0.093), (-2.527, 0.220), (-2.427, 0.424), (-2.415, 0.415), (-2.515, 0.215), (-2.595, 0.092)], 0.624, 0.636, "X", "stripe"))

    p.append(h.prism("splitter", [(0.0, -2.44), (0.0, -2.62), (0.62, -2.60), (0.92, -2.48), (0.98, -2.22), (0.86, -2.10), (0.0, -2.10)], 0.07, 0.10, "Z", "carbon", bevel=0.008))
    p.append(h.prism("splitter_line", [(0.0, -2.618), (0.62, -2.598), (0.92, -2.478), (0.925, -2.47), (0.625, -2.592), (0.0, -2.61)], 0.098, 0.103, "Z", "stripe"))

    for y in (-2.36, -2.24):
        at = b.point(y, 3.4) + b.normal(y, 3.4) * 0.03
        c = h.box("canard", (0.08, 0.14, 0.01), at, "carbon", bevel=0.003)
        h.rotate(c, 12, "X", about=at)
        p.append(c)

    path = [b.point(y, 2.5) + Vector((0.015, 0, 0)) for y in (-0.93, -0.6, -0.2, 0.2, 0.6, 1.0)]
    sk = h.sweep("skirt", [(-0.03, -0.035), (0.055, -0.04), (0.06, -0.008), (-0.03, 0.02)], path, "carbon")
    h.chamfer(sk, 0.006)
    p.append(sk)

    p.append(h.box("tail_led", (0.30, 0.02, 0.016), (0.73, 2.37, 0.833), "red", bevel=0.003))
    led2 = h.box("tail_led2", (0.24, 0.02, 0.016), (0.77, 2.37, 0.745), "red", bevel=0.003)
    h.rotate(led2, -32, "Y", about=(0.77, 2.37, 0.745))
    p.append(led2)
    p += h.grille("tail_grille", 1.30, 0.32, (0, 2.28, 0.57), pitch=0.07, bar=0.009, depth=0.02)
    p.append(h.cyl("exhaust", 0.17, 0.32, 6, (0, 2.36, 0.66), "Y", "steel", bevel=0.008))
    p.append(h.cyl("exhaust_in", 0.13, 0.02, 6, (0, 2.53, 0.66), "Y", "void"))

    for i in range(4):
        x = i * 0.22
        p.append(h.prism("strake", [(1.80, 0.16), (2.50, 0.19), (2.50, 0.36), (2.2, 0.25)], x - 0.006, x + 0.006, "X", "carbon"))

    root = b.point(-0.74, 6.0)
    head = Vector((root.x + 0.16, -0.70, root.z + 0.12))
    p.append(h.sweep("mirror_arm", [(-0.012, -0.03), (0.012, -0.03), (0.012, 0.03), (-0.012, 0.03)], [root - Vector((0.03, 0, 0)), head], "gloss", up=(0, 1, 0)))
    p += h.mirror_housing("mirror", tuple(head), (0.22, 0.10, 0.085), mat="gloss")
    p.append(h.box("mirror_line", (0.19, 0.08, 0.008), (head.x, head.y, head.z - 0.042), "stripe", bevel=0.002))
    p.append(h.wing("wing", 1.66, 0.32, 0.11, (0, 2.34, 1.04), -8, "carbon"))

    for sx in (-1, 1):
        p.append(h.prism("endplate", [(2.16, 1.08), (2.52, 1.10), (2.50, 0.98), (2.24, 0.99)], sx * 0.83 - 0.008, sx * 0.83 + 0.008, "X", "carbon", bevel=0.004))
        neck = [Vector((sx * 0.36, 2.16, 0.92)), Vector((sx * 0.36, 2.22, 1.0)), Vector((sx * 0.36, 2.32, 1.08))]
        p.append(h.sweep("pylon", [(-0.012, -0.05), (0.012, -0.05), (0.012, 0.05), (-0.012, 0.05)], neck, "carbon", up=(1, 0, 0)))

    return p


def wheel(name, r, width, rim_r, caliper_r):
    parts = [h.tyre(name + "_tyre", r, width, rim_r, seg=30, grooves=(width * 0.08,))]
    parts += h.rim(name + "_rim", rim_r, width, spokes=5, split=True, seg=30)
    parts += h.brake_disc(name + "_disc", caliper_r + 0.03, 0.12, -0.02, seg=24)
    ob = h.join(parts, name)
    h.rotate(ob, -90, "Y")
    cal = h.caliper_part(name + "_caliper", caliper_r, -0.02, centre=40)
    h.rotate(cal, -90, "Y")

    return ob, cal


def place_wheels(wf, cf, wr, cr):
    out = []

    for y, track, r, srcs in ((AXLE_F, TRACK_F, R_F, (wf, cf)), (AXLE_R, TRACK_R, R_R, (wr, cr))):
        for sx in (1, -1):
            for src in srcs:
                w = h.copy(src, src.name + "_i")
                w.location = (sx * track, y, r)

                if sx > 0:
                    w.rotation_euler = (0, 0, math.pi)

                out.append(w)

    return out


def detail():
    body = BODY.build("body")
    h.boolean(body, [canopy()], "UNION")
    h.boolean(body, body_cutters())
    livery(body)
    h.clean(body)
    h.bevel(body, BEVEL, 1, angle=34)
    h.boolean(body, seams())
    print("T body", h.count(body))
    parts = lamp_parts() + body_parts()
    print("T parts", sum(h.count(q) for q in parts))
    agg = {}

    for q in parts:
        k = q.name.split(".")[0]
        agg[k] = agg.get(k, 0) + h.count(q)

    print("T top", sorted(agg.items(), key=lambda kv: -kv[1])[:12])

    return h.join([body] + parts, "body")


def wheels():
    wf, cf = wheel("wheel", R_F, W_F, RIM_F, 0.19)
    wr, cr = wheel("wheel_rear", R_R, W_R, RIM_R, 0.20)

    return wf, cf, wr, cr


def ground():
    bm = h.bmesh.new()
    h.bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=6)

    return h.obj("ground", bm)


def export_glb(ob, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=True, export_image_format="AUTO", export_texcoords=True, export_normals=True, export_materials="EXPORT", export_tangents=False)

    return glb_info(path)


def glb_info(path):
    import struct

    data = open(path, "rb").read()
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + n])
    verts = [doc["accessors"][p["attributes"]["POSITION"]]["count"] for m in doc["meshes"] for p in m["primitives"]]
    tris = [doc["accessors"][p["indices"]]["count"] // 3 for m in doc["meshes"] for p in m["primitives"]]

    return {"verts": max(verts), "tris": sum(tris), "kb": len(data) // 1024, "images": len(doc.get("images", []))}


def lod(ob, ratio, name):
    c = h.copy(ob, name)
    mod = c.modifiers.new("dec", "DECIMATE")
    mod.ratio = ratio
    mod.use_symmetry = True
    mod.symmetry_axis = "X"
    h.apply_mod(c, mod)
    h.weighted_normals(c)

    return c


def final():
    body = detail()
    h.half(body)
    h.uv_unwrap([body], angle=62, margin=0.005)
    hidden = {h.mi(n) for n in ("void", "trim", "steel")}

    def weight(faces):
        area = sum(f.calc_area() for f in faces) or 1
        under = sum(f.calc_area() for f in faces if f.normal.z < -0.5 and f.calc_center_median().z < 0.3)
        dark = sum(f.calc_area() for f in faces if f.material_index in hidden)

        return 1.0 - 0.6 * max(under, dark) / area

    h.uv_weight_islands(body, weight)
    h.pack([body], 0.005)
    h.mirror_merge(body)
    h.weighted_normals(body)
    wf, cf, wr, cr = wheels()
    h.uv_unwrap([wf, cf, wr, cr], angle=50, margin=0.006)
    inst = place_wheels(wf, cf, wr, cr)
    floor = ground()
    h.uv_shift_negx(body, 1.0)
    maps = h.bake([body], TEX, ao_distance=0.5, margin=8)
    h.uv_shift_negx(body, -1.0)

    for o in [body, floor] + inst:
        o.hide_render = True

    wmaps = h.bake([wf, cf, wr, cr], WHEEL_TEX, ao_distance=0.15, wheel=R_F, margin=8)
    body.hide_render = False
    np = h.np
    np.savez_compressed(os.path.join(OUT, "passes.npz"), **{k: v.astype(np.float16) for k, v in maps.items()}, **{"w_" + k: v.astype(np.float16) for k, v in wmaps.items()})
    tex = os.path.join(OUT, "tex")
    os.makedirs(tex, exist_ok=True)
    albedo, orm = h.compose(maps, PAINTS[DEFAULT_PAINT], dust_amount=DUST_AMOUNT)
    h.save_maps(os.path.join(tex, "body"), albedo, orm, maps["aux"][..., 1])
    walb, worm = h.compose(wmaps, None, dust_amount=0.35)
    h.save_maps(os.path.join(tex, "wheel"), walb, worm)
    h.save_px(maps["rmm"][..., 2:3].repeat(3, axis=-1), os.path.join(tex, "body_paint_mask.png"), colorspace="Non-Color")
    bm = h.gltf_material("supercar_body", os.path.join(tex, "body_basecolor.png"), os.path.join(tex, "body_orm.png"))
    wm = h.gltf_material("supercar_wheel", os.path.join(tex, "wheel_basecolor.png"), os.path.join(tex, "wheel_orm.png"))
    h.single_material(body, bm)

    for o in (wf, cf, wr, cr):
        h.single_material(o, wm)

    for o in inst + [floor]:
        bpy.data.objects.remove(o)

    cf.name, cr.name = "caliper", "caliper_rear"
    info = {}

    for ob, fname in ((body, "body"), (wf, "wheel"), (wr, "wheel_rear"), (cf, "caliper"), (cr, "caliper_rear")):
        info[fname] = export_glb(ob, os.path.join(OUT, fname + ".glb"))

    for tag, ratio in (("lod1", 0.5), ("lod2", 0.2)):
        for ob, fname in ((body, "body"), (wf, "wheel"), (wr, "wheel_rear")):
            c = lod(ob, ratio, fname + "_" + tag)
            info[fname + "_" + tag] = export_glb(c, os.path.join(OUT, fname + "_" + tag + ".glb"))
            c.hide_render = True

    lo = [min(v[i] for v in body.bound_box) for i in range(3)]
    hi = [max(v[i] for v in body.bound_box) for i in range(3)]
    fleet = {
        "front": [round(-TRACK_F, 3), R_F, round(-AXLE_F, 3)],
        "rear": [round(-TRACK_R, 3), R_R, round(-AXLE_R, 3)],
        "radius": [R_F, R_R],
        "tyre_width": [W_F, W_R],
        "wheelbase": round(AXLE_R - AXLE_F, 3),
        "dims": [round(hi[0] - lo[0], 3), round(hi[2] - lo[2], 3), round(hi[1] - lo[1], 3)],
        "axes": "glTF y-up: x right, y up, z forward; wheel centres are the left (-x) wheels, mirror x for the right; front wheel.glb + caliper.glb, rear wheel_rear.glb + caliper_rear.glb",
        "files": info,
        "textures": {"body": [TEX, TEX], "wheel": [WHEEL_TEX, WHEEL_TEX]},
        "paint": DEFAULT_PAINT,
    }
    json.dump(fleet, open(os.path.join(OUT, "fleet.json"), "w"), indent=1)
    print("FLEET", json.dumps(fleet))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "supercar.blend"))


def preview_detail():
    body = detail()
    h.half(body)
    h.mirror_merge(body)
    h.weighted_normals(body)
    wf, cf, wr, cr = wheels()
    place_wheels(wf, cf, wr, cr)

    for o in (wf, cf, wr, cr):
        o.hide_render = True

    print("TRIS", h.count(body), "WHEEL", h.count(wf), "REAR", h.count(wr))
    h.workbench_sheet(os.path.join(OUT, "detail.png"), views=("ref", "side", "close_front", "close_rear"), res=(900, 506))
    h.workbench_sheet(os.path.join(OUT, "nose.png"), views=("nose",), res=(1000, 600))
    h.workbench_sheet(os.path.join(OUT, "refcmp.png"), views=("ref",), res=(1000, 562))

    if REF:
        import numpy as np

        r = load_reference(1000, 562)
        m = h.load_px(os.path.join(OUT, "refcmp.png"))
        h.save_px(np.concatenate([r, m], axis=0)[..., :3], os.path.join(OUT, "refcmp.png"))


def load_reference(w, hgt):
    import numpy as np

    px = h.load_px(REF)
    ih, iw = px.shape[:2]
    ys = (np.arange(hgt) * ih / hgt).astype(int)
    xs = (np.arange(w) * iw / w).astype(int)

    return px[ys][:, xs]


def sheet():
    import numpy as np

    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "supercar.blend"))
    keep = ("body", "wheel", "wheel_rear", "caliper", "caliper_rear")

    for o in list(bpy.data.objects):
        if o.name not in keep:
            bpy.data.objects.remove(o)

    ob = {n: bpy.data.objects[n] for n in keep}
    tex = os.path.join(OUT, "tex")
    h.gltf_material("supercar_body", os.path.join(tex, "body_basecolor.png"), os.path.join(tex, "body_orm.png"), os.path.join(tex, "body_emissive_mask.png"), 6.0)
    place_wheels(ob["wheel"], ob["caliper"], ob["wheel_rear"], ob["caliper_rear"])

    for n in keep[1:]:
        ob[n].hide_render = True

    samples = int(os.environ.get("SAMPLES", "96"))
    h.studio(samples)
    shots = {"hero": ("ref", (1600, 900)), "rear": ("rear_studio", (1600, 600)), "side": ("side_studio", (1600, 300))}
    imgs = {}

    for k, (view, res) in shots.items():
        az, el, dist, lens = h.VIEWS[view]
        cam = h.camera("cam_" + k, (0, -0.1, 0.5), az, el, dist, lens)
        imgs[k] = h.backdrop(h.render_rgba(cam, res, os.path.join(OUT, "_r.png")))

    passes = np.load(os.path.join(OUT, "passes.npz"))
    maps = {k: passes[k].astype(np.float32) for k in ("ao", "base", "aux", "rmm")}
    img = bpy.data.images[os.path.basename(os.path.join(tex, "body_basecolor.png"))]
    variants = []
    az, el, dist, lens = h.VIEWS["variant"]
    cam = h.camera("cam_v", (0, -0.1, 0.5), az, el, dist, lens)
    bpy.context.scene.cycles.samples = max(32, samples // 2)

    for name in VARIANTS:
        albedo, _ = h.compose(maps, PAINTS[name], dust_amount=DUST_AMOUNT)
        vp = os.path.join(OUT, "_v.png")
        h.save_px(h.to_srgb(albedo), vp)
        img.filepath = vp
        img.reload()
        variants.append(h.backdrop(h.render_rgba(cam, (800, 450), os.path.join(OUT, "_r.png"))))
        os.remove(vp)

    Wc, Hc = 3200, 900 + 900
    canvas = np.ones((Hc, Wc, 4), dtype=np.float32)
    canvas[..., :3] = 0.14

    def put(im, x, y):
        canvas[Hc - y - im.shape[0]:Hc - y, x:x + im.shape[1]] = im

    if REF:
        put(load_reference(1600, 900), 0, 0)

    put(imgs["hero"], 1600, 0)
    put(imgs["rear"], 0, 900)
    put(imgs["side"], 0, 1500)

    for i, v in enumerate(variants):
        put(v, 1600 + (i % 2) * 800, 900 + (i // 2) * 450)

    h.save_px(canvas[..., :3], os.path.join(OUT, "sheet.png"))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(OUT, exist_ok=True)

    if STAGE == "detail":
        preview_detail()

    if STAGE in ("final", "all"):
        final()

    if STAGE in ("sheet", "all"):
        sheet()


main()
