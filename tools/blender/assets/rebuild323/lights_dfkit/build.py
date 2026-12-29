import sys

sys.dont_write_bytecode = True
from math import pi, sin, cos
from pathlib import Path
import json
import bpy
from mathutils import Vector as V

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / "kit")]
import dfkit as k
import os

ROOT = Path.home() / "ssd/ironflare/rebuild323"
OUT = ROOT / "dfkit"
spec = json.loads((ROOT / "spec.json").read_text())["064"]
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]


T = Path(os.environ["TMPDIR"]) / "lights_dfkit_064"


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.82
    b.inputs["Specular IOR Level"].default_value = 0.045 if name in ("Yellow", "Hatch") else 0.18
    if name in ("Zinc", "Alloy", "Mirror"):
        b.inputs["Metallic"].default_value = 0.38
        b.inputs["Roughness"].default_value = 0.46
    if name in ("Red", "Caution", "Emerald"):
        b.inputs["Roughness"].default_value = 0.29
    t = nt.nodes.new("ShaderNodeTexImage")
    t.location = (-540, 220)
    t.image = bpy.data.images.load(str(T / (name + ".jpg")))
    t.image.pack()
    nt.links.new(t.outputs[0], b.inputs["Base Color"])
    return m


def patch(ids, tex, mat, blend=0.0):
    polys.append(list(ids))
    colors.append(mat)
    uvs.extend(tex)
    smooths.append(blend)


def remove(ob):
    mesh = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(mesh)


def put(p):
    coords.append(tuple(p))
    return len(coords) - 1


def piece(stock, mat, convert=lambda p: p, blend=0.04, omit=(), selector=None):
    # UV charts follow the local axis of each piece prior to placing it.
    local = [v.co.copy() for v in stock.data.vertices]
    ids = [put(convert(p)) for p in local]
    lo = list(map(min, zip(*local)))
    hi = list(map(max, zip(*local)))
    for f in stock.data.polygons:
        j = max(range(3), key=lambda a: abs(f.normal[a]))
        k = (j + 1) * (1 if f.normal[j] > 0 else -1)
        if k in omit:
            continue
        a, b = ((1, 2), (0, 2), (0, 1))[j]

        def unit(q, r):
            return (local[q][r] - lo[r]) / (hi[r] - lo[r])

        pts = [(0.016 + unit(q, a) * 0.968, 0.016 + unit(q, b) * 0.968) for q in f.vertices]
        shader = mat
        if selector:
            shader, pts = selector(k, pts, f, local)
        patch([ids[q] for q in f.vertices], pts, shader, blend if j != 2 else min(blend, 0.10))
    remove(stock)


def block(name, span, at, blend=0.08, omit=(), selector=None):
    stock = k.box(name, span)
    piece(stock, name, lambda p: p + V(at) - Z * span[2] * 0.5, blend, omit, selector)


def stem(mat, start, end, r, n=6, capped=True):
    a = V(start)
    b = V(end)
    delta = b - a
    rotation = Z.rotation_difference(delta.normalized())
    stock = k.prism(mat, n, r, delta.length, cap=capped, rotate=15)
    piece(stock, mat, lambda p: a + rotation @ p, 0.72)


def boxring(dx, dz, c):
    return [
        (-dx + c, -dz),
        (dx - c, -dz),
        (dx, -dz + c),
        (dx, dz - c),
        (dx - c, dz),
        (-dx + c, dz),
        (-dx, dz - c),
        (-dx, -dz + c),
    ]


def connect(a, b, mat, blend=0.065, project=None):
    for j in range(len(a)):
        ids = [a[j - 1], a[j], b[j], b[j - 1]]
        patch(
            ids,
            project(ids) if project else [(0.012, 0.013), (0.987, 0.013), (0.987, 0.986), (0.012, 0.986)],
            mat,
            blend,
        )


def column(mat, span, at, bevel=0.022):
    dx, dy, dz = [v * 0.5 for v in span]
    outline = boxring(dx, dy, bevel)
    a, b = [[put(V(at) + V((x, y, h))) for x, y in outline] for h in (-dz, dz)]
    connect(a, b, mat, 0.18)
    for ids in (a[::-1], b):
        patch(
            ids,
            [
                (0.5 + 0.48 * (coords[i][0] - at[0]) / dx, 0.5 + 0.48 * (coords[i][1] - at[1]) / dy)
                for i in ids
            ],
            mat,
        )


def signal(mat, z):
    # The visor's front lip is cut diagonally. Its inner skin returns to the recessed gasket.
    n = (12, 16, 18)[tier]
    pattern = [(0.126, 0.136, 0), (0.124, 0.28, 0.086), (0.114, 0.280, 0.086), (0.105, 0.171, 0)]
    if tier:
        pattern.insert(3, (0.111, 0.214, 0.025))
    circles = []
    for radius, depth, slope in pattern:
        ring = []
        for j in range(n):
            angle = 2 * pi * j / n
            ring.append(put((radius * cos(angle), -depth - slope * sin(angle), z + radius * sin(angle))))
        if circles:
            connect(circles[-1], ring, "Boot" if len(circles) != 2 else "Alloy", 0.61)
        circles.append(ring)

    def lenses(ids):
        r = pattern[-1][0]
        return [(0.5 + 0.491 * coords[p][0] / r, 0.5 + 0.491 * (coords[p][2] - z) / r) for p in ids]

    if tier:
        center = put((0, -0.204, z))
        for j in range(n):
            ids = [ring[j - 1], ring[j], center]
            patch(ids, lenses(ids), mat, 0.76)
    else:
        patch(ring, lenses(ring), mat)


def tire(x, s):
    n = (10, 12, 14)[tier]
    profile = [(0.148, 0.35), (0.162, 0.451), (0.143, 0.483)]
    if tier == 2:
        profile.insert(1, (0.162, 0.373))
    stock = k.lathe("Tire", profile, segments=n)

    def locate(p):
        return (x - p.y, -s * p.z, 0.162 + s * p.x)

    def chart(j, pts, f, local):
        if j == 3 and len(f.vertices) > 4:
            return "Rim", pts
        if j == -3 and len(f.vertices) > 4:
            return "Boot", pts
        u = [i % n for i in f.vertices]
        wrap = n - 1 in u and 0 in u
        return "Tread", [
            ((local[k].z - 0.349) / 0.136, ((i or n) if wrap else i) / n) for i, k in zip(u, f.vertices)
        ]

    piece(stock, "Tread", locate, 0.77, selector=chart)
    if tier == 2:
        hub = k.prism("Hub", 10, 0.087, 0.025, (0, 0, 0.476))
        piece(
            hub,
            "Zinc",
            locate,
            0.59,
            (-3,),
            lambda j, pts, f, local: ("Rim", [(0.209 + 0.582 * u, 0.209 + 0.582 * v) for u, v in pts])
            if j == 3
            else ("Zinc", pts),
        )


def chamfer(mat, w, d, z, h, bevel):
    levels = []
    for b, e in ((bevel, 0), (0, bevel), (0, h - bevel), (bevel, h)):
        levels.append([put((x, y, z + e)) for x, y in boxring(0.5 * w - b, 0.5 * d - b, 0.029)])
    for level, (a, b) in enumerate(zip(levels, levels[1:])):
        for j in range(8):
            skin = mat
            if mat == "Housing" and (level != 1 or j % 2 == 0):
                skin = "Boot"
            if mat == "Yellow" and level == 1 and j == 1 and not tier:
                skin = "Hatch"
            patch(
                [a[j - 1], a[j], b[j], b[j - 1]],
                [(0.012, 0.013), (0.987, 0.013), (0.987, 0.986), (0.012, 0.986)],
                skin,
                0.19,
            )

    for ids in (levels[0][::-1], levels[-1]):
        patch(
            ids, [(0.5 + coords[i][0] * 0.98 / w, 0.5 + coords[i][1] * 0.98 / d) for i in ids], mat, 0.076
        )


def construct():
    chamfer("Yellow", 1.10, 0.68, 0.167, 0.493, 0.048)
    (column if tier else block)("Yellow", (0.958, 0.566, 0.059), (0, 0, 0.683))
    if tier:
        block("Hatch", (0.929, 0.024, 0.36), (0, -0.344, 0.424))
    for z in (0.334, 0.422, 0.510):
        block("Alloy", (0.419, 0.037, 0.033), (-0.078, -0.353, z), 0.17)
    for sign in (-1, 1):
        block("Boot", (0.079, 0.13, 0.299), (sign * 0.579, 0, 0.1495))
        if tier:
            block("Alloy", (0.097, 0.159, 0.026), (sign * 0.571, 0, 0.013))
        stem("Alloy", (0.34 * sign, -0.401, 0.162), (0.34 * sign, 0.401, 0.162), 0.045, 5, False)
        for s in (-1, 1):
            tire(0.34 * sign, s)
    stem("Zinc", (0, 0, 0.705), (0, 0, 1.525), 0.059, (10, 12, 16)[tier], False)
    piece(
        k.prism("Socket", (8, 10, 12)[tier], 0.105, 0.121, (0, 0, 0.693)), "Alloy", blend=0.58, omit=(-3,)
    )
    if tier:
        block("Alloy", (0.32, 0.24, 0.027), (0, 0, 0.717))
        for x in (-0.13, 0.13):
            for y in (-0.071, 0.071):
                stem("Zinc", (x, y, 0.726), (x, y, 0.752), 0.018, 4)
    chamfer("Housing", 0.42, 0.295, 1.478, 0.922, 0.041)
    if tier == 2:
        block("Housing", (0.349, 0.017, 0.83), (0, 0.15, 1.94))
    for z, mat in ((1.68, "Emerald"), (1.95, "Caution"), (2.22, "Red")):
        signal(mat, z)


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ["064", "064-medium", "064-high"].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = "/home/siduck/ssd/tmp"
    construct()
    limit = int(spec["cap"] * (1 + tier * 0.5))
    count = sum(len(p) - 2 for p in polys)
    print("BUDGET", tag, count, limit, flush=True)
    if "--measure" in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new("Lights")
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print("ENVELOPE", lo, hi, flush=True)
    fixed = [
        tuple(
            spec["lo"][i] + (p[i] - lo[i]) * (spec["hi"][i] - spec["lo"][i]) / (hi[i] - lo[i])
            for i in range(3)
        )
        for p in coords
    ]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new("Lights " + tag, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    matnames = sorted(set(colors))

    for name in matnames:
        mesh.materials.append(material(name))
    for i, f in enumerate(mesh.polygons):
        f.material_index = matnames.index(colors[i])
        f.use_smooth = True
    mesh.uv_layers.new(name="Surface").data.foreach_set("uv", [x for pair in uvs for x in pair])
    mesh.update()
    normals = [
        f.normal.lerp(mesh.vertices[mesh.loops[j].vertex_index].normal, smooths[i]).normalized()
        for i, f in enumerate(mesh.polygons)
        for j in f.loop_indices
    ]
    mesh.normals_split_custom_set(normals)
    assert all(m.node_tree.nodes.get("Image Texture").image.packed_file for m in mesh.materials)
    assert not mesh.validate(verbose=True)
    assert len(mesh.loop_triangles) == count
    bpy.context.scene["recipe"] = "construction/lights"
    bpy.context.scene["triangles"] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (tag + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (tag + ".glb")),
        export_format="GLB",
        export_yup=True,
        export_image_format="JPEG",
        export_jpeg_quality=91,
        export_animations=False,
    )


if __name__ == "__main__":
    for tag in sys.argv[sys.argv.index("--") + 1 :]:
        if tag != "--measure":
            build(tag)
