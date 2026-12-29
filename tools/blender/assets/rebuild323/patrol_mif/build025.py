"""MifBlender construction of the ski patrol station and its winter detailing."""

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
TMP = Path("/home/siduck/ssd/tmp/patrol_mif_025")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["025"]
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
            "Ice": (0.065, 0.48),
            "Heart": (0.159, 0.159),
            "Zinc": (0.92, 0.675),
            "Iron": (0.954, 0.64),
            "Tread": (1.79, 0.51),
            "Door": (2.84, 0.761),
            "Vermilion": (2.52, 0.46),
        }.get(mat, (2.736, 0.79))
        if mat == "Vermilion":
            # Keep chipped paint and the narrow shadow at the two edges of
            # each jamb in register with the grain along its length.
            band = 0.5 if max(p.z for p in points) - min(p.z for p in points) > 1 else 0.0
            uv = [
                (0.015 + 0.97 * (u - min(a)) / (max(a) - min(a)),
                 band + 0.007 + 0.486 * (v - min(b)) / (max(b) - min(b)))
                for u, v in zip(a, b)
            ]
        elif mat == "Snow" and abs(normal.z) > 0.068:
            # Continuous projection in world space, including the shaped skirts.
            uv = [(0.5 + 0.195 * p.x, 0.645 + 0.141 * p.y + 0.0021 * p.z) for p in points]
        else:

            def unit(q, scale):
                start = min(q)
                step = min(1 / scale, 0.98 / max(1e-6, max(q) - start))
                offset = seed.uniform(0.005, 0.995 - (max(q) - start) * step)
                return [offset + (v - start) * step for v in q]

            uv = list(zip(unit(a, su), unit(b, sv)))
    if mat == "Tread":
        if (
            min(p.z for p in points) > 0.206
            and max(p.z for p in points) < 0.208
            and all(p.y < -1.92 for p in points)
        ):
            uv = [
                (
                    0.011 + 0.978 * (p.x - 0.314) / 1.432,
                    0.506 + 0.485 * (p.y + 2.44852) / 0.494,
                )
                for p in points
            ]
        else:
            uv = [(a, b * 0.495) for a, b in uv]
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


WIN = {0: (-0.83, 1.24, 1.58, 2.88), 1: (0, 1.5, 1.34, 2.78), 3: (0, 1.5, 1.34, 2.78)}
BASE = 0.175
HEAD = 3.302
WIDTH = 2.37997


def walls():
    # Retain the keyed below-grade foundation and fit a continuous timber sole.
    block(0, -1.991, 1.991, -1.991, 1.991, -0.99994, 0.173, "Tread")
    for s in range(4):
        block(s, -2.003, 2.003, 1.949, 2.01, 0.025, 0.19, "Tread", "FDU")
        block(s, 1.803, 2.026, 1.811, 2.026, 0.147, 3.305, "Fir", "FRBL")
        if tier:
            block(s, -2.018, -1.995, 2.021, 2.038, 0.188, 3.29, "Spruce", "FLR")
            block(s, 1.796, 1.82, 2.02, 2.037, 0.178, 3.277, "Spruce", "FLR")
        for j in range(18):
            zl = BASE + j * (HEAD - BASE) / 18
            zh = BASE + (j + 1) * (HEAD - BASE) / 18
            strips = [(-1.859, 1.852)]
            if s == 0:
                strips = [(-1.859, 0.404), (1.656, 1.852)]
            if s in WIN:
                x, w, lo, hi = WIN[s]
                if zl > lo - 0.093 and zh < hi + 0.097:
                    strips = [
                        (-1.859, x - w * 0.5 + 0.009),
                        (x + w * 0.5 - 0.009, strips[0][1]),
                    ] + strips[1:]
            for l, r in strips:
                lap(s, j, l, r, zl, zh)


def lap(s, j, l, r, zl, zh):
    # Each lap has a sloped face and a separate timber underside.
    row = (j + (4, 11, 16, 8)[s]) % 24 + (24 if s in (1, 2) else 0)
    t0 = 0.011 + (l + 1.86) * 0.257
    t1 = 0.011 + (r + 1.86) * 0.257
    if s in (1, 2):
        t0, t1 = 1 - t0, 1 - t1

    def panel(lower, upper, d0, d1, y0, y1):
        poly(
            [
                point(s, l, d0, lower),
                point(s, r, d0, lower),
                point(s, r, d1, upper),
                point(s, l, d1, upper),
            ],
            "Siding",
            uv=[
                (t0, (row + y0) / 48),
                (t1, (row + y0) / 48),
                (t1, (row + y1) / 48),
                (t0, (row + y1) / 48),
            ],
        )

    if tier == 2:
        panel(zl, zl + 0.013, 1.956, 1.964, 0.07, 0.119)
        panel(zl + 0.013, zh, 1.964, 1.93, 0.119, 0.951)
    else:
        panel(zl, zh, 1.957, 1.93, 0.07, 0.951)
    poly(
        [
            point(s, l, 1.93, zl),
            point(s, r, 1.93, zl),
            point(s, r, 1.957 if tier < 2 else 1.956, zl),
            point(s, l, 1.957 if tier < 2 else 1.956, zl),
        ],
        "Door",
        AX[s],
    )


def drift(s, l, r, b, f, z, rise, segments, seed):
    # The exposed ridge follows the edge of the sill or the cleared step.
    rnd = Random(seed)
    grid = []
    for j in range(segments + 1):
        t = j / segments
        h = rise * rnd.uniform(0.77, 1.14) * (0.22 if j in (0, segments) else 1)
        x = l + t * (r - l)
        d = f + (f - b) * rnd.uniform(-0.08, 0.023)
        if rise < 0.06:
            d -= 0.207 * (0.5 + 0.5 * sin(t * 7.1 + seed))
            h *= 0.35 + 0.55 * (0.5 + 0.5 * cos(t * 5 + seed))
        pts = [
            point(s, x, b, z + h * 0.91),
            point(s, x, b + (d - b) * 0.68, z + h),
            point(s, x, d, z - 0.005),
        ]
        if grid:
            prev = grid[-1]
            for k in (0, 1):
                poly([prev[k + 1], pts[k + 1], pts[k], prev[k]], "Snow", smooth=True)
        grid.append(pts)
    poly(grid[0][::-1], "Snow")
    poly(grid[-1], "Snow")


def windows():
    for s, (x, w, lo, hi) in WIN.items():
        l, r = x - w / 2, x + w / 2
        q = [
            point(s, l, 1.904, lo),
            point(s, r, 1.904, lo),
            point(s, r, 1.904, hi),
            point(s, l, 1.904, hi),
        ]
        p, qx = {0: (0.134, 0.945), 1: (0.81, 0.065), 3: (0.02, 0.86)}[s]
        v0, v1 = (0.30, 0.99) if s == 0 else (0.015, 0.985)
        poly(q, "Glass", uv=[(p, v0), (qx, v0), (qx, v1), (p, v1)])
        for pos in (l, r):
            block(
                s,
                pos - 0.047,
                pos + 0.047,
                1.89,
                2.016,
                lo - 0.028,
                hi + 0.032,
                "Sash",
                "FLR",
            )
            if tier:
                offset = 0.036 if pos == l else -0.036
                block(
                    s,
                    pos + offset - 0.015,
                    pos + offset + 0.015,
                    1.998,
                    2.028,
                    lo,
                    hi,
                    "Sash",
                    "FLR",
                )
        block(
            s,
            l - 0.119,
            r + 0.119,
            1.908,
            2.045,
            hi - 0.033,
            hi + 0.082,
            "Spruce",
            "FUDRL",
        )
        block(
            s,
            l - 0.141,
            r + 0.141,
            1.893,
            2.164,
            lo - 0.097,
            lo + 0.021,
            "Spruce",
            "FUDRL",
        )
        block(s, x - 0.034, x + 0.034, 1.898, 1.962, lo, hi, "Tread", "FLR")
        if s:
            mid = (hi + lo) / 2
            block(s, l, r, 1.899, 1.965, mid - 0.036, mid + 0.036, "Tread", "FUD")
        else:
            for j in range(5):
                bottom = hi - 0.156 * (j + 1)
                block(
                    s,
                    l + 0.04,
                    r - 0.04,
                    1.921,
                    2.024,
                    bottom,
                    bottom + 0.117,
                    "Zinc",
                    "FDU",
                )
                if tier:
                    block(
                        s,
                        l + 0.048,
                        r - 0.048,
                        2.008,
                        2.033,
                        bottom + 0.009,
                        bottom + 0.03,
                        "Sash",
                        "FDU",
                    )
            for pos in (l + 0.048, r - 0.048):
                block(
                    s,
                    pos - 0.015,
                    pos + 0.015,
                    1.999,
                    2.038,
                    lo + 0.007,
                    hi,
                    "Zinc",
                    "FLR",
                )
        if tier:
            block(
                s,
                l - 0.105,
                r + 0.105,
                2.04,
                2.055,
                hi + 0.018,
                hi + 0.047,
                "Sash",
                "FDU",
            )
            block(
                s,
                l - 0.132,
                r + 0.132,
                2.155,
                2.175,
                lo - 0.068,
                lo - 0.045,
                "Sash",
                "FDU",
            )
        drift(
            s,
            l - 0.108,
            r + 0.113,
            1.942,
            2.158,
            lo + 0.023,
            0.093,
            (6, 10, 15)[tier],
            70 + s,
        )


def entry():
    l, r = 0.523, 1.537
    # Beyond the green reveal is a recessed vermilion liner. Fit a shadow
    # board behind the sawn door leaves so light cannot pass between them.
    block(0, 0.396, 1.664, 1.704, 1.767, 0.116, 3.309, "Iron", "F")
    for a in (0.403, 1.657):
        block(0, a - 0.032, a + 0.032, 1.743, 1.986, 0.152, 3.306, "Fir", "FLR")
    for a in (0.433, 1.515):
        block(0, a, a + 0.112, 1.772, 1.897, 0.152, 2.573, "Vermilion", "FLR")
    block(0, 0.383, 1.677, 1.78, 1.916, 2.542, 2.694, "Vermilion", "FUDRL")
    for j in range(7):
        start = l + j * (r - l) / 7
        width = (r - l) / 7 - 0.011
        block(
            0,
            start,
            start + width,
            1.76,
            1.812 + 0.006 * sin(j * 8),
            0.148,
            2.558,
            "Door",
            "FLR" if tier else "F",
        )
        block(
            0,
            0.426 + j * 0.173,
            0.426 + j * 0.173 + 0.168,
            1.756,
            1.863,
            2.67,
            3.313,
            "Door",
            "F",
        )
    for z in (0.624, 1.942):
        block(
            0, l + 0.047, r - 0.047, 1.803, 1.857, z - 0.065, z + 0.06, "Fir", "FUDLR"
        )
        if tier:
            for x in (0.641, 1.423):
                pipe(point(0, x, 1.84, z), point(0, x, 1.869, z), 0.017, 6, "Zinc")
    block(0, 1.374, 1.442, 1.801, 1.838, 1.121, 1.417, "Zinc", "FLRUD")
    pipe(
        point(0, 1.411, 1.827, 1.317),
        point(0, 1.411, 1.94, 1.317),
        0.027,
        (5, 7, 9)[tier],
        "Iron",
    )
    block(0, 1.257, 1.437, 1.904, 1.952, 1.301, 1.336, "Zinc")
    if tier:
        block(0, 1.395, 1.421, 1.827, 1.846, 1.163, 1.218, "Iron", "FLRUD")
        for h in (0.613, 1.913):
            block(0, 0.53, 0.695, 1.851, 1.871, h - 0.026, h + 0.052, "Iron", "FLRUD")
            pipe(
                point(0, 0.553, 1.885, h - 0.049),
                point(0, 0.553, 1.885, h + 0.077),
                0.02,
                6,
                "Zinc",
            )
    # One broad, swept tread with three wet planks and residue at its ends.
    block(0, 0.347, 1.715, 1.914, 2.421, -0.055, 0.163, "Tread", "FRLU")
    for j in range(3):
        f = 2.44852 - 0.166 * j
        block(0, 0.314, 1.746, f - 0.162, f, 0.151, 0.207, "Tread", "FULR")
    if tier:
        block(0, 0.324, 1.733, 2.438, 2.447, 0.14, 0.157, "Iron", "FDU")
        for i in range(3):
            x = 0.417 + i * 0.597
            pipe(point(0, x, 2.351, 0.198), point(0, x, 2.351, 0.211), 0.014, 5, "Iron")
    # Return the underside of the front nosing and close the narrow board
    # gap so the side elevation shows the tread bearing on the riser.
    block(0, 0.349, 1.714, 1.938, 2.439, 0.139, 0.152, "Tread", "FDRL")
    for j, x in enumerate((0.325, 1.596)):
        drift(0, x, x + 0.137, 1.961, 2.372, 0.208, 0.041, (3, 5, 8)[tier], 660 + j)


def eaves():
    # Dark drip edge, slim green fascia and a separate soffit with warm
    # square purlin ends. Side purlins frame into the outermost long pair.
    block(0, -2.351, 2.351, -2.351, 2.351, 3.28, 3.425, "Fir", "D")
    # Slim routed timber lips set back from the galvanized edge.
    if not tier:
        for s in range(4):
            block(s, -2.377, 2.377, 2.365, 2.378, 3.289, 3.311, "Fir", "FD")
    block(0, -WIDTH, WIDTH, -WIDTH, WIDTH, 3.438, 3.479, "Iron", "FRBL")
    # A frosted upper flange keeps the exposed side edge from reading as
    # raised black rails when the camera looks down the length of the roof.
    block(0, -WIDTH, WIDTH, -WIDTH, WIDTH, 3.438, 3.479, "Ice", "U")
    for s in range(4):
        block(s, -2.376, 2.376, 2.317, 2.375, 3.274, 3.45, "Spruce", "FUD")
        if tier:
            block(s, -2.377, 2.377, 2.365, 2.378, 3.289, 3.312, "Fir", "FDU")
            block(s, -2.373, 2.373, 2.364, 2.379, 3.421, 3.439, "Sash", "FDU")
        xs = (
            [-2.164 + j * 0.7215 for j in range(7)]
            if s % 2 == 0
            else [-1.733 + j * 0.858 for j in range(5)]
        )
        for p in xs:
            block(
                s,
                p - 0.071,
                p + 0.071,
                1.92 if s % 2 == 0 else 1.905,
                2.364,
                3.134,
                3.283,
                "Tread",
                "FLRD",
                end="Heart",
            )
            if tier == 2:
                block(
                    s,
                    p - 0.057,
                    p + 0.057,
                    2.353,
                    2.372,
                    3.146,
                    3.268,
                    "Tread",
                    "FLRD",
                    end="Heart",
                )
    # Partial melt line under the shaded, windward edge.
    for j, t in enumerate(
        [
            -2.01,
            -1.836,
            -1.697,
            -1.541,
            -1.27,
            -1.134,
            -0.952,
            -0.567,
            -0.373,
            -0.212,
            -0.012,
        ]
    ):
        h = 0.143 + 0.196 * (0.5 + 0.5 * cos(j * 2.18))
        pipe(
            point(0, t, 2.339, 3.301),
            point(0, t - 0.007, 2.348, 3.275 - h),
            0.011 + 0.005 * abs(sin(j)),
            (3, 5, 7)[tier],
            "Ice",
            0,
        )


def weather():
    rnd = Random(1199)
    # The denser slab follows the deck. A broken lip gives way to a thin,
    # softly wind-scoured upper surface instead of an overhanging cap.
    n = (7, 12, 19)[tier]
    layers = [[], [], []]
    for side in range(4):
        for j in range(n):
            u = 2 * j / n - 1
            depth = 2.375 - rnd.uniform(0.001, 0.013)
            # Wind thins the snow at the southwest corner and combs it
            # into shallow ridges that stay in place between mesh tiers.
            crest = 0.106 + 0.019 * sin(side * 4 + u * 4.129) + 0.013 * cos(13 * u + side)
            rim = crest * (1 - 0.42 * abs(u)**5) + rnd.uniform(-0.019, 0.019)
            layers[0].append(point(side, depth * u, depth, 3.469))
            d = depth - rnd.uniform(0.006, 0.039)
            layers[1].append(point(side, d * u, d, 3.485 + rim * 0.61))
            v = depth - rnd.uniform(0.104, 0.228)
            layers[2].append(point(side, v * u, v, 3.507 + rim))
    for ring, upper in itertools.pairwise(layers):
        for i in range(len(ring)):
            side = ((i - 1) // n) % 4
            pts = [ring[i - 1], ring[i], upper[i], upper[i - 1]]
            # Unfold the steep crust across the bottom strip of the atlas.
            # Include the shoulder depth so texture remains crisp at the turn.
            uv = [(0.5 + 0.206 * p.dot(AX[side]),
                   0.019 + 0.86 * (p.z - 3.469) + 0.41 * (2.378 - p.dot(OUTWARD[side])))
                  for p in pts]
            poly(pts, "Snow", uv=uv, smooth=True)
    lip = layers[-1]
    center = V((-0.44, 0.32, 3.694))
    for i in range(len(lip)):
        poly([lip[i - 1], lip[i], center], "Snow", smooth=True)
    for s, x, rx, h in [(0, -1.147, 0.751, 0.221), (1, -0.562, 0.834, 0.21)]:
        n = (9, 12, 19)[tier]
        edge = []
        for j in range(n):
            a = tau * j / n
            edge.append(
                point(
                    s,
                    x + rx * cos(a) * (1 + 0.094 * cos(4 * a)),
                    1.967 + 0.341 * sin(a),
                    -0.019,
                )
            )
        peak = point(s, x - 0.146, 1.991, h)
        if tier:
            arc = [
                edge[i].lerp(peak, 0.621 + 0.074 * sin(i * 3))
                + Z * (0.038 * sin(i * 1.454) + 0.021)
                for i in range(n)
            ]
            for i in range(n):
                poly([edge[i], edge[i - 1], arc[i - 1], arc[i]], "Snow", smooth=True)
            edge = arc
        for i in range(n):
            poly([edge[i], edge[i - 1], peak], "Snow", smooth=True)


def aerial():
    pipe(V((1.35, 1.55, 3.45)), V((1.35, 1.55, 5.56)), 0.033, (5, 7, 9)[tier], "Iron")
    block(0, 1.218, 1.349, -1.577, -1.523, 4.842, 4.891, "Iron")
    block(0, 1.185, 1.243, -1.598, -1.503, 4.744, 4.978, "Zinc")
    if tier:
        for z in (3.674, 4.865):
            pipe(
                V((1.35, 1.55, z - 0.039)), V((1.35, 1.55, z + 0.041)), 0.051, 8, "Iron"
            )


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["025", "025-medium", "025-high"].index(key)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    for part in [walls, windows, entry, eaves, weather, aerial]:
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
            "name": "Alpine | Ski patrol 025",
            "vertices": points,
            "faces": faces,
            "uvs": {"Patrol joinery": uvs},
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
