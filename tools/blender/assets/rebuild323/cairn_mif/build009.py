"""Build the three packed 009 cairn tiers via MifBlender. Run paint009.py first."""

from math import cos, sin, tau
from mathutils.geometry import intersect_ray_tri
from mathutils import Vector as V
from pathlib import Path
from random import Random
import bpy, json, sys

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_mesh_quality, op_clean_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
TMP = Path("/home/siduck/ssd/tmp/cairn_mif_009")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["009"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def material(name):
    m = bpy.data.materials.new("Pass marker | " + name)
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.79 if name == "Snow" else 0.853
    bs.inputs["Specular IOR Level"].default_value = 0.22
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.location = (-425, 227)
    tex.image = bpy.data.images.load(str(TMP / (name + ".jpg")))
    tex.image.pack()
    tree.links.new(tex.outputs[0], bs.inputs["Base Color"])
    return m.name


def idx(p):
    key = tuple(round(x, 6) for x in p)
    if key not in refs:
        refs[key] = len(verts)
        verts.append(key)
    return refs[key]


def poly(points, m, axis=Z, uv=None, smooth=False):
    if uv is None:
        n = (points[1] - points[0]).cross(points[2] - points[0]).normalized()
        if abs(n.dot(axis)) > 0.999:
            axis = X if abs(n.x) < 0.95 else Y
        a = axis.cross(n).normalized()
        b = n.cross(a)
        su, sv = (0.48, 0.48) if m == "Snow" else (0.89, 0.89)
        uv = [(0.21 + p.dot(a) / su, 0.37 + p.dot(b) / sv) for p in points]
    faces.append([idx(p) for p in points])
    uvs.append(uv)
    mats.append(names.setdefault(m, len(names)))
    shading.append(smooth)


# Hand traced fracture outlines in centimetres, appending a point on a slab's chipped edge
# at higher levels of detail. Angled bearing planes are shared by adjacent courses.
BEDS = [
    (-0.011, 0, 0),
    (0.182, 0.042, 0.044),
    (0.36, 0.118, -0.045),
    (0.547, -0.075, 0.048),
    (0.669, 0.07, -0.064),
    (0.858, -0.097, 0.058),
    (1.001, 0.084, 0.023),
    (1.142, 0.072, 0.042),
]
PLANS = [
    [(-47, -17), (-27, -43), (6, -45), (42, -29), (48, 14), (23, 43), (-29, 40), (-49, 21)],
    [(-44, -8), (-27, -31), (12, -36), (31, -20), (27, 18), (2, 31), (-37, 26)],
    [(-37, -12), (-21, -36), (8, -35), (36, -18), (38, 10), (21, 24), (-24, 22)],
    [(-38, -18), (-29, -30), (-2, -27), (26, -16), (27, 15), (8, 28), (-22, 21)],
    [(-26, -20), (-13, -30), (21, -22), (32, -5), (20, 16), (-7, 26), (-23, 14)],
    [(-24, -10), (-16, -22), (14, -18), (23, -3), (16, 16), (-8, 20), (-25, 9)],
    [(-16, -11), (-5, -20), (17, -15), (29, 1), (19, 14), (-6, 18), (-18, 7)],
]


def bed(i, p):
    h, a, b = BEDS[i]
    return h + a * p.x + b * p.y


def block(i):
    outline = [V((x * 0.01, y * 0.01, 0)) for x, y in PLANS[i]]
    center = sum(outline, V()) / len(outline)
    focus = center + V((0.014 * (-1) ** i, -0.011, 0))
    # Each corner has a separately chosen bevel and a shear at the two fracture breaks.
    rows = []
    for j, p in enumerate(outline):
        g = Random(937 * i + 71 * j + 105)
        inward = (center - p).normalized()
        side = Z.cross(inward)
        span = bed(i + 1, p) - bed(i, p)
        cuts = [
            (g.uniform(0.108, 0.277), 0.007 if i else 0),
            (g.uniform(-0.024, 0.039), span * g.uniform(0.10, 0.4)),
            (g.uniform(-0.038, 0.044), span * g.uniform(0.53, 0.88)),
            (g.uniform(0.08, 0.219), span - 0.007),
        ]
        row = []
        for k, (shrink, h) in enumerate(cuts):
            v = p + (center - p) * shrink + side * g.uniform(-0.036, 0.036)
            if k == 0:
                z = bed(i, v) + (g.uniform(0.002, 0.012) if i else 0)
            elif k == 3:
                z = bed(i + 1, v) - g.uniform(0.003, 0.017)
            else:
                z = bed(i, v) + (bed(i + 1, v) - bed(i, v)) * h / span
            row.append(v + Z * z)
        rows.append(row)
    shape = []
    for j, a in enumerate(rows):
        b = rows[(j + 1) % len(rows)]
        shape.append(a)
        if (j * 3 + i * 2) % len(rows) < [0, 2, 4][tier]:
            # A chipped diagonal reappears consistently in the medium and high mesh.
            g = Random(7553 + i * 413 + j)
            t = g.uniform(0.3, 0.71)
            impact = V((center.x - a[1].x, center.y - a[1].y, 0)).normalized()
            e = g.choice([1, 2])
            shape.append(
                [
                    u.lerp(v, t)
                    + impact * (g.uniform(0.03, 0.059) if k == e else g.uniform(-0.014, 0.012))
                    + Z * (g.uniform(-0.014, 0.014) if k in (1, 2) else 0)
                    for k, (u, v) in enumerate(zip(a, b))
                ]
            )
    dist = [0]
    for j, r in enumerate(shape):
        dist.append(dist[-1] + (r[1] - shape[(j + 1) % len(shape)][1]).length)
    origin = focus + Z * (bed(i, focus) - (0.014 if i else 0))
    top = focus + Z * (bed(i + 1, focus) + 0.008)
    tri = []
    for j, a in enumerate(shape):
        b = shape[(j + 1) % len(shape)]
        poly([origin, b[0], a[0]], "Feldspar")
        poly([top, a[-1], b[-1]], "Feldspar")
        tri.append([top, a[-1], b[-1]])

        def tex(k, point, j):
            t = (point.z - bed(i, point)) / (bed(i + 1, point) - bed(i, point))
            t = 0.28 * max(0.036, min(0.964, t)) + 0.72 * [0.038, 0.267, 0.716, 0.964][k]
            return (0.003 + 0.994 * dist[j] / dist[-1], (6 - i + t) / 7)

        for k in range(3):
            points = [a[k], b[k], b[k + 1], a[k + 1]]
            uv = [
                tex(k, a[k], j),
                tex(k, b[k], j + 1),
                tex(k + 1, b[k + 1], j + 1),
                tex(k + 1, a[k + 1], j),
            ]
            inds = (
                ((0, 1, 2), (0, 2, 3))
                if (points[0] - points[2]).length < (points[1] - points[3]).length
                else ((0, 1, 3), (1, 2, 3))
            )
            for ids in inds:
                face = [points[s] for s in ids]
                poly(face, "Granite", uv=[uv[s] for s in ids])
                tri.append(face)
    return tri


def shard(center, extent, angle, n, seed):
    g = Random(seed)
    a, b, c = extent
    u = X * cos(angle) + Y * sin(angle)
    v = Z.cross(u)
    top = center + u * a * 0.14 + Z * c
    bottom = center - u * a * 0.32 - Z * c
    row = []
    for j in range(n):
        s = tau * j / n
        row.append(
            center
            + (u * a * cos(s) + v * b * sin(s)) * g.uniform(0.81, 1.14)
            + Z * (c * g.uniform(-0.57, 0.42))
        )
    for i, p in enumerate(row):
        poly([bottom, p, row[i - 1]], "Feldspar")
        poly([top, row[i - 1], p], "Feldspar")


def snow(layer, points, peak, depth, seed, wide=False):
    g = Random(seed)

    def project(p):
        if layer < 0:
            return -0.006
        hits = [intersect_ray_tri(a, b, c, -Z, p + Z * 2, True) for a, b, c in rockfaces[layer]]
        return max((q.z for q in hits if q is not None), default=-2.0)

    def seat(p, drop):
        # Keep every snow rim embedded in its rock, even where the chip removes the shelf.
        if layer < 0:
            return p
        anchor = sum([V((x * 0.01, y * 0.01, 0)) for x, y in PLANS[layer]], V()) / len(PLANS[layer])
        for k in range(44):
            q = p.lerp(anchor, k * 0.019)
            if project(q) > bed(layer + 1, q) - drop:
                return q
        return anchor

    center = seat(V((peak[0] * 0.01, peak[1] * 0.01, 0)), 0.021)
    crest = center + Z * (project(center) + depth)
    outline = []
    points = [V((x * 0.01, y * 0.01, 0)) for x, y in points]
    for j, p in enumerate(points):
        outline.append(p)
        if (tier == 2 and j % 2 == 0) or (tier and wide):
            q = points[(j + 1) % len(points)]
            outline.append(
                p.lerp(q, g.uniform(0.37, 0.72)) + (p - center).normalized() * g.uniform(-0.009, 0.012)
            )
    rows = []
    for j, p in enumerate(outline):
        p = seat(p, 0.062 if wide else 0.037)
        z = project(p)
        towards = seat(
            p.lerp(center, g.uniform(0.28, 0.47) if layer < 0 else g.uniform(0.105, 0.21)), 0.025
        )
        z2 = max(project(towards), z)
        tip = p + Z * (z - (0.014 if layer >= 0 else 0.006))
        rim = towards + Z * (z2 + depth * g.uniform(0.635, 0.88))
        row = [tip, rim]
        if wide and tier:
            mid = seat(p.lerp(center, g.uniform(0.5, 0.69)), 0.016)
            row.append(mid + Z * (max(project(mid), z2) + depth * g.uniform(0.74, 1)))
        rows.append(row)
    for j, b in enumerate(rows):
        a = rows[j - 1]
        ua = 0.01 + 0.98 * ((j - 1) % len(rows)) / len(rows)
        ub = ua + 0.98 / len(rows)
        v = [0.026, 0.583, 0.822]
        for k in range(len(b) - 1):
            poly(
                [a[k], b[k], b[k + 1], a[k + 1]],
                "Snow",
                uv=[(ua, v[k]), (ub, v[k]), (ub, v[k + 1]), (ua, v[k + 1])],
                smooth=True,
            )
        poly(
            [a[-1], b[-1], crest],
            "Snow",
            uv=[(ua, v[len(b) - 1]), (ub, v[len(b) - 1]), ((ua + ub) * 0.5, 0.99)],
            smooth=True,
        )


def cairn():
    global rockfaces
    rockfaces = [block(i) for i in range(len(PLANS))]
    # Small load-bearing chocks and two fragments shed by the chipped foundation.
    shard(V((0.288, -0.222, 0.218)), (0.103, 0.092, 0.068), 0.7, 6 + tier, 87)
    shard(V((-0.228, 0.215, 0.342)), (0.083, 0.073, 0.059), -0.34, 6 + tier, 898)
    shard(V((0.378, -0.334, 0.042)), (0.079, 0.06, 0.053), 0.14, 5 + tier, 11)
    if tier:
        shard(V((-0.397, -0.262, 0.032)), (0.083, 0.057, 0.043), -0.71, 5 + tier, 19)
    snow(
        6,
        [
            (-17, -7),
            (-15, -13),
            (-5, -21),
            (2, -17),
            (7, -13),
            (4, -6),
            (12, -4),
            (10, 2),
            (20, 8),
            (10, 15),
            (-6, 16),
            (-16, 12),
            (-18, 4),
        ],
        (-3, 1),
        0.061,
        613,
        True,
    )
    snow(0, [(-4, -42), (5, -45), (14, -39), (21, -36), (13, -32), (4, -33)], (8, -37), 0.026, 659)
    snow(1, [(16, 23), (26, 16), (31, 13), (29, 23), (16, 28)], (23, 21), 0.024, 374)
    snow(
        2, [(-25, -30), (-18, -37), (-11, -34), (-3, -33), (-14, -26), (-21, -24)], (-17, -30), 0.029, 485
    )
    snow(3, [(-36, -16), (-28, -27), (-19, -23), (-19, -16), (-28, -12)], (-27, -18), 0.024, 105)
    snow(
        -1, [(-50, -20), (-41, -33), (-35, -33), (-30, -26), (-38, -16), (-47, -15)], (-41, -24), 0.064, 9
    )
    if tier:
        snow(4, [(9, -24), (19, -21), (23, -15), (17, -13), (9, -17)], (16, -18), 0.019, 93)
        snow(-1, [(12, 36), (27, 33), (33, 40), (26, 45), (16, 45), (11, 42)], (22, 40), 0.065, 712)
        shard(V((0.236, 0.056, 0.676)), (0.077, 0.074, 0.047), 0.37, 6 + tier, 21)
    if tier == 2:
        snow(5, [(-24, 4), (-20, -6), (-16, -4), (-13, 4), (-19, 11)], (-18, 2), 0.018, 918)
        snow(6, [(8, -9), (12, -14), (17, -10), (18, -5), (14, -6)], (14, -9), 0.016, 812)
        snow(-1, [(25, -40), (34, -39), (38, -32), (30, -31), (23, -35)], (31, -35), 0.046, 104)
        shard(V((0.315, -0.342, 0.015)), (0.059, 0.046, 0.026), 0.6, 7, 97)
        shard(V((-0.41, 0.303, 0.042)), (0.091, 0.079, 0.051), 0.65, 8, 13)


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading, F
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["009", "009-medium", "009-high"].index(key)
    F = Random(733)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    cairn()
    cap = int(SPEC["cap"] * (1 + tier * 0.5))
    count = sum(len(f) - 2 for f in faces)
    print("TRIS", key, count, "CAP", cap, flush=True)
    assert count <= cap
    lo = V(map(min, zip(*verts)))
    hi = V(map(max, zip(*verts)))
    points = [
        [
            float(SPEC["lo"][k] + (p[k] - lo[k]) * (SPEC["hi"][k] - SPEC["lo"][k]) / (hi[k] - lo[k]))
            for k in range(3)
        ]
        for p in verts
    ]
    response = op_create_mesh(
        dict(
            name="Alpine | Pass marker cairn",
            vertices=points,
            faces=faces,
            uvs={"Fractures and snow": uvs},
            materials=[material(n) for n in names],
            materialIndices=mats,
            smooth=False,
        )
    )
    assert not response.get("zeroAreaFaces"), response
    ob = bpy.data.objects[response["name"]]
    me = ob.data
    for f, smooth in zip(me.polygons, shading):
        f.use_smooth = smooth
    me.update()
    op_clean_mesh(dict(object=ob.name, triangulate="ngons"))
    me.update()
    me.calc_loop_triangles()
    assert len(me.loop_triangles) == count and min(f.area for f in me.loop_triangles) > 0
    assert len(bpy.context.scene.objects) == 1 and all(
        img.packed_file for img in bpy.data.images if img.source == "FILE"
    )
    result = op_mesh_quality(dict(object=ob.name, gameReady=True))
    (TMP / (key + "-quality.json")).write_text(json.dumps(result, indent=1, default=str))
    for check in (
        "degenerateFaces",
        "looseVerts",
        "looseEdges",
        "nonManifoldEdges",
        "doubledFaces",
        "windingFlippedEdges",
        "insideOutParts",
        "zeroLengthEdges",
    ):
        assert not result["checks"][check]["count"], check
    assert not result["checks"]["tangents"]["nearZeroVertexInstances"]
    assert not result["checks"]["uv"]["nearZeroUvAreaFaces"]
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
