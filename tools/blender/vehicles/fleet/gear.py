import math

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

MATS = {
    "tyre": ((0.022, 0.022, 0.024), 0.0, 0.85),
    "hub": ((0.36, 0.37, 0.38), 0.6, 0.4),
    "leg": ((0.5, 0.52, 0.53), 0.35, 0.45),
    "piston": ((0.72, 0.74, 0.76), 1.0, 0.22),
    "door": ((0.2, 0.22, 0.235), 0.0, 0.5),
}
ORDER = list(MATS)


def material(key, color):
    m = bpy.data.materials.new(f"gear_{key}")
    m.use_nodes = True
    base, metal, rough = MATS[key]
    bs = [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
    bs.inputs["Base Color"].default_value = (*(color or base), 1)
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = rough

    return m


def ring(bm, center, a, b, radius, segments):
    return [bm.verts.new(center + a * (math.cos(t) * radius) + b * (math.sin(t) * radius)) for t in (2 * math.pi * k / segments for k in range(segments))]


def join(bm, one, two, key):
    n = len(one)

    for k in range(n):
        f = bm.faces.new((one[k], one[(k + 1) % n], two[(k + 1) % n], two[k]))
        f.material_index = ORDER.index(key)


def cap(bm, loop, key, flip):
    f = bm.faces.new(loop[::-1] if flip else loop)
    f.material_index = ORDER.index(key)


def rod(bm, start, end, radius, key, segments=10):
    axis = (end - start).normalized()
    a = axis.orthogonal().normalized()
    b = axis.cross(a)
    one = ring(bm, start, a, b, radius, segments)
    two = ring(bm, end, a, b, radius, segments)
    join(bm, one, two, key)
    cap(bm, one, key, True)
    cap(bm, two, key, False)


def wheel(bm, center, radius, width, segments=22):
    x = Vector((1, 0, 0))
    y = Vector((0, 1, 0))
    z = Vector((0, 0, 1))
    profile = [(-0.4, 0.6), (-0.5, 0.7), (-0.5, 0.86), (-0.36, 0.97), (-0.16, 1.0), (0.16, 1.0), (0.36, 0.97), (0.5, 0.86), (0.5, 0.7), (0.4, 0.6)]
    loops = [ring(bm, center + x * (width * px), y, z, radius * pr, segments) for px, pr in profile]

    for one, two in zip(loops, loops[1:]):
        join(bm, one, two, "tyre")

    for loop, side, flip in ((loops[0], -1, True), (loops[-1], 1, False)):
        lip = ring(bm, center + x * (side * width * 0.3), y, z, radius * 0.5, segments)
        boss = ring(bm, center + x * (side * width * 0.33), y, z, radius * 0.2, segments)
        tip = ring(bm, center + x * (side * width * 0.52), y, z, radius * 0.11, segments)

        for one, two, key in ((loop, lip, "hub"), (lip, boss, "hub"), (boss, tip, "piston")):
            if flip:
                join(bm, two, one, key)
            else:
                join(bm, one, two, key)

        cap(bm, tip, "piston", flip)


def plate(bm, center, size, tilt, key):
    made = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    m = Matrix.Translation(center) @ Matrix.Rotation(tilt, 4, "Y") @ Matrix.Diagonal((*size, 1))
    bmesh.ops.transform(bm, matrix=m, verts=made)

    for f in {f for v in made for f in v.link_faces}:
        f.material_index = ORDER.index(key)


def roof(tree, x, y, fallback):
    hit = tree.ray_cast(Vector((x, y, -0.5)), Vector((0, 0, 1)))

    return hit[0].z if hit[0] is not None else fallback


def build(scene, body, rule):
    lift = rule["lift"]
    body.data.transform(Matrix.Translation((0, 0, lift)))
    me = body.data
    tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [list(p.vertices) for p in me.polygons])
    bm = bmesh.new()
    ny, nr, nw = rule["nose"]
    top = roof(tree, 0.0, ny, lift + 0.5) + 0.12
    axle = Vector((0, ny, nr))
    knee = Vector((0, ny, nr * 2 + 0.12))
    wheel(bm, axle, nr, nw)

    for s in (-1, 1):
        leg = Vector((s * (nw * 0.5 + 0.05), ny, 0))
        rod(bm, leg + Vector((0, 0, nr)), leg + Vector((0, 0, knee.z)), 0.032, "leg", 8)

    rod(bm, axle - Vector((nw * 0.5 + 0.08, 0, 0)), axle + Vector((nw * 0.5 + 0.08, 0, 0)), 0.035, "piston", 8)
    rod(bm, knee - Vector((nw * 0.5 + 0.08, 0, 0)), knee + Vector((nw * 0.5 + 0.08, 0, 0)), 0.05, "leg", 8)
    mid = knee.lerp(Vector((0, ny, top)), 0.45)
    rod(bm, knee, mid, 0.05, "piston")
    rod(bm, mid, Vector((0, ny, top)), 0.085, "leg")
    rod(bm, mid, Vector((0, ny + 0.75, roof(tree, 0.0, ny + 0.75, top) + 0.08)), 0.038, "leg", 8)
    door = max(top - 0.12 - nr * 1.5, 0.25)
    plate(bm, Vector((nw * 0.5 + 0.17, ny - 0.12, top - 0.1 - door * 0.5)), (0.035, 0.8, door), 0.0, "door")

    for s in (-1, 1) if rule.get("main") else ():
        my, track, inner, mr, mw = rule["main"]
        axle = Vector((s * track, my, mr))
        foot = Vector((s * (track - mw * 0.5 - 0.11), my, mr))
        high = Vector((s * inner, my, roof(tree, s * inner, my, lift + 0.5) + 0.14))
        wheel(bm, axle, mr, mw)
        rod(bm, foot, axle, 0.06, "piston", 8)
        mid = foot.lerp(high, 0.45)
        rod(bm, foot - (mid - foot).normalized() * 0.08, mid, 0.062, "piston")
        rod(bm, mid, high, 0.1, "leg")
        brace = Vector((s * inner * 0.75, my - 0.85, 0))
        brace.z = roof(tree, brace.x, brace.y, high.z) + 0.08
        rod(bm, mid, brace, 0.045, "leg", 8)
        height = max(high.z - 0.14 - mr * 1.35, 0.25)
        plate(bm, Vector((s * (track + mw * 0.5 + 0.09), my, high.z - 0.12 - height * 0.5)), (0.035, mr * 1.7, height), -s * 0.16, "door")

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    data = bpy.data.meshes.new("gear")
    bm.to_mesh(data)
    bm.free()

    for key in ORDER:
        data.materials.append(material(key, rule.get(key)))

    data.shade_smooth()
    data.set_sharp_from_angle(angle=math.radians(38))
    ob = bpy.data.objects.new("gear", data)
    scene.collection.objects.link(ob)

    return ob
