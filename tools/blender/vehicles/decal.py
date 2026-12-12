import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


def resample(outline, step):
    out = []

    for i, a in enumerate(outline):
        b = outline[(i + 1) % len(outline)]
        n = max(1, int(math.ceil((Vector(b) - Vector(a)).length / step)))

        for j in range(n):
            t = j / n
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))

    return out


def inside(p, poly):
    x, y = p
    hit = False

    for i, a in enumerate(poly):
        b = poly[i - 1]

        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            hit = not hit

    return hit


def smooth(outline, radius, steps=4):
    out = []
    n = len(outline)

    for i in range(n):
        p = Vector(outline[i])
        a = Vector(outline[i - 1])
        b = Vector(outline[(i + 1) % n])
        da = (a - p)
        db = (b - p)
        r = min(radius, da.length * 0.45, db.length * 0.45)

        if r <= 1e-4:
            out.append(tuple(p))

            continue

        pa = p + da.normalized() * r
        pb = p + db.normalized() * r

        for j in range(steps + 1):
            t = j / steps
            q = pa * (1 - t) ** 2 + p * 2 * t * (1 - t) + pb * t * t
            out.append((q.x, q.y))

    return out


def decal(name, outline, to3d, direction, tree, color_index, lift=0.004, step=0.03, edge=0.012, round_r=0.0):
    """outline: 2D polygon in the projection plane; to3d(a, b) gives the ray origin far outside the body;
    direction is the ray direction. The panel is draped on the surface `lift` metres out."""
    if round_r > 0:
        outline = smooth(outline, round_r)

    ring = resample(outline, edge)
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    pts = list(ring)
    gx = min(xs) + step / 2

    while gx < max(xs):
        gy = min(ys) + step / 2

        while gy < max(ys):
            if inside((gx, gy), ring):
                d = min((Vector((gx, gy)) - Vector(q)).length for q in ring)

                if d > step * 0.45:
                    pts.append((gx, gy))

            gy += step

        gx += step

    verts2 = [Vector(p) for p in pts]
    res = delaunay_2d_cdt(verts2, [], [list(range(len(ring)))], 1, 1e-7)
    out_v, _, out_f = res[0], res[1], res[2]
    bm = bmesh.new()
    vmap = []
    dvec = Vector(direction).normalized()

    for p in out_v:
        origin = to3d(p.x, p.y)
        loc, nor, _, _ = tree.ray_cast(origin, dvec)

        if loc is None:
            vmap.append(None)

            continue

        vmap.append(bm.verts.new(loc + nor * lift))

    for f in out_f:
        vs = [vmap[i] for i in f]

        if any(v is None for v in vs) or len(set(vs)) < 3:
            continue

        if max((vs[i].co - vs[i - 1].co).length for i in range(3)) > max(step, edge) * 4:
            continue

        try:
            face = bm.faces.new(vs)
        except ValueError:
            continue

    bm.normal_update()

    for face in bm.faces:
        mid = face.calc_center_median()
        loc, nor, _, _ = tree.find_nearest(mid)

        if nor is not None and face.normal.dot(nor) < 0:
            face.normal_flip()

    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.003)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    attr = me.attributes.new("lpm_color", "INT", "FACE")

    for i in range(len(me.polygons)):
        attr.data[i].value = color_index

    return ob
