"""Generate three MifBlender meshes for prop 013. Axial coordinates in metres."""

import itertools
import json
import sys
from math import cos, sin, sqrt, tau
from pathlib import Path
from random import Random

import bpy
from mathutils import Vector as V

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")

from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_clean_mesh, op_mesh_quality

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
TMP = Path("/home/siduck/ssd/tmp/drum_mif_013")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["013"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
C = Z * 0.626
D = (-1, 1)
QUAD = [(0.005, 0.005), (0.995, 0.005), (0.995, 0.995), (0.005, 0.995)]


def material(name):
    m = bpy.data.materials.new("Reservoir | " + name)
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")
    rough, metal, spec = {
        "Posts": (0.84, 0, 0.17),
        "Rails": (0.8, 0, 0.17),
        "Frost": (0.81, 0, 0.21),
        "Enamel": (0.46, 0.08, 0.19),
        "Rubber": (0.62, 0.01, 0.19),
        "Hoop": (0.4, 0.49, 0.4),
        "Dish": (0.51, 0.41, 0.32),
    }.get(name, (0.48, 0.4, 0.34))
    for prop, val in zip(
        ["Roughness", "Metallic", "Specular IOR Level"], [rough, metal, spec]
    ):
        bs.inputs[prop].default_value = val
    image = tree.nodes.new("ShaderNodeTexImage")
    image.location = (-420, 200)
    image.image = bpy.data.images.load(str(TMP / (name + ".jpg")))
    image.image.pack()
    tree.links.new(image.outputs[0], bs.inputs["Base Color"])
    return m.name


def idx(p):
    key = tuple(round(x, 6) for x in p)
    if key not in refs:
        refs[key] = len(verts)
        verts.append(key)
    return refs[key]


def poly(points, m="Iron", uv=None, smooth=False, reverse=False):
    if uv is None:
        n = (points[1] - points[0]).cross(points[2] - points[0]).normalized()
        a = (Z if abs(n.z) < 0.88 else Y).cross(n).normalized()
        b = n.cross(a)
        uv = [(0.5 + p.dot(a) * 3.2, 0.5 + p.dot(b) * 3.2) for p in points]
    step = -1 if reverse else 1
    faces.append([idx(p) for p in points[::step]])
    mats.append(names.setdefault(m, len(names)))
    uvs.append(uv[::step])
    shading.append(smooth)


def loft(a, b, m="Iron", smooth=False):
    for i in range(len(a)):
        poly([a[i - 1], a[i], b[i], b[i - 1]], m, smooth=smooth)


def barrel():
    n = (20, 26, 28)[tier]

    def ring(x, r):
        return [
            C + X * x - (Y * sin(i * tau / n) + Z * cos(i * tau / n)) * r
            for i in range(n)
        ]

    def wrap(a, b, r, m):
        l, r = ring(a, r), ring(b, r)
        for i in range(n):
            j = (i + 1) % n
            u, v = (0.004, 0.996) if m == "Hoop" else (0, 1)
            poly(
                [l[i], r[i], r[j], l[j]],
                m,
                [(u, i / n), (v, i / n), (v, (i + 1) / n), (u, (i + 1) / n)],
                True,
            )

    wrap(-0.452, 0.452, 0.33, "Enamel")
    for sign in D:
        # The outer flange is spun around the shoulder. The head bows
        # out 82 mm from rim to centre, with a much flatter centre.
        profile = [(0.452, 0.33), (0.477, 0.314), (0.517, 0.227)]
        if tier:
            profile.insert(1, (0.467, 0.334))
        if tier == 2:
            profile.append((0.531, 0.119))
        loops = [ring(x * sign, r) for x, r in profile]

        def dish(p, sign=sign):
            poly(
                p,
                "Dish",
                [(0.5 + v.y * sign / 0.69, 0.5 + (v.z - C.z) / 0.69) for v in p],
                True,
                sign < 0,
            )

        for a, b in itertools.pairwise(loops):
            for i in range(n):
                dish([a[i - 1], b[i - 1], b[i], a[i]])
        for i in range(n):
            dish([loops[-1][i - 1], C + X * (sign * 0.534), loops[-1][i]])
        # Longitudinal station, clamp saddle and strap share one datum.
        x = sign * 0.17
        wrap(x - 0.021, x + 0.021, 0.336, "Hoop")
        for side in D:
            clamp(V((x, side * 0.341, 0.577)), Y * side, 0.069, 0.068, 0.029)
    cover()


def clamp(p, normal, w, h, depth):
    u = Z.cross(normal)

    def rectangle(q):
        return [
            q + (u * i * w + Z * j * h) * 0.5
            for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]

    a, b = [rectangle(p + normal * (s * depth * 0.5)) for s in D]
    loft(a, b)
    poly(b, "Clamp", QUAD)
    if (tier == 2 and normal.y) or (tier and normal.y < 0):
        bolt(p + normal * (depth * 0.5 - 0.002), normal, 0.015, 0.013)


def bolt(p, normal, r, h):
    a = [
        p
        + r
        * (
            normal.orthogonal().normalized() * cos(i * tau / 6)
            + normal.cross(normal.orthogonal().normalized()) * sin(i * tau / 6)
        )
        for i in range(6)
    ]
    b = [q + h * normal for q in a]
    loft(a, b)
    poly(b)


def cover():
    def octagon(x, r):
        return [
            C
            + X * x
            + r * (Y * cos((i + 0.5) * tau / 8) + Z * sin((i + 0.5) * tau / 8))
            for i in range(8)
        ]

    a = octagon(0.524, 0.12)
    b = octagon(0.549 if tier == 2 else 0.55775, 0.113)
    loft(a, b)
    poly(b, "Cover", [(0.5 + p.y / 0.219, 0.5 + (p.z - C.z) / 0.219) for p in b])
    if tier == 2:
        for p in octagon(0.547, 0.085):
            bolt(p, X, 0.00775, 0.01075)


def rail(a, b, width, h, grain):
    u = Z.cross((b - a).normalized())

    def corners(p):
        return [
            p + (u * w * width + Z * z * h) * 0.5
            for w, z in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]

    l, r = corners(a), corners(b)
    for i in range(4):
        uv = [(((i + grain) % 4 + u) / 4, v * (b - a).length * 1.34) for u, v in QUAD]
        poly([l[i - 1], l[i], r[i], r[i - 1]], "Rails", uv)


def legs():
    rng = Random(968)
    for sign in D:
        x = sign * 0.392
        rail(V((x, -0.376, 0.24)), V((x, 0.376, 0.24)), 0.128, 0.096, int(sign + 1))
        for side in D:
            y = -0.425 if side < 0 else 0.422
            h = 0.436 if side < 0 else 0.46
            p = V((x, y, 0))
            base = [
                p + X * a * 0.074 + Y * b * 0.073
                for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ]
            top = [q + Z * h for q in base]
            for i in range(4):
                t = (i + sign + (1 if side < 0 else 0)) % 4
                uv = [((t + u) * 0.25, v) for u, v in QUAD]
                poly([base[i - 1], base[i], top[i], top[i - 1]], "Posts", uv)
            poly(top, "Rails")
            # Bearing blocks follow the underside of the shell. Their
            # heels land on the rail, their backs against the upright.
            heel = [
                (0.09, 0.284),
                (0.36, 0.284),
                (0.36, h - 0.004),
                (0.262, h - 0.004),
                (0.09, 0.30),
            ]
            if tier:
                heel.insert(-1, (0.188, 0.35))
            a, b = [[V((x + 0.064 * k, side * u, z)) for u, z in heel] for k in D]
            for k in [2, 3] + ([4] if tier else []):
                poly([a[k], a[k + 1], b[k + 1], b[k]], "Rails", reverse=side < 0)
            for k, corners in zip(D, [a, b]):
                poly(
                    corners,
                    "Rails",
                    [(u * 1.39 + z * 0.88, z * 1.73 - u * 1.15) for u, z in heel],
                    reverse=side * k < 0,
                )
            # Post crowns are wind-rounded at the edge. Snow meets all
            # four timber corners before drifting toward the rear.
            foot = [q - Z * 0.0018 for q in top]
            crest = (
                p
                + Z * (h + rng.uniform(0.046, 0.061))
                + X * rng.uniform(-0.017, 0.017)
                + Y * 0.007
            )
            if tier or side < 0:
                span = [
                    q.lerp(crest, rng.uniform(0.27, 0.49))
                    + Z * rng.uniform(0.01, 0.019)
                    for q in foot
                ]
                loft(foot, span, "Frost", True)
                foot = span
            for i in range(4):
                poly([foot[i - 1], foot[i], crest], "Frost", smooth=True)
    rail(V((-0.336, 0.419, 0.199)), V((0.336, 0.419, 0.199)), 0.082, 0.093, 2)
    # The through stringer joins the two wedge frames. The underside of
    # each hoop rests on its top face, 6 mm below the painted barrel.
    rail(V((-0.343, 0, 0.268)), V((0.343, 0, 0.268)), 0.14, 0.054, 1)


def catch():
    def tray(w, d, z):
        return [
            V((w * i, -0.35 + d * j, z))
            for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]

    a, b, c, d = [
        tray(*p)
        for p in [
            (0.226, 0.146, 0),
            (0.234, 0.155, 0.088),
            (0.223, 0.144, 0.088),
            (0.217, 0.14, 0.011),
        ]
    ]
    for i in range(4):
        poly([a[i - 1], a[i], b[i], b[i - 1]], "Pan", QUAD)
    loft(b, c)
    loft(c, d)
    poly(d, "Iron")
    poly(a[::-1], "Iron")


def head():
    n = (8, 10, 12)[tier]

    def loop(r, z):
        return [
            X * 0.059 + Z * z + r * (X * cos(tau * i / n) + Y * sin(tau * i / n))
            for i in range(n)
        ]

    a, b, c, d = [
        loop(*p)
        for p in [(0.071, 0.938), (0.067, 0.994), (0.064, 1.054), (0.039, 1.0995)]
    ]
    loft(a, b, "Iron", True)
    for i in range(n):
        j = (i + 1) % n
        poly(
            [b[i], b[j], c[j], c[i]],
            "Rubber",
            [(i / n, 0.54), ((i + 1) / n, 0.54), ((i + 1) / n, 0.98), (i / n, 0.98)],
        )
    loft(c, d)
    poly(d)
    # Wind-built drift. Project the outside edge onto the actual current
    # tank contour and bury it slightly to avoid a floating cap.
    rng = Random(140)
    n = (7, 14, 20)[tier]
    foot, crest = [], []
    for i in range(n):
        a = tau * i / n
        x = -0.018 + 0.135 * cos(a) * rng.uniform(0.91, 1.14)
        y = 0.036 + 0.124 * sin(a) * rng.uniform(0.89, 1.09)
        foot.append(V((x, y, 0.626 + sqrt(0.33**2 - y * y) - 0.008)))
        crest.append(
            V(
                (
                    0.025 + 0.069 * cos(a),
                    0.048 + 0.059 * sin(a),
                    0.984 + 0.011 * cos(a) + rng.uniform(-0.005, 0.012),
                )
            )
        )
    loft(foot, crest, "Frost", True)
    for i in range(n):
        poly([crest[i - 1], crest[i], V((0.017, 0.06, 1.007))], "Frost", smooth=True)


def hose():
    # Transport one section along a smooth elbow and down to the tap.
    points = [
        V(p)
        for p in [
            (0.069, 0, 1.074),
            (0.268, -0.064, 1.073),
            (0.38, -0.149, 1.028),
            (0.44, -0.248, 0.933),
            (0.47, -0.343, 0.801),
            (0.48, -0.395, 0.663),
            (0.48, -0.401, 0.405),
        ]
    ]
    if tier:
        for j in (4, 3, 2):
            points.insert(
                j,
                points[j - 1].lerp(points[j], 0.5)
                + (points[j] - points[j + 1] + points[j - 1] - points[j - 2]) * 0.066,
            )
    n = (5, 6, 7)[tier]
    u = Y
    a = []
    for j, p in enumerate(points):
        d = (points[min(len(points) - 1, j + 1)] - points[max(0, j - 1)]).normalized()
        u = (u - d * u.dot(d)).normalized()
        v = d.cross(u)
        r = 0.0165 if j > 1 else 0.017
        b = [p + r * (u * cos(tau * i / n) + v * sin(tau * i / n)) for i in range(n)]
        if j:
            for i in range(n):
                k = (i + 1) % n
                uv = [(i / n, 0.05), (k / n, 0.05), (k / n, 0.44), (i / n, 0.44)]
                poly([a[i], a[k], b[k], b[i]], "Iron" if j == 1 else "Rubber", uv, True)
        a = b
    clamp(V((0.479, -0.4, 0.367)), X, 0.082, 0.119, 0.068)
    if tier:
        # Forged clip embraces the hose at its lower bend.
        clamp(V((0.471, -0.391, 0.675)), X, 0.051, 0.034, 0.065)
        # Small return below the clip enters the shoulder of the rolled head.
        clamp(V((0.443, -0.346, 0.675)), -X, 0.094, 0.022, 0.028)


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["013", "013-medium", "013-high"].index(key)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    for part in [barrel, legs, catch, head, hose]:
        part()
        print(part.__name__, sum(len(f) - 2 for f in faces), flush=True)
    cap = int(SPEC["cap"] * (1 + tier * 0.5)) if tier else 699
    count = sum(len(f) - 2 for f in faces)
    print("TRIS", key, count, "CAP", cap, flush=True)
    assert count <= cap
    lo = V(map(min, zip(*verts)))
    hi = V(map(max, zip(*verts)))
    points = [
        [
            float(
                SPEC["lo"][k]
                + (p[k] - lo[k]) * (SPEC["hi"][k] - SPEC["lo"][k]) / (hi[k] - lo[k])
            )
            for k in range(3)
        ]
        for p in verts
    ]
    response = op_create_mesh(
        {
            "name": "Alpine | Reservoir 013",
            "vertices": points,
            "faces": faces,
            "uvs": {"Spun and milled": uvs},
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
    result = op_mesh_quality({"object": ob.name, "gameReady": True})
    # The drip tray rests on the ground, clear of both feet. Only this
    # removable piece may be detached. Verify every flagged face by position.
    audit = result["gameReady"]
    detached = audit["measured"]["floatingFaceIndices"]
    assert len(detached) == 14 and audit["failCount"] == 1
    assert audit["reasons"][0]["check"] == "floatingParts"
    pan = [me.vertices[j].co for i in detached for j in me.polygons[i].vertices]
    assert all(
        abs(v.x) < 0.235 and -0.506 < v.y < -0.194 and -0.0001 < v.z < 0.089
        for v in pan
    )
    assert min(v.z for v in pan) == 0
    result = op_mesh_quality(
        {"object": ob.name, "gameReady": {"allowFloating": True, "triangleBudget": cap}}
    )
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
