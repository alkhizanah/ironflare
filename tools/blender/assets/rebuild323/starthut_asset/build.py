"""Staged Alpine starthut in metres. Forward is negative Y."""

import os
import random
import sys
from math import cos, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

kit.TEX = Path(os.environ["TMPDIR"]) / "if-starthut037-asset"
X, Y, Z = kit.X, kit.Y, kit.Z
face, beam, tube, box = kit.face, kit.beam, kit.tube, kit.box
FULL = [(0.002, 0.002), (0.998, 0.002), (0.998, 0.998), (0.002, 0.998)]


def chamfer(x, y, z0, z1, w, d, c, m, bevel=0):
    def ring(z, q):
        a, b = w / 2 - q, d / 2 - q
        k = min(c, 0.65 * a, 0.65 * b)
        return [
            (x + dx, y + dy, z)
            for dx, dy in [
                (-a, -b + k),
                (-a + k, -b),
                (a - k, -b),
                (a, -b + k),
                (a, b - k),
                (a - k, b),
                (-a + k, b),
                (-a, b - k),
            ]
        ]

    rings = [ring(z0, 0), ring(z1 - bevel, 0)]
    if bevel:
        rings.append(ring(z1, bevel))
    kit.loft(rings, m, (None, m), axis=Z, scale=1.45)


def drift(origin, u, v, a, b, h, n):
    # The variable shoulder has its own UVs so the color does not stretch at the foot.
    last = None
    for i in range(n + 1):
        t = i / n
        f = 1 if 0 < i < n else 0.35
        section = [(-1, 0), (-0.85, 0.68), (-0.51, 0.92), (0.28, 1), (0.82, 0.76), (1, 0)]
        if not tier:
            section = [(-1, 0), (-0.68, 0.91), (0.51, 0.96), (1, 0)]
        if tier == 2:
            section.insert(3, (-0.13, 1.05))
        row = []
        for s, r in section:
            along = (2 * t - 1) * a / 2 + (h * 0.35 * r * (1 if i == 0 else -1) if i in (0, n) else 0)
            across = b * 0.5 * (s * (0.86 + 0.14 * f) + 0.045 * sin(i * 3.3 + s))
            rise = h * f * r * (1 + 0.09 * cos(i * 2.2 + s * 3)) - 0.006
            row.append(V(origin) + u * along + v * across + Z * rise)
        if last:
            for j in range(len(row) - 1):
                face([last[j], row[j], row[j + 1], last[j + 1]], "snow", smooth=True)
        if i in (0, n):
            face(row, "snow", u * (1 if i else -1))
        last = row


def deck():
    # Recess the foundation. One longitudinal frost footing under each post pair.
    for x in [-0.92, 0.92]:
        box(x, 0, -0.4725, 0.22, 4.24, 1.055, "wall", Z, skip="b")
    box(0, 0, 0.026, 2.266, 4.51, 0.065, "chestnut", Y, skip="2")
    box(0, 0.034, 0.118, 2.28, 4.492, 0.132, "heart", Y)
    # Nine actual boards with the UV wear continuous over the grooves.
    for i in range(9):
        a = -2.24 + i * 0.19
        b = a + 0.187
        z = 0.215 + 0.0025 * sin(i * 8.2)
        for front, back, z0, z1 in (
            [(a, a + 0.011, z - 0.010, z), (a + 0.011, b - 0.009, z, z), (b - 0.009, b, z, z - 0.008)]
            if tier
            else [(a, b, z, z)]
        ):
            face(
                [(-1.14, front, z0), (1.14, front, z0), (1.14, back, z1), (-1.14, back, z1)],
                "packed",
                Z,
                [
                    (0, (front + 2.24) / 1.71),
                    (1, (front + 2.24) / 1.71),
                    (1, (back + 2.24) / 1.71),
                    (0, (back + 2.24) / 1.71),
                ],
            )
        for q in [a, b] if tier else [a]:
            face(
                [
                    (-1.14, q, 0.18),
                    (1.14, q, 0.18),
                    (1.14, q, z - 0.008 * bool(tier)),
                    (-1.14, q, z - 0.008 * bool(tier)),
                ],
                "chestnut",
                -Y if q == a else Y,
            )
    box(0, 0.87, 0.207, 2.278, 2.809, 0.05, "oak", Y)
    face(
        [(-0.899, -0.522, 0.234), (0.899, -0.522, 0.234), (0.899, 1.5, 0.234), (-0.899, 1.5, 0.234)],
        "lining",
        Z,
        [FULL[j] for j in (0, 3, 2, 1)],
    )
    for s in [-1, 1]:
        box(s * 1.028, -1.373, 0.196, 0.225, 1.735, 0.039, "oak", Y, skip="0ab")
    box(0, -0.523, 0.235, 1.83, 0.094, 0.055, "heart")
    # The narrow outer wrap turns back onto the deck. Fasteners repeat on the flange only.
    cross = [
        (-2.253, 0.103),
        (-2.28, 0.114),
        (-2.28, 0.19),
        (-2.257, 0.215),
        (-2.216, 0.216),
        (-2.216, 0.194),
        (-2.244, 0.17),
        (-2.244, 0.106),
    ]
    for i, (p, q) in enumerate(zip(cross, cross[1:])):
        face(
            [(-1.135, *p), (1.135, *p), (1.135, *q), (-1.135, *q)],
            "kick" if i == 1 else "tin",
            uv=FULL if i == 1 else None,
        )
    for s in (-1, 1):
        face([(s * 1.135, *p) for p in cross], "tin", s * X)
        drift((1.029 * s, -1.344, 0.213), Y, -X, 1.73, 0.224, 0.143, 4 + 2 * tier)
    drift((0, 1.964, 0.231), X, Y, 2.272, 0.625, 0.242, 5 + 2 * tier)
    if tier:
        for i in range(8) if tier == 2 else []:
            x = 2.27 * (-0.46 + i * 0.92 / 7)
            tube((x, -2.278, 0.151), (x, -2.285, 0.151), 0.018, "white", 6, caps=(False, True))


def timber():
    # Horizontal overlapping weatherboards miter into square posts.
    for s in [-1, 1]:
        for y in [-0.46, 1.58]:
            if tier:
                chamfer(0.95 * s, y, 0.222, 2.916, 0.20, 0.20, 0.017, "chestnut")
            else:
                box(0.95 * s, y, 1.571, 0.2, 0.2, 2.7, "chestnut", skip="ab")
        box(s * 0.877, -0.554, 1.49, 0.14, 0.097, 2.53, "red", skip="ab")
        face(
            [
                (0.895 * s, -0.48, 0.22),
                (0.895 * s, 1.48, 0.22),
                (0.895 * s, 1.48, 2.88),
                (0.895 * s, -0.48, 2.88),
            ],
            "lining",
            -s * X,
            [FULL[j] for j in (0, 3, 2, 1)],
        )
    box(0, -0.496, 2.818, 2.04, 0.23, 0.157, "red")
    for s in [-1, 1]:
        tube((s * 0.89, -0.60, 2.817), (s * 0.89, -0.622, 2.817), 0.026, "tin", 6, caps=(False, True))
    kit.panel(0, 1.494, 0.229, 1.81, 2.69, "wall")
    box(0, 1.235, 0.994, 1.797, 0.508, 0.092, "oak", skip="ab1")
    kit.panel(0, 1.481, 2.185, 1.39, 0.452, "heart")
    for c, u, n, width in [
        (V((0, 1.593, 0)), X, Y, 0.899),
        (V((0.968, 0.56, 0)), Y, X, 0.96),
        (V((-0.968, 0.56, 0)), Y, -X, 0.96),
    ]:
        for i in range(10):
            z = 0.228 + i * 0.266
            extents = [(-width, width)]
            if n == X and 4 <= i < 9:
                extents = [(-width, -0.726), (-0.07, width)]
            profile = [(-0.012, 0), (0.031, 0), (0, 0.266)]
            if tier:
                profile = [(-0.012, 0), (0.026, 0.002), (0.031, 0.014), (0.001, 0.266)]
            if tier == 2:
                profile.insert(-1, (0.008, 0.253))
            for a, b in extents:
                for (v, r), (w, t) in zip(profile, profile[1:]):

                    def tile(p, q, h):
                        return c + u * p + n * q + Z * (z + h)

                    face(
                        [tile(a, v, r), tile(b, v, r), tile(b, w, t), tile(a, w, t)],
                        "leeward" if n == -X else "clapboard",
                        n if t - r > 0.004 else -Z,
                        [
                            (
                                (d / width * 0.45 + 0.50 if n != Y else 0.5 - d / width * 0.45),
                                (
                                    (i + (2 if n == Y else 0)) % 10
                                    + 0.021
                                    + 0.955 * h / 0.266
                                    + 0.22 * min(0, q - 0.019)
                                )
                                / 10,
                            )
                            for d, q, h in [(a, v, r), (b, v, r), (b, w, t), (a, w, t)]
                        ],
                    )
    for s, y in [(-1, -0.493), (1, 1.592)]:
        face([(-1.04, y, 2.878), (1.04, y, 2.878), (0, y, 3.565)], "wall", s * Y)
        if tier:
            for j in range(1, 4):
                z = 2.875 + j * 0.16
                box(
                    0,
                    y + s * 0.014,
                    z,
                    (3.554 - z) * 2.96,
                    0.042,
                    0.027,
                    "chestnut",
                    skip="ab" + ("1" if s == -1 else "3"),
                )


def window():
    x = 1.013
    face([(x, -0.195, 1.282), (x, 0.515, 1.282), (x, 0.515, 2.57), (x, -0.195, 2.57)], "glass", X, FULL)
    for y in [-0.197, 0.517]:
        box(1.03, y, 1.921, 0.166, 0.094, 1.31, "oak", skip="ab3")
        box(1.075, y, 1.126, 0.224, 0.09, 0.218, "oak", X, skip="a2")
        if tier:
            beam((1.033, y, 1.016), (1.244, y, 1.214), 0.062, 0.068, "heart", skip="ab")
    box(1.053, 0.16, 2.61, 0.18, 0.915, 0.131, "oak")
    box(1.146, 0.16, 1.229, 0.368, 0.944, 0.114, "heart")
    box(1.047, 0.16, 1.92, 0.065, 0.046, 1.28, "heart", skip="ab3")
    box(1.049, 0.16, 1.953, 0.066, 0.643, 0.046, "heart", skip="ab1")
    drift((1.207, 0.16, 1.282), Y, -X, 0.876, 0.225, 0.11, 4 + tier)
    if tier:
        for y in [-0.137, 0.457]:
            box(1.077, y, 1.922, 0.056, 0.031, 1.286, "heart", skip="ab3")


def roof():
    for s in (-1, 1):
        # Fascias and roof deck share the exact ridge mitre.
        shape = [(0, 3.512), (1.204 * s, 2.727), (1.223 * s, 2.876), (0, 3.674)]
        for a, b in [(-0.778, -0.68), (-0.68, 1.71), (1.71, 1.805)]:
            for i in range(3):
                p, q = shape[i], shape[i + 1]
                face(
                    [(p[0], a, p[1]), (p[0], b, p[1]), (q[0], b, q[1]), (q[0], a, q[1])],
                    "oak" if i == 1 else "chestnut",
                    [-Z, X * s, Z][i],
                    ax=Y,
                )
        for y, d in [(-0.778, -1), (1.805, 1)]:
            face([(x, y, z) for x, z in shape], "oak", Y * d, ax=(s, 0, -0.652))
            if tier:
                beam(
                    (0.01 * s, y + d * 0.012, 3.62),
                    (1.214 * s, y + d * 0.012, 2.831),
                    0.027,
                    0.036,
                    "heart",
                    skip="a",
                )
    # Transverse snow profiles have a single crown. Lower edge is tucked beneath the fascia.
    side = [
        (0, 4.0416),
        (0.178, 4.016),
        (0.92, 3.534),
        (1.150, 3.318),
        (1.244, 3.111),
        (1.256, 2.852),
        (1.236, 2.732),
        (1.206, 2.746),
    ]
    if tier:
        side.insert(2, (0.329, 3.945))
    if tier == 2:
        side.insert(-2, (1.246, 2.775))
    profile = [(-x, z) for x, z in side[:0:-1]] + side
    prev = None
    count = 8 + tier
    for j in range(count + 1):
        t = j / count
        end = j in (0, count)
        y = -0.764 + 2.553 * t
        if j == 1:
            y = -0.629
        if j == count - 1:
            y = 1.661
        row = []
        for x, z in profile:
            s = 1 if x > 0 else -1
            rel = abs(x) / 1.26
            extra = 0.029 * sin(j * 2.21 + s * 3.9 + z) * rel**3
            px = x + rel**2 * 0.008 * sin(j * 2.67 + s)
            pz = z + extra - 0.065 * end + 0.007 * sin(j * 1.84 + x * 6)
            if z < 2.97:
                pz += 0.176 * end + 0.029 * cos(j * 3.46 + s)
                px -= s * 0.057 * end
            py = y + (0.044 if j == 0 else -0.044 if j == count else 0) * (0.71 + sin(4 * x))
            row.append((px, py, pz))
        if prev:
            for k in range(len(row) - 1):
                face([prev[k], prev[k + 1], row[k + 1], row[k]], "snow", smooth=True)
        if end:
            for k in range(len(row) - 1):

                def bottom(p):
                    x, y, z = p
                    return (x, y, 3.613 - abs(x) * 0.652)

                p, q = row[k : k + 2]
                if abs(k - len(row) // 2 + 0.5) < len(row) // 2 - 1:
                    face([bottom(p), bottom(q), q, p], "snow", Y * (1 if j else -1))
                else:
                    keep = q if k == 0 else p
                    face([bottom(keep), q, p], "snow", Y * (1 if j else -1))
        prev = row


def clock():
    # A timber stand-off carries the clock just forward of the verge.
    box(0, -0.625, 3.12, 0.25, 0.271, 0.199, "chestnut", skip="ab")
    n = [20, 28, 36][tier]
    tube((0, -0.742, 3.12), (0, -0.834, 3.12), 0.232, "oak", n, caps=(True, False))
    ring = [(cos(i * tau / n), sin(i * tau / n)) for i in range(n)]
    face(
        [(x * 0.232, -0.834, 3.12 + z * 0.232) for x, z in ring],
        "dial",
        -Y,
        [(0.5 + 0.496 * x, 0.5 + 0.496 * z) for x, z in ring],
    )
    if tier:
        tube((0, -0.835, 3.12), (0, -0.85, 3.12), 0.015, "iron", 8, caps=(False, True))
        for phi, dist in [(-0.57, 0.138), (0.83, 0.125)]:
            a = V((0, -0.839, 3.12))
            beam(a, a + V((cos(phi), 0, sin(phi))) * dist, 0.009, 0.011, "iron", skip="a")


def gate():
    for s in [-1, 1]:
        x = s * 0.82
        if tier:
            chamfer(x, -1.91, 0.246, 1.194, 0.146, 0.15, 0.014, "oak")
        else:
            box(x, -1.91, 0.72, 0.146, 0.15, 0.956, "oak", skip="ab")
        chamfer(x, -1.91, 1.18, 1.324, 0.203, 0.203, 0.022, "amber", 0.042)
        box(x, -1.91, 0.228, 0.198, 0.212, 0.039, "tin", skip="0")
        box(x, -1.91, 0.292, 0.16, 0.162, 0.117, "iron", skip="0")
        if tier:
            for z in [0.277, 1.149]:
                tube((x, -1.974, z), (x, -2.01, z), 0.021, "tin", 6, caps=(False, True))
        # The latch at right is shorter. The pivot pin passes through the left straps.
        box(x * 0.956, -1.999, 0.865, 0.109, 0.041, 0.238 if s < 0 else 0.161, "tin", skip="2")
        if not tier:
            box(s * 0.744, -1.942, 0.861, 0.042, 0.116, 0.136, "tin", skip="ab")
        for sign in [-1, 1]:
            z = 0.865 + sign * (0.079 if s < 0 else 0.053)
            tube((x * 0.956, -2.016, z), (x * 0.956, -2.03, z), 0.017, "iron", 6, caps=(False, True))
    tube((-0.715, -1.965, 0.749), (-0.715, -1.965, 0.981), 0.026, "tin", 8 + tier * 2)
    for a, b, m in [(-0.747, -0.31, "red"), (-0.31, 0.092, "white"), (0.092, 0.746, "red")]:
        box((a + b) * 0.5, -1.94, 0.861, b - a, 0.089, 0.127, m, skip="ab")
    box(-1.037, -2.086, 0.873, 0.095, 0.102, 1.37, "heart", skip="a")
    box(-1.037, -2.097, 1.086, 0.202, 0.204, 0.266, "tin", Z, skip="0")
    if not tier:
        kit.panel(-1.037, -2.199, 0.953, 0.202, 0.266, "timer")
    if tier:
        for z in [0.947, 1.225]:
            box(-1.037, -2.097, z, 0.196, 0.197, 0.019, "iron")
        box(-1.037, -2.195, 1.086, 0.221, 0.032, 0.280, "iron", skip="0")
        kit.panel(-1.037, -2.212, 0.953, 0.202, 0.266, "timer")
        for s in (-1, 1):
            box(s * 0.743, -1.942, 0.861, 0.061, 0.122, 0.151, "tin")
        tube((-0.715, -1.965, 0.978), (-0.715, -1.965, 1.004), 0.039, "iron", 8, caps=(False, True))
    if tier == 2:
        for s in (-1, 1):
            for k in (-1, 1):
                for j in (-1, 1):
                    tube(
                        (s * 0.82 + 0.087 * k, -1.91 + 0.092 * j, 0.242),
                        (s * 0.82 + 0.087 * k, -1.91 + 0.092 * j, 0.265),
                        0.012,
                        "tin",
                        6,
                        caps=(False, True),
                    )


def starthut():
    for fn in [deck, timber, window, roof, clock, gate]:
        start = sum(len(f) - 2 for f in kit.faces)
        fn()
        print(fn.__name__, sum(len(f) - 2 for f in kit.faces) - start)


def save(key):
    global tier
    tier = ["037", "037-medium", "037-high"].index(key)
    spec = kit.SPEC["037"]
    cap = [1424, 2136, 2848][tier]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("starthut")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    starthut()
    lo, hi = map(V, (spec["lo"], spec["hi"]))
    a, b = V(map(min, zip(*kit.verts))), V(map(max, zip(*kit.verts)))
    print(key, "tris", sum(len(f) - 2 for f in kit.faces), "cap", cap, "bounds", a, b, flush=True)

    def fit(point):
        x, y, z = point
        return (
            x * hi.x / b.x if x >= 0 else x * lo.x / a.x,
            y * hi.y / b.y if y >= 0 else y * lo.y / a.y,
            z * hi.z / b.z if z >= 0 else z * lo.z / a.z,
        )

    mesh = kit.mesh
    mesh.from_pydata([fit(v) for v in kit.verts], [], kit.faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Alpine")
    uv.data.foreach_set("uv", [v for p in kit.uvs for v in p])
    for p, (m, s) in zip(mesh.polygons, kit.attrs):
        p.material_index = m
        p.use_smooth = s
    mesh.update()

    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) <= cap
    ob = bpy.data.objects.new("starthut", mesh)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(kit.DEST / (key + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(kit.DEST / (key + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
    )


if __name__ == "__main__":
    for name in sys.argv[sys.argv.index("--") + 1 :]:
        save(name)
