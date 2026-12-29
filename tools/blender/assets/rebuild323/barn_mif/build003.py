"""Build the three packed 003 barn tiers via MifBlender. Run paint003.py first."""

from math import copysign, cos, sin, tau
from mathutils import Vector as V
from pathlib import Path
from random import Random
import bpy, json, sys

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_mesh_quality, op_clean_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
TMP = Path("/home/siduck/ssd/tmp/barn_mif_003")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["003"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def material(name):
    m = bpy.data.materials.new("Hearth | " + name)
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = {
        "Glass": 0.243,
        "Ice": 0.195,
        "Oxide": 0.493,
        "Snow": 0.74,
    }.get(name, 0.815)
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
        if m == "Fieldstone":
            axis = Z
        n = (points[1] - points[0]).cross(points[2] - points[0]).normalized()
        if abs(n.dot(axis)) > 0.999:
            axis = X if abs(n.x) < 0.95 else Y
        a = axis.cross(n).normalized()
        b = n.cross(a)
        su, sv = {
            "Granite": (1.65, 0.85),
            "Fieldstone": (3.78, 3.35),
            "Joinery": (1.58, 3.78),
            "Shade": (1.55, 3.4),
            "Pine": (2.2, 4.2),
            "Snow": (2.66, 1.76),
        }.get(m, (0.68, 0.71))
        uv = [(0.21 + p.dot(a) / su, 0.37 + p.dot(b) / sv) for p in points]
    faces.append([idx(p) for p in points])
    uvs.append(uv)
    mats.append(names.setdefault(m, len(names)))
    shading.append(smooth)


def ringjoin(a, b, m, axis, skip=()):
    for i in range(len(a)):
        if i in skip:
            continue
        j = (i + 1) % len(a)
        poly([a[i], a[j], b[j], b[i]], m, axis)


def beam(a, b, w, h, m="Joinery", guide=Z, skip=(), caps=True):
    d = (b - a).normalized()
    u = guide.cross(d).normalized() if abs(guide.dot(d)) < 0.999 else X
    v = d.cross(u)

    def ring(p):
        return [p + u * w * i * 0.5 + v * h * j * 0.5 for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]

    l, r = ring(a), ring(b)
    ringjoin(l, r, m, d, skip)
    if caps:
        poly(l[::-1], m)
        poly(r, m)


def box(c, width, depth, height, m, across=X):
    beam(c - across * (width / 2), c + across * (width / 2), depth, height, m)


def cylinder(a, b, r, m, segments=6, tip=None, close=True):
    d = (b - a).normalized()
    u = d.orthogonal().normalized()
    v = d.cross(u)

    def ring(p, R):
        return [
            p + (u * cos(tau * k / segments) + v * sin(tau * k / segments)) * R for k in range(segments)
        ]

    s = ring(a, r)
    if tip == 0:
        for k in range(segments):
            poly([s[k - 1], s[k], b], m, d)
    else:
        e = ring(b, tip or r)
        ringjoin(s, e, m, d)
        if close:
            poly(s[::-1], m)
            poly(e, m)


def log(center, u, l, r, radius, n, capL=True, capR=True):
    # Every log mantle has its own grain offset. Independent saw cuts reuse an irregular heartwood study.
    side = Z.cross(u)
    rho = R.uniform(0.94, 1.025)
    theta = R.uniform(-0.07, 0.07)

    def ring(e):
        return [
            center
            + u * e
            + radius * (side * cos(i * tau / n + theta) + Z * sin(i * tau / n + theta) * rho)
            for i in range(n)
        ]

    a, b = ring(l), ring(r)
    start = R.uniform(0.02, 0.42)
    q = R.uniform(0, 0.3)
    for k in range(n):
        j = (k + 1) % n
        x0 = start + k * 0.39 / n
        x1 = start + (k + 1) * 0.39 / n
        poly(
            [a[k], a[j], b[j], b[k]],
            "Pine",
            uv=[(x0, q), (x1, q), (x1, q + (r - l) / 3.52), (x0, q + (r - l) / 3.52)],
            smooth=True,
        )
    for flag, pts in [(capL, a[::-1]), (capR, b)]:
        if not flag:
            continue
        rot = R.uniform(0, tau)
        poly(
            pts,
            "Growth",
            uv=[
                (0.5 + 0.48 * cos(rot + i * tau / n), 0.5 + 0.48 * sin(rot + i * tau / n))
                for i in range(n)
            ],
        )


def face_axes(side):
    axis = [X, Y, -X, -Y][side]
    normal = axis.cross(Z)
    return axis, normal, normal * (3.812 if side % 2 == 0 else 2.657)


def snowstrip(a, b, depth, rise, N):
    d = (b - a).normalized()
    norm = d.cross(Z)
    row = []
    for i in range(N + 1):
        t = i / N
        p = a.lerp(b, t)
        h = rise * F.uniform(0.36, 1.26) * (0.14 if i in [0, N] else 1)
        row.append(
            [
                p - norm * 0.056 + Z * h * 0.91,
                p + norm * depth * F.uniform(0.19, 0.34) + Z * h,
                p + norm * depth * F.uniform(0.43, 1.21),
            ]
        )
    for a0, b0 in zip(row, row[1:]):
        for k in (0, 1):
            poly([a0[k], a0[k + 1], b0[k + 1], b0[k]], "Snow", smooth=True)
    poly(row[0][::-1], "Snow")
    poly(row[-1], "Snow")


def base():
    # Below-ground metre is part of the source module and retained for intersection with steep terrain.
    box(Z * (-0.067), 5.91, 8.195, 1.866, "Fieldstone")
    for side in range(4):
        u, n, c = face_axes(side)
        L = 4.1 if side % 2 else 2.95
        c = n * (2.955 if side % 2 else 4.098)
        if not side:
            spans = [(-L, -1.68), (0.16, L)]
        else:
            spans = [(-L, L)]
        for a, b in spans:
            snowstrip(
                c + u * a - 0.025 * Z,
                c + u * b - 0.025 * Z,
                0.514,
                0.273,
                round((b - a) * [1.48, 1.7, 2.18][tier]),
            )
            if tier:
                snowstrip(
                    c + u * a + 0.85 * Z - n * 0.158,
                    c + u * b + 0.85 * Z - n * 0.158,
                    0.18,
                    0.067,
                    round((b - a) * 1.33),
                )
    for j in range(3):
        t = 3 - j
        p = X * (-0.76) - Y * (4.025 + 0.191 * t) + Z * (0.14 + 0.285 * j)
        w = (1.96 - 0.047 * j) / 2
        d = 0.191 * t + 0.05
        rings = [
            [p + X * (a * w0) + Y * (b * d0) + Z * h for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
            for h, w0, d0 in [(-0.145, w, d), (0.107, w, d), (0.148, w - 0.037, d - 0.041)]
        ]
        for a, b in zip(rings, rings[1:]):
            ringjoin(a, b, "Granite", Z, skip=(2,))
        poly(rings[2], "Granite")
        if tier:
            snowstrip(
                p + Z * 0.151 - Y * (0.191 * t + 0.042) - X * 0.866,
                p + Z * 0.151 - Y * (0.191 * t + 0.042) + X * 0.866,
                0.069,
                0.028,
                6,
            )


def window(side):
    u, n, c = face_axes(side)
    c += 2.386 * Z

    def p(x, y, z):
        return c + x * u + y * n + z * Z

    poly(
        [p(i * 0.61, 0.097, j * 0.615) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]],
        "Glass",
        uv=[(0, 0), (1, 0), (1, 1), (0, 1)],
    )
    for k in [-1, 1]:
        beam(
            p(k * 0.628, 0.168, -0.622),
            p(k * 0.628, 0.168, 0.622),
            0.141,
            0.285,
            "Joinery",
            n,
            caps=False,
        )
        beam(p(-0.788, 0.18, k * 0.633), p(0.788, 0.18, k * 0.633), 0.332, 0.146, "Joinery")
        if tier:
            beam(
                p(k * 0.546, 0.14, -0.545),
                p(k * 0.546, 0.14, 0.545),
                0.051,
                0.088,
                "Shade",
                n,
                caps=False,
            )
            beam(
                p(-0.559, 0.126, k * 0.528), p(0.559, 0.126, k * 0.528), 0.077, 0.048, "Shade", caps=False
            )
    beam(p(0, 0.156, -0.589), p(0, 0.156, 0.589), 0.06, 0.091, "Joinery", n, caps=False)
    beam(p(-0.584, 0.157, 0), p(0.584, 0.157, 0), 0.091, 0.058, "Joinery", caps=False)
    snowstrip(p(-0.69, 0.175, -0.566), p(0.69, 0.175, -0.566), 0.175, 0.064, 5 + tier * 2)
    if tier == 2:
        for k in [-1, 1]:
            for h in [-1, 1]:
                cylinder(p(k * 0.62, 0.34, h * 0.64), p(k * 0.62, 0.369, h * 0.64), 0.027, "Oxide", 5)


def door():
    c = -0.76 * X - 3.812 * Y

    def p(x, y, z):
        return c + x * X - y * Y + z * Z

    box(p(0, 0.11, 2.01), 1.56, 0.095, 2.32, "Shade")
    for i in range(5):
        x = (i - 2) * 0.299
        beam(p(x, 0.186, 0.877), p(x, 0.186, 3.152), 0.29, 0.092, "Joinery", -Y, skip=(0,), caps=False)
    for s in [-1, 1]:
        beam(p(0.81 * s, 0.214, 0.864), p(0.81 * s, 0.214, 3.19), 0.161, 0.288, "Joinery", -Y)
    box(p(0, 0.207, 3.235), 1.984, 0.358, 0.201, "Joinery")
    for h in (1.342, 2.675):
        box(p(-0.313, 0.261, h), 0.981, 0.065, 0.112, "Oxide")
        if tier:
            cylinder(p(-0.77, 0.29, h - 0.105), p(-0.77, 0.29, h + 0.105), 0.043, "Oxide")
            for x in [-0.646, -0.316, 0.039]:
                cylinder(p(x, 0.294, h), p(x, 0.318, h), 0.026, "Oxide", 5)
    box(p(0.61, 0.267, 1.968), 0.126, 0.062, 0.247, "Oxide")
    box(p(0.57, 0.318, 1.997), 0.31, 0.072, 0.049, "Oxide")
    if tier:
        a = p(0.619, 0.368, 1.902)
        for j in range(7):

            def q(i):
                return a + (0.064 * cos(i * tau / 7)) * X + (0.087 * sin(i * tau / 7)) * Z

            beam(q(j), q(j + 1), 0.025, 0.023, "Oxide", Y, caps=False)
    snowstrip(p(-0.91, 0.213, 3.335), p(0.91, 0.213, 3.335), 0.166, 0.036, 6 + tier)
    if tier == 2:
        for s in [-1, 1]:
            beam(
                p(0.771 * s, 0.352, 0.856),
                p(0.771 * s, 0.352, 3.141),
                0.038,
                0.034,
                "Shade",
                -Y,
                caps=False,
            )
        snowstrip(p(-0.785, 0.19, 0.862), p(0.785, 0.19, 0.862), 0.16, 0.082, 8)


def wall(side):
    u, n, c = face_axes(side)
    L = 4.243 if side % 2 else 3.085
    seg = [7, 9, 12][tier]
    for j in range(7):
        z = 1.045 + j * 0.38 + (0.045 if side % 2 else 0)
        gap = (
            (-1.579, 0.06) if side == 0 and j < 6 else ((-0.627, 0.627) if side and 2 <= j <= 5 else None)
        )
        a = -L - R.uniform(-0.043, 0.04)
        b = L + R.uniform(-0.043, 0.04)
        if gap:
            log(c + z * Z, u, a, gap[0], 0.223, seg, True, False)
            log(c + z * Z, u, gap[1], b, 0.223, seg, False, True)
        else:
            log(c + z * Z, u, a, b, 0.223, seg)
    if side % 2 == 0:
        # Sloping barge boards conceal the short ends under the gable.
        for j in range(4):
            z = 3.705 + j * 0.378
            L = (5.105 - z - 0.031) / 0.555
            log(c + Z * z, u, -L, L, 0.224, seg, False, False)
        tri = [c - 2.89 * u + Z * 3.42, c + 2.89 * u + Z * 3.42, c + Z * 5.122]
        poly(tri, "Shade")
        for x in [-2.16, -1.063, 0, 1.063, 2.16]:
            h = 4.994 - 0.555 * abs(x)
            log(X * x + Z * h, n, 3.749, 5.147, 0.135 if x else 0.164, 6 if tier < 2 else 8, False, True)

    if side:
        window(side)
    else:
        door()


def roof(sign):
    # Individual crests, overhanging irregular rolled edge, exposed fascia and uneven melt.
    xf = 3.937
    yf = -5.106
    yb = 5.16

    def p(x, y, z=0):
        return V((x * sign, y, 5.26 - 0.555 * x + z))

    def quad(a, b, c, d, m, smooth=False, uv=None):
        pts = [a, b, c, d]
        if sign < 0:
            pts.reverse()
            uv = uv[::-1] if uv else None
        poly(pts, m, Y, uv, smooth)

    quad(p(0, yb, -0.132), p(xf, yb, -0.132), p(xf, yf, -0.132), p(0, yf, -0.132), "Shade")
    quad(p(xf, yf, -0.137), p(xf, yb, -0.137), p(xf, yb, 0.001), p(xf, yf, 0.001), "Pine")
    for y in [yf, yb]:
        beam(p(0, y, -0.113), p(3.927, y, -0.113), 0.21, 0.235, "Joinery")
        if tier:
            beam(
                p(0, y + copysign(0.101, y), -0.177),
                p(3.932, y + copysign(0.101, y), -0.177),
                0.061,
                0.066,
                "Shade",
            )
    for j in range(12):
        y = yf + 0.334 + (yb - yf - 0.668) * j / 11
        beam(p(2.56, y, -0.2), p(3.924, y, -0.244), 0.134, 0.162, "Pine", skip=(2,), caps=False)
        # Only the outer end is exposed.
        b = p(3.924, y, -0.244)
        q = (X * 0.555 * sign + Z).normalized() * 0.081
        pts = [b - Y * 0.067 - q, b + Y * 0.067 - q, b + Y * 0.067 + q, b - Y * 0.067 + q]
        poly(
            pts if sign > 0 else pts[::-1],
            "Growth",
            uv=[(0.02, 0.02), (0.98, 0.02), (0.98, 0.98), (0.02, 0.98)],
        )
    N = [16, 22, 32][tier]
    rows = []
    for j in range(N + 1):
        f = j / N
        y = yf - 0.058 + (yb - yf + 0.116) * f
        depth = 0.132 + 0.059 * sin(y * 2.44 + 0.79 * sign) + F.uniform(-0.047, 0.05)
        lip = 3.96 + F.uniform(-0.028, 0.034)
        row = [
            p(0, y, 0.154),
            p(3.54, y, depth + 0.052),
            p(lip - 0.04, y, depth),
            p(lip, y, depth * 0.16 - 0.059),
        ]
        if tier:
            row.insert(1, p(1.83, y, 0.183 + F.uniform(-0.034, 0.028)))
        rows.append(row)
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        for k in range(len(a) - 1):
            quad(
                a[k],
                a[k + 1],
                b[k + 1],
                b[k],
                "Crust",
                True,
                [
                    (i / N, 1 - a[k].x * sign / 4),
                    (i / N, 1 - a[k + 1].x * sign / 4),
                    ((i + 1) / N, 1 - b[k + 1].x * sign / 4),
                    ((i + 1) / N, 1 - b[k].x * sign / 4),
                ],
            )
    for j in [0, -1]:
        row = rows[j]
        y = row[0].y
        shape = row[:] + [p(xf, y, -0.123), p(0, y, -0.123)]
        poly(shape if sign * (1 if j == 0 else -1) < 0 else shape[::-1], "Snow")
    for a in [-4.58, -2.26, -1.83, 0.89, 3.48, 4.49]:
        for j in range([2, 3, 5][tier]):
            y = a + j * 0.083 + F.uniform(-0.02, 0.02)
            q = p(3.968, y, 0.036)
            cylinder(
                q,
                q - Z * (F.uniform(0.133, 0.53) if j == 0 else F.uniform(0.081, 0.324)),
                F.uniform(0.018, 0.041),
                "Ice",
                3 + tier,
                0,
            )


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading, R, F
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["003", "003-medium", "003-high"].index(key)
    R = Random(433)
    F = Random(733)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    base()
    for i in range(4):
        wall(i)
    for s in [-1, 1]:
        roof(s)
    log(5.295 * Z, Y, -5.22, 5.28, 0.161, [8, 10, 12][tier])
    cylinder(-Y * 5.215 + Z * 5.393, Y * 5.275 + Z * 5.393, 0.154, "Snow", 8)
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
            name="Alpine | Saddlenotch barn",
            vertices=points,
            faces=faces,
            uvs={"Barn surface": uvs},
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
