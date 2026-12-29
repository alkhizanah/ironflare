"""Trough, staged through MifBlender. See run.sh."""

import json
import os
import sys
from math import cos, pi, sin, sqrt, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
import itertools

from MifBlender.ops_create import op_create_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
OUT.mkdir(exist_ok=True, parents=True)
D = Path(os.environ["TMPDIR"]) / "trough_mif"
SPEC = json.loads((OUT.parent / "spec.json").read_text())["040"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
SIGNS = (-1, 1)


def material(name):
    m = bpy.data.materials.new("Trough | " + name)
    m.use_nodes = True
    t = m.node_tree
    img = t.nodes.new("ShaderNodeTexImage")
    img.location = (-420, 230)
    img.image = bpy.data.images.load(str(D / (name + ".jpg")))
    img.image.pack()
    bs = t.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = {
        "Steel": 0.55,
        "Water": 0.19,
        "Grain": 0.52,
        "Adzed": 0.56,
    }.get(name, 0.8)
    bs.inputs["Metallic"].default_value = {"Steel": 0.52, "Black": 0.44, "Rivet": 0.52}.get(
        name, 0.0
    )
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


# Tangent and normal of each stave along the continuous carved cross-section.
FRONT, REAR = -0.85, 0.92987
MID = 0.639
R = 0.338


def arc(n, r, top):
    return (
        [(-r, top)]
        + [(-r * cos(pi * i / n), MID - r * sin(pi * i / n)) for i in range(n + 1)]
        + [(r, top)]
    )


def sweep(a, b, profile, mat, inward=False, scale=1):
    n = len(profile)
    for i, ((x, z), (u, v)) in enumerate(itertools.pairwise(profile)):
        pts = [(x, a, z), (x, b, z), (u, b, v), (u, a, v)]
        normal = V((v - z, 0, x - u)) * (-1 if inward else 1)
        lo, hi = (i / (n - 1), (i + 1) / (n - 1))
        width = 0.163 if mat == "Steel" else 0.993
        face(
            pts,
            mat,
            uv=[
                (0.007, lo * 0.98 + 0.01),
                (width, lo * 0.98 + 0.01),
                (width, hi * 0.98 + 0.01),
                (0.007, hi * 0.98 + 0.01),
            ],
            normal=normal,
            smooth=True,
        )


def bowl():
    n = (8, 14, 18)[tier]
    outer = arc(n, R, 0.686)
    inner = arc(n, 0.248, 0.687)
    sweep(FRONT, REAR, outer, "Log")
    sweep(FRONT + 0.072, REAR - 0.072, inner, "Adzed", True)
    for sign in SIGNS:
        y = FRONT if sign < 0 else REAR
        j = y - 0.072 * sign
        for d, outline, normal, mat in [
            (y, outer, sign * Y, "Grain"),
            (j, inner, -sign * Y, "Adzed"),
        ]:
            pts = [(x, d, z) for x, z in outline]
            face(
                pts,
                mat,
                uv=[(0.50 + x * 0.134e1, 0.50 + (z - 0.603) * 1.34) for x, _, z in pts],
                normal=normal,
            )
        face(
            [(-0.25, y, 0.686), (0.25, y, 0.686), (0.25, j, 0.687), (-0.25, j, 0.687)],
            "Grain",
            X,
            normal=Z,
        )
        # Narrow worn lip with bevel on each side of the cut.
        profile = [(0.338, 0.686), (0.325, 0.704), (0.26, 0.704), (0.248, 0.687)]
        for i in range(3):
            x, z = profile[i]
            u, v = profile[i + 1]
            face(
                [
                    (sign * x, FRONT, z),
                    (sign * x, REAR, z),
                    (sign * u, REAR, v),
                    (sign * u, FRONT, v),
                ],
                "Wood",
                Y,
                uv=[
                    (0.005, 0.13 + i * 0.07),
                    (0.995, 0.13 + i * 0.07),
                    (0.995, 0.20 + i * 0.07),
                    (0.005, 0.20 + i * 0.07),
                ],
                normal=Z,
            )
        for y, d in [(FRONT, -1), (REAR, 1)]:
            face(
                [(x * sign, y, z) for x, z in profile],
                "Grain",
                uv=[(0.5 + sign * x * 1.34, 0.5 + (z - 0.603) * 1.34) for x, z in profile],
                normal=Y * d,
            )
    face(
        [
            (-0.182, FRONT + 0.07, 0.473),
            (-0.182, REAR - 0.07, 0.473),
            (0.182, REAR - 0.07, 0.473),
            (0.182, FRONT + 0.07, 0.473),
        ],
        "Water",
        uv=[(0, 0), (1, 0), (1, 1), (0, 1)],
        normal=Z,
    )


def sleepers():
    for cy in [-0.576, 0.606]:
        for j in (0, 1):
            m, w, a, b = [(0.355, 0.193, 0, 0.16), (0.332, 0.166, 0.16, 0.349)][j]
            c = 0.029
            path = [(-m + c, a), (m - c, a), (m, a + c), (m, b - c), (m - c, b)]
            if j:
                path += [
                    (x, MID - sqrt(0.352**2 - x**2))
                    for x in ((0.191, 0.109, 0, -0.109, -0.191) if tier else (0.191, 0, -0.191))
                ]
            path += [(-m + c, b), (-m, b - c), (-m, a + c)]
            if not tier and not j:
                path = [(-m, a), (m, a), (m, b - c), (m - c, b), (-m + c, b), (-m, b - c)]

            def end(s, z, cy=cy, w=w, a=a, b=b):
                return cy + s * (w - (0.022 if z in (a, b) else 0))

            for s in SIGNS:
                pts = [(x, end(s, z), z) for x, z in path]
                face(
                    pts,
                    "Sleeper",
                    uv=[(0.5 + x * 1.32, 0.41 + z * 1.17 + cy * 0.18) for x, _, z in pts],
                    normal=s * Y,
                )
            for i, (x, z) in enumerate(path):
                u, v = path[i - 1]
                if v == z == 0:
                    continue
                side = [
                    (x, end(-1, z), z),
                    (x, end(1, z), z),
                    (u, end(1, v), v),
                    (u, end(-1, v), v),
                ]
                face(
                    side,
                    "Sleeper",
                    uv=[
                        (0.5 + 1.86 * dy, 0.19 + z * 1.56 + cy * 0.14)
                        if abs(u - x) < 0.001
                        else (0.5 + x * 1.101, 0.5 + 0.94 * dy)
                        for x, dy, z in [(x, -w, z), (x, w, z), (u, w, v), (u, -w, v)]
                    ],
                    normal=V((z - v, 0, u - x)),
                )


def post():
    a = 0.074
    c = 0.011
    shape = [
        (-a + c, -a),
        (a - c, -a),
        (a, -a + c),
        (a, a - c),
        (a - c, a),
        (-a + c, a),
        (-a, a - c),
        (-a, -a + c),
    ]

    def section(scale, z):
        return [V((x * scale, y * scale - 0.92, z)) for x, y in shape]

    bottom, top = section(1, 0), section(1, 0.849)
    for i in range(8):
        face(
            [bottom[i - 1], bottom[i], top[i], top[i - 1]],
            "Wood",
            uv=[
                (0.005, 0.11 * i + 0.02),
                (0.005, 0.11 * i + 0.125),
                (0.995, 0.11 * i + 0.125),
                (0.995, 0.11 * i + 0.02),
            ],
        )
    face(top, "Grain", normal=Z)
    c = section(0.08 / a, 0.842)
    ring = section(0.073 / a, 0.866)
    for i in range(8):
        ring[i].z += sin(i * 13.8) * 0.009
    for i in range(8):
        face([c[i - 1], c[i], ring[i], ring[i - 1]], "Snow", smooth=True)
        face([ring[i - 1], ring[i], (0.006, -0.923, 0.90909)], "Snow", normal=Z, smooth=True)

    # Folded iron chute, with a slightly recessed, open dark throat.
    def hoop(y, z, r):
        return [
            V((u * r, y + (-0.485 * v * r if y > -0.74 else 0), z + v * r))
            for u, v in [(-1, 1), (-1, -1), (1, -1), (1, 1)]
        ]

    rows = [
        hoop(-0.858, 0.781, 0.031),
        hoop(-0.678, 0.759, 0.031),
        hoop(-0.678, 0.759, 0.025),
        hoop(-0.735, 0.765, 0.025),
    ]
    for k, (p, q) in enumerate(itertools.pairwise(rows)):
        for i in range(4):
            face([p[i - 1], q[i - 1], q[i], p[i]], "Steel" if k == 1 else "Black")
    face(rows[-1], "Black", normal=Y)


def collars():
    n = (8, 14, 18)[tier]
    for j, cy in enumerate([-0.623, 0.686]):
        r = 0.352
        out = arc(n, r, 0.707)
        inside = arc(n, 0.329, 0.672)
        a, b = cy - 0.044, cy + 0.044
        sweep(a, b, out, "Steel")
        for s in SIGNS:
            y = cy + s * 0.044
            for i in range(1, len(out)):
                if not tier and i in (4, 5, 6, 7):
                    continue
                face(
                    [(p[0], y, p[1]) for p in [inside[i - 1], out[i - 1], out[i], inside[i]]],
                    "Steel",
                    normal=Y * s,
                )
            face(
                [
                    (s * x, y, z)
                    for x, y, z in [
                        (0.352, a, 0.707),
                        (0.352, b, 0.707),
                        (0.308, b, 0.707),
                        (0.308, a, 0.707),
                    ]
                ],
                "Steel",
                normal=Z,
            )
            for th in [0.015, 0.311, 0.651]:
                angle = th * n / pi
                f = int(angle)
                x0, z0 = out[f + 1]
                x1, z1 = out[f + 2]
                p = V((-s * (x0 + (x1 - x0) * (angle - f)), cy, z0 + (z1 - z0) * (angle - f)))
                normal = V((s * cos(th), 0, -sin(th)))
                upright = V((s * sin(th), 0, cos(th)))
                count = (5, 7, 10)[tier]
                circle = [
                    p
                    + 0.016 * (Y * cos(i * tau / count) + upright * sin(i * tau / count))
                    - 0.002 * normal
                    for i in range(count)
                ]
                tip = p + 0.013 * normal
                if th == 0.015:
                    tip.x = s * 0.365
                for i in range(count):
                    face([circle[i - 1], circle[i], tip], "Rivet", normal=normal, smooth=True)


def remnant():
    for sign, pairs in [
        (-1, [(-0.765, -0.294), (0.216, 0.787)]),
        (1, [(-0.732, -0.163), (0.211, 0.881)]),
    ]:
        for k, (a, b) in enumerate(pairs):
            n = (3, 6, 14)[tier]
            strips = []
            for i in range(n + 1):
                t = i / n
                y = a + (b - a) * t
                w = 0.032 * (0.96 + 0.16 * sin(y * 45)) * min(1, 0.49 + t * 7, 0.54 + (1 - t) * 6)
                h = 0.020 * (1 + 0.23 * sin(57 * y)) * min(1, 0.19 + t * 5, 0.17 + (1 - t) * 7)
                center = sign * 0.292 + 0.008 * sin(y * 21)
                strips.append(
                    [(center - w, y, 0.703), (center, y, 0.704 + h), (center + w, y, 0.703)]
                )
            for p, q in itertools.pairwise(strips):
                for i in range(2):
                    face([p[i], p[i + 1], q[i + 1], q[i]], "Snow", normal=Z, smooth=True)


BUILD = (bowl, sleepers, post, collars, remnant)


def build(name):
    global tier, vertices, cache, faces, slots, mats, corners, flags
    tier = ["040", "040-medium", "040-high"].index(name)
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
    assert count <= SPEC["cap"] * (2 + tier) // 2, count
    lo = V(list(map(min, zip(*vertices))))
    hi = V(list(map(max, zip(*vertices))))
    print(name, lo, hi, count)
    assert (lo - V(SPEC["lo"])).length < 0.0001 and (hi - V(SPEC["hi"])).length < 0.0001
    pts = [list(v) for v in vertices]
    result = op_create_mesh(
        {
            "name": "Trough",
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
