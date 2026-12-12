import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.cache/battle/bpylib"))

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

MATS = {
    "paint": ((0.55, 0.55, 0.55), 0.22, 0.0),
    "carbon": ((0.026, 0.027, 0.030), 0.42, 0.0),
    "trim": ((0.022, 0.022, 0.024), 0.62, 0.0),
    "rubber": ((0.018, 0.018, 0.019), 0.88, 0.0),
    "glass": ((0.030, 0.040, 0.052), 0.04, 0.0),
    "metal": ((0.62, 0.62, 0.63), 0.30, 1.0),
    "steel": ((0.20, 0.20, 0.21), 0.48, 1.0),
    "void": ((0.006, 0.006, 0.007), 0.95, 0.0),
    "light": ((0.86, 0.88, 0.90), 0.08, 0.0),
    "red": ((0.42, 0.010, 0.008), 0.15, 0.0),
    "amber": ((0.70, 0.26, 0.02), 0.15, 0.0),
    "accent": ((0.50, 0.020, 0.018), 0.35, 0.0),
    "rim": ((0.050, 0.052, 0.056), 0.36, 0.85),
    "stripe": ((0.55, 0.018, 0.02), 0.30, 0.0),
    "gloss": ((0.012, 0.013, 0.015), 0.16, 0.0),
}
ORDER = list(MATS)


def mi(name):
    return ORDER.index(name)


def materials():
    out = []

    for name in ORDER:
        m = bpy.data.materials.get("hs_" + name) or bpy.data.materials.new("hs_" + name)
        rgb, rough, metal = MATS[name]
        m.diffuse_color = (*rgb, 1)
        m.roughness = rough
        m.metallic = metal
        out.append(m)

    return out


def obj(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()

    for m in materials():
        me.materials.append(m)

    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)

    return ob


def set_mat(bm, faces, name):
    for f in faces:
        f.material_index = mi(name)


def paint_where(ob, name, test):
    me = ob.data

    for p in me.polygons:
        if test(Vector(p.center), Vector(p.normal), p.material_index):
            p.material_index = mi(name)


def transform(ob, m):
    ob.data.transform(m)
    ob.data.update()

    return ob


def move(ob, x=0, y=0, z=0):
    return transform(ob, Matrix.Translation((x, y, z)))


def rotate(ob, deg, axis, about=(0, 0, 0)):
    p = Vector(about)

    return transform(ob, Matrix.Translation(p) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-p))


def scale(ob, sx, sy, sz, about=(0, 0, 0)):
    p = Vector(about)
    s = Matrix.Diagonal((sx, sy, sz, 1))

    return transform(ob, Matrix.Translation(p) @ s @ Matrix.Translation(-p))


def flip_x(ob):
    scale(ob, -1, 1, 1)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()

    return ob


def bevel_bm(bm, width, segments=1, edges=None, angle=None):
    es = edges if edges is not None else list(bm.edges)

    if angle is not None:
        es = [e for e in es if e.is_manifold and e.calc_face_angle(0) > math.radians(angle)]

    if es and width > 0:
        bmesh.ops.bevel(bm, geom=es, offset=width, segments=segments, profile=0.5, affect="EDGES", clamp_overlap=True)

    return bm


def box(name, size, at=(0, 0, 0), mat="paint", bevel=0.0, segments=1, taper=(1.0, 1.0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        if v.co.z > 0:
            v.co.x *= taper[0]
            v.co.y *= taper[1]

        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
        v.co += Vector(at)

    set_mat(bm, bm.faces, mat)
    bevel_bm(bm, min(bevel, min(size) * 0.45), segments)

    return obj(name, bm)


def lathe(name, profile, seg, mat="paint", at=(0, 0, 0), cap=False, start=0.0):
    """profile: (r, z) around the Z axis; r == 0 points collapse to the axis."""
    bm = bmesh.new()
    rings = []

    for r, z in profile:
        if r < 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
            continue

        rings.append([bm.verts.new((r * math.cos(start + 2 * math.pi * i / seg), r * math.sin(start + 2 * math.pi * i / seg), z)) for i in range(seg)])

    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg

            if len(a) == 1:
                bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[i], b[0], a[j]))
            else:
                bm.faces.new((a[i], b[i], b[j], a[j]))

    if cap:
        for ring in (rings[0], rings[-1]):
            if len(ring) > 2:
                bm.faces.new(ring)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    set_mat(bm, bm.faces, mat)
    ob = obj(name, bm)
    move(ob, *at)

    return ob


def cyl(name, r, h, seg, at=(0, 0, 0), axis="Z", mat="metal", bevel=0.0, r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    set_mat(bm, bm.faces, mat)
    bevel_bm(bm, bevel, 1, angle=40)
    ob = obj(name, bm)

    if axis == "X":
        rotate(ob, 90, "Y")
    elif axis == "Y":
        rotate(ob, 90, "X")

    return move(ob, *at)


def prism(name, outline, a0, a1, axis="X", mat="paint", bevel=0.0, segments=1):
    """outline: 2D polygon in the plane across `axis` ((y, z) for X, (x, z) for Y, (x, y) for Z), extruded a0..a1."""
    bm = bmesh.new()

    def put(u, v, a):
        if axis == "X":
            return (a, u, v)

        if axis == "Y":
            return (u, a, v)

        return (u, v, a)

    lo = [bm.verts.new(put(u, v, a0)) for u, v in outline]
    hi = [bm.verts.new(put(u, v, a1)) for u, v in outline]
    n = len(outline)
    bm.faces.new(lo)
    bm.faces.new(list(reversed(hi)))

    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    set_mat(bm, bm.faces, mat)
    bevel_bm(bm, bevel, segments, angle=30)

    return obj(name, bm)


def sweep(name, section, path, mat="paint", up=(0, 0, 1), cap=True, scales=None):
    """section: closed 2D polygon (u along `side`, v along `up`) swept along a 3D polyline."""
    bm = bmesh.new()
    pts = [Vector(p) for p in path]
    rings = []
    upv = Vector(up)

    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = t.cross(upv).normalized()
        u = side.cross(t).normalized()
        s = scales[i] if scales else 1.0
        rings.append([bm.verts.new(p + side * a * s + u * b * s) for a, b in section])

    n = len(section)

    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))

    if cap:
        bm.faces.new(rings[0])
        bm.faces.new(list(reversed(rings[-1])))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    set_mat(bm, bm.faces, mat)

    return obj(name, bm)


def chamfer(ob, width, segments=1, angle=30):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bevel_bm(bm, width, segments, angle=angle)
    bm.to_mesh(ob.data)
    bm.free()

    return ob


def join(objs, name=None):
    objs = [o for o in objs if o is not None]
    bpy.ops.object.select_all(action="DESELECT")

    for o in objs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = objs[0]

    if len(objs) > 1:
        bpy.ops.object.join()

    ob = bpy.context.view_layer.objects.active

    if name:
        ob.name = name
        ob.data.name = name

    return ob


def copy(ob, name=None):
    new = ob.copy()
    new.data = ob.data.copy()
    new.name = name or ob.name + "_copy"
    bpy.context.collection.objects.link(new)

    return new


def apply_mod(ob, mod):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.remove(mod)
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)

    return ob


def boolean(target, cutters, op="DIFFERENCE"):
    coll = bpy.data.collections.new("cutters")
    bpy.context.scene.collection.children.link(coll)

    for c in cutters:
        for u in list(c.users_collection):
            u.objects.unlink(c)

        coll.objects.link(c)

    mod = target.modifiers.new("bool", "BOOLEAN")
    mod.operation = op
    mod.operand_type = "COLLECTION"
    mod.collection = coll
    mod.solver = "EXACT"
    mod.material_mode = "TRANSFER"
    apply_mod(target, mod)

    for c in cutters:
        bpy.data.objects.remove(c)

    bpy.data.collections.remove(coll)
    fix_slots(target)

    return target


def fix_slots(ob):
    me = ob.data
    names = [m.name if m else None for m in me.materials]
    remap = [mi(n[3:]) if n and n.startswith("hs_") else 0 for n in names]

    idx = np.zeros(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get("material_index", idx)

    if len(remap):
        idx = np.array(remap, dtype=np.int32)[np.clip(idx, 0, len(remap) - 1)]

    me.materials.clear()

    for m in materials():
        me.materials.append(m)

    me.polygons.foreach_set("material_index", idx)
    me.update()


def bevel(ob, width, segments=2, angle=30, harden=False):
    mod = ob.modifiers.new("bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(angle)
    mod.use_clamp_overlap = True
    mod.miter_outer = "MITER_ARC"
    mod.harden_normals = harden
    mod.profile = 0.5

    return apply_mod(ob, mod)


def clean(ob, dist=0.0004):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()

    return ob


def half(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_inner=True)
    bm.to_mesh(ob.data)
    bm.free()

    return ob


def mirror_merge(ob):
    mod = ob.modifiers.new("mirror", "MIRROR")
    mod.use_axis[0] = True
    mod.use_mirror_merge = True
    mod.merge_threshold = 0.0005
    mod.use_clip = True
    mod.use_mirror_u = False

    return apply_mod(ob, mod)


def weighted_normals(ob, sharp=40):
    me = ob.data
    me.shade_smooth()
    bm = bmesh.new()
    bm.from_mesh(me)
    sharp_edges = {e.index for e in bm.edges if not e.is_manifold or e.calc_face_angle(0) > math.radians(sharp)}
    bm.free()
    attr = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    vals = np.zeros(len(me.edges), dtype=bool)
    vals[list(sharp_edges)] = True
    attr.data.foreach_set("value", vals)
    mod = ob.modifiers.new("wn", "WEIGHTED_NORMAL")
    mod.mode = "FACE_AREA"
    mod.weight = 50
    mod.keep_sharp = True

    return apply_mod(ob, mod)


def triangulate(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(ob.data)
    bm.free()

    return ob


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def count(ob):
    me = ob.data.copy()
    bm = bmesh.new()
    bm.from_mesh(me)
    n = sum(len(f.verts) - 2 for f in bm.faces)
    bm.free()
    bpy.data.meshes.remove(me)

    return n


class Loft:
    """Closed shell from cross-sections. section(y) returns the half profile from the bottom centre (x = 0) up the
    +X side to the top centre (x = 0); the shell is mirrored to -X. point(y, s) evaluates the surface at a fractional
    profile index s, which lets cutters follow it."""

    def __init__(self, section, ys):
        self.section = section
        self.ys = list(ys)

    def point(self, y, s):
        pts = self.section(y)
        s = max(0.0, min(len(pts) - 1.0001, s))
        i = int(s)
        t = s - i
        x = pts[i][0] * (1 - t) + pts[i + 1][0] * t
        z = pts[i][1] * (1 - t) + pts[i + 1][1] * t

        return Vector((x, y, z))

    def normal(self, y, s, e=0.01):
        dy = self.point(y + e, s) - self.point(y - e, s)
        ds = self.point(y, s + 0.02) - self.point(y, s - 0.02)
        n = dy.cross(ds).normalized()

        return n

    def build(self, name, mat="paint"):
        bm = bmesh.new()
        rings = []

        for y in self.ys:
            h = self.section(y)
            ring = [(x, z) for x, z in h] + [(-x, z) for x, z in reversed(h[1:-1])]
            rings.append([bm.verts.new((x, y, z)) for x, z in ring])

        n = len(rings[0])

        for a, b in zip(rings, rings[1:]):
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((a[i], a[j], b[j], b[i]))

        bm.faces.new(rings[0])
        bm.faces.new(list(reversed(rings[-1])))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        set_mat(bm, bm.faces, mat)

        return obj(name, bm)


def resample(path, step):
    out = [Vector(path[0])]

    for a, b in zip(path, path[1:]):
        a, b = Vector(a), Vector(b)
        n = max(1, int((b - a).length / step))
        out += [a.lerp(b, (i + 1) / n) for i in range(n)]

    return out


def groove(name, surf, path, width=0.012, depth=0.008, out=0.03, step=0.04, extend=0.0):
    """Cutter for a panel gap following the surface. path: [(y, s)] in the Loft's parameters."""
    pts = resample([(y, s, 0) for y, s in path], step)
    ps = [surf.point(p.x, p.y) for p in pts]
    ns = [surf.normal(p.x, p.y) for p in pts]

    if extend:
        d0 = (ps[0] - ps[1]).normalized()
        d1 = (ps[-1] - ps[-2]).normalized()
        ps[0] = ps[0] + d0 * extend
        ps[-1] = ps[-1] + d1 * extend

    bm = bmesh.new()
    rings = []

    for i, (p, n) in enumerate(zip(ps, ns)):
        t = (ps[min(i + 1, len(ps) - 1)] - ps[max(i - 1, 0)]).normalized()
        side = n.cross(t).normalized() * width / 2
        rings.append([bm.verts.new(p + side + n * out), bm.verts.new(p - side + n * out), bm.verts.new(p - side - n * depth), bm.verts.new(p + side - n * depth)])

    for a, b in zip(rings, rings[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j], b[i]))

    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    set_mat(bm, bm.faces, "paint")

    return obj(name, bm)


def both(make):
    """Calls make(sx) for sx in (+1, -1) and returns both parts (cutters must exist on both sides)."""
    return [make(1), make(-1)]


def slats(name, count, size, start, step, mat="trim", tilt=0.0, axis="X"):
    parts = []

    for i in range(count):
        at = Vector(start) + Vector(step) * i
        b = box(name, size, at, mat, bevel=min(size) * 0.3)

        if tilt:
            rotate(b, tilt, axis, about=at)

        parts.append(b)

    return parts


def frame_box(name, w, h, t, depth, at, mat="trim", plane="XZ"):
    """Rectangular frame (four bars) in a plane; plane 'XZ' faces Y, 'YZ' faces X."""
    x, y, z = at
    parts = []

    if plane == "XZ":
        parts.append(box(name, (w, depth, t), (x, y, z + h / 2 - t / 2), mat, bevel=t * 0.3))
        parts.append(box(name, (w, depth, t), (x, y, z - h / 2 + t / 2), mat, bevel=t * 0.3))
        parts.append(box(name, (t, depth, h - 2 * t), (x - w / 2 + t / 2, y, z), mat, bevel=t * 0.3))
        parts.append(box(name, (t, depth, h - 2 * t), (x + w / 2 - t / 2, y, z), mat, bevel=t * 0.3))
    else:
        parts.append(box(name, (depth, w, t), (x, y, z + h / 2 - t / 2), mat, bevel=t * 0.3))
        parts.append(box(name, (depth, w, t), (x, y, z - h / 2 + t / 2), mat, bevel=t * 0.3))
        parts.append(box(name, (depth, t, h - 2 * t), (x, y - w / 2 + t / 2, z), mat, bevel=t * 0.3))
        parts.append(box(name, (depth, t, h - 2 * t), (x, y + w / 2 - t / 2, z), mat, bevel=t * 0.3))

    return parts


def vent(name, w, h, at, count=5, plane="XZ", depth=0.03, mat="trim", tilt=-25):
    """Louvred vent: frame plus angled slats, facing Y (XZ) or X (YZ)."""
    t = min(w, h) * 0.08
    parts = frame_box(name + "_frame", w, h, t, depth, at, mat, plane)
    inner = h - 2 * t
    pitch = inner / count
    x, y, z = at

    for i in range(count):
        zz = z - inner / 2 + pitch * (i + 0.5)

        if plane == "XZ":
            s = box(name + "_slat", (w - 2 * t, depth * 0.25, pitch * 0.9), (x, y, zz), mat, bevel=0.002)
            rotate(s, tilt, "X", about=(x, y, zz))
        else:
            s = box(name + "_slat", (depth * 0.25, w - 2 * t, pitch * 0.9), (x, y, zz), mat, bevel=0.002)
            rotate(s, tilt, "Y", about=(x, y, zz))

        parts.append(s)

    return parts


def grille(name, w, h, at, pitch=0.035, bar=0.008, depth=0.02, plane="XZ", mat="trim"):
    """Crossed bar grille (diagonal mesh) inside a rectangle facing Y (XZ) or X (YZ)."""
    x, y, z = at
    parts = []
    n = int(w / pitch)

    for i in range(n + 1):
        u = -w / 2 + i * w / n

        if plane == "XZ":
            parts.append(box(name, (bar, depth, h), (x + u, y, z), mat))
        else:
            parts.append(box(name, (depth, bar, h), (x, y + u, z), mat))

    m = max(1, int(h / pitch))

    for i in range(m + 1):
        v = -h / 2 + i * h / m

        if plane == "XZ":
            parts.append(box(name, (w, depth * 0.6, bar), (x, y + depth * 0.2, z + v), mat))
        else:
            parts.append(box(name, (depth * 0.6, w, bar), (x + depth * 0.2, y, z + v), mat))

    return parts


def light_unit(name, w, h, depth, at, lens="light", plane="XZ", dots=3, strip=True):
    """Recessed lamp: dark housing tray, lens, projector dots and an LED strip, facing -Y (XZ) or the side."""
    x, y, z = at
    parts = []

    if plane == "XZ":
        parts.append(box(name + "_tray", (w, depth, h), (x, y + depth / 2, z), "trim", bevel=0.006))
        parts.append(box(name + "_lens", (w * 0.94, 0.006, h * 0.86), (x, y - 0.002, z), "glass", bevel=0.002))

        for i in range(dots):
            u = x - w * 0.32 + i * (w * 0.64 / max(1, dots - 1))
            parts.append(cyl(name + "_proj", h * 0.24, 0.02, 12, (u, y + 0.004, z + h * 0.08), "Y", lens, bevel=0.002))

        if strip:
            parts.append(box(name + "_led", (w * 0.88, 0.012, h * 0.12), (x, y - 0.004, z - h * 0.30), lens, bevel=0.002))
    else:
        parts.append(box(name + "_tray", (depth, w, h), (x - depth / 2, y, z), "trim", bevel=0.006))
        parts.append(box(name + "_lens", (0.006, w * 0.94, h * 0.86), (x + 0.002, y, z), "glass", bevel=0.002))

        if strip:
            parts.append(box(name + "_led", (0.012, w * 0.88, h * 0.2), (x + 0.004, y, z), lens, bevel=0.002))

    return parts


def bolt_ring(name, n, ring_r, bolt_r, h, z, seg=6, mat="metal", start=0.0):
    parts = []

    for i in range(n):
        a = start + 2 * math.pi * i / n
        parts.append(cyl(name, bolt_r, h, seg, (ring_r * math.cos(a), ring_r * math.sin(a), z), "Z", mat))

    return parts


def tyre(name, r, width, rim_r, seg=36, grooves=(-0.045, 0.045), groove_w=0.012, groove_d=0.008):
    """Tyre around Z, outer sidewall toward +Z. Sidewall bulge, rounded shoulders, circumferential grooves."""
    h = width / 2
    sh = 0.022
    prof = [
        (rim_r + 0.004, -h + 0.012),
        (r - sh * 0.9, -h + 0.002),
        (r - sh * 0.15, -h + sh * 0.75),
    ]
    tread = [(r, -h + sh * 1.5)]

    for g in grooves:
        tread += [(r, g - groove_w / 2 - 0.002), (r - groove_d, g - groove_w / 2), (r - groove_d, g + groove_w / 2), (r, g + groove_w / 2 + 0.002)]

    tread += [(r, h - sh * 1.5)]
    prof += tread
    prof += [
        (r - sh * 0.15, h - sh * 0.75),
        (r - sh * 0.9, h - 0.002),
        (rim_r + (r - rim_r) * 0.45, h + 0.006),
        (rim_r + 0.004, h - 0.008),
    ]

    return lathe(name, prof, seg, "rubber")


def rim(name, rim_r, width, spokes=5, split=True, seg=36, mat="rim", lip_mat="metal", face=None, dish=0.035):
    """Multi-spoke rim around Z, face toward +Z: lip, barrel, split spokes with a concave dish, hub, lug bolts."""
    h = width / 2
    face = h - 0.012 if face is None else face
    parts = [
        lathe(name + "_lip", [(rim_r - 0.012, face + 0.004), (rim_r + 0.008, face + 0.006), (rim_r + 0.010, face - 0.012), (rim_r - 0.006, face - 0.022)], seg, lip_mat),
        lathe(name + "_barrel", [(rim_r - 0.006, face - 0.022), (rim_r - 0.012, -h + 0.03)], seg, "steel"),
    ]
    hub_r = rim_r * 0.30
    parts.append(lathe(name + "_hub", [(hub_r * 1.05, face - dish - 0.03), (hub_r, face - dish + 0.008), (hub_r * 0.5, face - dish + 0.018), (0, face - dish + 0.022)], 15, mat))
    arms = spokes * (2 if split else 1)

    for i in range(arms):
        base = 2 * math.pi * (i // 2 if split else i) / spokes
        ang = base + ((-0.13 if i % 2 == 0 else 0.13) if split else 0)
        r0, r1 = hub_r * 0.85, rim_r - 0.008
        w0, w1 = (0.026, 0.020) if split else (0.05, 0.034)
        outline = [(-w0 / 2, r0), (w0 / 2, r0), (w1 / 2, r1), (-w1 / 2, r1)]
        sp = prism(name + "_spoke", outline, -0.024, 0.0, "Z", mat)
        bm = bmesh.new()
        bm.from_mesh(sp.data)
        top = [e for e in bm.edges if all(v.co.z > -0.001 for v in e.verts) and all(abs(v.co.y - r0) > 1e-4 for v in e.verts)]
        bevel_bm(bm, 0.006, 1, edges=top)
        bm.to_mesh(sp.data)
        bm.free()

        for v in sp.data.vertices:
            t = (v.co.y - r0) / (r1 - r0)
            v.co.z += face - dish + 0.012 + dish * t * t * 0.9 - 0.004

        rotate(sp, math.degrees(ang) - 90, "Z")
        parts.append(sp)

    parts += bolt_ring(name + "_bolt", 5, hub_r * 0.62, 0.0105, 0.022, face - dish + 0.018, 6, "metal", start=math.pi / 5)
    parts.append(cyl(name + "_cap", hub_r * 0.34, 0.012, 10, (0, 0, face - dish + 0.026), "Z", lip_mat))

    return parts


def brake_disc(name, r_out, r_in, z, thick=0.028, seg=32):
    prof = [(r_in, z - thick / 2), (r_out, z - thick / 2), (r_out, z + thick / 2), (r_in, z + thick / 2)]
    disc = lathe(name, prof, seg, "steel")
    bell = lathe(name + "_bell", [(r_in + 0.004, z + thick / 2 - 0.002), (r_in * 0.82, z + thick / 2 + 0.03), (0, z + thick / 2 + 0.034)], 12, "steel")

    return [disc, bell]


def caliper_part(name, r_mid, z, span=70, height=0.07, thick=0.075, seg=6, mat="accent", centre=90):
    pts = []

    for i in range(seg + 1):
        a = math.radians(centre - span / 2 + span * i / seg)
        pts.append((math.cos(a), math.sin(a)))

    outer = r_mid + height / 2
    inner = r_mid - height / 2
    outline = [(p[0] * outer, p[1] * outer) for p in pts] + [(p[0] * inner, p[1] * inner) for p in reversed(pts)]
    ob = prism(name, outline, z - thick / 2, z + thick / 2, "Z", mat, bevel=0.008)

    return ob


def mirror_housing(name, at, size=(0.20, 0.12, 0.10), mat="paint", glass="glass"):
    """Wing mirror head facing +X outward with the glass toward +Y (rear)."""
    x, y, z = at
    w, d, h = size
    outline = [(-w / 2, -h * 0.35), (-w * 0.40, h * 0.45), (w * 0.30, h * 0.50), (w / 2, h * 0.10), (w * 0.42, -h * 0.50), (-w * 0.30, -h * 0.50)]
    head = prism(name, outline, -d / 2, d / 2, "Y", mat, bevel=0.012, segments=1)

    for v in head.data.vertices:
        if v.co.y < 0:
            v.co.x *= 0.86
            v.co.z *= 0.86

    move(head, x, y, z)
    pane = prism(name + "_glass", [(u * 0.86, v * 0.82) for u, v in outline], d / 2 - 0.004, d / 2 + 0.003, "Y", glass)
    move(pane, x, y, z)

    return [head, pane]


def airfoil(chord, thick, n=7):
    top, bot = [], []

    for i in range(n + 1):
        t = i / n
        yt = 5 * thick * (0.2969 * math.sqrt(t) - 0.126 * t - 0.3516 * t * t + 0.2843 * t ** 3 - 0.1036 * t ** 4)
        camber = 0.04 * chord * math.sin(math.pi * t)
        top.append((t * chord, camber + yt * chord))
        bot.append((t * chord, camber - yt * chord))

    return top + list(reversed(bot[1:-1]))


def wing(name, span, chord, thick, at, aoa=-8, mat="carbon"):
    """Airfoil blade along X, leading edge toward -Y."""
    sec = airfoil(chord, thick)
    sec = [(p[0] - chord / 2, p[1]) for p in sec]
    bm = bmesh.new()
    rings = []

    for xx in (-span / 2, span / 2):
        rings.append([bm.verts.new((xx, u, v)) for u, v in sec])

    n = len(sec)

    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))

    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    set_mat(bm, bm.faces, mat)
    ob = obj(name, bm)
    rotate(ob, -aoa, "X")

    return move(ob, *at)


def setup_world(bg=0.035, strength=1.0):
    w = bpy.data.worlds.get("hs_world") or bpy.data.worlds.new("hs_world")
    w.use_nodes = True
    nt = w.node_tree
    bgn = nt.nodes.get("Background")
    bgn.inputs[0].default_value = (bg, bg, bg, 1)
    bgn.inputs[1].default_value = strength
    bpy.context.scene.world = w

    return w


def camera(name, target, az, el, dist, lens=50, ortho=None):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.clip_end = 200

    if ortho:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho

    ob = bpy.data.objects.new(name, cam)
    bpy.context.collection.objects.link(ob)
    t = Vector(target)
    a, e = math.radians(az), math.radians(el)
    ob.location = t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
    ob.rotation_euler = (t - ob.location).to_track_quat("-Z", "Y").to_euler()

    return ob


VIEWS = {
    "front": (0, 3, 12, 50),
    "side": (90, 0, 12, 50),
    "three_quarter": (-40, 16, 8.0, 50),
    "rear": (180 + 38, 18, 8.0, 50),
    "rear_low": (180 + 30, 8, 7.5, 50),
    "front_low": (-30, 6, 7.0, 50),
    "top": (0, 89.5, 12, 50),
    "close_front": (-40, 14, 6.6, 50),
    "close_rear": (180 + 35, 12, 6.6, 50),
    "ref": (-38, 3, 5.4, 32),
    "variant": (-35, 9, 10.5, 70),
    "rear_studio": (180 + 36, 9, 13.0, 70),
    "side_studio": (90, 1, 13.5, 70),
    "nose": (-35, 8, 2.6, 50),
    "tail": (180 + 25, 8, 3.2, 50),
}


def workbench_sheet(out, views=("three_quarter", "side", "front", "rear"), res=(800, 450), target=(0, 0, 0.55), ortho=5.0, wire=False):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "MATERIAL"
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.curvature_ridge_factor = 1.0
    sh.curvature_valley_factor = 1.0
    sh.show_object_outline = False
    sh.show_specular_highlight = True
    sh.background_type = "VIEWPORT"
    sh.background_color = (0.035, 0.035, 0.038)
    sc.display.render_aa = "16"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    files = []

    for v in views:
        az, el, dist, lens = VIEWS[v]
        tgt = {"nose": (-0.55, -2.1, 0.4), "tail": (0.3, 1.8, 0.5), "ref": (0, -0.5, 0.5)}.get(v, target)
        cam = camera("cam_" + v, tgt, az, el, dist, lens, ortho=(ortho if ortho and v in ("side", "front", "top") else None))
        sc.camera = cam
        f = out.replace(".png", "_" + v + ".png")
        sc.render.filepath = f
        bpy.ops.render.render(write_still=True)
        files.append(f)
        bpy.data.objects.remove(cam)

    stitch(files, out, cols=min(2, len(files)))

    for f in files:
        os.remove(f)

    return out


def load_px(path):
    im = bpy.data.images.load(path)
    w, h = im.size
    a = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)

    return a.reshape(h, w, 4)


def save_px(arr, path, colorspace="sRGB", alpha=False):
    h, w = arr.shape[:2]

    if arr.shape[2] == 3 or not alpha:
        rgba = np.ones((h, w, 4), dtype=np.float32)
        rgba[..., : min(3, arr.shape[2])] = arr[..., :3] if arr.shape[2] >= 3 else arr[..., :1]
    else:
        rgba = arr.astype(np.float32)

    im = bpy.data.images.new("tmp_save", w, h, alpha=alpha, float_buffer=False)
    im.colorspace_settings.name = colorspace
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)

    return path


def stitch(files, out, cols=2, pad=0):
    imgs = [load_px(f) for f in files]
    h, w = imgs[0].shape[:2]
    rows = (len(imgs) + cols - 1) // cols
    sheet = np.zeros((rows * h, cols * w, 4), dtype=np.float32)
    sheet[..., 3] = 1

    for i, im in enumerate(imgs):
        r = rows - 1 - i // cols
        c = i % cols
        sheet[r * h:(r + 1) * h, c * w:(c + 1) * w] = im

    save_px(sheet, out)

    return out


def curve(points):
    """Smooth monotone curve through (t, value) control points (Catmull-Rom, clamped at the ends)."""
    pts = sorted(points)
    ts = [p[0] for p in pts]
    vs = [p[1] for p in pts]

    def f(t):
        if t <= ts[0]:
            return vs[0]

        if t >= ts[-1]:
            return vs[-1]

        i = max(j for j in range(len(ts) - 1) if ts[j] <= t)
        t0, t1 = ts[i], ts[i + 1]
        u = (t - t0) / (t1 - t0)
        p0 = vs[max(i - 1, 0)]
        p1, p2 = vs[i], vs[i + 1]
        p3 = vs[min(i + 2, len(vs) - 1)]
        d0 = t1 - ts[max(i - 1, 0)] or 1
        d1 = ts[min(i + 2, len(ts) - 1)] - t0 or 1
        m1 = (p2 - p0) / d0 * (t1 - t0)
        m2 = (p3 - p1) / d1 * (t1 - t0)
        lo, hi = min(p1, p2), max(p1, p2)
        u2, u3 = u * u, u * u * u
        v = (2 * u3 - 3 * u2 + 1) * p1 + (u3 - 2 * u2 + u) * m1 + (-2 * u3 + 3 * u2) * p2 + (u3 - u2) * m2

        if (p1 - p0) * (p2 - p1) <= 0 or (p2 - p1) * (p3 - p2) <= 0:
            v = max(lo, min(hi, v)) if (p1 - p0) * (p2 - p1) <= 0 and (p2 - p1) * (p3 - p2) <= 0 else v

        return v

    return f


def param_resample(poly, closed=True, step_y=0.09, step_s=0.32):
    pts = list(poly) + ([poly[0]] if closed else [])
    out = []

    for (y0, s0), (y1, s1) in zip(pts, pts[1:]):
        n = max(1, int(max(abs(y1 - y0) / step_y, abs(s1 - s0) / step_s)))
        out += [(y0 + (y1 - y0) * i / n, s0 + (s1 - s0) * i / n) for i in range(n)]

    if not closed:
        out.append(pts[-1])

    return out


def surface_solid(name, surf, poly, top, bottom, mat="void"):
    """Closed solid between two offsets (along the surface normal) of a polygon given in Loft parameters (y, s)."""
    ps = param_resample(poly)
    bm = bmesh.new()
    hi = [bm.verts.new(surf.point(y, s) + surf.normal(y, s) * top) for y, s in ps]
    lo = [bm.verts.new(surf.point(y, s) + surf.normal(y, s) * bottom) for y, s in ps]
    n = len(ps)
    bm.faces.new(hi)
    bm.faces.new(list(reversed(lo)))

    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((hi[i], lo[i], lo[j], hi[j]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    set_mat(bm, bm.faces, mat)

    return obj(name, bm)


def pocket(name, surf, poly, depth, mat="void"):
    return surface_solid(name, surf, poly, 0.015, -depth, mat)


def ribbon(name, surf, path, width, top, bottom, mat="paint", step=0.1, extend=0.0):
    """Solid strip following a path in Loft parameters, between two normal offsets: a groove cutter when it spans
    the surface, a raised strip (trim, LED) when both offsets are above it."""
    pts = param_resample(path, closed=False, step_y=step, step_s=step * 3)
    ps = [surf.point(y, s) for y, s in pts]
    ns = [surf.normal(y, s) for y, s in pts]

    if extend:
        ps[0] = ps[0] + (ps[0] - ps[1]).normalized() * extend
        ps[-1] = ps[-1] + (ps[-1] - ps[-2]).normalized() * extend

    bm = bmesh.new()
    rings = []

    for i, (p, n) in enumerate(zip(ps, ns)):
        t = (ps[min(i + 1, len(ps) - 1)] - ps[max(i - 1, 0)]).normalized()
        side = n.cross(t).normalized() * width / 2
        rings.append([bm.verts.new(p + side + n * top), bm.verts.new(p - side + n * top), bm.verts.new(p - side + n * bottom), bm.verts.new(p + side + n * bottom)])

    for a, b in zip(rings, rings[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j], b[i]))

    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    set_mat(bm, bm.faces, mat)

    return obj(name, bm)


def seam(name, surf, path, width=0.012, depth=0.009, extend=0.006):
    return ribbon(name, surf, path, width, 0.012, -depth, "paint", extend=extend)


def inset(ob, test, thickness, depth, mat=None, frame=None):
    """Inset the face region picked by test(centre, normal); the inner faces get `mat`, the new rim `frame`."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    faces = [f for f in bm.faces if test(f.calc_center_median(), f.normal)]

    if faces:
        before = set(bm.faces)
        bmesh.ops.inset_region(bm, faces=faces, thickness=thickness, depth=depth, use_even_offset=True)

        if mat:
            set_mat(bm, faces, mat)

        if frame:
            set_mat(bm, [f for f in bm.faces if f not in before], frame)

    bm.to_mesh(ob.data)
    bm.free()

    return ob


def frame_at(surf, y, s, along):
    """Orthonormal frame (t, b, n) on a Loft surface: n outward normal, t toward `along` (another (y, s) point)."""
    n = surf.normal(y, s)
    t = surf.point(*along) - surf.point(y, s)
    t = (t - n * t.dot(n)).normalized()

    return t, n.cross(t).normalized(), n


def place(ob, origin, frame):
    t, b, n = frame
    m = Matrix((
        (t.x, b.x, n.x, origin.x),
        (t.y, b.y, n.y, origin.y),
        (t.z, b.z, n.z, origin.z),
        (0, 0, 0, 1),
    ))

    return transform(ob, m)


def lamp(name, origin, frame, length, width, depth, lens="light", dots=2, cutter_pad=0.008):
    """Recessed lamp aligned to a surface frame: returns (cutter, parts). Local axes: x along the lamp, y across, z out."""
    cut = box(name + "_cut", (length + cutter_pad, width + cutter_pad, depth + 0.08), (0, 0, 0.04 - depth / 2), "trim")
    place(cut, origin, frame)
    parts = []

    for i in range(dots):
        u = -length * 0.28 + i * (length * 0.5 / max(1, dots - 1))
        ring = cyl(name + "_ring", width * 0.36, 0.012, 16, (u, -width * 0.12, -depth + 0.006), "Z", "metal", bevel=0.002)
        glass = cyl(name + "_proj", width * 0.27, 0.014, 16, (u, -width * 0.12, -depth + 0.012), "Z", lens, bevel=0.003)
        parts += [ring, glass]

    parts.append(box(name + "_drl", (length * 0.9, width * 0.13, 0.012), (0, width * 0.33, -depth + 0.006), lens, bevel=0.003))
    parts.append(box(name + "_drl2", (width * 0.13, width * 0.55, 0.012), (length * 0.45 - width * 0.065, width * 0.1, -depth + 0.006), lens, bevel=0.003))

    for p in parts:
        place(p, origin, frame)

    return cut, parts


WEAR = {
    "paint": dict(grime=0.75, wear=1.0, gain=1.55, add=0.05, dust=1.0),
    "carbon": dict(grime=0.6, wear=0.7, gain=2.2, add=0.025, dust=0.9),
    "trim": dict(grime=0.6, wear=0.6, gain=2.0, add=0.02, dust=1.0),
    "rubber": dict(grime=0.5, wear=0.3, gain=1.8, add=0.02, dust=1.0),
    "glass": dict(grime=0.3, wear=0.0, gain=1.0, add=0.0, dust=0.12),
    "metal": dict(grime=0.6, wear=0.4, gain=1.1, add=0.02, dust=0.6),
    "steel": dict(grime=0.6, wear=0.5, gain=1.6, add=0.03, dust=0.9),
    "void": dict(grime=0.2, wear=0.0, gain=1.0, add=0.0, dust=0.3),
    "light": dict(grime=0.25, wear=0.0, gain=1.0, add=0.0, dust=0.2),
    "red": dict(grime=0.25, wear=0.0, gain=1.0, add=0.0, dust=0.2),
    "amber": dict(grime=0.25, wear=0.0, gain=1.0, add=0.0, dust=0.2),
    "accent": dict(grime=0.6, wear=0.6, gain=1.3, add=0.04, dust=0.6),
    "rim": dict(grime=0.6, wear=0.6, gain=2.4, add=0.04, dust=0.8),
    "stripe": dict(grime=0.5, wear=0.5, gain=1.4, add=0.03, dust=0.8),
    "gloss": dict(grime=0.6, wear=0.8, gain=3.0, add=0.03, dust=0.8),
}
EMISSIVE = ("light", "red", "amber")


def uv_unwrap(objs, angle=60, margin=0.003):
    bpy.ops.object.select_all(action="DESELECT")

    for o in objs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(margin=margin, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")


def uv_shift_negx(ob, du):
    me = ob.data
    uv = me.uv_layers.active.data

    for p in me.polygons:
        if p.center.x < -1e-4:
            for li in p.loop_indices:
                uv[li].uv.x += du


def new_image(name, size):
    im = bpy.data.images.get(name)

    if im:
        bpy.data.images.remove(im)

    im = bpy.data.images.new(name, size, size, alpha=False, float_buffer=True)
    im.colorspace_settings.name = "Non-Color"

    return im


def image_array(im):
    w, h = im.size
    a = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(a)

    return a.reshape(h, w, 4)


def to_srgb(x):
    x = np.clip(x, 0, 1)

    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


class Nodes:
    def __init__(self, mat):
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.n = self.nt.nodes
        self.l = self.nt.links

    def node(self, kind, **props):
        nd = self.n.new(kind)

        for k, v in props.items():
            setattr(nd, k, v)

        return nd

    def put(self, sock, val):
        if isinstance(val, (int, float)):
            sock.default_value = val
        elif isinstance(val, tuple):
            sock.default_value = val
        else:
            self.l.new(val, sock)

    def math(self, op, a, b=0.0, clamp=False):
        nd = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.put(nd.inputs[0], a)
        self.put(nd.inputs[1], b)

        return nd.outputs[0]

    def vec(self, op, a, b=None, s=None):
        nd = self.node("ShaderNodeVectorMath", operation=op)
        self.put(nd.inputs[0], a)

        if b is not None:
            self.put(nd.inputs[1], b)

        if s is not None:
            self.put(nd.inputs["Scale"], s)

        return nd.outputs[0] if op != "DOT_PRODUCT" else nd.outputs["Value"]

    def noise(self, scale, detail=3.0, coord=None):
        nd = self.node("ShaderNodeTexNoise")
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Detail"].default_value = detail

        if coord is not None:
            self.l.new(coord, nd.inputs["Vector"])

        return nd.outputs["Fac"]

    def tex(self, im):
        nd = self.node("ShaderNodeTexImage")
        nd.image = im

        return nd

    def emit(self, color):
        em = self.node("ShaderNodeEmission")
        self.put(em.inputs["Color"], color)
        out = self.node("ShaderNodeOutputMaterial")
        self.l.new(em.outputs[0], out.inputs["Surface"])


def bake_material(mat, name, pass_name, target, ao_img=None, wheel=None):
    """Emission network for one bake pass: 'base' (weathered albedo), 'aux' (dust, emissive mask), 'rmm'."""
    rgb, rough, metal = MATS[name]
    w = WEAR[name]
    g = Nodes(mat)
    geo = g.node("ShaderNodeNewGeometry")
    tc = g.node("ShaderNodeTexCoord")
    obj_co = tc.outputs["Object"]
    sep = g.node("ShaderNodeSeparateXYZ")
    g.l.new(obj_co, sep.inputs[0])
    ao = g.tex(ao_img).outputs["Color"] if ao_img else 1.0
    ao_f = g.math("MULTIPLY", ao, 1.0)
    tgt = g.tex(target)
    g.n.active = tgt

    if pass_name == "base":
        grime = g.math("ADD", 1 - w["grime"], g.math("MULTIPLY", g.math("POWER", ao_f, 1.4), w["grime"]))
        var = g.math("ADD", 0.93, g.math("MULTIPLY", g.noise(3.5, 2.0, obj_co), 0.12))
        bev = g.node("ShaderNodeBevel", samples=8)
        bev.inputs["Radius"].default_value = 0.012
        edge = g.math("SUBTRACT", 1.0, g.vec("DOT_PRODUCT", bev.outputs[0], geo.outputs["Normal"]))
        e = g.math("MULTIPLY", g.math("SUBTRACT", edge, 0.015), 14.0, clamp=True)
        convex = g.math("MULTIPLY", g.math("SUBTRACT", ao_f, 0.82), 6.0, clamp=True)
        chips = g.math("MULTIPLY", g.math("SUBTRACT", g.noise(22.0, 6.0, obj_co), 0.38), 4.0, clamp=True)
        wear = g.math("MULTIPLY", g.math("MULTIPLY", e, convex), g.math("MULTIPLY", chips, w["wear"]))
        s = g.math("MULTIPLY", g.math("MULTIPLY", grime, var), g.math("ADD", 1.0, g.math("MULTIPLY", wear, w["gain"] - 1)))

        if wheel and name == "rubber":
            ang = g.math("ARCTAN2", sep.outputs["Z"], sep.outputs["Y"])
            wave = g.math("SINE", g.math("ADD", g.math("MULTIPLY", ang, 70.0), g.math("MULTIPLY", g.math("ABSOLUTE", sep.outputs["X"]), 22.0)))
            groove = g.math("MULTIPLY", g.math("SUBTRACT", wave, 0.55), 6.0, clamp=True)
            r = g.math("SQRT", g.math("ADD", g.math("MULTIPLY", sep.outputs["Y"], sep.outputs["Y"]), g.math("MULTIPLY", sep.outputs["Z"], sep.outputs["Z"])))
            on_tread = g.math("MULTIPLY", g.math("SUBTRACT", r, wheel - 0.006), 400.0, clamp=True)
            s = g.math("MULTIPLY", s, g.math("SUBTRACT", 1.0, g.math("MULTIPLY", g.math("MULTIPLY", groove, on_tread), 0.6)))

        col = g.vec("SCALE", rgb, s=s)
        col = g.vec("ADD", col, g.vec("SCALE", (w["add"],) * 3, s=wear))
        g.emit(col)
    elif pass_name == "aux":
        if wheel:
            dust = g.math("MULTIPLY", g.math("MULTIPLY", g.math("SUBTRACT", g.noise(7.0, 3.0, obj_co), 0.3), 0.5, clamp=True), w["dust"])
        else:
            low = g.math("POWER", g.math("MULTIPLY", g.math("SUBTRACT", 0.42, sep.outputs["Z"]), 3.2, clamp=True), 1.6)
            n1 = g.math("ADD", 0.35, g.math("MULTIPLY", g.noise(5.0, 4.0, obj_co), 0.65))
            nz = g.node("ShaderNodeSeparateXYZ")
            g.l.new(geo.outputs["Normal"], nz.inputs[0])
            up = g.math("MULTIPLY", g.math("MAXIMUM", g.math("SUBTRACT", nz.outputs["Z"], 0.5), 0.0), g.math("MULTIPLY", g.noise(11.0, 4.0, obj_co), 0.25))
            cav = g.math("MULTIPLY", g.math("SUBTRACT", 1.0, ao_f), 0.12)
            dust = g.math("MULTIPLY", g.math("ADD", g.math("ADD", g.math("MULTIPLY", low, n1), up), cav), w["dust"], clamp=True)

        comb = g.node("ShaderNodeCombineXYZ")
        g.l.new(dust, comb.inputs[0])
        comb.inputs[1].default_value = 1.0 if name in EMISSIVE else 0.0
        g.emit(comb.outputs[0])
    else:
        r = g.math("ADD", rough, g.math("MULTIPLY", g.math("SUBTRACT", g.noise(8.0, 3.0, obj_co), 0.5), 0.10))
        comb = g.node("ShaderNodeCombineXYZ")
        g.l.new(r, comb.inputs[0])
        comb.inputs[1].default_value = metal
        comb.inputs[2].default_value = 1.0 if name == "paint" else 0.0
        g.emit(comb.outputs[0])


def bake(objs, size, ao_samples=96, ao_distance=0.6, extra=(), wheel=None, margin=6):
    """Bakes AO, then the weathered albedo, aux (dust, emissive) and rmm (roughness, metal, paint mask) passes."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = False
    sc.render.bake.margin = margin
    sc.render.bake.margin_type = "EXTEND"
    sc.render.bake.use_clear = True
    setup_world(0.5, 1.0)
    sc.world.light_settings.distance = ao_distance
    out = {}
    bpy.ops.object.select_all(action="DESELECT")

    for o in objs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = objs[0]
    mats = materials()
    ao = new_image("bake_ao", size)

    for m, name in zip(mats, ORDER):
        g = Nodes(m)
        bsdf = g.node("ShaderNodeBsdfDiffuse")
        o = g.node("ShaderNodeOutputMaterial")
        g.l.new(bsdf.outputs[0], o.inputs["Surface"])
        t = g.tex(ao)
        g.n.active = t

    sc.cycles.samples = ao_samples
    bpy.ops.object.bake(type="AO")
    out["ao"] = image_array(ao)[..., 0].copy()
    sc.cycles.samples = 24

    for pass_name in ("base", "aux", "rmm"):
        target = new_image("bake_" + pass_name, size)

        for m, name in zip(mats, ORDER):
            bake_material(m, name, pass_name, target, ao, wheel)

        bpy.ops.object.bake(type="EMIT")
        out[pass_name] = image_array(target)[..., :3].copy()
        bpy.data.images.remove(target)

    bpy.data.images.remove(ao)

    return out


DUST = np.array([0.20, 0.165, 0.125], dtype=np.float32)


def compose(maps, tint=None, dust_amount=0.45):
    """Final albedo (linear) and ORM from the bake passes; tint recolours the paint mask."""
    base = maps["base"].copy()
    mask = maps["rmm"][..., 2:3]

    if tint is not None:
        ratio = np.array(tint, dtype=np.float32) / np.array(MATS["paint"][0], dtype=np.float32)
        base = base * (1 - mask) + base * ratio * mask

    d = np.clip(maps["aux"][..., 0:1] * dust_amount, 0, 1)
    albedo = base * (1 - d) + DUST * d
    rough = np.clip(maps["rmm"][..., 0] + d[..., 0] * 0.35, 0.03, 1)
    metal = maps["rmm"][..., 1] * (1 - d[..., 0] * 0.6)
    orm = np.stack([maps["ao"], rough, metal], axis=-1)

    return albedo, orm


def save_maps(prefix, albedo, orm, emissive=None):
    save_px(to_srgb(albedo), prefix + "_basecolor.png")
    save_px(orm, prefix + "_orm.png", colorspace="Non-Color")

    if emissive is not None:
        save_px(np.repeat(emissive[..., None], 3, axis=-1), prefix + "_emissive_mask.png", colorspace="Non-Color")


def gltf_material(name, base_png, orm_png, emissive_png=None, emissive=0.0):
    """Principled material reading the atlas, laid out so the glTF exporter writes baseColor, metallicRoughness
    and occlusion textures."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    g = Nodes(m)
    bsdf = g.node("ShaderNodeBsdfPrincipled")
    out = g.node("ShaderNodeOutputMaterial")
    g.l.new(bsdf.outputs[0], out.inputs["Surface"])
    bt = g.tex(bpy.data.images.load(base_png, check_existing=True))
    bt.image.colorspace_settings.name = "sRGB"
    g.l.new(bt.outputs["Color"], bsdf.inputs["Base Color"])
    ot = g.tex(bpy.data.images.load(orm_png, check_existing=True))
    ot.image.colorspace_settings.name = "Non-Color"
    sep = g.node("ShaderNodeSeparateColor")
    g.l.new(ot.outputs["Color"], sep.inputs[0])
    g.l.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    g.l.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    grp = bpy.data.node_groups.get("glTF Material Output")

    if grp is None:
        grp = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        grp.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")

    gn = g.node("ShaderNodeGroup")
    gn.node_tree = grp
    g.l.new(sep.outputs["Red"], gn.inputs["Occlusion"])

    if emissive_png and emissive > 0:
        et = g.tex(bpy.data.images.load(emissive_png, check_existing=True))
        et.image.colorspace_settings.name = "Non-Color"
        mul = g.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mul.inputs["Factor"].default_value = 1.0
        g.l.new(et.outputs["Color"], mul.inputs[6])
        g.l.new(bt.outputs["Color"], mul.inputs[7])
        g.l.new(mul.outputs[2], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emissive

    return m


def single_material(ob, mat):
    me = ob.data
    me.materials.clear()
    me.materials.append(mat)

    for p in me.polygons:
        p.material_index = 0

    return ob


def uv_weight_islands(ob, weight):
    """Scale each UV island by weight(faces) before packing, so hidden surfaces get fewer texels."""
    from bpy_extras import bmesh_utils

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uvl = bm.loops.layers.uv.active

    for isl in bmesh_utils.bmesh_linked_uv_islands(bm, uvl):
        k = weight(isl)

        if abs(k - 1) < 1e-3:
            continue

        pts = [l[uvl].uv for f in isl for l in f.loops]
        cx = sum(p.x for p in pts) / len(pts)
        cy = sum(p.y for p in pts) / len(pts)

        for f in isl:
            for l in f.loops:
                u = l[uvl].uv
                u.x = cx + (u.x - cx) * k
                u.y = cy + (u.y - cy) * k

    bm.to_mesh(ob.data)
    bm.free()


def pack(objs, margin=0.003):
    bpy.ops.object.select_all(action="DESELECT")

    for o in objs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(margin=margin, rotate=True)
    bpy.ops.object.mode_set(mode="OBJECT")


def look_at(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()


def area_light(name, at, target, size, energy, color=(1, 1, 1)):
    li = bpy.data.lights.new(name, "AREA")
    li.size = size
    li.energy = energy
    li.color = color
    ob = bpy.data.objects.new(name, li)
    bpy.context.collection.objects.link(ob)
    ob.location = at
    look_at(ob, target)

    return ob


def studio(samples=96):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "AgX"

    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass

    w = setup_world(0.06, 1.0)
    nt = w.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.42
    ramp.color_ramp.elements[0].color = (0.012, 0.012, 0.013, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.55, 0.56, 0.58, 1)
    mid = ramp.color_ramp.elements.new(0.52)
    mid.color = (0.09, 0.09, 0.095, 1)
    mp = nt.nodes.new("ShaderNodeMapRange")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mp.inputs[0])
    mp.inputs[1].default_value = -1.0
    mp.inputs[2].default_value = 1.0
    nt.links.new(mp.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], nt.nodes["Background"].inputs[0])
    sc.view_settings.exposure = -0.2
    area_light("key", (-4.5, -5.0, 5.5), (0, 0, 0.4), 4.0, 1500)
    area_light("fill", (5.5, -3.0, 2.5), (0, 0, 0.5), 3.0, 350, (0.92, 0.96, 1.0))
    area_light("rim", (2.0, 6.5, 3.5), (0, 0, 0.6), 3.0, 1300)
    area_light("top", (0, 0, 6.0), (0, 0, 0), 6.0, 450)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=30)
    floor = obj("floor", bm)
    fm = bpy.data.materials.new("floor")
    fm.use_nodes = True
    fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.18, 0.18, 0.18, 1)
    fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.7
    floor.data.materials.clear()
    floor.data.materials.append(fm)
    floor.is_shadow_catcher = True

    return floor


def render_rgba(cam, res, path):
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    px = load_px(path)
    os.remove(path)

    return px


def backdrop(px, centre=0.215, edge=0.14):
    h, w = px.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w / 2) / (w * 0.7)) ** 2 + ((yy - h * 0.45) / (h * 0.8)) ** 2)
    bg = (centre + (edge - centre) * np.clip(r, 0, 1) ** 1.6)[..., None]
    a = px[..., 3:4]
    out = np.ones_like(px)
    out[..., :3] = px[..., :3] * a + bg * (1 - a)

    return out


def bar(name, a, b, width, thick, mat):
    """Thin box from 2D point a to b in a local XY plane, `thick` along Z (centred on z = 0)."""
    a, b = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0))
    d = b - a
    ob = box(name, (d.length + width, width, thick), (0, 0, 0), mat, bevel=min(width, thick) * 0.3)
    rotate(ob, math.degrees(math.atan2(d.y, d.x)), "Z")

    return move(ob, *((a + b) / 2))


def y_lamp(name, origin, frame, tri, junction, depth=0.05, led=0.016, dots=()):
    """Triangular recessed lamp with a Y-shaped LED, in a surface frame (local x, y on the surface, z out).
    tri: three 2D corners; the LED arms run from `junction` toward each corner. Returns (cutter, parts)."""
    cut = prism(name + "_cut", tri, -depth, 0.08, "Z", "gloss")
    place(cut, origin, frame)
    parts = []
    jx, jy = junction

    for cx, cy in tri:
        tip = (jx + (cx - jx) * 0.86, jy + (cy - jy) * 0.86)
        b = bar(name + "_led", junction, tip, led, 0.012, "light")
        move(b, 0, 0, -depth + 0.012)
        parts.append(b)

    for dx, dy in dots:
        parts.append(cyl(name + "_ring", 0.022, 0.012, 10, (dx, dy, -depth + 0.008), "Z", "metal"))
        parts.append(cyl(name + "_proj", 0.014, 0.014, 10, (dx, dy, -depth + 0.012), "Z", "light"))

    for p in parts:
        place(p, origin, frame)

    return cut, parts


def planar_cut(name, origin, frame, poly, depth, mat="void", out=0.08):
    """Prism cutter from a 2D polygon in a surface frame, from `out` above to `depth` below the surface."""
    cut = prism(name, poly, -depth, out, "Z", mat)

    return place(cut, origin, frame)
