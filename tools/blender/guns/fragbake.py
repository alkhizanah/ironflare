import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index("--") + 1 :]
tree, out_dir = args[0], args[1]
SIZES = [int(s) for s in (args[2] if len(args) > 2 else "512").split(",")]
sys.path.insert(0, os.path.join(tree, "tools", "blender", "vehicles", "fleet"))

import msimp

BAKE = 1024
LOD_TRIS = 260
ENVELOPE = [(0.0425, 0.0120), (0.0400, 0.0130), (0.0340, 0.01525), (0.0280, 0.0175), (0.0262, 0.0205), (0.0250, 0.0237), (0.0190, 0.0267), (0.0100, 0.0290), (-0.0050, 0.0290), (-0.0110, 0.0280), (-0.0200, 0.02575), (-0.0260, 0.02325), (-0.0320, 0.02025), (-0.0380, 0.0175), (-0.0410, 0.0155), (-0.0432, 0.0128), (-0.0445, 0.0110)]
ROWS = [0.02625, 0.01425, 0.00075, -0.01325, -0.0280, -0.04175]
BASE_Z = -0.0445
NECK_Z = 0.0425
GROOVE = 0.16


def envelope(z):
    zs = [p[0] for p in ENVELOPE][::-1]
    rs = [p[1] for p in ENVELOPE][::-1]

    return np.interp(z, zs, rs)


def groove(theta, z):
    d = np.abs(((theta - math.pi / 8) % (math.pi / 4)) - math.pi / 8)
    col = np.exp(-((d / 0.11) ** 2))
    dz = np.min(np.abs(np.subtract.outer(np.atleast_1d(z), ROWS)), axis=-1).reshape(np.shape(z))
    row = np.exp(-((dz / 0.0033) ** 2))
    cone = np.clip((z - ROWS[0]) / 0.004, 0, 1)
    below = np.clip((ROWS[-1] - z) / 0.002, 0, 1)
    col = col * (1 - 0.65 * cone) * (1 - below)
    row = row * (1 - cone) * (1 - below)

    return col, row


def radius(theta, z):
    c, r = groove(theta, z)

    return envelope(z) * (1 - 0.17 * c) * (1 - 0.13 * r)


def radius_hi(theta, z):
    c, r = groove(theta, z)

    return envelope(z) * (1 - 0.17 * c) * (1 - 0.13 * r)


def link(ob):
    bpy.context.scene.collection.objects.link(ob)

    return ob


def mesh_object(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update(calc_edges=True)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()

    return link(bpy.data.objects.new(name, me))


def lathe(name, thetas, profile, fn, cap_bottom=True):
    verts = []
    faces = []
    n = len(thetas)

    for z, r0 in profile:
        for t in thetas:
            r = fn(t, z) if fn else r0
            verts.append((r * math.cos(t), r * math.sin(t), z))

    for i in range(len(profile) - 1):
        for j in range(n):
            a = i * n + j
            b = i * n + (j + 1) % n
            faces.append((a, b, b + n, a + n))

    if cap_bottom:
        c = len(verts)
        verts.append((0, 0, profile[0][0]))

        for j in range(n):
            faces.append((c, (j + 1) % n, j))

    return mesh_object(name, verts, faces)


def ring_points(z, r, n, offset):
    return [(r * math.cos(offset + 2 * math.pi * k / n), r * math.sin(offset + 2 * math.pi * k / n), z) for k in range(n)]


def body(hi):
    smooth_n = 32 if hi else 16
    band_n = 8
    sink = 0.95
    off = 0.0
    verts = []
    faces = []

    def add_ring(z, r, n):
        start = len(verts)
        verts.extend(ring_points(z, r, n, off))

        return list(range(start, start + n))

    def bridge(a, b):
        n = len(a)

        for k in range(n):
            faces.append((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))

    def join(band, smooth, upward):
        for k in range(band_n):
            b0, b1 = band[k], band[(k + 1) % band_n]
            c = [smooth[(2 * k + m) % smooth_n] for m in range(3)]

            if smooth_n == 16:
                tris = [(b0, c[1], c[0]), (b0, b1, c[1]), (b1, c[2], c[1])]
            else:
                c = [smooth[(4 * k + m) % smooth_n] for m in range(5)]
                tris = [(b0, c[1], c[0]), (b0, c[2], c[1]), (b0, b1, c[2]), (b1, c[3], c[2]), (b1, c[4], c[3])]

            for t in tris:
                faces.append(t if upward else t[::-1])

    lower = [(BASE_Z, 0.0102), (BASE_Z + 0.0006, 0.0108), (-0.0432, 0.0128 * sink)]
    if hi:
        lower = [(BASE_Z, 0.0102), (BASE_Z + 0.0003, 0.0106), (BASE_Z + 0.0008, 0.0110), (-0.0436, 0.0122 * sink), (-0.0432, 0.0128 * sink)]

    centre = len(verts)
    verts.append((0, 0, BASE_Z))
    rings = [add_ring(z, r, smooth_n) for z, r in lower]

    for k in range(smooth_n):
        faces.append((centre, rings[0][(k + 1) % smooth_n], rings[0][k])[::-1])

    for a, b in zip(rings, rings[1:]):
        bridge(a, b)

    band = [add_ring(z, envelope(z) * sink / math.cos(math.pi / band_n), band_n) for z in ROWS[::-1]]
    join(band[0], rings[-1], False)

    for a, b in zip(band, band[1:]):
        bridge(a, b)

    tile_faces = list(range(len(faces) - band_n * (len(band) - 1), len(faces)))
    upper_z = [ROWS[0] + 0.0012, 0.0300, 0.0360, NECK_Z] if not hi else [ROWS[0] + 0.0012, 0.0285, 0.0310, 0.0335, 0.0360, 0.0390, NECK_Z]
    upper = [add_ring(z, envelope(z) * (sink if z < 0.0275 else 1.0) if z > ROWS[0] + 0.002 else envelope(ROWS[0]) * sink * 0.98, smooth_n) for z in upper_z]
    join(band[-1], upper[0], True)

    for a, b in zip(upper, upper[1:]):
        bridge(a, b)

    ob = mesh_object("body", verts, faces)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    tiles = [bm.faces[i] for i in tile_faces]
    depth = 0.0290 * 0.075
    res = bmesh.ops.inset_individual(bm, faces=tiles, thickness=0.0013, depth=depth, use_even_offset=True)
    tops = set(tiles)
    edges = list({e for f in tops for e in f.edges})
    bmesh.ops.bevel(bm, geom=edges, offset=0.00045 if not hi else 0.0007, segments=1 if not hi else 3, profile=0.5, affect="EDGES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()

    return ob


def box(name, lo, hi, bevel=0.0):
    ob = mesh_object(name, [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])

    if bevel:
        m = ob.modifiers.new("b", "BEVEL")
        m.width = bevel
        m.segments = 3
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier="b")

    return ob


def cylinder(name, a, b, r, seg, caps=True):
    a, b = Vector(a), Vector(b)
    axis = (b - a).normalized()
    u = axis.orthogonal().normalized()
    w = axis.cross(u)
    verts = []

    for p in (a, b):
        for k in range(seg):
            t = 2 * math.pi * k / seg
            verts.append(p + (u * math.cos(t) + w * math.sin(t)) * r)

    faces = [(k, (k + 1) % seg, seg + (k + 1) % seg, seg + k) for k in range(seg)]

    if caps:
        faces += [tuple(range(seg))[::-1], tuple(range(seg, 2 * seg))]

    return mesh_object(name, verts, faces)


def torus(name, centre, normal, big, small, seg, sides):
    n = Vector(normal).normalized()
    u = n.orthogonal().normalized()
    w = n.cross(u)
    verts = []

    for i in range(seg):
        a = 2 * math.pi * i / seg
        d = u * math.cos(a) + w * math.sin(a)

        for j in range(sides):
            b = 2 * math.pi * j / sides
            verts.append(Vector(centre) + d * (big + small * math.cos(b)) + n * (small * math.sin(b)))

    faces = [(i * sides + j, i * sides + (j + 1) % sides, ((i + 1) % seg) * sides + (j + 1) % sides, ((i + 1) % seg) * sides + j) for i in range(seg) for j in range(sides)]

    return mesh_object(name, verts, faces)


SPOON = [(0.0135, 0.0662), (0.0178, 0.0652), (0.0205, 0.0605), (0.0290, 0.0215), (0.0325, -0.0060), (0.0360, -0.0340)]


def spoon(hi):
    pts = [Vector((x, 0, z)) for x, z in SPOON]

    if hi:
        dense = []

        for i in range(len(pts) - 1):
            for s in np.linspace(0, 1, 8, endpoint=False):
                dense.append(pts[i].lerp(pts[i + 1], float(s)))

        pts = dense + [pts[-1]]

    total = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
    verts = []
    run = 0.0
    sec = [(-0.5, 0.5), (0.5, 0.5), (0.5, -2.2), (0.38, -2.2), (0.38, -0.5), (-0.38, -0.5), (-0.38, -2.2), (-0.5, -2.2)]

    for i, p in enumerate(pts):
        if i:
            run += (pts[i] - pts[i - 1]).length

        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        nrm = Vector((-t.z, 0, t.x))
        width = 0.0175 + (0.0115 - 0.0175) * (run / total)
        thick = 0.0017

        for sy, sn in sec:
            verts.append(p + Vector((0, sy * width, 0)) + nrm * (sn * thick))

    faces = []

    for i in range(len(pts) - 1):
        for k in range(8):
            a = i * 8 + k
            b = i * 8 + (k + 1) % 8
            faces.append((a, b, b + 8, a + 8))

    last = (len(pts) - 1) * 8
    for q in ((0, 1, 4, 5), (1, 2, 3, 4), (0, 5, 6, 7)):
        faces.append(tuple(reversed(q)))
        faces.append(tuple(last + k for k in q))
    ob = mesh_object("spoon", verts, faces)

    if hi:
        m = ob.modifiers.new("b", "BEVEL")
        m.width = 0.0005
        m.segments = 2
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier="b")

    return ob


RING_C = Vector((0.0250, 0.0190, 0.0440))
RING_N = Vector((0.60, -0.70, 0.15)).normalized()
RING_R = 0.0122


def ring_top():
    up = Vector((0, 0, 1))
    d = (up - RING_N * up.dot(RING_N)).normalized()

    return RING_C + d * RING_R


def fuze(hi):
    parts = []
    parts.append(box("fuze", (-0.0150, -0.0094, 0.0488), (0.0150, 0.0094, 0.0655), 0.0012 if hi else 0.0))
    skirt = [(0.0418, 0.0118), (0.0440, 0.0123), (0.0468, 0.0117), (0.0492, 0.0098)]
    thetas = list(np.linspace(0, 2 * math.pi, 48 if hi else 12, endpoint=False))
    parts.append(lathe("skirt", thetas, skirt, None, cap_bottom=False))
    parts.append(cylinder("knob", (-0.0152, -0.0062, 0.0628), (-0.0152, 0.0062, 0.0628), 0.0034, 24 if hi else 8))
    parts.append(cylinder("boss", (0.0, 0.0090, 0.0505), (0.0, 0.0108, 0.0505), 0.0056, 32 if hi else 12))
    parts.append(cylinder("pin", (0.0120, 0.0080, 0.0545), ring_top() + Vector((0, -0.0003, 0)), 0.00075, 12 if hi else 5, caps=False))
    parts.append(torus("ring", RING_C, RING_N, RING_R, 0.0012 if hi else 0.0013, 64 if hi else 16, 12 if hi else 4))

    if hi:
        parts.append(cylinder("screw", (0.0122, 0.0090, 0.0600), (0.0122, 0.0106, 0.0600), 0.0026, 24))
        parts.append(cylinder("screw2", (0.0122, -0.0090, 0.0600), (0.0122, -0.0106, 0.0600), 0.0026, 24))
        parts.append(box("slot", (-0.0035, -0.0010, 0.0649), (0.0035, 0.0010, 0.0661), 0.0))

    return parts


def text(body, at, normal_axis, size, depth):
    bpy.ops.object.text_add()
    ob = bpy.context.active_object
    ob.data.body = body
    ob.data.size = size
    ob.data.extrude = depth
    ob.data.align_x = "CENTER"
    ob.data.align_y = "CENTER"
    bpy.ops.object.convert(target="MESH")
    ob.rotation_euler = normal_axis
    ob.location = at

    return ob


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")

    for o in objs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    ob = bpy.context.active_object
    ob.name = name

    return ob


def emission_material(name, kind):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], out.inputs[0])
    coord = nt.nodes.new("ShaderNodeTexCoord")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nodes = {"coord": coord, "geo": geo, "em": em}

    def noise(scale, detail, rough, key):
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        nt.links.new(coord.outputs["Object"], n.inputs["Vector"])
        nodes[key] = n

        return n

    noise(900, 6, 0.65, "fine")
    noise(140, 4, 0.55, "mid")
    noise(35, 3, 0.5, "big")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 260
    nt.links.new(coord.outputs["Object"], vor.inputs["Vector"])
    nodes["vor"] = vor
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nodes["comb"] = comb
    sep = nt.nodes.new("ShaderNodeCombineColor")
    sep.inputs[0].default_value = {"paint": 0.0, "spoon": 0.0, "bronze": 1.0, "steel": 0.0, "dark": 0.0, "stamp": 0.0}[kind]
    sep.inputs[1].default_value = {"paint": 0.0, "spoon": 1.0, "bronze": 0.0, "steel": 0.0, "dark": 0.0, "stamp": 0.0}[kind]
    sep.inputs[2].default_value = {"paint": 0.0, "spoon": 0.0, "bronze": 0.0, "steel": 1.0, "dark": 0.5, "stamp": 0.25}[kind]
    nodes["ids"] = sep
    return mat, nodes


MATS = {}


def set_mode(mode):
    for kind, (mat, nodes) in MATS.items():
        nt = mat.node_tree
        em = nodes["em"]

        for l in list(em.inputs[0].links):
            nt.links.remove(l)

        if mode == "noise":
            c = nodes["comb"]
            nt.links.new(nodes["fine"].outputs["Fac"], c.inputs[0])
            nt.links.new(nodes["mid"].outputs["Fac"], c.inputs[1])
            nt.links.new(nodes["vor"].outputs["Distance"], c.inputs[2])
            nt.links.new(c.outputs[0], em.inputs[0])
        elif mode == "noise2":
            c = nodes["comb"]
            nt.links.new(nodes["big"].outputs["Fac"], c.inputs[0])
            nt.links.new(nodes["geo"].outputs["Pointiness"], c.inputs[1])
            nt.links.new(nodes["mid"].outputs["Fac"], c.inputs[2])
            nt.links.new(c.outputs[0], em.inputs[0])
        elif mode == "ids":
            nt.links.new(nodes["ids"].outputs[0], em.inputs[0])


def bake_image(name):
    img = bpy.data.images.new(name, BAKE, BAKE, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"

    return img


def bake(low, kind, img, **kw):
    for slot in low.material_slots:
        nt = slot.material.node_tree
        node = nt.nodes.get("target") or nt.nodes.new("ShaderNodeTexImage")
        node.name = "target"
        node.image = img
        nt.nodes.active = node

    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=0.0015, max_ray_distance=0.006, margin=12, **kw)
    a = np.empty(BAKE * BAKE * 4, np.float32)
    img.pixels.foreach_get(a)

    return a.reshape(BAKE, BAKE, 4)[:, :, :3].copy()


def srgb(c):
    c = np.asarray(c, np.float32) / 255

    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(lin):
    lin = np.clip(lin, 0, 1)

    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)


def smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)

    return t * t * (3 - 2 * t)


def compose(ids, n1, n2, nrm, ao, wear_cav):
    bronze, spoonm, blue = ids[..., 0], ids[..., 1], ids[..., 2]
    steel = np.clip(blue - 0.75, 0, 1) * 4
    dark = np.exp(-((blue - 0.5) / 0.08) ** 2)
    stamp = np.exp(-((blue - 0.25) / 0.08) ** 2)
    paint = np.clip(1 - bronze - steel - dark - stamp, 0, 1)
    fine, mid, cell = n1[..., 0], n1[..., 1], n1[..., 2]
    big, point, mid2 = n2[..., 0], n2[..., 1], n2[..., 2]
    lo, hi = np.percentile(point[ids.sum(-1) > 0], [8, 92])
    print("FRAG pointiness", lo, hi, flush=True)
    convex = smooth(point, hi - 0.25 * (hi - lo), hi + 0.1 * (hi - lo))
    concave = smooth(lo + 0.35 * (hi - lo) - point, 0.0, 0.3 * (hi - lo))
    up = np.clip(nrm[..., 2] * 2 - 1, -1, 1)
    col = paint[..., None] * srgb((63, 66, 70)) * (1 - 0.3 * smooth(up, 0.35, 0.8))[..., None]
    col = col * (0.86 + 0.28 * big[..., None]) * (0.93 + 0.14 * mid[..., None])
    col = col * (0.84 + 0.32 * fine[..., None])
    sp = spoonm[..., None]
    col = col * (1 - sp) + sp * srgb((44, 45, 49)) * (0.85 + 0.3 * fine[..., None])
    brz_a = srgb((136, 116, 78))
    brz_b = srgb((68, 60, 40))
    mott = smooth(big * 0.35 + mid * 0.45 + fine * 0.2, 0.40, 0.60)[..., None]
    brz = brz_a * mott + brz_b * (1 - mott)
    brz = brz * (0.85 + 0.3 * fine[..., None])
    col = col + bronze[..., None] * brz
    col = col + steel[..., None] * srgb((40, 41, 45)) * (0.9 + 0.2 * fine[..., None])
    col = col + dark[..., None] * srgb((26, 26, 28))
    col = col + stamp[..., None] * srgb((34, 30, 24))
    chips = smooth(mid2 * 0.55 + fine * 0.45 + convex * 0.35, 0.66, 0.70) * paint
    primer = chips * smooth(fine, 0.5, 0.55)
    bare = chips - primer
    col = col * (1 - chips[..., None]) + primer[..., None] * srgb((38, 36, 34)) + bare[..., None] * srgb((150, 148, 142))
    edge = convex * (paint + steel)
    lift = 0.7 + 0.18 * paint * (1 - np.clip(spoonm, 0, 1))
    col = col + (edge * lift)[..., None] * (srgb((168, 172, 178)) - col)
    scratch = smooth(0.012 - cell, 0.0, 0.01) * smooth(mid, 0.62, 0.72) * smooth(big, 0.5, 0.6) * paint
    col = col + scratch[..., None] * (srgb((110, 112, 116)) - col) * 0.3
    dust = smooth(concave + (1 - ao) * 0.8, 0.25, 0.9)
    col = col * (1 - 0.35 * dust[..., None]) + dust[..., None] * srgb((70, 60, 46)) * 0.22
    n = nrm * 2 - 1
    n = n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    light = Vector((0.25, -0.35, 0.90)).normalized()
    lam = np.clip((n * np.array(light)).sum(-1), 0, 1)
    sky = 0.70 + 0.15 * n[..., 2] + 0.45 * lam
    view = Vector((0.0, -0.6, 0.8)).normalized()
    h = np.array(light + view)
    h = h / np.linalg.norm(h)
    nh = np.clip((n * h).sum(-1), 0, 1)
    rough = 0.55 + 0.35 * (fine - 0.5) - 0.25 * steel - 0.2 * bronze - 0.25 * edge
    gloss = np.clip(1 - rough, 0.05, 1)
    spec = (nh ** (8 + 60 * gloss)) * gloss * (0.10 + 0.30 * (steel + bronze + edge + bare))
    occ = ao[..., None] ** 1.4
    col = col * (occ * 0.72 + 0.28) * sky[..., None] + spec[..., None]

    return col


def shrink(img, size):
    f = img.shape[0] // size

    return img.reshape(size, f, size, f, 3).mean(axis=(1, 3))


def gun_material(name, rgb):
    size = rgb.shape[0]
    image = bpy.data.images.new(name, size, size, alpha=False)
    rgba = np.ones((size, size, 4), np.float32)
    rgba[:, :, :3] = np.round(to_srgb(rgb) * 48) / 48
    image.pixels.foreach_set(rgba.ravel())
    image.filepath_raw = os.path.join(out_dir, f"{name}.png")
    image.file_format = "PNG"
    image.save()
    mat = bpy.data.materials.new("gun")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Metallic"].default_value = 0.1
    bsdf.inputs["Roughness"].default_value = 0.55
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = image
    nt.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])

    return mat


def export(ob, name):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    glb = os.path.join(out_dir, f"{name}.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_materials="EXPORT", export_image_format="AUTO", export_normals=True, export_texcoords=True, export_yup=True)
    print("FRAG", name, len(ob.data.polygons), os.path.getsize(glb), flush=True)


def assign(ob, kind):
    if kind not in MATS:
        MATS[kind] = emission_material(kind, kind)

    ob.data.materials.clear()
    ob.data.materials.append(MATS[kind][0])


def build_high():
    b = body(True)
    assign(b, "paint")
    s = spoon(True)
    assign(s, "spoon")
    f = fuze(True)
    kinds = {"fuze": "bronze", "skirt": "bronze", "boss": "bronze", "knob": "steel", "pin": "steel", "ring": "steel", "screw": "dark", "screw2": "dark", "slot": "dark"}

    for o in f:
        assign(o, kinds[o.name.split(".")[0]])

    stamps = [
        text("FZ 7A", (-0.002, 0.0096, 0.0590), (math.pi / 2, 0, math.pi), 0.0042, 0.00012),
        text("LOT 21-04", (-0.002, -0.0096, 0.0570), (math.pi / 2, 0, 0), 0.0033, 0.00012),
        text("HE 3", (-0.007, 0.0, 0.0657), (0, 0, 0), 0.0030, 0.00008),
    ]

    for o in stamps:
        assign(o, "stamp")

    plate = cylinder("plate", (0, 0, BASE_Z - 0.0006), (0, 0, BASE_Z + 0.0002), 0.0102, 64)
    assign(plate, "paint")
    lot = text("4 17", (0.0, -0.0105, BASE_Z - 0.00062), (math.pi, 0, 0), 0.0036, 0.00008)
    assign(lot, "stamp")
    hi = [b, s, plate, lot] + f + stamps

    for o in hi:
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.shade_smooth()
        o.select_set(False)

    return hi


def build_low():
    parts = [body(False), spoon(False)] + fuze(False)
    ob = join(parts, "Frag")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.00001)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=0.012, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(32))
    mat = bpy.data.materials.new("lowbake")
    mat.use_nodes = True
    ob.data.materials.clear()
    ob.data.materials.append(mat)

    return ob


bpy.ops.wm.read_factory_settings(use_empty=True)
os.makedirs(out_dir, exist_ok=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 1
scene.world = bpy.data.worlds.new("w")
scene.world.light_settings.distance = 0.006
hi = build_high()
low = build_low()

if os.environ.get("FRAG_PREVIEW"):
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, "frag.blend"))
    print("FRAG low", len(low.data.polygons), flush=True)
    sys.exit(0)

bpy.ops.object.select_all(action="DESELECT")

for o in hi:
    o.select_set(True)

low.select_set(True)
bpy.context.view_layer.objects.active = low
maps = {}
set_mode("ids")
maps["ids"] = bake(low, "EMIT", bake_image("ids"))
set_mode("noise")
maps["n1"] = bake(low, "EMIT", bake_image("n1"))
set_mode("noise2")
maps["n2"] = bake(low, "EMIT", bake_image("n2"))
scene.cycles.samples = 64
maps["ao"] = bake(low, "AO", bake_image("ao"))[..., 0]
scene.cycles.samples = 1
maps["nrm"] = bake(low, "NORMAL", bake_image("nrm"), normal_space="OBJECT")
lin = compose(maps["ids"], maps["n1"], maps["n2"], maps["nrm"], maps["ao"], None)

for o in hi:
    bpy.data.objects.remove(o, do_unlink=True)

far = low.copy()
far.data = low.data.copy()
link(far)
msimp.reduce(far, [{"name": "body", "tris": LOD_TRIS, "error": 1.0, "options": msimp.PERMISSIVE}])

if len(far.data.polygons) > LOD_TRIS * 1.1:
    msimp.reduce(far, [{"name": "body", "tris": LOD_TRIS, "error": 1.0, "options": msimp.PERMISSIVE, "protect": False}])

for size in SIZES:
    tag = "" if size == SIZES[0] else f"_{size}"
    low.data.materials.clear()
    low.data.materials.append(gun_material(f"Grenade{tag}", shrink(lin, size)))
    low.name = f"Grenade{tag}"
    export(low, f"Grenade{tag}")

far.data.materials.clear()
far.data.materials.append(gun_material("Grenade.lod1", shrink(lin, 128)))
far.name = "Grenade.lod1"
export(far, "Grenade.lod1")
np.save(os.path.join(out_dir, "lin.npy"), lin.astype(np.float16))
