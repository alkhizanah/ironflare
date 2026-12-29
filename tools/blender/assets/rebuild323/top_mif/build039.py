"""Summit terminal. Local Y points towards the incoming span."""

import itertools
import json
import random
import sys
from math import cos, pi, sin, tau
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
TMP = Path("/home/siduck/ssd/tmp/top_mif_039")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["039"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


RECT = [(0.002, 0.002), (0.998, 0.002), (0.998, 0.998), (0.002, 0.998)]
SIGNS = (-1, 1)
U = random.uniform


def material(name):
    mat = bpy.data.materials.new("Summit | " + name)
    mat.use_nodes = True
    tree = mat.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.load(str(TMP / (name + ".jpg")))
    node.image.pack()
    node.location = (-520, 270)
    bs = tree.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = {
        "Marine": 0.50,
        "Flange": 0.7,
        "Bearing": 0.44,
        "Spun": 0.39,
        "Iron": 0.51,
        "Glazing": 0.30,
        "Snow": 0.62,
        "Cornice": 0.65,
    }.get(name, 0.78)
    bs.inputs["Metallic"].default_value = {
        "Spun": 0.51,
        "Iron": 0.29,
        "Marine": 0.26,
        "Rope": 0.31,
        "Flange": 0.065,
        "Bearing": 0.31,
    }.get(name, 0)
    bs.inputs["Specular IOR Level"].default_value = 0.19
    tree.links.new(node.outputs[0], bs.inputs["Base Color"])
    glow = {
        "Snow": 0.39,
        "Pine": 0.21,
        "Iron": 0.183,
        "Bearing": 0.183,
        "Marine": 0.155,
        "Flange": 0.215,
        "Glazing": 0.115,
        "Plate": 0.083,
    }
    if name in glow:
        tree.links.new(node.outputs[0], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = glow[name]
    return mat.name


def idx(p):
    key = tuple(p)
    if key not in refs:
        refs[key] = len(verts)
        verts.append(key)
    return refs[key]


def face(points, mat, axis=None, uv=None):
    p = list(map(V, points))
    if uv is None:
        normal = (p[1] - p[0]).cross(p[2] - p[0]).normalized()
        along = Z if axis is None else axis
        if abs(along.dot(normal)) > 0.998:
            along = X if abs(normal.x) < 0.95 else Y
        across = along.cross(normal).normalized()
        along = normal.cross(across)
        w, l = {
            "Fir": (1.91, 4.74),
            "Dark": (2.2, 4.8),
            "Snow": (7.0, 7.0),
            "Bearing": (1.29, 1.97),
            "Frame": (1.5, 3.8),
            "Rope": (0.2, 0.62),
            "Footing": (1.92, 1.38),
        }.get(mat, (1.24, 2.36))
        rnd = Random(round(p[0].dot(V((197, -331, 138))) * 25))

        def fit(u, scale):
            a = [q.dot(u) for q in p]
            lo = min(a)
            m = min(1 / scale, 0.99 / max(0.00001, max(a) - lo))
            o = rnd.uniform(0.004, 0.996 - (max(a) - lo) * m)
            return [o + (x - lo) * m for x in a]

        uv = list(zip(fit(across, w), fit(along, l)))
        if mat == "Snow" and abs(normal.z) > 0.76:
            uv = [(0.5 + q.x * 0.101, 0.5 + q.y * 0.081) for q in p]
    faces.append([idx(q) for q in p])
    mats.append(names.setdefault(mat, len(names)))
    shading.append(mat in ("Snow", "Rope"))
    uvs.append(uv)


def panel(points, mat, normal):
    a, b, c = map(V, points[:3])
    if (b - a).cross(c - a).dot(normal) < 0:
        points = [points[i] for i in (1, 0, 3, 2)]
    face(points, mat, uv=RECT)


def plinth(a, b, w, d, mat, guide=Z, cut=0, caps=True):
    a, b = V(a), V(b)
    k = (b - a).normalized()
    i = guide.cross(k).normalized()
    if i.length < 0.1:
        i = (Y if abs(k.y) < 0.95 else X).cross(k).normalized()
    j = k.cross(i)
    x, y = w * 0.5, d * 0.5
    rect = [(-x, -y), (x, -y), (x, y), (-x, y)]
    if cut:
        rect = [
            (-x + cut, -y),
            (x - cut, -y),
            (x, -y + cut),
            (x, y - cut),
            (x - cut, y),
            (-x + cut, y),
            (-x, y - cut),
            (-x, -y + cut),
        ]
    lower = [a + i * t + j * s for t, s in rect]
    upper = [b + i * t + j * s for t, s in rect]
    for t in range(len(rect)):
        face([lower[t - 1], lower[t], upper[t], upper[t - 1]], mat, k)
    if caps:
        face(lower[::-1], mat)
        face(upper, mat)


def box(x, y, z, w, d, h, m, cut=0, caps=True):
    if w > max(d, h):
        plinth((x - w / 2, y, z), (x + w / 2, y, z), d, h, m, Z, cut, caps)
    elif d > h:
        plinth((x, y - d / 2, z), (x, y + d / 2, z), w, h, m, Z, cut, caps)
    else:
        plinth((x, y, z - h / 2), (x, y, z + h / 2), w, d, m, Z, cut, caps)


def turn(c, axis, profile, finish, n, close=False, caps=False):
    # Profiles are listed counterclockwise in (radius,height). The horizontal
    # wheel and the two upright guides share the same machined groove.
    c = V(c)
    i = Y if abs(axis.x) > 0.8 else X
    j = axis.cross(i)
    steps = [i * cos(k * tau / n) + j * sin(k * tau / n) for k in range(n)]
    rings = [[c + axis * h + s * r for s in steps] for r, h in profile]
    if close:
        rings.append(rings[0])
    for section, (a, b, m) in enumerate(zip(rings, rings[1:], finish)):
        for k in range(n):
            l = (k + 1) % n
            uv = None
            if m == "Flange":
                # Circumferential machined edge and enamel wear are registered to the groove.
                v0, v1 = (0.015, 0.985) if section == 0 else (0.985, 0.015)
                uv = [
                    ((k % 4) / 4, v0),
                    ((k % 4 + 1) / 4, v0),
                    ((k % 4 + 1) / 4, v1),
                    ((k % 4) / 4, v1),
                ]
            face([a[k], a[l], b[l], b[k]], m, axis, uv)
    if caps:
        face(rings[0][::-1], finish[0])
        face(rings[-1], finish[-1])


def tube(a, b, r, m, n=6, caps=False, r2=None):
    a, b = V(a), V(b)
    axis = (b - a).normalized()
    if abs(axis.x) < 0.001 or abs(axis.x) > 0.999:
        turn(
            a,
            axis,
            [(r, 0), (r if r2 is None else r2, (b - a).length)],
            [m],
            n,
            caps=caps,
        )
    else:
        plinth(a, b, 2 * r, 2 * r, m, caps=caps)


def drift(c, rx, ry, h, n):
    a = []
    b = []
    for k in range(n):
        t = tau * k / n + U(-0.12, 0.12)
        v = V((rx * cos(t), ry * sin(t), 0)) * U(0.91, 1.03)
        a.append(V(c) + v - Z * h * 0.07)
        b.append(V(c) + v * U(0.57, 0.87) + Z * h * U(0.38, 0.81))
    for k in range(n):
        face([a[k - 1], a[k], b[k], b[k - 1]], "Snow")
        face([b[k - 1], b[k], V(c) + Z * h], "Snow")


GAUGE = 1.82 * 1.3
CY = -3.24
HZ = 9.60
DECK = 3.96


def plate(c, w, h, out):
    out = V(out)
    u = Z.cross(out)
    if u.length < 0.5:
        u = X
    v = out.cross(u)
    panel(
        [
            V(c) + u * i * w / 2 + v * j * h / 2
            for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ],
        "Plate",
        out,
    )


def trestle():
    for s in SIGNS:
        for t in SIGNS:
            x, y = s * 3.75, 1 + 4 * t
            # Four spread footings, including the original below-grade key.
            limit = SPEC["hi"][0] if s > 0 else SPEC["lo"][0]
            box(
                (x - s * 0.54 + limit) / 2,
                y,
                -0.51406,
                abs(limit - x + s * 0.54),
                1.132,
                0.97212,
                "Footing",
            )
            box(x, y, 0.206, 1.258, 1.242, 0.513, "Footing", 0.061 if tier else 0)
            drift((x, y, 0.447), 0.652, 0.623, 0.143, 6 + tier * 2)
            box(x, y, 0.545, 0.804, 0.772, 0.164, "Bearing")
            plate((x, y, 0.632), 0.792, 0.762, Z)
            a, b = V((s * 3.79, y, 0.535)), V((s * 3.0, 1 + t * 3.10, 3.655))
            plinth(a, b, 0.449, 0.418, "Iron", Y, 0.026 if tier else 0, False)
            joint = a.lerp(b, (2.09 - a.z) / (b.z - a.z))
            plinth(
                joint,
                (s * 3.053, 1 + t * 0.35, 3.592),
                0.171,
                0.184,
                "Frame",
                Y,
                0,
                False,
            )
            box(s * 3.595, joint.y, 2.101, 0.123, 0.633, 0.416, "Frame")
            plate((s * 3.661, joint.y, 2.101), 0.602, 0.406, X * s)
            if tier:
                for xx in SIGNS:
                    for yy in SIGNS if tier == 2 else [t]:
                        bolt = V((x + 0.304 * xx, y + 0.296 * yy, 0.618))
                        tube(bolt, bolt + Z * 0.132, 0.061, "Spun", 5, True)
            if tier == 2:
                for k in SIGNS:
                    plinth(
                        a + X * 0.218 * k,
                        b + X * 0.218 * k,
                        0.042,
                        0.494,
                        "Iron",
                        Y,
                        0,
                        False,
                    )
        box(s * 3.397, 1, 2.09, 0.164, 7.123, 0.173, "Frame", caps=False)


def platform():
    box(0, 0.47, 3.734, 8.28, 9.74, 0.392, "Frame")
    box(0, 0.47, 3.922, 8.188, 9.688, 0.076, "Dark")
    for x in [-3.05, -1.14, 1.14, 3.05]:
        box(x, 0.46, 3.461, 0.227, 9.56, 0.204, "Frame")
    for s in SIGNS:
        for y in [-4.167, -2.4, 0, 2.7, 5.02]:
            plate((4.146 * s, y, 3.743), 0.263, 0.243, s * X)
        for x in [2.78, 3.88]:
            plate((s * x, -4.405, 3.746), 0.264, 0.265, -Y)
        # Weathered steel guard, snow on the crown.
        for x, y in [(2.574, -4.276), (4.01, -4.276), (4.01, -2.367)]:
            box(x * s, y, 4.542, 0.105, 0.11, 1.255, "Frame", caps=False)
            if tier:
                box(x * s, y, 4.002, 0.218, 0.215, 0.123, "Bearing")
        box(s * 3.283, -4.276, 5.161, 1.565, 0.124, 0.108, "Snow")
        box(s * 4.01, -3.305, 5.16, 0.124, 1.835, 0.108, "Snow")
        box(s * 3.283, -4.026, 3.991, 1.502, 0.719, 0.082, "Snow")
        box(s * 3.814, 1.017, 3.991, 0.59, 9.222, 0.074, "Snow")
        if tier == 2:
            for y in [-2.4, 5.02]:
                tube(
                    (4.14 * s, y, 3.743), (4.194 * s, y, 3.743), 0.061, "Spun", 6, True
                )
    for x in [-3.69, -2.11, -1.13, 1.13, 2.11, 3.69]:
        plate((x, 5.346, 3.744), 0.25, 0.245, Y)
    box(0, 4.954, 4.005, 7.114, 0.717, 0.132, "Snow")
    if tier:
        for x in [-3.03, -1.4, 1.37, 2.87]:
            drift((x, 4.846, 4.065), 0.749, 0.367, 0.158, 7)


def ramp():
    # The top edge is coplanar with the deck. The hinge spans both plates.
    y0 = -6.035
    y1 = -4.353
    normal = V((0, -0.64, y1 - y0)).normalized()
    top = [
        V((x, y, z))
        for x, y, z in [
            (-2.45, y0, 3.32),
            (2.45, y0, 3.32),
            (2.45, y1, 3.96),
            (-2.45, y1, 3.96),
        ]
    ]
    bot = [q - normal * 0.171 for q in top]
    face(top, "Grating", uv=RECT)
    face(bot[::-1], "Frame")
    for j in range(4):
        face([bot[j - 1], bot[j], top[j], top[j - 1]], "Bearing")
    box(0, -6.00294, 3.232, 4.939, 0.134, 0.208, "Yellow")
    tube((-2.5, -4.388, 3.909), (2.5, -4.388, 3.909), 0.085, "Spun", 6 + tier * 2, True)
    for s in SIGNS:
        x = s * 2.365
        plinth((x, -6.018, 3.367), (x, -4.358, 3.994), 0.166, 0.148, "Fir")
        plinth((x, -5.23, 3.393), (x, -4.285, 3.499), 0.141, 0.134, "Iron")
        box(x, -4.474, 3.756, 0.261, 0.228, 0.48, "Bearing")
        plate((x, -4.595, 3.754), 0.228, 0.406, -Y)
        if tier:
            for xx in [0.327, 2.165] if tier == 2 else [1.98]:
                tube(
                    (xx * s - 0.155, -4.388, 3.909),
                    (xx * s + 0.155, -4.388, 3.909),
                    0.106,
                    "Bearing",
                    6,
                    True,
                )


def wall_window(p, u, out):
    def bar(q, w, d, h, mat="Fir", caps=True):
        box(*q, w if u.x else d, d if u.x else w, h, mat, caps=caps)

    def pane(w, h):
        panel(
            [
                p + u * i * w / 2 + Z * j * h / 2
                for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ],
            "Glazing",
            out,
        )

    pane(1.261, 1.141)
    for s in SIGNS:
        bar(p + u * s * 0.675 + out * 0.065, 0.136, 0.184, 1.234, caps=False)
        bar(p + Z * 0.615 * s + out * 0.067, 1.495, 0.202, 0.126)
        bar(
            p + Z * (0.677 * s + 0.026) + out * 0.156, 1.451, 0.087, 0.04, "Snow", False
        )
    if tier:
        bar(p + out * 0.035, 1.256, 0.065, 0.046, caps=False)
        bar(p + out * 0.036, 0.042, 0.065, 1.109, caps=False)


def walls():
    for s in SIGNS:
        for y in [-2.38, 1.1, 4.58]:
            box(
                3.42 * s,
                y,
                7.475,
                0.356,
                0.327,
                7.096,
                "Fir",
                0.039 if tier else 0,
                False,
            )
        box(3.432 * s, 1.1, 7.925, 0.287, 6.973, 0.264, "Fir", caps=False)
        box(3.408 * s, 1.082, 10.914, 0.373, 7.196, 0.241, "Dark", caps=False)
        for x in [3.341, 3.232]:
            panel(
                [
                    (s * x, y, z)
                    for y, z in [
                        (-2.379, 3.955),
                        (4.58, 3.955),
                        (4.58, 10.956),
                        (-2.379, 10.956),
                    ]
                ],
                "Pine",
                s * X * (1 if x > 3.3 else -1),
            )
        wall_window(V((3.374 * s, 0, 6.046)), Y, X * s)
        if tier == 2:
            for j in range(1, 24, 2):
                y = -2.379 + 6.959 * j / 24
                if abs(y) < 0.91 or abs(y - 1.1) < 0.2:
                    continue
                box(s * 3.351, y, 7.462, 0.033, 0.042, 6.95, "Pine", caps=False)
    for y, v in [(4.62, 1), (4.49, -1)]:
        # Two bearing openings for the returning cable below the eave.
        for a, b, top in [
            (-3.365, -2.581, 10.98),
            (-2.581, -2.151, 10.446),
            (-2.151, 2.151, 10.98),
            (2.151, 2.581, 10.446),
            (2.581, 3.365, 10.98),
        ]:
            p = [(x, y, z) for x, z in [(a, 3.956), (b, 3.956), (b, top), (a, top)]]
            if v > 0:
                p.reverse()
            face(
                p,
                "Pine",
                uv=[((x + 3.365) / 6.73, (z - 3.956) / 7.024) for x, _, z in p],
            )
    for x in [-1.56, 0, 1.56]:
        wall_window(V((x, 4.663, 6.046)), X, Y)
    for x, w, h in [(-0.638, 1.038, 1.397), (0.975, 0.835, 1.93)]:
        box(x, 2.251, 3.958 + h / 2, w, 0.935, h, "Frame", 0.06 if tier else 0)
        box(x, 1.767, 3.968 + h / 2, w - 0.155, 0.05, h - 0.16, "Iron")
        plate((x, 1.737, 3.684 + h), w * 0.44, 0.357, -Y)
        if tier:
            for j in range(5):
                box(
                    x,
                    1.711,
                    3.553 + h + j * 0.065,
                    w * 0.4,
                    0.048,
                    0.035,
                    "Bearing",
                    caps=False,
                )


def roof():
    for y, v in [(-2.418, -1), (4.599, 1)]:
        box(0, y, 10.975, 6.987, 0.318, 0.302, "Fir")
        for side in SIGNS:
            p = [
                (-3.462, y + side * 0.079, 11.032),
                (3.462, y + side * 0.079, 11.032),
                (0, y + side * 0.079, 12.602),
            ]
            if side > 0:
                p.reverse()
            face(p, "Dark", uv=[(0.5 + x / 6.94, (z - 11.03) / 1.582) for x, _, z in p])
        if tier:
            box(0, y + v * 0.102, 11.787, 0.149, 0.159, 1.539, "Fir", caps=False)
    for s in SIGNS:
        plinth((0, 1.18, 12.639), (3.991 * s, 1.18, 10.884), 7.984, 0.20, "Dark", Z)
        for y in [-2.827, 5.171]:
            plinth((0, y, 12.633), (s * 4.027, y, 10.865), 0.191, 0.191, "Fir")
        box(3.942 * s, 1.18, 10.876, 0.183, 8.175, 0.208, "Dark")
        for i in range(6 + 2 * tier):
            y = -2.608 + 7.576 * i / (5 + 2 * tier)
            tip = V((3.849 * s, y, 10.872 - U(0.253, 0.62)))
            p = V((3.84 * s, y, 10.907))
            n = 3 + tier
            corners = [
                p + 0.048 * (cos(tau * j / n) * X + sin(tau * j / n) * Y)
                for j in range(n)
            ]
            for j in range(n):
                face([corners[j], corners[j - 1], tip], "Snow")
            if tier and i % 2 == 0:
                plinth(
                    (3.276 * s, y, 11.124), (s * 3.938, y, 10.827), 0.143, 0.145, "Dark"
                )
    # Windswept roof cap spanning both pitches as one snowpack.
    n = 4 + tier * 3
    rows = []
    for i in range(n + 1):
        y = -2.784 + 7.949 * i / n
        crest = SPEC["hi"][2] if i == n // 2 else 13.128 + U(-0.03, 0.024)
        row = [
            (-3.977, y, 10.932),
            (-3.971 + U(-0.049, 0.055), y, 11.207 + U(-0.042, 0.049)),
            (-3.803, y, 11.423 + U(-0.055, 0.036)),
            (0, y, crest),
            (3.814, y, 11.423 + U(-0.047, 0.041)),
            (3.964 + U(-0.04, 0.044), y, 11.198 + U(-0.043, 0.029)),
            (3.965, y, 10.938),
        ]
        rows.append(row)
    for a, b in itertools.pairwise(rows):
        for k in range(6):
            face([a[k], a[k + 1], b[k + 1], b[k]], "Snow")
    for row, s in [(rows[0], -1), (rows[-1], 1)]:
        p = row + [(0, row[0][1], 12.68)]
        if s < 0:
            p.reverse()
        face(p, "Snow")


def pulley():
    c = V((0, CY, HZ))
    n = (20, 28, 32)[tier]
    profile = [
        (2.387, -0.198),
        (2.387, -0.069),
        (GAUGE - 0.046, -0.053),
        (GAUGE - 0.046, 0.053),
        (2.387, 0.069),
        (2.387, 0.198),
        (2.104, 0.198),
        (2.104, -0.198),
    ]
    turn(
        c,
        Z,
        profile,
        ["Flange", "Spun", "Coal", "Spun", "Flange", "Spun", "Marine", "Spun"],
        n,
        True,
    )
    for k in range(6):
        vec = V((cos(k * tau / 6), sin(k * tau / 6), 0))
        plinth(c + vec * 0.26, c + vec * 2.159, 0.171, 0.209, "Marine", Z, 0, False)
        if tier:
            plinth(
                c + vec * 0.264 - Z * 0.104,
                c + vec * 2.153 - Z * 0.104,
                0.269,
                0.044,
                "Bearing",
                Z,
                0,
                False,
            )
        if tier == 2:
            plinth(
                c + vec * 0.262 + Z * 0.104,
                c + vec * 2.156 + Z * 0.104,
                0.258,
                0.05,
                "Bearing",
                Z,
                0,
                False,
            )
    # The installed station faces away from the line. Its full-size wire
    # passes through two rear fairleads and around the exposed downhill rim.
    # All bends and tangent runs are the same uninterrupted sweep.
    run = [(6.01004, 10.81), (4.895, 10.81), (4.52, 10.773), (-1.63, 9.612), (CY, HZ)]
    rings = []
    m = (4, 6, 8)[tier]

    def ring(p, radial):
        return [
            p + 0.0465 * (radial * cos(k * tau / m) + Z * sin(k * tau / m))
            for k in range(m)
        ]

    for y, z in run[:-1]:
        rings.append(ring(V((-GAUGE, y, z)), -X))
    for j in range(n // 2 + 1):
        angle = pi + j * tau / n
        radial = V((cos(angle), sin(angle), 0))
        rings.append(ring(c + radial * GAUGE, radial))
    for y, z in run[-2::-1]:
        rings.append(ring(V((GAUGE, y, z)), X))
    for a, b in itertools.pairwise(rings):
        for k in range(m):
            face((a[k - 1], b[k - 1], b[k], a[k]), "Rope", uv=RECT)


def drive():
    # Bearing plate overlaps the axle, crosshead and the two jamb brackets.
    c = V((0, CY, HZ))
    box(0, CY, 4.063, 1.28, 1.24, 0.222, "Bearing", 0.051 if tier else 0)
    box(0, CY, 4.247, 0.89, 0.88, 0.221, "Spun")
    box(0, CY, 6.833, 0.612, 0.574, 5.192, "Bearing", 0.079, caps=False)
    turn(
        c,
        Z,
        [
            (0.396, -0.352),
            (0.396, -0.239),
            (0.323, -0.239),
            (0.323, 0.207),
            (0.483, 0.207),
            (0.483, 0.319),
            (0.202, 0.319),
            (0.202, 0.913),
        ],
        ["Spun", "Iron", "Bearing", "Iron", "Spun", "Bearing", "Spun"],
        (10, 12, 16)[tier],
    )
    # The assembled bearing block has visible flanges on both sides.
    box(0, CY, 9.265, 0.762, 0.71, 0.106, "Spun")
    box(0, CY, 10.393, 6.727, 0.414, 0.431, "Bearing")
    box(0, CY, 10.275, 0.719, 0.688, 0.551, "Iron")
    box(0, CY, 10.558, 0.866, 0.749, 0.121, "Spun")
    plate((0, CY - 0.352, 10.265), 0.656, 0.445, -Y)
    for s in SIGNS:
        x = s * 3.18
        box(x, -2.886, 10.365, 0.428, 1.203, 0.502, "Iron")
        box(x, -3.507, 10.382, 0.479, 0.093, 0.514, "Spun")
        plate((x, -3.558, 10.382), 0.465, 0.5, -Y)
        plinth(
            (x, -3.192, 10.237),
            (s * 3.377, -2.448, 9.648),
            0.225,
            0.245,
            "Bearing",
            X,
            0,
            False,
        )
        plate((s * 3.39, -2.552, 9.688), 0.269, 0.327, -Y)
    for s in SIGNS:
        for q in SIGNS:
            x, y = s * 0.471, CY + q * 0.448
            tube((x, y, 4.16), (x, y, 4.334), 0.072, "Spun", 5 + tier, True)
            if tier:
                tube(
                    (s * 0.312, CY + q * 0.27, 9.90),
                    (s * 0.312, CY + q * 0.27, 10.019),
                    0.058,
                    "Bearing",
                    6,
                    True,
                )
            if tier == 2:
                for d in SIGNS:
                    x = s * 3.18 + d * 0.152
                    tube(
                        (x, -3.547, 10.382 + q * 0.156),
                        (x, -3.631, 10.382 + q * 0.156),
                        0.045,
                        "Spun",
                        6,
                        True,
                    )
    if tier:
        for z in [10.185, 10.605]:
            box(0, CY, z, 6.631, 0.525, 0.065, "Spun", caps=False)


def guide():
    # Rear pilot sheaves connect the two fairleads directly to the rear
    # posts. Each channel supports the rope at local height 10.81 m.
    box(0, 4.786, 10.265, 6.812, 0.38, 0.271, "Bearing")
    for s in SIGNS:
        x = GAUGE * s
        c = V((x, 4.895, 10.55))
        tube(c - X * 0.132, c + X * 0.132, 0.213, "Iron", 8 + 4 * tier, True)
        tube(c - X * 0.256, c + X * 0.256, 0.075, "Spun", 5 + 2 * tier, True)
        for q in SIGNS:
            box(x + q * 0.177, 4.878, 10.408, 0.087, 0.235, 0.447, "Frame")
            if tier == 2:
                tube(
                    c + X * (q * 0.093), c + X * (q * 0.133), 0.266, "Bearing", 12, True
                )
        if tier:
            plate((x, 4.983, 10.266), 0.35, 0.25, Y)


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["039", "039-medium", "039-high"].index(key)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    random.seed(39)
    for part in [trestle, platform, ramp, walls, roof, pulley, drive, guide]:
        part()
        print(part.__name__, sum(len(f) - 2 for f in faces), flush=True)
    cap = 2556 if tier == 0 else int(SPEC["cap"] * (1 + tier * 0.5))
    count = sum(len(f) - 2 for f in faces)
    print("TRIS", key, count, "CAP", cap, flush=True)
    assert count <= cap
    points = [list(p) for p in verts]
    for k in range(3):
        print(k, min(p[k] for p in points), max(p[k] for p in points), flush=True)
        assert abs(min(p[k] for p in points) - SPEC["lo"][k]) < 0.0001
        assert abs(max(p[k] for p in points) - SPEC["hi"][k]) < 0.0001
    response = op_create_mesh(
        {
            "name": "Alpine | Upper return 039",
            "vertices": points,
            "faces": faces,
            "uvs": {"Station": uvs},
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
