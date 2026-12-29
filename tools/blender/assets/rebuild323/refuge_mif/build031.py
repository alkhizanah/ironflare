"""MifBlender construction of the ski refuge station and its winter detailing."""

import itertools
import json
import sys
from math import cos, sin, tau
from pathlib import Path
from random import Random

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_clean_mesh, op_mesh_quality

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
TMP = Path("/home/siduck/ssd/tmp/refuge_mif_031")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["031"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def material(name):
    m = bpy.data.materials.new("High pass | " + name)
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = {
        "Iron": 0.51,
        "Zinc": 0.635,
        "Ice": 0.215,
        "Glass": 0.289,
        "Snow": 0.775,
    }.get(name, 0.828)
    bs.inputs["Specular IOR Level"].default_value = (
        0.214 if name in ("Glass", "Ice", "Zinc") else 0.114
    )
    image = tree.nodes.new("ShaderNodeTexImage")
    image.location = (-385, 250)
    image.image = bpy.data.images.load(str(TMP / (name + ".jpg")))
    image.image.pack()
    tree.links.new(image.outputs[0], bs.inputs["Base Color"])
    if name == "Snow":
        tree.links.new(image.outputs[0], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = 0.33
    return m.name


def idx(p):
    key = tuple(p)
    if key not in refs:
        refs[key] = len(verts)
        verts.append(key)
    return refs[key]


def poly(points, mat, grain=X, uv=None, smooth=False):
    if uv is None:
        normal = (points[1] - points[0]).cross(points[2] - points[0]).normalized()
        if abs(normal.dot(grain)) > 0.996:
            grain = Y if abs(normal.y) < 0.88 else Z
        across = normal.cross(grain).normalized()
        along = across.cross(normal)
        a = [p.dot(along) for p in points]
        b = [p.dot(across) for p in points]
        # Scale the strips in metres and choose a stable offset per piece.
        seed = Random(
            10000 + round(points[0].x * 331 + points[0].y * 229 + points[0].z * 619)
        )
        su, sv = {
            "Snow": (2.5, 2.5),
            "Granite": (2.386, 1.514),
            "Zinc": (0.9, 0.576),
            "Iron": (0.67, 0.9),
            "Larch": (2.55, 0.6),
            "Trim": (2.1, 0.65),
            "Fascia": (3.35, 0.55),
        }.get(mat, (3.084, 0.963))
        if mat == "Snow" and abs(normal.z) > 0.72:
            uv = [(0.5 + 0.118 * p.x, 0.5 + 0.105 * p.y + 0.007 * p.z) for p in points]
        else:

            def unit(q, scale):
                start = min(q)
                step = min(1 / scale, 0.98 / max(1e-6, max(q) - start))
                offset = seed.uniform(0.005, 0.995 - (max(q) - start) * step)
                return [offset + (v - start) * step for v in q]

            uv = list(zip(unit(a, su), unit(b, sv)))
            if mat == "Granite":
                if seed.choice([0, 1]):
                    uv = [(1 - u, v) for u, v in uv]
                if seed.choice([0, 1]):
                    uv = [(u, 1 - v) for u, v in uv]
    faces.append([idx(p) for p in points])
    mats.append(names.setdefault(mat, len(names)))
    uvs.append(uv)
    shading.append(smooth)


def point(side, u, v, z):
    return AX[side] * u + OUTWARD[side] * v + Z * z


AX = (X, Y, -X, -Y)
OUTWARD = (-Y, X, Y, -X)


def block(s, l, r, b, f, z0, z1, m, show="FBDRUL", end=None, grain=None):
    # Projection in the local plane of this wall, f is the outboard face.
    if grain is None:
        grain = max(
            ((r - l, AX[s]), (z1 - z0, Z), (f - b, OUTWARD[s])),
            key=lambda pair: pair[0],
        )[1]

    def rectangle(v):
        return [point(s, u, v, z) for u, z in ((l, z0), (r, z0), (r, z1), (l, z1))]

    out, back = rectangle(f), rectangle(b)
    if "F" in show:
        poly(out, end or m, grain)
    if "B" in show:
        poly(back[::-1], m, grain)
    for i, key in enumerate("DRUL"):
        j = (i + 1) % 4
        if key in show:
            poly([back[i], back[j], out[j], out[i]], m, grain)


def pipe(a, b, r, n, material, tip=None):
    axis = (b - a).normalized()
    e = axis.orthogonal().normalized()
    f = axis.cross(e)

    def ring(p, radius):
        return [
            p + radius * (e * cos(tau * j / n) + f * sin(tau * j / n)) for j in range(n)
        ]

    bottom = ring(a, r)
    top = ring(b, r if tip is None else tip)
    for j in range(n):
        poly(
            [bottom[j - 1], bottom[j], b]
            if tip == 0
            else [bottom[j - 1], bottom[j], top[j], top[j - 1]],
            material,
            axis,
            smooth=True,
        )
    if tip != 0:
        poly(top, material, axis)


def join(a, b, mat, grain=X, smooth=False):
    for k in range(len(a)):
        poly([a[k - 1], a[k], b[k], b[k - 1]], mat, grain, smooth=smooth)


def base():
    # The buried footing ends inside the irregular courses. The front return
    # stops at each jamb so it cannot protrude through the closed door.
    block(0, -2.82, 2.82, -2.82, 2.82, -0.99991, 1.014, "Mortar")
    for s in range(4):
        rnd = Random(119 + s)
        for j in range(2):
            n = 6 + j
            joints = (
                [-2.918]
                + [
                    -2.918 + k * 5.836 / n + rnd.uniform(-0.112, 0.112)
                    for k in range(1, n)
                ]
                + [2.918]
            )
            if s == 0:
                joints = [x for x in joints if x < -0.563 or x > 1.604] + [
                    -0.185,
                    1.226,
                ]
                joints.sort()
            for l, r in itertools.pairwise(joints):
                if s == 0 and l == -0.185:
                    continue
                bottom, top = 0.51 * j - 0.008, 0.51 * j + 0.497
                depth = rnd.uniform(2.927, 2.987)

                def face(adjust, v, l=l, r=r, top=top, bottom=bottom, s=s):
                    return [
                        point(s, xx, v, yy)
                        for xx, yy in [
                            (l + adjust, bottom + adjust),
                            (r - adjust, bottom + adjust),
                            (r - adjust, top - adjust),
                            (l + adjust, top - adjust),
                        ]
                    ]

                back = face(0.001, 2.782)
                ring = face(0.033, depth)
                for p in ring:
                    p.z += rnd.uniform(-0.018, 0.017)
                    p += AX[s] * rnd.uniform(-0.015, 0.02)
                if tier == 2 or (tier and s == 0):
                    mid = face(0.015, depth - 0.038)
                    join(back, mid, "Granite", AX[s])
                    back = mid
                join(back, ring, "Granite", AX[s])
                poly(ring, "Granite", AX[s])


def panel(s, l, r, b, t, v, mat, window=0, vertical=False):
    pts = [point(s, u, v, z) for u, z in [(l, b), (r, b), (r, t), (l, t)]]
    if vertical:
        uv = [(0.086 + (p.z - 1) * 0.224, (p.dot(AX[s]) + 3.2) / 6.4) for p in pts]
    else:
        uv = [
            (0.5 + p.dot(AX[s]) * 0.157, (p.z + 0.098 + window * 0.43) * 0.207)
            for p in pts
        ]
    poly(pts, mat, uv=uv)


def roofz(x):
    return 4.971 - abs(x) * 0.552


def walls():
    for s in (0, 2):
        # Gable planks are sawn to meet the actual roof soffit.
        floor = 3.218 if s == 0 else 2.923
        for a, b in ((-2.827, 0), (0, 2.827)):
            pts = [
                point(s, a, 2.826, floor),
                point(s, b, 2.826, floor),
                point(s, b, 2.826, roofz(b) - 0.147),
                point(s, a, 2.826, roofz(a) - 0.147),
            ]
            poly(
                pts,
                "Gable",
                uv=[
                    (0.086 + (p.z - 1) * 0.224, (p.dot(AX[s]) + 3.2) / 6.4) for p in pts
                ],
            )
        if s == 0:
            panel(0, -2.828, -0.205, 0.985, floor, 2.826, "Gable", vertical=True)
            panel(0, 1.248, 2.828, 0.985, floor, 2.826, "Gable", vertical=True)
            panel(0, -0.254, 1.289, 0.188, floor, 2.817, "Siding")
        else:
            panel(2, -2.829, 2.829, 0.986, floor, 2.821, "Siding", 0.66)
    for s in range(4):
        block(s, 2.6, 2.901, 2.599, 2.902, 0.991, 3.234, "Larch", "FRBL")
        for x in (-2.12, -1.365, -0.542, 1.594, 2.314) if not s else ():
            block(
                s,
                x - 0.052,
                x + 0.052,
                2.789,
                2.911,
                0.984,
                roofz(x) - 0.218,
                "Fascia",
                "FLR",
            )
    for s, x in ((1, -0.9), (3, 0.3)):
        l, r = x - 0.5, x + 0.5
        for a, b, lo, hi in [
            (-2.82, l, 0.986, 3.31),
            (r, 2.82, 0.986, 3.31),
            (l, r, 0.986, 1.7),
            (l, r, 2.56, 3.31),
        ]:
            panel(s, a, b, lo, hi, 2.838, "Siding", s * 0.635)
        pts = [
            point(s, a, 2.755, z) for a, z in [(l, 1.7), (r, 1.7), (r, 2.56), (l, 2.56)]
        ]
        poly(
            pts, "Glass", uv=[(0.07, 0.03), (0.92, 0.03), (0.92, 0.966), (0.07, 0.966)]
        )
        for u in (l, r):
            block(s, u - 0.062, u + 0.062, 2.746, 2.958, 1.665, 2.588, "Trim", "FLR")
        for z in (1.645, 2.611):
            block(
                s,
                l - 0.159,
                r + 0.159,
                2.749,
                3.048,
                z - 0.072,
                z + 0.072,
                "Larch",
                "FUDRL",
            )
        block(s, x - 0.022, x + 0.022, 2.745, 2.819, 1.69, 2.563, "Trim", "FLR")
        block(s, l, r, 2.746, 2.825, 2.11, 2.153, "Trim", "FUD")
        if tier:
            for u in (l + 0.079, r - 0.079):
                block(
                    s, u - 0.021, u + 0.021, 2.751, 2.884, 1.68, 2.601, "Larch", "FLR"
                )
            block(s, l - 0.134, r + 0.134, 2.815, 3.017, 1.536, 1.593, "Trim", "FLRD")


def entry():
    # Dark portal and fitted vertical leaf.
    pts = [
        point(0, x, 2.885, z)
        for x, z in [(-0.047, 0.218), (1.087, 0.218), (1.087, 2.62), (-0.047, 2.62)]
    ]
    poly(
        pts, "Door", uv=[(0.003, 0.067), (0.003, 0.665), (0.941, 0.665), (0.941, 0.067)]
    )
    for x in (-0.071, 1.111):
        block(0, x - 0.065, x + 0.065, 2.786, 2.991, 0.219, 2.624, "Larch", "FLR")
    for z in (0.716, 2.031):
        block(0, 0.039, 1.001, 2.864, 2.954, z - 0.063, z + 0.061, "Trim", "FUDRL")
        if tier:
            for x in (0.104, 0.926):
                pipe(point(0, x, 2.945, z), point(0, x, 2.972, z), 0.025, 5, "Iron")
    for z, h in [(2.67, 0.164), (3.006, 0.235)]:
        block(
            0, -0.201, 1.241, 2.798, 2.991, z - h * 0.5, z + h * 0.5, "Larch", "FRLUD"
        )
    block(0, 0.837, 0.934, 2.863, 2.94, 1.277, 1.524, "Iron", "FLRUD")
    pipe(point(0, 0.883, 2.923, 1.408), point(0, 0.883, 3.005, 1.408), 0.041, 6, "Iron")
    block(0, -0.157, 1.203, 2.769, 3.38, -0.017, 0.218, "Granite", "FRLU")
    if tier:
        block(0, -0.124, 1.17, 2.796, 3.351, 0.204, 0.249, "Granite", "FRLU")
    block(0, -2.346, -0.861, 2.79, 2.973, 1.002, 1.172, "Larch", "FRLUD")
    block(0, -2.313, -0.84, 2.972, 3.342, 0.527, 0.638, "Larch", "FBRLUD")
    for x in (-2.146, -1.018):
        block(0, x - 0.079, x + 0.079, 3.046, 3.27, -0.014, 0.552, "Trim", "FRLB")
    if tier:
        block(0, -2.274, -0.887, 3.176, 3.279, 0.456, 0.533, "Trim", "FLRUD")
    bank(0, -1.924, 2.987, 0.333, 0.313, 0.742, (4, 6, 8)[tier], 0.632)


def roof():
    # Underboarding, projecting purlins and the two deep verge pieces.
    extent = 4.01207
    n = (7, 9, 11)[tier]
    for x in (-3.368, -1.989, -0.837, 0, 0.837, 1.989, 3.368):
        z = roofz(x) - 0.335
        r = 0.132 if not x else 0.111
        rings = []
        for y in (-3.72003, 3.72003):
            rings.append(
                [
                    V((x + r * cos(tau * j / n), y, z - r * sin(tau * j / n)))
                    for j in range(n)
                ]
            )
        join(*rings, "Trim", Y)
        for k, ring in enumerate(rings):
            ps = ring if k else ring[::-1]
            poly(
                ps,
                "Heart",
                uv=[
                    (0.5 + 0.46 * (p.x - x) / r, 0.5 + 0.46 * (p.z - z) / r) for p in ps
                ],
            )
    for l, r in ((-extent, 0), (0, extent)):

        def border(y, l=l, r=r):
            return [
                V((x, y, roofz(x) - d))
                for x, d in [(l, 0.231), (r, 0.231), (r, 0), (l, 0)]
            ]

        a, b = border(-3.632), border(3.632)
        poly(a, "Fascia")
        poly(b[::-1], "Fascia")
        for i in range(4):
            if i == (0 if l == 0 else 2):
                continue
            poly([b[i - 1], b[i], a[i], a[i - 1]], "Fascia")
        if tier:
            for edge in (-1, 1):
                left = border(3.63 * edge)
                right = border(3.676 * edge)
                for g in [left, right]:
                    for k, p in enumerate(g):
                        p.z += 0.023 if k in (0, 1) else -0.164
                poly(right if edge < 0 else right[::-1], "Trim")
                low, high = (left, right) if edge < 0 else (right, left)
                for i in range(4):
                    if i == (0 if l == 0 else 2):
                        continue
                    poly([low[i - 1], low[i], high[i], high[i - 1]], "Trim")
    # A common ridge grid keeps the snow continuous at the peak.
    nx, ny = ((3, 7), (6, 9), (7, 12))[tier]
    grid = []
    for k in range(-nx, nx + 1):
        x = (1 if k >= 0 else -1) * 3.99 * (abs(k) / nx) ** 0.853
        row = []
        for j in range(ny + 1):
            y = -3.66 + 7.32 * j / ny
            px = x + 0.012 * cos(k * 9 + j * 5)
            py = y + 0.024 * sin(k * 4 + j * 6.7)
            d = 0.232 + 0.042 * sin(3.2 * px + py) + 0.032 * cos(6 * py - 3 * px)
            if k == 0:
                d += 0.057
            if abs(k) == nx:
                d -= 0.125
            if j in (0, ny):
                d -= 0.039
            row.append(V((px, py, roofz(px) + max(0.051, d))))
        grid.append(row)
    for a, b in itertools.pairwise(grid):
        for j in range(ny):
            poly([a[j], b[j], b[j + 1], a[j + 1]], "Snow", smooth=True)
    ring = (
        [row[0] for row in grid]
        + grid[-1][1:]
        + [row[-1] for row in grid[-2::-1]]
        + grid[0][-2:0:-1]
    )
    hem = [V((p.x * 0.992, p.y * 0.984, roofz(p.x) - 0.014)) for p in ring]
    join(hem, ring, "Snow", smooth=True)


def flue():
    # The metal boot follows the roof angle, unlike the vertical pipe and hat.
    x, y = 1.25, 0.55
    n = (8, 11, 14)[tier]

    def band(r, h, fall):
        return [
            V(
                (
                    x + r * cos(tau * i / n),
                    y + r * sin(tau * i / n),
                    h - fall * r * cos(tau * i / n),
                )
            )
            for i in range(n)
        ]

    rings = [
        band(0.482, 4.401, 0.552),
        band(0.445, 4.693, 0.482),
        band(0.177, 4.781, 0.142),
    ]
    if tier:
        rings[1:2] = [
            band(0.441, 4.65, 0.482),
            band(0.469, 4.661, 0.482),
            band(0.461, 4.696, 0.482),
        ]
    for a, b in itertools.pairwise(rings):
        join(a, b, "Zinc")
    join(rings[-1], band(0.15, 4.846, 0), "Iron")
    if not tier:
        join(band(0.451, 4.644, 0.482), band(0.456, 4.681, 0.482), "Iron")
    else:
        join(band(0.177, 4.821, 0), band(0.179, 4.859, 0), "Iron")
    pipe(V((x, y, 4.532)), V((x, y, 5.604)), 0.145, n, "Iron")
    if tier:
        pipe(V((x, y, 5.522)), V((x, y, 5.569)), 0.156, n, "Iron")
    for side in (-1, 1):
        p = V((x + side * 0.105, y, 5.59))
        pipe(p, p + 0.12 * Z, 0.017, 4, "Iron")
    pipe(V((x, y, 5.688)), V((x, y, 5.73)), 0.232, n, "Iron", 0.217)


def bank(s, x, wall, rx, depth, h, n, floor=-0.024):
    # Every row reaches a common tapered toe, just below the ground plane.
    steps = (2, 3, 4)[tier]
    grid = []
    for k in range(n + 1):
        t = 2 * k / n - 1
        u = x + rx * t
        falloff = max(0, 1 - abs(t) ** 1.56)
        amp = (0.918 + 0.121 * sin(t * 5 + 0.72) + 0.04 * cos(t * 12 + 1)) * falloff
        row = []
        for j in range(steps + 1):
            w = j / steps
            d = depth * (0.19 + 0.86 * falloff**0.55) * (0.955 + 0.039 * cos(13 * t))
            p = point(
                s, u, wall + w * d, floor + (h - floor) * amp * (1 - w**1.39) ** 1.68
            )
            row.append(p)
        grid.append(row)
    for a, b in itertools.pairwise(grid):
        for j in range(steps):
            poly([a[j + 1], b[j + 1], b[j], a[j]], "Snow", smooth=True)


def drifts():
    bank(1, 0.878, 2.906, 1.93, 1.035, 0.963, (8, 13, 17)[tier])
    bank(2, 0.36, 2.91, 1.993, 0.74, 0.789, (7, 10, 15)[tier])


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["031", "031-medium", "031-high"].index(key)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    for part in [base, walls, entry, roof, flue, drifts]:
        part()
        print(part.__name__, sum(len(f) - 2 for f in faces), flush=True)
    cap = int(SPEC["cap"] * (1 + tier * 0.5))
    count = sum(len(f) - 2 for f in faces)
    print("TRIS", key, count, "CAP", cap, flush=True)
    assert count <= cap
    points = [list(p) for p in verts]
    for k in range(3):
        assert abs(min(p[k] for p in points) - SPEC["lo"][k]) < 0.0001
        assert abs(max(p[k] for p in points) - SPEC["hi"][k]) < 0.0001
    response = op_create_mesh(
        {
            "name": "Alpine | Mountain refuge 031",
            "vertices": points,
            "faces": faces,
            "uvs": {"Refuge joinery": uvs},
            "materials": [material(n) for n in names],
            "materialIndices": mats,
            "smooth": False,
        }
    )
    assert not response.get("zeroAreaFaces"), response
    ob = bpy.data.objects[response["name"]]
    me = ob.data
    for f, smooth in zip(me.polygons, shading):
        f.use_smooth = smooth
    me.update()
    op_clean_mesh({"object": ob.name, "triangulate": "ngons"})
    me.update()
    me.calc_loop_triangles()
    assert (
        len(me.loop_triangles) == count and min(f.area for f in me.loop_triangles) > 0
    )
    assert len(bpy.context.scene.objects) == 1 and all(
        img.packed_file for img in bpy.data.images if img.source == "FILE"
    )
    result = op_mesh_quality({"object": ob.name, "gameReady": {"triangleBudget": cap}})
    print(
        "MIF CHECK",
        result["gameReady"]["verdict"],
        [q["check"] for q in result["gameReady"]["reasons"]],
        flush=True,
    )
    if not result["gameReady"]["pass"]:
        print(result["checks"]["windingFlippedEdges"], flush=True)
        print(result["gameReady"]["reasons"], flush=True)
    assert result["gameReady"]["pass"], result["gameReady"]["reasons"]
    (TMP / (key + "-quality.json")).write_text(
        json.dumps(result, indent=1, default=str)
    )
    print("READBACK", ob.name, count, result.get("concerns"), flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (key + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (key + ".glb")),
        export_format="GLB",
        export_image_format="AUTO",
        export_yup=True,
        export_animations=False,
    )


for key in sys.argv[sys.argv.index("--") + 1 :]:
    build(key)
