import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.cache/battle/bpylib"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kit"))

import bmesh
import bpy
import dfkit as k
from mathutils import Vector

lpm = k.lpm
MID = os.environ.get("MID", "1") == "1"
k.set_mid(MID)


def c(name):
    return k.c(name)


def smooth(points, passes):
    for _ in range(passes):
        out = [points[0]]

        for a, b in zip(points, points[1:]):
            out.append((a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25))
            out.append((a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75))

        out.append(points[-1])
        points = out

    return points


def loft(name, stations, color, cap=True):
    """stations: list of (y, half_points) with half_points running from the bottom centre (x = 0) up the
    left side to the top centre (x = 0). Every station needs the same number of points. Mirrored to the
    right side, so the shell is closed and symmetric."""
    rings = []

    for y, half in stations:
        right = [(-x, z) for x, z in half]
        ring = [(x, z) for x, z in half] + [(x, z) for x, z in reversed(right[1:-1])]
        rings.append([(x, y, z) for x, z in ring])

    n = len(rings[0])
    verts = [v for ring in rings for v in ring]
    faces = []

    for r in range(len(rings) - 1):
        a = r * n
        b = (r + 1) * n

        for i in range(n):
            j = (i + 1) % n
            faces.append((a + i, b + i, b + j, a + j))

    if cap:
        faces.append(tuple(range(n)))
        last = (len(rings) - 1) * n
        faces.append(tuple(last + i for i in reversed(range(n))))

    bm = lpm._bm_from(verts, faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = lpm._object(name, bm, color)

    if cap:
        k.earclip(ob)

    return ob


def body_section(w, zb, zs, zt, dip=0.0, crown=0.84, belly=0.86):
    pts = [
        (0.0, zb),
        (w * belly, zb),
        (w * 0.97, zb + 0.05),
        (w, zb + (zs - zb) * 0.55),
        (w, zs),
        (w * 0.95, zs + (zt - zs) * 0.6),
        (w * crown, zt),
        (w * 0.45, zt - dip * 0.75),
        (0.0, zt - dip),
    ]

    return pts


def canopy_section(wb, wt, zb, zt):
    pts = [
        (0.0, zb),
        (wb, zb),
        (wb * 0.98, zb + (zt - zb) * 0.35),
        (wt * 1.04, zt - (zt - zb) * 0.12),
        (wt * 0.82, zt),
        (0.0, zt + 0.015),
    ]

    return smooth(pts, 1) if MID else pts


def apply_boolean(target, cutter, op="DIFFERENCE"):
    mod = target.modifiers.new("cut", "BOOLEAN")
    mod.operation = op
    mod.object = cutter
    mod.solver = "EXACT"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(target.evaluated_get(dg))
    target.modifiers.remove(mod)
    old = target.data
    target.data = me
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(cutter)

    return target


def arches(body, axles, radius, half_width, depth=0.5, color="void"):
    sides = 32 if MID else 16

    for y, z in axles:
        for sx in (-1, 1):
            x0 = sx * (half_width + 0.05)
            x1 = sx * (half_width - depth)
            lo, hi = min(x0, x1), max(x0, x1)
            cyl = lpm.prism("arch", sides, radius, hi - lo, (0, 0, 0), c(color), rotate=180 / sides)
            lpm.rotate(cyl, 90, "Y")
            lpm.move(cyl, lo, y, z)
            apply_boolean(body, cyl)

    return body


def tube(name, profile, segments, color):
    verts, rings = [], []

    for r, z in profile:
        base = len(verts)
        verts += [(r * math.cos(2 * math.pi * i / segments), r * math.sin(2 * math.pi * i / segments), z) for i in range(segments)]
        rings.append(list(range(base, base + segments)))

    faces = []

    for a, b in zip(rings, rings[1:]):
        faces += [(a[i], a[(i + 1) % segments], b[(i + 1) % segments], b[i]) for i in range(segments)]

    return lpm._object(name, lpm._bm_from(verts, faces), color)


def tyre_profile(r, width, rim_r):
    h = width / 2
    s = 0.035 if MID else 0.03

    return [
        (rim_r, -h + 0.01),
        (r - s * 1.6, -h),
        (r - s * 0.45, -h + s * 0.55),
        (r, -h + s * 1.6),
        (r, h - s * 1.6),
        (r - s * 0.45, h - s * 0.55),
        (r - s * 1.6, h),
        (rim_r, h - 0.01),
    ]


def wheel(name, r, width, spokes=5, rim="rim", rim_dark="rim_dark", style="twin"):
    """Wheel at the origin, axle along X, outer face towards -X (the game mirrors it for the right side)."""
    seg = 28 if MID else 14
    rim_r = r * 0.7
    parts = []
    tyre = tube(name + "_tyre", tyre_profile(r, width, rim_r), seg, c("tyre"))
    k.paint(tyre, c("tyre_wall"), lambda cc, n, i: abs(n.z) > 0.6)
    parts.append(tyre)
    h = width / 2
    lip = tube(name + "_lip", [(rim_r * 1.02, h - 0.035), (rim_r * 1.04, h - 0.01), (rim_r * 0.9, h - 0.012), (rim_r * 0.88, h - 0.05)], seg, c(rim))
    parts.append(lip)
    barrel = tube(name + "_barrel", [(rim_r * 0.99, -h + 0.02), (rim_r * 0.99, h - 0.04)], seg, c(rim_dark))
    parts.append(barrel)
    face_z = h - 0.05
    disc = lpm.prism(name + "_disc", seg, rim_r * 0.82, 0.03, (0, 0, -0.02), c("steel_dark"))
    parts.append(disc)
    hub = lpm.lathe(name + "_hub", [(rim_r * 0.24, face_z - 0.04), (rim_r * 0.26, face_z), (rim_r * 0.18, face_z + 0.025), (0, face_z + 0.03)], 12 if MID else 8, (0, 0, 0), c(rim))
    parts.append(hub)
    nut = lpm.prism(name + "_cap", 8, rim_r * 0.08, 0.02, (0, 0, face_z + 0.025), c(rim_dark))
    parts.append(nut)
    arms = spokes * (2 if style == "twin" else 1)

    if style == "star":
        arms = 0
        a, b0, r0, r1 = rim_r * 0.15, rim_r * 0.21, rim_r * 0.2, rim_r * 0.9

        for i in range(spokes):
            sp = k.sweep(name + "_spoke", [(-a, r0), (a, r0), (b0, r1), (-b0, r1)], 0.045, (0, 0, face_z - 0.05), c(rim), axis="z")
            k.chamfer(sp, 0.008, 30, 2)
            lpm.rotate(sp, 360 / spokes * i, "Z")
            parts.append(sp)

    for i in range(arms):
        base = 360 / spokes * (i // 2 if style == "twin" else i)
        ang = base + ((-5.5 if i % 2 == 0 else 5.5) if style == "twin" else 0)
        thick = rim_r * (0.07 if style == "twin" else 0.13)
        sp = k.beveled_box(name + "_spoke", (thick, rim_r * 0.72, 0.03), (0, rim_r * 0.24 + rim_r * 0.36, face_z - 0.03), c(rim), bevel=0.006)
        lpm.rotate(sp, -8, "X", about=(0, rim_r * 0.24, face_z))
        lpm.rotate(sp, ang, "Z")
        parts.append(sp)

    for p in parts:
        lpm.rotate(p, -90, "Y")

    ob = k.finish(name, parts, ground=False, center=False)

    return ob


def caliper(name, r, width, color):
    rim_r = r * 0.7
    seg = 6 if MID else 4
    pts = []

    for i in range(seg + 1):
        a = math.radians(15 + 70 * i / seg)
        pts.append((math.cos(a), math.sin(a)))

    outer = rim_r * 0.84
    inner = rim_r * 0.56
    outline = [(p[0] * outer, p[1] * outer) for p in pts] + [(p[0] * inner, p[1] * inner) for p in reversed(pts)]
    ob = k.sweep(name, outline, 0.07, (0, 0, 0), c(color), axis="z")
    lpm.move(ob, 0, 0, -0.035 + width / 2 - 0.11)
    k.chamfer(ob, 0.008, 30, 1)
    lpm.rotate(ob, -90, "Y")

    return k.finish(name, [ob], ground=False, center=False)


def cage_body(name, stations, color, creases=None, levels=2, ring_creases=None):
    """stations: (y, half_points) like loft; the shell is closed with small end caps, given crease weights on the
    longitudinal edges of the listed ring indices (and their mirrors), then Catmull-Clark subdivided."""
    ob = loft(name, stations, color, cap=False)
    n_half = len(stations[0][1])
    ring = n_half + n_half - 2
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    rows = len(stations)

    ends = [(r, [bm.verts[r * ring + i] for i in range(ring)]) for r in (0, rows - 1)]

    for r, vs in ends:
        centre = sum((v_.co for v_ in vs), Vector()) / ring
        hub = bm.verts.new(centre)

        for i in range(ring):
            a, b = vs[i], vs[(i + 1) % ring]
            bm.faces.new((a, b, hub) if r == rows - 1 else (b, a, hub))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.index_update()
    layer = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")
    want = {}

    for idx, weight in (creases or {}).items():
        want[idx] = weight
        want[ring - idx] = weight

    for e in bm.edges:
        a, b = e.verts

        if a.index >= rows * ring or b.index >= rows * ring:
            continue

        ia, ib = a.index % ring, b.index % ring

        if ia == ib and ia in want:
            e[layer] = want[ia]

        ra, rb = a.index // ring, b.index // ring

        if ra == rb:
            for row, i0, i1, weight in ring_creases or []:
                row = row % rows
                band = set(range(i0, i1 + 1)) | {(ring - i) % ring for i in range(i0, i1 + 1)}

                if ra == row and ia in band and ib in band:
                    e[layer] = weight

    bm.to_mesh(me)
    bm.free()
    mod = ob.modifiers.new("sub", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(mod)
    old = ob.data
    ob.data = new
    bpy.data.meshes.remove(old)

    return ob
