import sys

sys.dont_write_bytecode = True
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
spec = json.loads((ROOT / "spec.json").read_text())["063"]
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]


T = Path(os.environ["TMPDIR"]) / "lamp_dfkit_063"


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.82
    b.inputs["Specular IOR Level"].default_value = 0.045 if name == "Yellow" else 0.18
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


def head(cx, cz):
    # Locally concentric octagons make the die-cast shell, gasket and recessed reflector.
    specs = [
        (0.280, 0.195, 0.093),
        (0.319, 0.232, 0.026),
        (0.319, 0.232, -0.082),
        (0.250, 0.175, -0.082),
        (0.221, 0.145, -0.033),
    ]
    if tier:
        specs.insert(2, (0.318, 0.231, -0.062))
        specs.insert(5, (0.247, 0.172, -0.066))
    if tier == 2:
        specs.insert(1, (0.293, 0.207, 0.079))
    rings = []
    for w, h, d in specs:
        local = boxring(w, h, 0.021 if w > 0.25 else 0.010)
        rings.append(
            [put((cx + x, -0.017 + 0.996 * d - 0.091 * z, cz + 0.091 * d + 0.996 * z)) for x, z in local]
        )

    def project(ids):
        return [
            (0.5 + 0.49 * (coords[i][0] - cx) / 0.319, 0.5 + 0.48 * (coords[i][2] - cz) / 0.242)
            for i in ids
        ]

    patch(rings[0][::-1], project(rings[0][::-1]), "Fins")
    for j, (a, b) in enumerate(zip(rings, rings[1:])):
        front = specs[j][2] == specs[j + 1][2]
        connect(
            a,
            b,
            "Mirror" if j == len(rings) - 2 else ("Bezel" if front else "Boot"),
            0.08,
            project if front else None,
        )
    patch(
        rings[-1],
        [
            (0.5 + 0.49 * (coords[i][0] - cx) / 0.221, 0.5 + 0.49 * (coords[i][2] - cz + 0.003) / 0.145)
            for i in rings[-1]
        ],
        "Mirror",
    )
    if tier == 2:
        for x in (-0.21, -0.14, 0.14, 0.21):
            block("Boot", (0.036, 0.047, 0.356), (cx + x, 0.081, cz))
    if tier:
        for sign in (-1, 1):
            stem(
                "Zinc", (cx + sign * 0.291, -0.022, cz), (cx + sign * 0.334, -0.022, cz), 0.035, 5, False
            )


def rack():
    for z in (8.229, 8.721):
        block("Alloy", (1.89, 0.093, 0.092), (0, 0.105, z))
        for x in (-0.665, 0, 0.665):
            head(x, z)
    block("Zinc", (0.15, 0.11, 0.948), (0, 0.135, 8.341))
    piece(
        k.sweep(
            "Brace",
            [(-0.85, 7.975), (-0.114, 7.601), (0.114, 7.601), (0.85, 7.975)],
            0.125,
            at=(0, 0.008, 0),
        ),
        "Alloy",
        blend=0.05,
    )
    block("Zinc", (1.76, 0.137, 0.076), (0, 0.003, 7.989))
    block("Alloy", (0.265, 0.294, 0.145), (0, 0.0, 7.91))
    for x in (-0.079, 0.079):
        stem("Zinc", (x, -0.17, 7.91), (x, -0.127, 7.91), 0.034, 5)
    if tier:
        for sign in (-1, 1):
            pts = [
                (sign * 0.674, 0.11, 8.22),
                (sign * 0.674, 0.217, 8.01),
                (sign * 0.548, 0.21, 7.91),
                (sign * 0.122, 0.183, 7.96),
                (0, 0.104, 8.07),
            ]
            for a, b in zip(pts, pts[1:]):
                stem("Boot", a, b, 0.015, 4, False)


def mast():
    for a, b, w in ((1.342, 3.79, 0.326), (3.75, 6.01, 0.262), (5.98, 7.98, 0.207)):
        column("Zinc", (w, w, b - a), (0, 0, (a + b) * 0.5))
    block("Alloy", (0.47, 0.47, 0.091), (0, 0, 1.389))
    for z, w in ((3.784, 0.416), (5.996, 0.363)):
        column("Zinc", (w, w, 0.17), (0, 0, z))
        for side in (-1, 1):
            stem(
                "Alloy",
                (side * w * 0.263, -w * 0.62, z),
                (side * w * 0.263, -w * 0.48, z),
                0.042,
                (5, 6, 8)[tier],
            )
        stem("Zinc", (w * 0.41, 0, z), (w * 0.778, 0, z), 0.033, 6)
        if tier:
            pts = [
                (w * 0.69, 0, z),
                (w * 0.80, 0.001, z - 0.143),
                (w * 0.72, 0.002, z - 0.18),
                (w * 0.65, 0.001, z - 0.146),
                (w * 0.69, 0, z),
            ]
            for a, b in zip(pts, pts[1:]):
                stem("Boot", a, b, 0.010, 3, False)
    cable = [(0.211, 0.082, 1.379), (0.188, 0.083, 3.76), (0.16, 0.062, 5.98), (0.13, 0.055, 7.952)]
    for a, b in zip(cable, cable[1:]):
        stem("Boot", a, b, 0.021, 5, False)


def cabinet():
    column("Alloy", (1.97, 1.438, 0.173), (0, 0, 0.228), 0.046)
    column("Yellow", (1.794, 1.271, 1.017), (0, 0, 0.795), 0.041)
    column("Yellow", (1.882, 1.352, 0.128), (0, 0, 1.317), 0.043)
    for sign in (-1, 1):
        block("Vent", (0.609, 0.078, 0.607), (-0.383, sign * 0.643, 0.811), 0.09)
        block("Boot", (0.739, 0.04, 0.908), (0.425, sign * 0.636, 0.790))
        block("Yellow", (0.708, 0.052, 0.88), (0.425, sign * 0.646, 0.790))
        block("Alloy", (0.095, 0.046, 0.149), (0.673, sign * 0.679, 0.791))
        if tier:
            for z in (0.486, 1.119):
                block("Alloy", (0.067, 0.069, 0.103), (0.079, sign * 0.67, z))
        if tier == 2:
            for i in range(7):
                block("Alloy", (0.544, 0.035, 0.021), (-0.383, sign * 0.687, 0.568 + i * 0.080))
    block("Vent", (0.051, 0.697, 0.611), (0.894, 0, 0.811))
    for x in (-0.78, 0.78):
        for sign in (-1, 1):
            y = sign * 1.605
            block("Alloy", (0.133, 1.153, 0.107), (x, sign * 1.073, 0.217))
            shoe = [(0.133, 0), (0.133, 0.034), (0.099, 0.046)]
            if tier:
                shoe.append((0.054, 0.061))
            piece(k.lathe("Sole", shoe, segments=(7, 8, 10)[tier], at=(x, y, 0)), "Alloy", blend=0.28)
            stem("Zinc", (x, y, 0.032), (x, y, 0.335), 0.043, (5, 6, 7)[tier])
            if tier:
                stem("Alloy", (x, y, 0.309), (x, y, 0.35), 0.067, 6)
    for x in (-0.812, 0.812):
        block("Boot", (0.16, 1.225, 0.16), (x, 0, 0.08))


def construct():
    cabinet()
    mast()
    rack()


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ["063", "063-medium", "063-high"].index(tag)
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
    mesh = bpy.data.meshes.new("Lamp")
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
    obj = bpy.data.objects.new("Lamp " + tag, mesh)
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
    bpy.context.scene["recipe"] = "construction/lamp"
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
