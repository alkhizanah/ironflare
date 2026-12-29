"""Build the construction hoarding in local metres. Run from the Ironflare root via run.sh."""

import os, sys, json
from pathlib import Path
from math import sin, cos, pi
import bpy
from mathutils import Vector as V

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
scratch = Path(os.environ["TMPDIR"]) / "hoarding_asset"
spec = json.loads((root / "spec.json").read_text())["061"]
Z = V((0, 0, 1))
X, Y = V((1, 0, 0)), V((0, 1, 0))
finishes = {"MarinePly": 0.88, "Studs": 0.86, "Concrete": 0.92, "Dust": 0.96}


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = finishes[name]
    b.inputs["Specular IOR Level"].default_value = 0.066
    t = tree.nodes.new("ShaderNodeTexImage")
    t.location = (-431, 296)
    t.image = bpy.data.images.load(
        str(scratch / (name + (".png" if name == "Dust" else ".jpg"))), check_existing=True
    )
    t.image.pack()
    tree.links.new(t.outputs[0], b.inputs["Base Color"])
    if name == "Dust":
        threshold = tree.nodes.new("ShaderNodeMath")
        threshold.operation = "GREATER_THAN"
        threshold.inputs[1].default_value = 0.4
        tree.links.new(t.outputs["Alpha"], threshold.inputs[0])
        tree.links.new(threshold.outputs[0], b.inputs["Alpha"])
    mesh.materials.append(m)
    return len(mesh.materials) - 1


def surface(pts, m, uv, normal=None, smooth=False, group=None):
    pts = list(map(V, pts))
    uv = list(uv)
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
    assert n.length > 1e-9
    if normal is not None and n.dot(normal) < 0:
        pts.reverse()
        uv.reverse()
    f = []
    for p in pts:
        key = (tuple(p), group)
        if key not in index:
            index[key] = len(vertices)
            vertices.append(tuple(p))
        f.append(index[key])
    faces.append(f)
    uvs.extend(uv)
    info.append((slots[m], smooth))


def quad(u, v, r, s):
    return [(u, v), (r, v), (r, s), (u, s)]


def rect(w, h, r):
    a, b = w * 0.5, h * 0.5
    return [
        (-a + r, -b),
        (a - r, -b),
        (a, -b + r),
        (a, b - r),
        (a - r, b),
        (-a + r, b),
        (-a, b - r),
        (-a, -b + r),
    ]


def board(a, b, wide, w, d, zone, bevel=0.006):
    run = (b - a).normalized()
    side = run.cross(wide).normalized()
    across = side.cross(run)
    outline = rect(w, d, bevel)
    start = [a + across * x + side * y for x, y in outline]
    stop = [b + across * x + side * y for x, y in outline]
    # End checks and annual rings appear only on cross-grain cuts.
    key = zone % 3
    cut = [((key + 0.5 + x / w * 0.93) * 0.25, 0.875 + y / d * 0.23) for x, y in outline]
    surface(start, "Studs", cut, -run)
    surface(stop, "Studs", cut, run)
    for j, p in enumerate(start):
        k = (j + 1) % len(start)
        q = start[k]
        t = j % 4
        grain = zone if j % 2 == 0 else 0
        u = 0.025 + j * 0.013
        span = min(0.86, (b - a).length * 0.37 + 0.16)
        v = (grain + 0.023) / 8
        cap = (grain + (0.97 if t % 2 == 0 else 0.26)) / 8
        surface(
            [p, q, stop[k], stop[j]],
            "Studs",
            [(u, v), (u, cap), (u + span, cap), (u + span, v)],
            (q - p).cross(run),
        )


def nail(c, u, v, r, n=5, depth=0.004):
    normal = u.cross(v).normalized()

    def ring(rad, h):
        return [
            c + normal * h + rad * (u * cos(2 * pi * j / n) + v * sin(2 * pi * j / n)) for j in range(n)
        ]

    top = ring(r, depth)
    coords = [
        (0.875 + 0.115 * cos(2 * pi * j / n), 0.875 + 0.115 * sin(2 * pi * j / n)) for j in range(n)
    ]
    surface(top, "Studs", coords, normal)
    if tier == 2 and r > 0.011:
        root = ring(r * 1.22, -0.002)
        for j, p in enumerate(root):
            q = (j + 1) % n
            surface([p, root[q], top[q], top[j]], "Studs", quad(0.791, 0.784, 0.952, 0.834))
    else:
        # Taper the head into its small countersink.
        tip = c - normal * 0.004
        for j, p in enumerate(top):
            q = (j + 1) % n
            surface([top[q], p, tip], "Studs", [coords[q], coords[j], (0.875, 0.875)])


def panel(i):
    ox = -1.5 + i
    foot = 0.238
    height = 2.054
    wall = rect(0.989, 0.060, 0.004)
    low = [V((ox + x, y, foot)) for x, y in wall]
    high = [p + Z * height for p in low]
    for j, p in enumerate(low):
        q = (j + 1) % len(low)
        a, b = low[q], high[q]
        rear = j in (3, 4, 5)
        y = 0 if rear else 0.5
        if j in (0, 4):
            u = 0.015 if j == 0 else 0.985
            w = 1 - u
        elif j in (2, 6):
            # Saw cuts retain a narrow band of blue overspray at both ends.
            u, w = 0.08, 0.138
        else:
            u, w = 0.005, 0.017
        surface(
            [p, a, b, high[j]],
            "MarinePly",
            quad((i + u) / 4, y + 0.002, (i + w) / 4, y + 0.498),
            (a - p).cross(Z),
        )
    if tier:
        for x in (-0.4155, 0.4155):
            for z in (0.057, 0.35, 0.641, 0.938):
                nail(
                    X * (ox + x) - Y * 0.03 + Z * (foot + height * z),
                    X,
                    Z,
                    0.009,
                    4 if tier == 1 else 6,
                    0.002,
                )
    if i < 3:
        x = ox + 0.5
        for s in (-1, 1):
            # A recessed backing strip keeps daylight out of the sheet joints.
            p = X * x + Y * s * 0.009
            surface(
                [p + X * u + Z * z for u, z in quad(-0.01, 0.24, 0.01, 2.29)],
                "Studs",
                quad(0.79, 0.762, 0.804, 0.769),
                Y * s,
            )


def shoe(x, i):
    z = 0.203
    # As-cast concrete shoe with a rolled nose and two bevels around the side.
    profile = [(-0.475, 0), (-0.038, 0), (-0.038, z), (-0.262, z), (-0.458, 0.115), (-0.475, 0.096)]
    if tier:
        profile = [
            (-0.464, 0),
            (-0.044, 0),
            (-0.038, 0.011),
            (-0.038, 0.19),
            (-0.047, z),
            (-0.249, z),
            (-0.285, 0.194),
            (-0.455, 0.119),
            (-0.475, 0.096),
            (-0.475, 0.011),
        ]

    def ring(s, step):
        return [
            V(
                (
                    x + s * (0.242 if step else 0.225),
                    y + (-0.255 - y) * step * 0.076,
                    h + (0.103 - h) * step * 0.12,
                )
            )
            for y, h in profile
        ]

    layers = [ring(-1, 1), ring(-1, 0), ring(1, 0), ring(1, 1)]
    for a, b in zip(layers, layers[1:]):
        for j, p in enumerate(a):
            q = (j + 1) % len(a)
            if p.z == a[q].z == 0:
                continue
            coords = quad(0.026 + i * 0.09, 0.021, 0.77 + i * 0.09, 0.367 if j == len(a) - 1 else 0.78)
            if abs(p.x - x) < 0.23 and abs(b[j].x - x) < 0.23:
                # Continuous UVs unfold the flat land, sloped nose and front.
                coords = [
                    (0.5 + (t.x - x) * 1.81, (0.021 + t.z * 1.66 + (t.y + 0.475) * 1.1))
                    for t in (p, a[q], b[q], b[j])
                ]
            surface([p, a[q], b[q], b[j]], "Concrete", coords, (a[q] - p).cross(X))
    for s, layer in ((-1, layers[0]), (1, layers[-1])):
        surface(
            layer, "Concrete", [(0.04 + (p.y + 0.475) * 2, 0.025 + p.z * 2.05) for p in layer], X * s
        )
    support = quad(x - 0.413, -0.475, x + 0.413, 0.088)
    surface([(u, v, 0.00025) for u, v in support], "Dust", quad(0.003, 0.004, 0.997, 0.996), Z)


def hoarding():
    for i in range(4):
        panel(i)
    board(V((-2, 0.031, 2.345)), V((2, 0.031, 2.345)), Y, 0.191, 0.110, 0, 0.012)
    board(V((-2, 0.001, 0.12)), V((2, 0.001, 0.12)), Y, 0.082, 0.24, 1, 0.008)
    for j, x in enumerate((-1.30, 0, 1.30)):
        shoe(x, j)
    for i, x in enumerate((-1.952, -0.65, 0.65, 1.952)):
        board(V((x, 0.081, 0)), V((x, 0.081, 2.296)), X, 0.096, 0.102, 2 + i % 3)
        for z in (0.208, 2.17):
            nail(V((x, 0.132, z)), -X, Z, 0.013)
    for s in (-1, 1):
        x = s * 0.65
        a = V((s * 0.795, 0.413, 0.094))
        b = V((x, 0.139, 1.548))
        board(a, b, X, 0.085, 0.077, 2)
        board(V((s * 0.795, 0.4, 0.139)), V((x, 0.111, 0.139)), X, 0.068, 0.068, 3)
        board(V((a.x - 0.112, 0.397, 0.049)), V((a.x + 0.112, 0.397, 0.049)), Y, 0.144, 0.098, 5)
        d = (b - a).normalized()
        out = d.cross(X).normalized()
        for t in (0.048, 0.944):
            nail(a.lerp(b, t) + out * 0.0385, -out.cross(d), d, 0.014, 6)
    if tier == 2:
        for x in (-1.88, -1.29, -0.66, -0.21, 0.29, 0.62, 1.28, 1.89):
            for z, y in ((0.146, -0.04), (2.35, -0.0645)):
                nail(V((x, y, z)), X, Z, 0.010, 5)


def main(name):
    global mesh, vertices, uvs, info, faces, index, slots, tier
    tier = ["061", "061-medium", "061-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new("Construction hoarding")
    vertices = []
    uvs = []
    info = []
    faces = []
    index = {}
    slots = {m: material(m) for m in finishes}
    hoarding()
    mesh.from_pydata(vertices, [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Construction hoarding")
    uv.data.foreach_set("uv", [v for pair in uvs for v in pair])
    for p, (m, smooth) in zip(mesh.polygons, info):
        p.material_index = m
        p.use_smooth = smooth
    mesh.update()
    mesh.calc_loop_triangles()
    cap = 664 if tier == 0 else int(spec["cap"] * (1 + 0.5 * tier))
    print(name, len(mesh.loop_triangles), "cap", cap, flush=True)
    assert len(mesh.loop_triangles) <= cap
    obj = bpy.data.objects.new("Construction hoarding", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / (name + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(folder / (name + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
    )


for name in sys.argv[sys.argv.index("--") + 1 :]:
    main(name)
