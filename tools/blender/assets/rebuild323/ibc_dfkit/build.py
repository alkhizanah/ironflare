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
spec = json.loads((ROOT / "spec.json").read_text())["062"]
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]


T = Path(os.environ["TMPDIR"]) / "ibc_dfkit_062"


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.82
    b.inputs["Specular IOR Level"].default_value = 0.18
    if name == "Zinc":
        b.inputs["Metallic"].default_value = 0.52
        b.inputs["Roughness"].default_value = 0.46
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


def mould(x, y, r, n):
    pts = []
    for i in range(4):
        for j in range(n + 1):
            a = -pi / 2 + i * pi / 2 + j * pi / (2 * n)
            pts.append(
                (
                    (1 if i in (0, 1) else -1) * (x - r) + r * cos(a),
                    (1 if i in (1, 2) else -1) * (y - r) + r * sin(a),
                )
            )
    return pts


def shell():
    sections = [
        (0.519, 0.418, 0.085, 0.151),
        (0.554, 0.453, 0.095, 0.202),
        (0.554, 0.453, 0.095, 0.975),
        (0.467, 0.36, 0.093, 1.074),
    ]
    if tier:
        sections.insert(3, (0.528, 0.427, 0.094, 1.037))
    if tier == 2:
        sections.insert(4, (0.505, 0.403, 0.091, 1.056))
    steps = (1, 2, 3)[tier]
    n = 4 * (steps + 1)
    rings = []
    for x, y, r, z in sections:
        rings.append([put((u, v, z)) for u, v in mould(x, y, r, steps)])

    def surface(ids, s=0.74):
        points = [coords[i] for i in ids]
        # The U coordinate follows the projected perimeter, including the radiused corners.
        dx = max(q[0] for q in points) - min(q[0] for q in points)
        dy = max(q[1] for q in points) - min(q[1] for q in points)
        axis = 0 if dx >= dy or s == 0.36 else 1
        patch(
            ids,
            [(0.5 + coords[i][axis] * 0.84, (coords[i][2] - 0.073) / 1.08) for i in ids],
            "Blowmould",
            s,
        )

    for l, (base, top) in enumerate(zip(rings, rings[1:])):
        for j in range(n):
            ids = [base[j - 1], base[j], top[j], top[j - 1]]
            if l == 1 and j == 0:
                recess(ids, surface)
            else:
                surface(ids, 0.82 if j % (steps + 1) != 0 or l != 1 else 0.20)
    for ids in (rings[0][::-1], rings[-1]):
        patch(
            ids, [(0.5 + coords[i][0] * 0.79, 0.53 + coords[i][1] * 0.7) for i in ids], "Blowmould", 0.19
        )


def recess(ids, surface):
    from mathutils.geometry import delaunay_2d_cdt

    shape = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    if tier:
        shape = [
            (-0.77, -1),
            (0.77, -1),
            (1, -0.75),
            (1, 0.74),
            (0.75, 1),
            (-0.75, 1),
            (-1, 0.74),
            (-1, -0.75),
        ]

    def loop(w, h, y):
        return [put((0.298 + u * w, y, 0.316 + v * h)) for u, v in shape]

    mouth = loop(0.112, 0.111, -0.453)
    back = loop(0.088, 0.092, -0.327)
    pts = ids + mouth
    edges = [(3, 0), (0, 1), (1, 2), (2, 3)] + [
        (4 + j, 4 + ((j + 1) % len(shape))) for j in range(len(shape))
    ]
    _, _, tris, orig, *_ = delaunay_2d_cdt(
        [V((coords[i][0], coords[i][2])) for i in pts], edges, [], 0, 1e-7
    )
    for f in tris:
        q = [pts[orig[k][0]] for k in f]
        if any(i in ids for i in q):
            surface(q, 0.11)
    for j in range(len(shape)):
        surface([mouth[j - 1], mouth[j], back[j], back[j - 1]], 0.36)
    surface(back, 0.16)


def grille():
    # Wound guard rails share the same oval profile over every bend.
    path = mould(0.582, 0.482, 0.050, 1)
    for h in (0.169, 0.459, 0.744, 1.042):
        rings = []
        sections = [
            [(0, -1), (1, 0), (0, 1)],
            [(-0.30, -1), (1, 0), (-0.30, 1)],
            [(0, -1), (1, 0), (0, 1), (-0.72, 0)],
        ][tier]
        for i, (x, y) in enumerate(path):
            a = -pi / 2 + (i // 2 + i % 2) * pi / 2
            rings.append(
                [
                    put((x + 0.015 * cos(a) * u, y + 0.015 * sin(a) * u, h + 0.014 * v))
                    for u, v in sections
                ]
            )
        for j, b in enumerate(rings):
            a = rings[j - 1]
            pairs = (
                [(0, 1), (1, 2)]
                if tier == 0
                else ([(0, 1), (1, 2), (2, 0)] if tier == 1 else [(0, 1), (1, 2), (2, 3), (3, 0)])
            )
            for m, n in pairs:
                patch(
                    [a[m], b[m], b[n], a[n]],
                    [
                        (0.013, 0.75 + sections[m][1] * 0.22),
                        (0.99, 0.75 + sections[m][1] * 0.22),
                        (0.99, 0.75 + sections[n][1] * 0.22),
                        (0.013, 0.75 + sections[n][1] * 0.22),
                    ],
                    "Zinc",
                    0.84,
                )
    posts = []
    for s in (-1, 1):
        for d in (-1, 1):
            posts += [
                (s * 0.564, d * 0.456),
                (s * 0.172, d * 0.478),
                (s * 0.406, d * 0.478),
                (s * 0.578, d * 0.093),
                (s * 0.578, d * 0.289),
            ]
    for i, (x, y) in enumerate(posts):
        n = (3, 4, 5)[tier]
        ob = k.prism("Upright", n, 0.015, 0.879, (x, y, 0.167), cap=False, rotate=(45 if n == 4 else 28))

        def steel(k, pts, f, local):
            return "Zinc", [(0.03 + 0.94 * v, 0.02 + 0.46 * u) for u, v in pts]

        piece(ob, "Zinc", blend=1, selector=steel)


def pallet():
    # The HDPE pallet has a continuous lower shoe and a separate reinforced bearing deck.
    block("Graphite", (1.20, 1, 0.038), (0, 0, 0.019))
    block("Graphite", (1.20, 1, 0.025), (0, 0, 0.145))
    for x in (-0.519, 0, 0.519):
        for y in (-0.411, 0.411):
            block("Graphite", (0.15, 0.171, 0.107), (x, y, 0.086), omit=(-3, 3))


def fittings():
    def lids(j, pts, f, local):
        if j == 3:
            return "Graphite", pts

        u = [(i % n) for i in f.vertices]
        wrap = 0 in u and n - 1 in u
        return "Cap", [
            ((i if i or not wrap else n) / n, (local[k].z - 1.068) / 0.093) for i, k in zip(u, f.vertices)
        ]

    n = (9, 10, 13)[tier]
    profile = [(0.129, 1.068), (0.123, 1.16)]
    if tier:
        profile.insert(1, (0.137, 1.09))
    if tier == 2:
        profile.insert(-1, (0.124, 1.151))
        profile[-1] = (0.112, 1.16)
    piece(
        k.lathe("Cap", profile, segments=n, at=(0.18, -0.10, 0)),
        "Cap",
        blend=0.78,
        omit=(-3,),
        selector=lids,
    )
    # The red cover sits 20 mm behind the surrounding plastic face.
    n = (8, 9, 12)[tier]

    def flow(p):
        return V((0.297 + p.x, -0.320 - p.z, 0.294 + p.y))

    def valve(j, pts, f, local):
        return ("Oxide" if j == 3 or f.center.z > 0.064 else "Graphite", pts)

    profile = [(0.045, 0), (0.065, 0.086), (0.062, 0.113)]
    if tier == 0:
        profile.pop(1)
    piece(k.lathe("Outlet", profile, segments=n), "Oxide", flow, 0.50, (-3,), valve)
    block(
        "Oxide",
        (0.135, 0.044, 0.027),
        (0.304, -0.385, 0.357),
        0.32,
        selector=lambda k, pts, f, local: (
            "Oxide",
            [(0.23 + u * 0.54, 0.397 + v * 0.15) for u, v in pts],
        ),
    )
    block("Placard", (0.401, 0.022, 0.175), (-0.087, -0.460, 0.600), 0.04)
    if tier:
        block("Graphite", (0.292, 0.022, 0.031), (-0.087, -0.488, 0.622), 0.12)


def construct():
    shell()
    grille()
    pallet()
    fittings()


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ["062", "062-medium", "062-high"].index(tag)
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
    mesh = bpy.data.meshes.new("Ibc")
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
    obj = bpy.data.objects.new("Ibc " + tag, mesh)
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
    bpy.context.scene["recipe"] = "construction/ibc"
    bpy.context.scene["triangles"] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (tag + ".blend")), compress=True)
    # The opaque inner shell receives no bounced light in the GLB viewer.
    # Fade from the lip into the recess without darkening the valve or
    # double-applying the path tracer's occlusion in the Blender scene.
    shade = mesh.color_attributes.new(name="Tap recess", type="BYTE_COLOR", domain="CORNER")
    corners = 0
    for loop in mesh.loops:
        x, y, z = coords[loop.vertex_index]
        recess_back = abs(y + .327) < .0001 and abs(x - .298) <= .089 and abs(z - .316) <= .093
        light = .22 if recess_back else 1.
        corners += recess_back
        shade.data[loop.index].color = (light, light, light, 1.)
    assert corners >= 12
    mesh.color_attributes.active_color = shade
    bpy.ops.export_scene.gltf(
        export_vertex_color="ACTIVE",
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
