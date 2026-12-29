"""Washhouse, staged through MifBlender. See run.sh."""

import json
import os
import sys
from math import cos, pi, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
import itertools

from MifBlender.ops_create import op_create_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
OUT.mkdir(exist_ok=True, parents=True)
D = Path(os.environ["TMPDIR"]) / "washhouse_mif"
SPEC = json.loads((OUT.parent / "spec.json").read_text())["041"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
SIGNS = (-1, 1)


def material(name):
    m = bpy.data.materials.new("Washhouse | " + name)
    m.use_nodes = True
    t = m.node_tree
    img = t.nodes.new("ShaderNodeTexImage")
    img.location = (-420, 230)
    img.image = bpy.data.images.load(str(D / (name + ".jpg")))
    img.image.pack()
    bs = t.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = {
        "Strap": 0.57,
        "Zinc": 0.64,
        "Latch": 0.42,
        "Lantern": 0.28,
    }.get(name, 0.82)
    bs.inputs["Metallic"].default_value = {"Strap": 0.48, "Zinc": 0.47, "Latch": 0.54}.get(name, 0)
    bs.inputs["Specular IOR Level"].default_value = 0.15
    t.links.new(img.outputs[0], bs.inputs["Base Color"])
    return m.name


def face(points, mat, along=Z, uv=None, normal=None, smooth=False):
    p = list(map(V, points))
    n = (p[1] - p[0]).cross(p[2] - p[0]).normalized()
    if uv is None:
        across = along.cross(n).normalized()
        if across.length < 0.1:
            across = (X if abs(n.x) < 0.8 else Y).cross(n).normalized()
        length = {"Snow": 4.5, "Iron": 1.15, "Stone": 3.9, "Joinery": 2.55, "Pine": 5.84}.get(
            mat, 2.0
        )
        uv = [(0.49 + v.dot(across) / length, 0.75 + v.dot(n.cross(across)) / length) for v in p]
    if normal is not None and n.dot(normal) < 0:
        p.reverse()
        uv = list(reversed(uv))
    row = []
    for v in p:
        k = tuple(v)
        if k not in cache:
            cache[k] = len(vertices)
            vertices.append(v)
        row.append(cache[k])
    faces.append(row)
    slots.append(mats.setdefault(mat, len(mats)))
    corners.append(uv)
    flags.append(smooth)


# All elevations use the original grade, including its submerged plinth.
bays = (-3.15, -1.05, 1.05, 3.15)


def roof_z(y):
    return 3.544 - (y + 2.42) * 0.154


def box(x0, y0, z0, x1, y1, z1, mat="Joinery", skip="", slope=False):
    base = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    corners = [V((x, y, z + (roof_z(y) if slope else 0))) for z in (z0, z1) for x, y in base]
    for code, ids, u, v in [
        ("f", [0, 1, 5, 4], 0, 2),
        ("r", [1, 2, 6, 5], 1, 2),
        ("b", [2, 3, 7, 6], 0, 2),
        ("l", [3, 0, 4, 7], 1, 2),
        ("d", [3, 2, 1, 0], 0, 1),
        ("u", [4, 5, 6, 7], 0, 1),
    ]:
        if code in skip:
            continue
        pts = [corners[i] for i in ids]
        span = [x1 - x0, y1 - y0, z1 - z0]
        if span[u] < span[v]:
            u, v = v, u
        scale = {"Strap": 0.55, "Latch": 0.34, "Sill": 4.6, "Black": 0.55, "Trim": 2.5}.get(
            mat, 3.84
        )
        seed = 0.018 + (0.6 + 0.46 * sin(x0 * 54 + y0 * 3 + z1 * 17)) * 0.55
        uv = [
            (
                0.01 + (p[u] - min(q[u] for q in pts)) / scale,
                seed + (p[v] - min(q[v] for q in pts)) / (scale * 0.42),
            )
            for p in pts
        ]
        face(pts, mat, uv=uv)


def bolt(center, normal, r=0.023):
    n = [4, 6, 8][tier]
    p = V(center)
    right = normal.cross(Z)
    ring = [p + r * (right * cos(tau * k / n) + Z * sin(tau * k / n)) for k in range(n)]
    for k in range(n):
        face([ring[k - 1], ring[k], p + normal * r * 0.54], "Latch", normal=normal, smooth=True)


def framing():
    box(-4.45, -2.197, -0.99997, 4.45, 2.202, 0.119, "Sill", "du")
    for s in SIGNS:
        x = s * 4.30
        box(x - 0.49, -2.578, -0.99997, x + 0.49, -2.1, -0.017, "Sill", "bd")
    box(-4.49, -2.23, 0, 4.49, 2.23, 0.137, "Sill", "d")
    box(-4.465, -2.249, 0.131, 4.465, -1.91, 0.178, "Trim", "bd")
    # The cladding wraps the side roof slope and receives the same weather stain at grade.
    for normal, span in [(Y, 8.5), (X, 4.0), (-X, 4.0)]:
        count = 32 if normal.y else 16
        rows = (1, count, count)[tier]
        for j in range(rows):
            l = j * span / rows - span * 0.5
            r = (j + 1) * span / rows - span * 0.5
            bias = 0 if not tier else 0.009 * sin(6.43 * j)
            plane = 2 + bias if normal.y else normal.x * (4.232 + bias)

            def edge(w, z, plane=plane, normal=normal):
                x, y = (w, plane) if normal.y else (plane, w)
                return (x, y, z if z else roof_z(y) - 0.078)

            pts = [edge(l, 0.131), edge(r, 0.131), edge(r, None), edge(l, None)]
            face(
                pts,
                "Board",
                normal=normal,
                uv=[
                    ((z - 0.131) / 3.252, 0.0001 + (x if normal.y else y) / span * count / 16)
                    for x, y, z in pts
                ],
            )
            if tier and j:
                p, q = pts[0], pts[-1]
                side = X if normal.y else Y
                face(
                    [
                        p,
                        q,
                        V(q) - 0.033 * normal - 0.013 * side,
                        V(p) - 0.033 * normal - 0.013 * side,
                    ],
                    "Joinery",
                    normal=-side,
                )
    for s in SIGNS:
        x = s * 4.232
        box(x - 0.108, 1.909, 0.139, x + 0.108, 2.109, 2.772, "Joinery", "du")
        x = s * 4.30
        box(x - 0.051, -1.99, 1.546, x + 0.051, 2, 1.7, "Joinery", "l" if s == 1 else "r")
        for y in [-1.868, 1.855]:
            bolt((s * 4.352, y, 1.627), s * X, 0.03)
    for x in [-4.217, -2.1, 0, 2.1, 4.217]:
        box(x - 0.126, -2.183, 0.157, x + 0.126, -1.918, 3.361, "Joinery", "du")
        if tier:
            for s in SIGNS:
                box(
                    x + s * 0.106 - 0.012,
                    -2.195,
                    0.19,
                    x + s * 0.106 + 0.012,
                    -2.179,
                    3.329,
                    "Trim",
                    "bdu",
                )
    box(-4.29, -2.1, 3.213, 4.29, -1.915, 3.353, "Joinery", "bu")


def doors():
    for i, c in enumerate(bays):
        for s in SIGNS:
            a, b = sorted([c + s * 0.589, c + s * 0.982])
            face(
                [(a, -2.044, 0.168), (b, -2.044, 0.168), (b, -2.044, 2.841), (a, -2.044, 2.841)],
                "Siding",
                uv=[(0.11, 0.005), (0.48, 0.005), (0.48, 0.995), (0.11, 0.995)],
                normal=-Y,
            )
            x = c + s * 0.573
            box(x - 0.071, -2.117, 0.168, x + 0.071, -1.865, 2.665, "Joinery", "bud")
            box(
                c + s * 0.503 - 0.025,
                -2.018,
                0.173,
                c + s * 0.503 + 0.025,
                -1.878,
                2.644,
                "Trim",
                "bud",
            )
        # Deep timber rebates, an inner shadow line, and four separate five-board leaves.
        box(c - 0.52, -1.933, 0.17, c + 0.52, -1.89, 2.686, "Black", "rlbud")
        n = 5 if tier else 1
        for k in range(n):
            a, b = c - 0.481 + 0.962 * k / n, c - 0.481 + 0.962 * (k + 1) / n
            y = -1.967 + sin(k * 4 + i) * 0.004
            lo, hi = (i + k / n) / 4, (i + (k + 1) / n) / 4
            face(
                [(a, y, 0.201), (b, y, 0.201), (b, y, 2.632), (a, y, 2.632)],
                "Door",
                uv=[(0.005, lo), (0.005, hi), (0.995, hi), (0.995, lo)],
                normal=-Y,
            )
            if tier:
                box(a - 0.007, y - 0.007, 0.2, a + 0.003, y + 0.005, 2.632, "Joinery", "rlbud")
        box(c - 0.681, -2.176, 2.618, c + 0.681, -1.9, 2.766, "Trim", "b")
        box(c - 0.985, -2.054, 2.745, c + 0.985, -1.924, 2.864, "Siding", "bd")
        box(c - 0.526, -2.2, 0.157, c + 0.52, -1.888, 0.208, "Joinery", "bd")
        box(c - 0.968, -1.971, 2.817, c + 0.968, -1.89, 3.284, "Black", "rlbud")
        for j in range(3):
            h = 2.884 + j * 0.111
            box(c - 0.90, -2.085, h, c + 0.90, -1.946, h + 0.058, "Siding", "b")
            z = 2.014 + j * 0.118
            box(c - 0.211, -2.036, z, c + 0.211, -1.955, z + 0.052, "Zinc", "b")
        box(c - 0.181, -1.978, 1.995, c + 0.181, -1.96, 2.327, "Black", "rlbud")
        # Each hinge spans the leaf and the first step of the reveal.
        for h in (0.512, 2.325):
            box(c - 0.515, -2.105, h - 0.046, c - 0.216, -1.954, h + 0.046, "Strap", "b")
            box(c - 0.556, -2.156, h - 0.121, c - 0.49, -2.099, h + 0.121, "Strap", "b")
            for dx in (-0.424, -0.257):
                bolt((c + dx, -2.106, h), -Y, 0.021)
            if tier:
                for z in (h - 0.075, h + 0.075):
                    bolt((c - 0.523, -2.159, z), -Y, 0.017)
        # Handle plate sits apart from the door frame.
        box(c + 0.294, -2.012, 1.139, c + 0.410, -1.954, 1.483, "Latch", "b")
        box(c + 0.314, -2.061, 1.204, c + 0.385, -2.008, 1.408, "Strap", "b")
        box(c + 0.326, -2.107, 1.232, c + 0.377, -2.056, 1.38, "Latch", "b")
        if tier:
            for h in [1.173, 1.451]:
                bolt((c + 0.35, -2.015, h), -Y, 0.016)


def canopy():
    # Continuous single pitch. Exposed standing seams remain above thin powder.
    box(-4.80993, -2.42, -0.133, 4.79, 2.42, -0.035, "Joinery", "u", True)
    box(-4.802, -2.42, -0.038, 4.788, 2.42, 0, "Zinc", "du", True)
    for i in range(18):
        x = -4.55 + i * 9.1 / 17
        box(x - 0.03, -2.421, -0.002, x + 0.03, 2.42, 0.046, "Zinc", "d", True)
        if not i % 2:
            for a, b in [(-2.354, -1.941), (1.95, 2.343)]:
                box(x - 0.073, a, -0.268, x + 0.073, b, -0.119, "Joinery", "u", True)
    for s in SIGNS:
        for j in range(5):
            y = -1.89 + j * 0.94
            box(
                min(s * 4.2, s * 4.58),
                y - 0.07,
                -0.27,
                max(s * 4.2, s * 4.58),
                y + 0.07,
                -0.121,
                "Joinery",
                "u",
                True,
            )
    n = (16, 24, 38)[tier]
    nr = (5, 8, 11)[tier]
    surface = []
    for j in range(nr + 1):
        y = -2.42 + 4.84 * j / nr
        row = []
        for i in range(n + 1):
            x = -4.8 + 9.58 * i / n
            depth = 0.067 + 0.019 * sin(1.5 * x + y * 1.7) + 0.011 * cos(x * 4.2 - y * 2)
            if j == 0:
                depth = 0.01 + 0.019 * (0.5 + 0.5 * sin(4.3 * x))
                if i == n // 4:
                    depth = 0.11542
            if j == nr:
                depth = 0.014
            if i in (0, n):
                depth = 0.042 + 0.012 * cos(2 * y)
            row.append((x, y, min(3.65942, roof_z(y) + max(0.002, depth))))
        surface.append(row)
    for a, b in itertools.pairwise(surface):
        for i in range(n):
            pts = [a[i], a[i + 1], b[i + 1], b[i]]
            face(
                pts,
                "Roof",
                normal=Z,
                uv=[((x + 4.8) / 9.58, (y + 2.42) / 4.84) for x, y, z in pts],
                smooth=True,
            )
    for side in (0, n):
        for p, q in itertools.pairwise(surface):
            a, b = p[side], q[side]
            face(
                [a, b, (b[0], b[1], roof_z(b[1]) - 0.003), (a[0], a[1], roof_z(a[1]) - 0.003)],
                "Snow",
                normal=X if side else -X,
            )
    for i in range(n):
        a, b = surface[0][i : i + 2]
        face([a, b, (b[0], b[1], 3.54), (a[0], a[1], 3.54)], "Snow", normal=-Y)


def fittings():
    box(-0.117, -2.398, 2.007, 0.117, -2.17, 2.302, "Lantern", "bud")
    for h in (1.98, 2.301):
        box(-0.146, -2.446, h, 0.146, -2.154, h + 0.043, "Strap", "b")
    for s in SIGNS:
        x = s * 0.106
        box(x - 0.014, -2.416, 2.011, x + 0.014, -2.377, 2.313, "Black", "bdu")
    box(-0.032, -2.34, 2.34, 0.032, -2.16, 2.441, "Black", "bd")
    for z in (2.046, 2.277):
        box(-0.104, -2.427, z, 0.104, -2.396, z + 0.012, "Strap", "b")
    # One fixed seat and a separately fastened backrest on the right elevation.
    box(4.208, -0.6, 0.96, 4.456, 1.4, 1.257, "Trim", "l")
    for i in range(2):
        box(4.706 + i * 0.231, -0.6, 0.62, 4.929 + i * 0.231, 1.40, 0.721, "Trim")
    for y in (-0.45, 1.25):
        box(4.214, y - 0.049, 0.54, 5.092, y + 0.049, 0.628, "Joinery", "u")
        box(4.916, y - 0.07, 0, 5.06, y + 0.07, 0.636, "Joinery", "ud")
        for h in (1.021, 1.198):
            bolt((4.458, y, h), X, 0.022)


def powder():
    n = (32, 62, 88)[tier]
    front, rear = [], []
    for i in range(n + 1):
        t = i / n
        x = t * 9.34 - 4.67
        f = min(1, 8 * t, 8 * (1 - t))
        # Keep the four routes to the doors compacted. Rounded snow lips bank
        # up in the lee of the five posts and break off toward the foreground.
        lee = max(0, cos(2 * pi * (x + .045 * sin(x*7)) / 2.1)) ** 2
        h = 0.028 + (0.16 + .029 * sin(3.7*x)) * lee + .012 * sin(x*11)
        retreat = (.061 * (1 + sin(8.17*x)) + .037 * (1 + cos(17*x))) if i != n//2 else 0
        lip = -2.68228 + retreat + .11 * (1 - f)
        front.append(
            [
                (x, lip, -.012),
                (x, lip + .31 * (-2.134 - lip), f * (0.012 + 0.26 * h)),
                (x, -2.243 + .026*sin(9*x), f * (0.021 + 0.76 * h)),
                (x, -2.134, f * (0.011 + h)),
            ]
        )
        x = -4.15 + 8.3 * t
        h = f * (0.365 + 0.087 * sin(2 * x) + 0.04 * cos(7 * x))
        rear.append([(x, 1.986, 0.022 + h), (x, 2.22, 0.02 + 0.82 * h), (x, 2.49583, 0)])
    for strips, mat in [(front, "Track"), (rear, "Snow")]:
        for p, q in itertools.pairwise(strips):
            for i in range(len(p) - 1):
                pts = [p[i], q[i], q[i + 1], p[i + 1]]
                face(
                    pts,
                    mat,
                    uv=[((x + 4.67) / 9.34, (y + 2.683) / 0.55) for x, y, z in pts],
                    normal=Z,
                    smooth=True,
                )


BUILD = (framing, doors, canopy, fittings, powder)


def build(name):
    global tier, vertices, cache, faces, slots, mats, corners, flags
    tier = ["041", "041-medium", "041-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    vertices = []
    cache = {}
    faces = []
    slots = []
    mats = {}
    corners = []
    flags = []
    for fn in BUILD:
        fn()
        print(fn.__name__, sum(len(f) - 2 for f in faces))
    count = sum(len(f) - 2 for f in faces)
    assert count <= (2300, 3453, 4604)[tier], count
    lo = V(list(map(min, zip(*vertices))))
    hi = V(list(map(max, zip(*vertices))))
    print(name, lo, hi, count)
    assert (lo - V(SPEC["lo"])).length < 0.0001 and (hi - V(SPEC["hi"])).length < 0.0001
    pts = [list(v) for v in vertices]
    result = op_create_mesh(
        {
            "name": "Washhouse",
            "vertices": pts,
            "faces": faces,
            "uvs": {"Surface": corners},
            "materials": [material(key) for key in mats],
            "materialIndices": slots,
            "smooth": flags,
        }
    )
    assert not result.get("zeroAreaFaces"), result
    ob = bpy.data.objects[result["name"]]
    mesh = ob.data
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) == count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (name + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (name + ".glb")),
        export_format="GLB",
        export_image_format="AUTO",
        export_yup=True,
        export_animations=False,
    )


for arg in sys.argv[sys.argv.index("--") + 1 :]:
    build(arg)
