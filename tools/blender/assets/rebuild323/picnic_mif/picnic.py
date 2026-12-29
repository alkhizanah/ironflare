"""Alpine picnic table. Run paint.py, then Blender -P picnic.py -- 026 026-medium 026-high."""

import json
import sys
from math import cos, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from deposits import PATCHES, SEATS, drift_radius  # noqa: E402

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
from MifBlender.ops_create import op_create_mesh  # noqa: E402

OUT = Path("/home/siduck/ssd/ironflare/rebuild323/mif")
D = Path("/home/siduck/ssd/tmp/picnic_mif")
spec = json.loads((OUT.parent / "spec.json").read_text())["026"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
SIGNS = (-1, 1)


def material(name):
    mat = bpy.data.materials.new("Picnic | " + name)
    mat.use_nodes = True
    tree = mat.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.load(str(D / (name + ".jpg")))
    node.image.pack()
    node.location = (-520, 270)
    bs = tree.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = {"Bolt": 0.47, "Iron": 0.61, "Top": 0.74, "Snow": 0.86}.get(
        name, 0.81
    )
    bs.inputs["Metallic"].default_value = {"Bolt": 0.44, "Iron": 0.31}.get(name, 0.0)
    bs.inputs["Specular IOR Level"].default_value = 0.16
    tree.links.new(node.outputs[0], bs.inputs["Base Color"])
    return mat.name


def face(pts, mat, uv=None, norm=None):
    def index(p):
        v = tuple(p)
        if v not in cache:
            cache[v] = len(verts)
            verts.append(v)
        return cache[v]

    pts = list(map(V, pts))
    if uv is None:
        n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
        t = Z if abs(n.z) < 0.83 else Y
        i = t.cross(n).normalized()
        j = n.cross(i)
        uv = [(0.123 + p.dot(i) / 0.48, 0.237 + p.dot(j) / 0.48) for p in pts]
    faces.append([index(q) for q in pts])
    maps.append(uv)
    slots.append(mats.setdefault(mat, len(mats)))
    normals.extend(norm if norm else [(0, 0, 0)] * len(pts))


def pipe(path, r, m, n, guide=X, caps=False, smooth=True, end=None):
    path = list(map(V, path))
    axis = guide
    h = 0
    cyclic = []
    lower = prev = None
    for j, p in enumerate(path):
        a = (p - path[j - 1]).normalized() if j else V((0, 0, 0))
        b = (path[j + 1] - p).normalized() if j < len(path) - 1 else V((0, 0, 0))
        v = (a + b).normalized()
        if abs(axis.dot(v)) > 0.99:
            axis = Y if abs(v.y) < 0.94 else Z
        side = v.cross(axis).normalized()
        axis = side.cross(v)
        directions = [axis * cos(i * tau / n) + side * sin(i * tau / n) for i in range(n)]
        radius = r[j] if isinstance(r, list) else r
        ring = [p + d * radius for d in directions]
        if j:
            length = (path[j] - path[j - 1]).length
            h2 = h + length / 0.14
            for i in range(n):
                k = (i + 1) % n
                uv = [(i / n, h), ((i + 1) / n, h), ((i + 1) / n, h2), (i / n, h2)]
                ns = [prev[i], prev[k], directions[k], directions[i]] if smooth else None
                face([lower[i], lower[k], ring[k], ring[i]], m, uv, ns)
            h = h2
        cyclic.append(ring)
        lower = ring
        prev = directions
    if caps:
        for row in [cyclic[-1]] if caps == "end" else [cyclic[0][::-1], cyclic[-1]]:
            uv = [(0.5 + 0.496 * cos(i * tau / n), 0.5 + 0.496 * sin(i * tau / n)) for i in range(n)]
            face(row, end or m, uv)


def chamfer(w, h, c):
    return [
        (-w + c, -h),
        (w - c, -h),
        (w, -h + c),
        (w, h - c),
        (w - c, h),
        (-w + c, h),
        (-w, h - c),
        (-w, -h + c),
    ]


def strip(j, v):
    return 1 - (j + 1 - (0.014 + 0.972 * v)) / 9


def endrow(index, u, v):
    column, row = divmod(index, 14)
    return (0.5 * (column + u), 1 - (row + 1 - (0.018 + 0.964 * v)) / 14)


def planks():
    # Two rows of end cuts per board. Neither face mirrors the opposite checks.
    for j, (c, w) in enumerate(SEATS):
        top = 0.5 if abs(c) > 0.45 else 0.84
        shape = chamfer(w / 2, 0.04, 0.009)
        if tier == 0:
            shape = [(-w / 2, -0.04), (w / 2, -0.04), *shape[3:7]]
        a, b = [[V((s * 1.08, c + y, top - 0.04 + z)) for y, z in shape] for s in SIGNS]
        for k in range(len(shape)):
            following = (k + 1) % len(shape)
            p = [a[k], a[following], b[following], b[k]]
            if shape[k][1] > 0 and shape[following][1] > 0:
                face(p, "Top", [((v.x + 1.08) / 2.16, strip(j, 0.5 + (v.y - c) / w)) for v in p])
            elif k:
                face(p, "Edge", [((v.x + 1.08) / 2.16, strip(j, 1 + (v.z - top) / 0.08)) for v in p])
            else:
                face(p, "Bearer", [((v.x + 1.08) / 2.16, 0.5 + (v.y - c) / w) for v in p])
        for side, row in enumerate([a[::-1], b]):
            face(
                row,
                "End",
                [endrow(j + 9 * side, 0.5 + 0.983 * (v.y - c) / w, 1 + (v.z - top) / 0.08) for v in row],
            )


def timber(start, end, w, h, m, up, *, c=0.006, flat=False, caps=True, j=3):
    a, b = V(start), V(end)
    axis = (b - a).normalized()
    u = up.cross(axis).normalized()
    v = axis.cross(u)
    shape = (
        chamfer(w * 0.5, h * 0.5, c)
        if c
        else [(x * w * 0.5, y * h * 0.5) for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    )

    def point(p, x, y):
        q = p + u * x + v * y
        if flat:
            q += axis * ((p.z - q.z) / axis.z)
        return q

    side1, side2 = [[point(p, x, y) for x, y in shape] for p in [a, b]]
    n = len(shape)
    for i in range(n):
        k = (i + 1) % n
        # Wrap all four planes with locally oriented lengthwise grain.
        span = min(0.974, (side1[i] - side1[k]).length / 0.163)
        yy = 0.008 + ((j * 0.13 + i * 0.297) % 1) * (0.984 - span)
        length = 0.995 if m == "Leg" else min(0.995, (a - b).length / 1.09)
        uv = [(0.005, yy), (0.005, yy + span), (length, yy + span), (length, yy)]
        if m == "Leg":
            normal = (side1[k] - side1[i]).cross(axis).normalized()
            offset = 0.0 if abs(normal.y) > 0.65 else 0.5
            uv = [(x, offset + 0.5 * y) for x, y in uv]
        face([side1[i], side1[k], side2[k], side2[i]], m, uv)
    if caps:
        for side, row in enumerate([side1[::-1], side2]):
            if m == "Bearer":
                idx = 18 + 2 * ([2, 4, 5, 7, 3].index(j)) + side
                face(
                    row,
                    "End",
                    [endrow(idx, 0.5 + 0.96 * (p - a).dot(u) / w, 0.5 + (p - a).dot(v) / h) for p in row],
                )
            else:
                face(row, m)


def frame():
    for s in SIGNS:
        x = s * 0.78
        for t in SIGNS:
            timber(
                (x, t * 0.587, -0.01622),
                (x, t * 0.24, 0.762),
                0.10,
                0.127,
                "Leg",
                -s * Y * t,
                c=0.006 if tier else 0.0,
                flat=True,
                j=2 + s + t,
            )
        timber(
            (x, -0.40, 0.721),
            (x, 0.40, 0.721),
            0.122,
            0.092,
            "Bearer",
            Z,
            c=0.007 if tier else 0.0,
            j=3 + s,
        )
        timber(
            (x, -0.88, 0.37), (x, 0.88, 0.37), 0.092, 0.108, "Bearer", Z, c=0.007 if tier else 0.0, j=6 + s
        )
        timber(
            (s * 0.761, 0, 0.381),
            (0, 0, 0.727),
            0.081,
            0.086,
            "Brace",
            Z,
            c=0.005 if tier == 2 else 0.0,
            caps=False,
            j=5 + s,
        )
    if tier:
        timber((-0.052, 0, 0.71), (0.052, 0, 0.71), 0.096, 0.102, "Bearer", Z, c=0.0)
        for s in SIGNS:
            pipe([(0, s * 0.046, 0.712), (0, s * 0.056, 0.712)], 0.017, "Iron", 6, caps="end", end="Bolt")


def fixings():
    for s in SIGNS:
        for t in SIGNS:
            for x, y, z in [(0.841, 0.26, 0.705), (0.83, 0.414, 0.375)]:
                a = V((s * x, t * y, z))
                n = [5, 7, 9][tier]
                pipe(
                    [a - s * X * 0.002, a + s * X * 0.007],
                    0.0185,
                    "Iron",
                    n,
                    guide=Z,
                    caps="end",
                    end="Bolt",
                )
                if tier == 2:
                    pipe(
                        [a + s * X * 0.006, a + s * X * 0.012],
                        [0.011, 0.009],
                        "Iron",
                        6,
                        guide=Z,
                        caps="end",
                        end="Bolt",
                        smooth=False,
                    )


def drift(x, y, z, rx, ry, h, k, n, shelf=False):
    # The perimeter is the same wind-driven curve as on the exposed planks.
    # Analytic gradients keep the shoulder continuous across triangle edges.
    ring = []
    norm = []
    for i in range(n):
        t = tau * i / n + k * 0.663
        r = drift_radius(t, k) * 0.977
        ring.append(V((x + rx * r * cos(t), y + ry * r * sin(t), z - 0.0013)))
        norm.append(V((cos(t) * h / rx, sin(t) * h / ry, 0.163)).normalized())

    def snow(p, ns):
        face(p, "Snow", [(0.5 + 0.403 * (a.x - x) / rx, 0.5 + 0.403 * (a.y - y) / ry) for a in p], ns)

    if not shelf:
        inner = []
        inside = []
        for i in range(n):
            a = ring[i]
            t = tau * i / n + k * 0.663
            r = 0.678 + 0.113 * sin(k + 4 * t)
            # Offset low lobes and scooped areas between higher pillows.
            crest = 0.675 + 0.181 * cos(k + 3 * t) + 0.091 * sin(k + 5 * t)
            inner.append(V((x + (a.x - x) * r, y + (a.y - y) * r, z + h * crest)))
            spin = t + 0.164 * sin(k + 3 * t)
            inside.append(
                V((cos(spin) * h / rx, sin(spin) * h / ry, 0.41 + 0.19 * cos(k + 3 * t))).normalized()
            )
        for i in range(n):
            j = (i + 1) % n
            snow([ring[i], ring[j], inner[j], inner[i]], [norm[i], norm[j], inside[j], inside[i]])
        ring, norm = inner, inside
    for i in range(n):
        j = (i + 1) % n
        snow(
            [ring[i], ring[j], V((x + 0.079 * rx * sin(k), y + 0.059 * ry * cos(k), z + h))],
            [norm[i], norm[j], Z],
        )


def powder():
    counts = [
        [13, 8, 9, 6, 6, 9, 6, 6, 9, 6, 9, 5],
        [17, 9, 11, 7, 6, 11, 8, 6, 10, 7, 11, 7],
        [21, 13, 13, 10, 7, 14, 10, 7, 14, 9, 14, 8],
    ][tier]
    for (x, y, rx, ry, h, k), n in zip(PATCHES, counts):
        # The deeply brushed seats retain a higher shoulder only at the two ends of the sweep.
        if abs(y) > 0.45:
            h *= 1.18
        elif k != 1:
            h = min(0.057, h * 1.12)
        drift(x, y, 0.84 if abs(y) < 0.45 else 0.5, rx, ry, h, k, n)
    for s in SIGNS:
        for t in SIGNS:
            drift(s * 0.819, t * 0.637, -0.0149, 0.054, 0.053, 0.048, 17 + s + t, [5, 5, 8][tier], False)
            drift(s * 0.78, t * 0.487, 0.424, 0.044, 0.039, 0.017, 31 + s - t, [7, 8, 9][tier], True)
            if tier == 2:
                drift(s * 0.772, t * 0.508, 0.424, 0.038, 0.048, 0.019, 22 + s - t, 6, True)
    if tier:
        # Low isolated remnants at the ends of wiped streaks.
        for i, (x, y, rx, ry, h) in enumerate(
            [
                (-0.21, -0.73, 0.174, 0.032, 0.011),
                (0.645, -0.64, 0.135, 0.031, 0.009),
                (-0.733, 0.65, 0.153, 0.052, 0.014),
                (-0.826, 0.262, 0.104, 0.044, 0.013),
                (0.901, -0.136, 0.11, 0.034, 0.009),
                (-0.301, -0.225, 0.12, 0.041, 0.014),
            ]
        ):
            drift(x, y, 0.84 if abs(y) < 0.45 else 0.5, rx, ry, h, 17 + i, 6 if tier == 1 else 9, True)


def build(key):
    global tier, verts, cache, faces, slots, mats, maps, normals
    tier = ["026", "026-medium", "026-high"].index(key)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    verts = []
    cache = {}
    faces = []
    slots = []
    mats = {}
    maps = []
    normals = []
    for fn in (planks, frame, fixings, powder):
        before = sum(len(f) - 2 for f in faces)
        fn()
        print(fn.__name__, sum(len(f) - 2 for f in faces) - before)
    count = sum(len(f) - 2 for f in faces)
    cap = [764, 1158, 1544][tier]
    print("TRIS", key, count, cap, flush=True)
    assert count <= cap
    lo = V(map(min, zip(*verts)))
    hi = V(map(max, zip(*verts)))
    print(lo, hi)
    assert (lo - V(spec["lo"])).length < 0.002 and (hi - V(spec["hi"])).length < 0.002, (lo, hi)
    res = op_create_mesh(
        dict(
            name="Alpine picnic",
            vertices=verts,
            faces=faces,
            uvs={"Larch": maps},
            materials=[material(m) for m in mats],
            materialIndices=slots,
            smooth=True,
        )
    )
    assert not res.get("zeroAreaFaces"), res
    obj = bpy.data.objects[res["name"]]
    mesh = obj.data
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) == count
    assert all(tuple(poly.vertices) == tuple(f) for poly, f in zip(mesh.polygons, faces))
    custom = [
        tuple(n) if any(n) else tuple(poly.normal)
        for poly in mesh.polygons
        for n in normals[poly.loop_start : poly.loop_start + poly.loop_total]
    ]
    mesh.normals_split_custom_set(custom)
    assert all(i.packed_file for i in bpy.data.images if i.type == "IMAGE" and i.source == "FILE")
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
