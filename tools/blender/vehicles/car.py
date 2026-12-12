import importlib.util
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import vkit as v

k = v.k
lpm = v.lpm
c = v.c
bpy = v.bpy
OUT = os.environ.get("OUT", "/tmp/car")
DESIGN = os.environ["DESIGN"]
spec = importlib.util.spec_from_file_location("design", DESIGN)
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
L = d.LENGTH


def Y(u):
    return u - L / 2


def chaikin(points, passes, closed=True):
    for _ in range(passes):
        out = []
        n = len(points)

        for i in range(n if closed else n - 1):
            a = points[i]
            b = points[(i + 1) % n]
            out.append((a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25))
            out.append((a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75))

        points = out

    return points


def crossings(poly, u):
    zs = []

    for (u0, z0), (u1, z1) in zip(poly, poly[1:] + poly[:1]):
        if (u0 - u) * (u1 - u) <= 0 and u0 != u1:
            zs.append(z0 + (z1 - z0) * (u - u0) / (u1 - u0))

    return zs


def top(u, centre=True):
    z = max(crossings(d.SIDE, u))

    if centre and d.HOOD[0][0] <= u <= d.HOOD[-1][0]:
        z = min(z, max(crossings([(a, b) for a, b in d.HOOD] + [(d.HOOD[-1][0], 2.0), (d.HOOD[0][0], 2.0)], u)))

    return z


def bottom(u):
    return min(crossings(d.SIDE, u))


def half(u):
    pts = d.PLAN

    for (u0, w0), (u1, w1) in zip(pts, pts[1:]):
        if u0 <= u <= u1:
            return w0 + (w1 - w0) * (u - u0) / (u1 - u0)

    return pts[0][1] if u < pts[0][0] else pts[-1][1]


def inside(pt, poly):
    x, y = pt
    hit = False

    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit

    return hit


def blueprint_body():
    passes = 1 if v.MID else 0
    side = chaikin([(Y(u), z) for u, z in d.SIDE], passes)
    plan_half = [(Y(u), w) for u, w in d.PLAN]
    plan = chaikin([(w, y) for y, w in plan_half] + [(-w, y) for y, w in reversed(plan_half)], passes)
    front = chaikin([(w, z) for z, w in d.FRONT] + [(-w, z) for z, w in reversed(d.FRONT)], passes)
    body = k.sweep("side", side, 3.0, (0, 0, 0), c(d.PAINT), axis="y")
    lpm.rotate(body, 90, "Z")
    cut_plan = k.sweep("plan", plan, 3.0, (0, 0, -1.0), c(d.PAINT), axis="z")
    v.apply_boolean(body, cut_plan, "INTERSECT")
    cut_front = k.sweep("front", front, L + 1.0, (0, 0, 0), c(d.PAINT), axis="y")
    v.apply_boolean(body, cut_front, "INTERSECT")
    hood = d.HOOD
    valley = chaikin([(Y(u), z) for u, z in hood] + [(Y(hood[-1][0]), 1.6), (Y(hood[0][0]), 1.6)], passes)
    cut = k.sweep("valley", valley, d.HOOD_HALF * 2, (0, 0, 0), c(d.PAINT), axis="y")
    lpm.rotate(cut, 90, "Z")
    v.apply_boolean(body, cut)

    return body


def recess(body, size, at, color, rot=None, both=True):
    for sx in ((-1, 1) if both else (1,)):
        cut = k.box("recess", size, (sx * at[0], at[1], at[2]), c(color))

        if rot:
            for deg, axis in rot:
                lpm.rotate(cut, deg * (sx if axis != "X" else 1), axis, about=(sx * at[0], at[1], at[2] + size[2] / 2))

        v.apply_boolean(body, cut)


def bevel(ob, width, segments, angle=32):
    mod = ob.modifiers.new("b", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(angle)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(mod)
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)


def slice_lines(ob):
    import bmesh
    from mathutils import Vector

    planes = []
    win = d.SIDE_WINDOW

    for (u0, z0), (u1, z1) in zip(win, win[1:] + win[:1]):
        du, dz = u1 - u0, z1 - z0
        planes.append((Vector((0, Y(u0), z0)), Vector((0, -dz, du)).normalized()))

    for u in d.WINDSHIELD + (d.AXLES[0] + d.WHEEL_R, d.AXLES[1] - d.WHEEL_R):
        planes.append((Vector((0, Y(u), 0)), Vector((0, 1, 0))))

    for z in (d.ROOF_Z, d.SKIRT_Z, d.BAND_Z):
        planes.append((Vector((0, 0, z)), Vector((0, 0, 1))))

    bm = bmesh.new()
    bm.from_mesh(ob.data)

    for co, no in planes:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no)

    bm.to_mesh(ob.data)
    bm.free()


def paint_body(ob):
    slice_lines(ob)
    def region(cc, n, i):
        u = cc.y + L / 2

        if cc.z > d.ROOF_Z:
            return "carbon"

        if d.WINDSHIELD[0] <= u <= d.WINDSHIELD[1] and cc.z > top(u) - 0.035 and abs(n.x) < 0.75:
            return "glass"

        if abs(n.x) > 0.3 and inside((u, cc.z), d.SIDE_WINDOW):
            return "glass"

        if cc.z < d.SKIRT_Z:
            return "carbon"

        if cc.z < d.BAND_Z and abs(n.x) > 0.5 and d.AXLES[0] + d.WHEEL_R < u < d.AXLES[1] - d.WHEEL_R:
            return "carbon"

        return None

    for name in ("carbon", "glass"):
        k.paint(ob, c(name), lambda cc, n, i, name=name: region(cc, n, i) == name)


def on_surface(name, size, u, x, lift, color, sides=(-1, 1), yaw=0.0):
    out = []
    du = 0.05
    centre = abs(x) < d.HOOD_HALF
    slope = math.degrees(math.atan2(top(u + du, centre) - top(u - du, centre), 2 * du))

    for sx in sides:
        z = top(u, centre) + lift
        ob = k.beveled_box(name, size, (sx * x, Y(u), z - size[2] / 2), c(color), bevel=min(size) * 0.3)
        lpm.rotate(ob, slope, "X", about=(sx * x, Y(u), z))

        if yaw:
            lpm.rotate(ob, yaw * sx, "Z", about=(sx * x, Y(u), z))

        out.append(ob)

    return out


def details(body):
    p = []
    nose = d.SIDE[1][1]
    recess(body, (0.30, 0.20, 0.11), (0.52, Y(0.0) - 0.06, 0.15), "void", rot=[(-12, "Z")])
    recess(body, (0.56, 0.18, 0.09), (0.0, Y(0.0) - 0.08, 0.16), "void", both=False)
    p += on_surface("lamp_bed", (0.36, 0.30, 0.04), 0.32, half(0.32) - 0.27, 0.006, "carbon", yaw=-10)
    p += on_surface("lamp", (0.30, 0.09, 0.03), 0.27, half(0.27) - 0.27, 0.022, "headlight", yaw=-10)
    p += on_surface("drl", (0.32, 0.03, 0.02), 0.37, half(0.37) - 0.28, 0.024, "headlight", yaw=-10)
    p.append(k.beveled_box("splitter", (1.72, 0.34, 0.035), (0, Y(0.14), 0.085), c("carbon"), bevel=0.01))

    for u in (1.40, 2.98):
        recess(body, (0.08, 0.012, 0.62), (half(u) + 0.03, Y(u), 0.22), "carbon")

    s0, s1, z0, z1 = d.SCOOP
    recess(body, (0.20, s1 - s0, z1 - z0), (half((s0 + s1) / 2) + 0.06, Y((s0 + s1) / 2), z0), "void", rot=[(5, "Z")])

    for sx in (-1, 1):
        blade = k.beveled_box("scoop_blade", (0.05, s1 - s0 + 0.18, 0.05), (sx * (half(s0) + 0.005), Y((s0 + s1) / 2 - 0.08), z0 + (z1 - z0) * 0.55), c(d.PAINT), bevel=0.012)
        p.append(blade)

    for sx in (-1, 1):
        p.append(k.beveled_box("skirt", (0.05, 1.95, 0.09), (sx * (half(2.2) + 0.012), Y(2.4), 0.12), c("carbon"), bevel=0.012))
        stalk = k.box("mirror_stalk", (0.16, 0.04, 0.04), (sx * (half(1.62) + 0.03), Y(1.62), 0.70), c("carbon"))
        p.append(stalk)
        p.append(k.beveled_box("mirror", (0.13, 0.17, 0.09), (sx * (half(1.62) + 0.14), Y(1.66), 0.69), c(d.PAINT), bevel=0.025))
        p.append(k.beveled_box("tail", (0.56, 0.05, 0.05), (sx * 0.50, Y(4.70) + 0.005, 0.82), c("taillight"), bevel=0.01))
        pipe = lpm.prism("pipe", 14 if v.MID else 8, 0.06, 0.10, (0, 0, 0), c("steel_dark"))
        lpm.rotate(pipe, -90, "X")
        lpm.move(pipe, sx * 0.14, Y(4.62), 0.44)
        p.append(pipe)
        hole = lpm.prism("pipe_in", 14 if v.MID else 8, 0.042, 0.02, (0, 0, 0), c("void"))
        lpm.rotate(hole, -90, "X")
        lpm.move(hole, sx * 0.14, Y(4.71), 0.44)
        p.append(hole)

    p.append(k.beveled_box("tail_bar", (1.52, 0.05, 0.045), (0, Y(4.70) + 0.006, 0.80), c("taillight"), bevel=0.01))
    p.append(k.beveled_box("tail_trim", (1.60, 0.04, 0.10), (0, Y(4.70) + 0.002, 0.76), c("carbon"), bevel=0.01))

    for sx in (-1, 1):
        p.append(k.beveled_box("wing_post", (0.05, 0.12, 0.16), (sx * 0.60, Y(4.48), top(4.48, False) - 0.01), c("carbon"), bevel=0.01))

    wing = k.beveled_box("wing", (1.64, 0.34, 0.045), (0, Y(4.50), top(4.48, False) + 0.15), c("carbon"), bevel=0.014)
    lpm.rotate(wing, -8, "X", about=(0, Y(4.50), top(4.48, False) + 0.17))
    p.append(wing)

    for sx in (-1, 1):
        p.append(k.beveled_box("wing_plate", (0.03, 0.42, 0.15), (sx * 0.83, Y(4.50), top(4.48, False) + 0.10), c(d.PAINT), bevel=0.01))
    p.append(k.beveled_box("tail_panel", (1.70, 0.05, 0.22), (0, Y(4.66) + 0.005, 0.30), c("carbon"), bevel=0.012))

    for i in range(5):
        p.append(k.box("fin", (0.03, 0.24, 0.10), ((i - 2) * 0.24, Y(4.52), 0.20), c("carbon")))

    for i in range(5):
        u = 3.05 + i * 0.13
        p += on_surface("louvre", (0.76, 0.05, 0.02), u, 0.0, 0.004, "carbon", sides=(1,))

    return p


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    k.harmonize("#c9c2b4", amount=0.08, accents=(d.PAINT, d.ACCENT, "taillight", "headlight"), accent_amount=0.0)
    body = blueprint_body()
    track = half(d.AXLES[0]) - d.TYRE_W / 2 - 0.03
    v.arches(body, [(Y(a), d.WHEEL_R) for a in d.AXLES], d.WHEEL_R * 1.1, max(w for _, w in d.PLAN) + 0.02, depth=0.5)
    parts = details(body)
    bevel(body, 0.022 if v.MID else 0.015, 2 if v.MID else 1)
    paint_body(body)
    car = k.finish("body", [body] + parts, ground=False, center=False)
    os.makedirs(OUT, exist_ok=True)
    k.export(car, os.path.join(OUT, "body.glb"))
    wheel = v.wheel("wheel", d.WHEEL_R, d.TYRE_W)
    k.export(wheel, os.path.join(OUT, "wheel.glb"))
    cal = v.caliper("caliper", d.WHEEL_R, d.TYRE_W, d.ACCENT)
    k.export(cal, os.path.join(OUT, "caliper.glb"))
    show = []

    for a in d.AXLES:
        for sx in (-1, 1):
            w = wheel.copy()
            w.data = wheel.data.copy()
            bpy.context.collection.objects.link(w)
            w.location = (sx * track, Y(a), d.WHEEL_R)

            if sx > 0:
                w.rotation_euler = (0, 0, math.pi)

            show.append(w)

    k.preview([car] + show, os.path.join(OUT, "sheet.png"), res=720)
    k.preview([car], os.path.join(OUT, "gate.png"), views=("elevation",), res=900, ortho=True, transparent=True)
    tris = {n: k.stats(o)["tris"] for n, o in (("body", car), ("wheel", wheel), ("caliper", cal))}
    print("STATS", json.dumps({"tris": tris, "total": tris["body"] + 4 * (tris["wheel"] + tris["caliper"]), "dims": k.stats(car)["dims_m"]}))
    print("FLEET", f".front = vec({-track:.3f}, {d.WHEEL_R:.3f}, {-Y(d.AXLES[0]):.3f}), .rear = vec({-track:.3f}, {d.WHEEL_R:.3f}, {-Y(d.AXLES[1]):.3f})")


main()
