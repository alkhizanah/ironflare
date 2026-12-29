"""Build the three packed 008 log cabin tiers via MifBlender. Run paint008.py first."""

from math import cos, sin, tau
from mathutils import Vector as V
from pathlib import Path
from random import Random
import bpy, json, sys

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_mesh_quality, op_clean_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
TMP = Path("/home/siduck/ssd/tmp/cabin_mif_008")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["008"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def material(name):
    m = bpy.data.materials.new("Frostline | " + name)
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
        if m == "Pine":
            m = "Joinery"
        if m in ("Stonework", "Plinth"):
            axis = Z
        n = (points[1] - points[0]).cross(points[2] - points[0]).normalized()
        if abs(n.dot(axis)) > 0.999:
            axis = X if abs(n.x) < 0.95 else Y
        a = axis.cross(n).normalized()
        b = n.cross(a)
        su, sv = {
            "Granite": (1.65, 0.85),
            "Joinery": (1.58, 3.78),
            "Shade": (1.55, 3.4),
            "Gable": (2.9, 3.0),
            "Shutter": (0.604, 1.395),
            "Deck": (3.1, 3.04),
            "Stonework": (3.09, 3.08),
            "Plinth": (3.09, 3.08),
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
        return [
            p + u * w * i * 0.5 + v * h * j * 0.5
            for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]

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
            p + (u * cos(tau * k / segments) + v * sin(tau * k / segments)) * R
            for k in range(segments)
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


def log(center, u, l, r, radius, n, capL=True, capR=True, strip=0):
    # Every log mantle has its own grain offset. Independent saw cuts reuse an irregular heartwood study.
    side = Z.cross(u)
    rho = R.uniform(0.94, 1.025)
    theta = R.uniform(-0.07, 0.07)

    def ring(e):
        return [
            center
            + u * e
            + radius
            * (side * cos(i * tau / n + theta) + Z * sin(i * tau / n + theta) * rho)
            for i in range(n)
        ]

    a, b = ring(l), ring(r)
    start = strip / 3
    q = R.uniform(0, 1)
    if R.random() < 0.5:
        q += (r - l) / 3.52
        scale = -3.52
    else:
        scale = 3.52
    for k in range(n):
        j = (k + 1) % n
        x0 = start + k * 1.0 / (3 * n)
        x1 = start + (k + 1) * 1.0 / (3 * n)
        poly(
            [a[k], a[j], b[j], b[k]],
            "Pine",
            uv=[(x0, q), (x1, q), (x1, q + (r - l) / scale), (x0, q + (r - l) / scale)],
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
                (
                    0.5 + 0.48 * cos(rot + i * tau / n),
                    0.5 + 0.48 * sin(rot + i * tau / n),
                )
                for i in range(n)
            ],
        )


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


# Original building axes. The front is -Y, the chimney is at the east end of the ridge.
RIDGE = 1.25
FRONT = -1.66
REAR = 4.16
LEFT = -3.88
RIGHT = 3.88
BREAK = -1.87
EAVE = -4.75
TAIL = 5.08
PEAK = 6.51


def deck():
    # One metre of keyed foundation is required beneath terrain level.
    box(Y * RIDGE - Z * 0.236, 8.31, 6.25, 1.528, "Plinth")
    # A recessed continuous stone course shows through the two gaps below
    # the apron. Its ends key into the larger post footings.
    box(-4.277 * Y - 0.305 * Z, 6.56, 0.379, 1.39, "Plinth")
    for s in [-1, 1]:
        box(X * (s * 3.76) - 3.16 * Y - Z * 0.288, 1.132, 2.73, 1.424, "Plinth")
    box(-3.12 * Y + Z * 0.405, 8.71, 2.86, 0.175, "Shade")
    box(-3.12 * Y + Z * 0.527, 2.875, 8.735, 0.076, "Deck", Y)
    box(-4.68 * Y - Z * 0.36, 2.282, 0.64, 1.28, "Shade")
    box(-4.67 * Y + 0.311 * Z, 2.36, 0.659, 0.085, "Joinery")
    box(-4.542 * Y + 0.458 * Z, 2.284, 0.135, 0.227, "Shade")
    box(-4.603 * Y + 0.527 * Z, 2.397, 0.115, 0.078, "Joinery")
    for x in [-4.11, -1.37, 1.37, 4.11]:
        p = X * x - Y * 4.245
        beam(p + Z * 0.53, p + Z * 3.108, 0.229, 0.229, caps=False)
        for s in [-1, 1]:
            if abs(x + s * 0.71) < 4.23:
                beam(
                    p + Z * 2.506,
                    p + s * 0.61 * X + 3.106 * Z,
                    0.163,
                    0.146,
                    "Joinery",
                    caps=False,
                )
                # Exposed end of the dark dowel locking each brace into the beam.
                cylinder(
                    p + s * 0.564 * X + Z * 3.055 - Y * 0.098,
                    p + s * 0.564 * X + Z * 3.055 - Y * 0.122,
                    0.032, "Shade", 5,
                )
        if tier:
            for h in [0.617, 2.981]:
                box(p + Z * h, 0.262, 0.259, 0.093, "Shade")
        if tier == 2:
            for h in [0.72, 2.93]:
                cylinder(
                    p + Z * h - Y * 0.114, p + Z * h - Y * 0.131, 0.027, "Oxide", 6
                )
    beam(
        X * -4.974 - Y * 4.245 + Z * 3.127,
        X * 4.974 - Y * 4.245 + Z * 3.127,
        0.212,
        0.219,
        "Pine",
    )
    for s in [-1, 1]:
        for start, end in [
            (X * (s * 1.37) - Y * 4.245, X * (s * 4.11) - Y * 4.245),
            (X * (s * 4.11) - Y * 4.245, X * (s * 4.11) - Y * 1.732),
        ]:
            for h in [0.666, 1.485]:
                beam(start + Z * h, end + Z * h, 0.147, 0.114, "Joinery", caps=False)
            for k in range(1, 6):
                p = start.lerp(end, k / 6)
                beam(p + Z * 0.695, p + Z * 1.441, 0.091, 0.091, "Joinery", caps=False)
            if tier:
                d = (end - start).normalized()
                snowstrip(
                    start + d * 0.125 + Z * 1.543,
                    end - d * 0.125 + Z * 1.543,
                    0.117,
                    0.045,
                    7 + tier * 3,
                )
    if tier:
        beam(
            -4.34 * X - 4.542 * Y + 0.464 * Z,
            4.34 * X - 4.542 * Y + 0.464 * Z,
            0.096,
            0.113,
            "Joinery",
        )
        for s in [-1, 1]:
            l, r = sorted((s * 1.28, s * 4.293))
            snowstrip(
                X * l - Y * 4.465 + Z * 0.566,
                X * r - Y * 4.465 + Z * 0.566,
                0.066,
                0.044,
                9,
            )


def opening(c, u, shutters=False):
    outside = u.cross(Z)

    def p(x, y, z):
        return c + x * u + y * outside + z * Z

    poly(
        [
            p(i * 0.67, 0.033, j * 0.658)
            for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ],
        "Glass",
        uv=[(0.5 * (x + int(shutters)), y) for x, y in [(0, 0), (1, 0), (1, 1), (0, 1)]],
    )
    for s in [-1, 1]:
        beam(
            p(s * 0.673, 0.116, -0.696),
            p(s * 0.673, 0.116, 0.696),
            0.132,
            0.332,
            "Joinery",
            outside,
            caps=False,
        )
        beam(
            p(-0.817, 0.137, s * 0.713),
            p(0.817, 0.137, s * 0.713),
            0.389,
            0.163,
            "Joinery",
        )
        if shutters:
            q = p(s * 1.077, 0.27, 0)
            beam(q - Z * 0.694, q + Z * 0.694, 0.595, 0.101, "Shutter", outside)
            for h in [-0.478, 0.478]:
                beam(
                    q - u * 0.303 + outside * 0.077 + Z * h,
                    q + u * 0.303 + outside * 0.077 + Z * h,
                    0.065,
                    0.102,
                    "Shutter" if tier else "Shade",
                )
                if tier:
                    beam(
                        q - u * 0.293 + outside * 0.118 + Z * h,
                        q + u * 0.293 + outside * 0.118 + Z * h,
                        0.023,
                        0.048,
                        "Oxide",
                        caps=False,
                    )
                    if tier == 2:
                        for x in [-0.221, 0.221]:
                            a = q + u * x + outside * 0.123 + Z * h
                            cylinder(a, a + outside * 0.028, 0.018, "Lead", 5)
        if tier:
            beam(
                p(0.588 * s, 0.086, -0.622),
                p(0.588 * s, 0.086, 0.622),
                0.055,
                0.109,
                "Shade",
                outside,
                caps=False,
            )
            beam(
                p(-0.605, 0.086, 0.608 * s),
                p(0.605, 0.086, 0.608 * s),
                0.11,
                0.052,
                "Shade",
                caps=False,
            )
    beam(
        p(0, 0.086, -0.656),
        p(0, 0.086, 0.656),
        0.057,
        0.084,
        "Joinery",
        outside,
        caps=False,
    )
    beam(p(-0.624, 0.086, 0), p(0.624, 0.086, 0), 0.082, 0.056, "Joinery", caps=False)
    # The jambs seat against a narrow square-hewn buck in the round log wall.
    for s in [-1, 1]:
        beam(
            p(-0.706, 0.073, 0.816 * s),
            p(0.706, 0.073, 0.816 * s),
            0.201,
            0.166,
            "Pine",
            caps=False,
        )
    if shutters:
        snowstrip(
            p(-0.706, 0.187, -0.629),
            p(0.706, 0.187, -0.629),
            0.163,
            0.055,
            6 + 2 * tier,
        )
        if tier:
            snowstrip(
                p(-0.71, 0.212, 0.791),
                p(0.71, 0.212, 0.791),
                0.136,
                0.073,
                6 + 2 * tier,
            )


def entry():
    def p(x, y, z):
        return X * x + Y * (FRONT - y) + Z * z

    box(p(0, 0.035, 1.907), 1.43, 0.111, 2.716, "Shade")
    for i in range(7):
        a = p(0.194 * (i - 3), 0.113, 0.565)
        beam(a, a + Z * 2.634, 0.186, 0.078, "Joinery", -Y, caps=False)
    for s in [-1, 1]:
        beam(
            p(0.744 * s, 0.153, 0.543),
            p(0.744 * s, 0.153, 3.279),
            0.165,
            0.292,
            "Joinery",
            -Y,
            caps=False,
        )
    box(p(0, 0.142, 3.276), 1.829, 0.322, 0.179, "Joinery")
    for h in [1.125, 2.591]:
        box(p(0.346, 0.187, h), 0.691, 0.071, 0.086, "Oxide")
        if tier:
            cylinder(
                p(0.665, 0.234, h - 0.091),
                p(0.665, 0.234, h + 0.091),
                0.041,
                "Oxide",
                6,
            )
            for x in [0.069, 0.298, 0.515]:
                cylinder(p(x, 0.221, h), p(x, 0.24, h), 0.021, "Lead", 5)
    box(p(-0.487, 0.181, 1.856), 0.09, 0.085, 0.294, "Oxide")
    box(p(-0.458, 0.245, 1.913), 0.233, 0.058, 0.052, "Oxide")
    if tier:
        box(p(0, 0.182, 0.579), 1.44, 0.337, 0.055, "Joinery")
    if tier == 2:
        for i in range(12):

            def pos(k):
                return p(
                    -0.487 + 0.072 * cos(k * tau / 12),
                    0.269,
                    1.795 + 0.096 * sin(k * tau / 12),
                )

            beam(pos(i), pos(i + 1), 0.024, 0.018, "Oxide", Y, caps=False)


def walls():
    # Cut slots for glass, frames and door. Log ends extend through the corner
    # joints, half a course out of phase on the gable walls.
    for side, (c, u, half) in enumerate(
        [
            (Y * FRONT, X, 4.36),
            (X * RIGHT + Y * RIDGE, Y, 3.345),
            (Y * REAR, -X, 4.36),
            (X * LEFT + Y * RIDGE, -Y, 3.345),
        ]
    ):
        if side % 2:
            beam(
                c - u * 2.93 + Z * 0.531,
                c + u * 2.93 + Z * 0.531,
                0.368,
                0.172,
                "Shade",
                caps=False,
            )
        for row in range(8):
            h = 0.711 + 0.391 * row + 0.061 * (side % 2)
            cuts = []
            if side == 0 and row < 7:
                cuts.append((-0.756, 0.756))
            if 2 <= row <= 5:
                if side == 0:
                    cuts.extend([(-3.044, -1.732), (1.732, 3.044)])
                if side in [2, 3]:
                    cuts.append((-0.651, 0.651))
            l = -half - R.uniform(-0.044, 0.057)
            r = half + R.uniform(-0.031, 0.066)
            if side % 2 and row == 7:
                l, r = -3.018, 3.018
            spans = []
            for a, b in sorted(cuts):
                spans.append((l, a))
                l = b
            spans.append((l, r))
            for j, (a, b) in enumerate(spans):
                log(
                    c + h * Z,
                    u,
                    a,
                    b,
                    0.229,
                    [8, 10, 14][tier],
                    j == 0,
                    j == len(spans) - 1,
                    [0, 1, 1, 2][side],
                )
        if side in [1, 3]:
            # Closed gable with vertical sawn infill facing outwards.
            n = u.cross(Z)
            a = c - 3.08 * u + 3.53 * Z
            b = c + 3.08 * u + 3.53 * Z
            apex = c + 6.475 * Z
            poly([a, b, apex], "Gable", uv=[(-0.55, 0.02), (1.55, 0.02), (0.5, 0.982)])
            beam(
                a + n * 0.128 + Z * 0.183,
                b + n * 0.128 + Z * 0.183,
                0.186,
                0.151,
                "Shade",
            )
            if tier:
                for x in [-2.44, -1.87, -1.31, -0.73, 0, 0.73, 1.31, 1.87, 2.44]:
                    if side == 1 and not x:
                        continue
                    p = c + u * x + n * 0.034
                    beam(
                        p + Z * 3.684,
                        p + Z * (6.322 - 0.921 * abs(x)),
                        0.055,
                        0.069,
                        "Pine",
                        n,
                        caps=False,
                    )
        if side == 0:
            for x in [-2.388, 2.388]:
                opening(c + X * x + Z * 2.076, u)
            entry()
        elif side in [2, 3]:
            opening(c + Z * 2.097, u, True)


def roof():
    def height(y):
        if y > RIDGE:
            return PEAK - (y - RIDGE) * 0.872
        if y < BREAK:
            return PEAK - (RIDGE - BREAK) * 0.908 - (BREAK - y) * 0.161
        return PEAK - (RIDGE - y) * 0.908

    def p(x, y, d=0):
        return x * X + y * Y + Z * (height(y) + d)

    def panel(a, b, x0=-5.071, x1=5.071):
        upper = [p(x0, a), p(x1, a), p(x1, b), p(x0, b)]
        lower = [q - Z * 0.137 for q in upper]
        poly(upper, "Shade", X)
        poly(lower[::-1], "Shade", X)
        ringjoin(lower, upper, "Pine", X, skip=(0, 2))

    for a, b in [(EAVE, BREAK), (BREAK, RIDGE), (RIDGE, TAIL)]:
        panel(a, b)
        for s in [-1, 1]:
            x = s * 5.036
            beam(p(x, a, -0.111), p(x, b, -0.111), 0.233, 0.248, "Joinery")
            if tier:
                beam(
                    p(x + s * 0.09, a, -0.216),
                    p(x + s * 0.09, b, -0.216),
                    0.087,
                    0.079,
                    "Shade",
                )
            if tier == 2:
                beam(
                    p(x + s * 0.085, a, -0.036),
                    p(x + s * 0.085, b, -0.036),
                    0.084,
                    0.064,
                    "Shade",
                )
    for y in [TAIL, EAVE, BREAK]:
        beam(p(-5.092, y, -0.116), p(5.092, y, -0.116), 0.127, 0.216, "Pine")
        if y != BREAK:
            over = 1 if y == TAIL else -1
            beam(
                p(-5.1, y + over * 0.05, -0.181),
                p(5.1, y + over * 0.05, -0.181),
                0.061,
                0.061,
                "Joinery",
            )
    for y in [FRONT, REAR]:
        beam(p(-4.87, y, -0.235), p(4.87, y, -0.235), 0.258, 0.267, "Pine")
    for j in range(12 + 2 * tier):
        x = -4.796 + 9.592 * j / (11 + 2 * tier)
        for a, b in [(EAVE + 0.023, BREAK + 0.013), (REAR - 0.105, TAIL - 0.073)]:
            beam(p(x, a, -0.181), p(x, b, -0.18), 0.135, 0.163, "Joinery", skip=(2,))
    # Distinct main and secondary snow lips, with a dark contact line over
    # the lean-to. X-stations share their crest to prevent daylight leaks.
    N = [18, 26, 36][tier]
    for lane, (sy, y0, y1, origin, deep) in enumerate([
            (-1, RIDGE, BREAK, 0, 420), (-1, BREAK, EAVE, 822, 202),
            (1, RIDGE, TAIL, 420, 402)]):
        overhang = y1 != BREAK
        rows = []
        melt = Random(8019 + 147*lane)
        for i in range(N + 1):
            x = (i / N - 0.5) * 10.16
            bank = .039*sin(x*2.5+lane*2) + .023*cos(x*5.4-sy)
            thin = .063 * max(0, cos(x*2.98 + lane - .4))**5
            thick = max(.049, .132 + bank - thin + melt.uniform(-.039, .032))
            crest = .21 + .022*cos(x*2.11) + .018*sin(x*7.1) + .012*cos(x*13.74)
            lip = y1 + sy * (.076 + .036*sin(x*1.7+lane) + melt.uniform(-.009, .049))
            h = .207 if y0 == RIDGE else .08
            row = [
                p(x, y0, crest if y0 == RIDGE else h),
                p(x, y0 + sy * .191, h + .025 + melt.uniform(-.023, .029)),
                p(x, y1 - sy * .27, thick + (.089 if not overhang else .044)),
                p(x, lip - sy * .026, thick if overhang else .195 + .62*(thick-.124)),
                p(x, lip, -.012 + melt.uniform(-.031,.012) if overhang else .06),
            ]
            if tier:
                row.insert(2, p(x, (y0+y1)*.5, h + bank*.63 + melt.uniform(-.026,.031)))
            if tier == 2:
                row.insert(1, p(x, y0+sy*.072, crest+.012 if y0==RIDGE else .075))
            rows.append(row)

        # Subdivide the rake locally instead of adding columns across the
        # span. These boundary points belong to both the white edge and top.
        border = {}
        for index, sign in [(0,-1),(N,1)]:
            row = rows[index]
            for point in row:
                if abs(point.y - RIDGE) < .001:
                    point.x = sign*5.014
                else:
                    point.x = sign * (5.027 + melt.uniform(-.042,.056))
                point.z -= .03 if point is not row[-1] else 0
            row[-1].x = row[-2].x
            for k, (a,b) in enumerate(zip(row,row[1:])):
                count = 1 + int(abs(b.y-a.y) / (.57-.055*tier))
                edge = [a]
                for j in range(1,count):
                    q = a.lerp(b,j/count)
                    q.x = sign*(5.022 + melt.uniform(-.056,.061))
                    q.z += melt.uniform(-.063,.044)
                    edge.append(q)
                edge.append(b)
                border[index,k] = edge
                for l,r in zip(edge,edge[1:]):
                    if abs(r.y-l.y)<.05:
                        continue
                    points = [l,p(l.x,l.y,-.078),p(r.x,r.y,-.078),r]
                    poly(points if sy == sign else points[::-1],"Snow")

        def crust(points):
            if sy < 0:
                points.reverse()
            uv = []
            for q in points:
                t = max(.016,abs((q.y-y0)/(y1-y0+sy*.151)))
                if q is ra[-1] or q is rb[-1]:
                    t = .995
                elif q is ra[-2] or q is rb[-2]:
                    t = .942
                uv.append((.5 + q.x/10.30, 1-(origin+t*deep)/1024))
            poly(points, "Crust", uv=uv, smooth=True)

        for i,(ra,rb) in enumerate(zip(rows,rows[1:])):
            for k in range(len(ra)-1):
                if (i,k) in border:
                    curve = border[i,k]
                    for j,(a,b) in enumerate(zip(curve,curve[1:])):
                        crust([a,rb[k],rb[k+1],b] if j==len(curve)-2 else [a,rb[k],b])
                elif (i+1,k) in border:
                    curve = border[i+1,k]
                    for j,(a,b) in enumerate(zip(curve,curve[1:])):
                        crust([ra[k],a,b,ra[k+1]] if j==len(curve)-2 else [ra[k],a,b])
                else:
                    crust([ra[k],rb[k],rb[k+1],ra[k+1]])

        if overhang:
            # Meltwater falls from isolated low spots on the two distinct
            # eaves. Every taper begins inside the local folded snow lip.
            groups = ([(-4.68,1,.164),(-2.88,3,.287),(-2.06,1,.133),(-.63,1,.153),
                       (.83,2,.204),(3.12,3,.318),(4.67,1,.12)] if sy<0 else
                      [(-4.56,1,.114),(-3.07,3,.31),(-2.49,1,.17),(-.58,1,.14),
                       (.13,2,.18),(2.34,3,.376),(3.19,1,.17),(4.49,2,.217)])
            for x, count, length in groups:
                drops = Random(9321 + int(1000*x) + lane*2)
                for j in range(min(count, 1+tier)):
                    xp = x + j*drops.uniform(.052,.085)
                    v = (xp/10.16 + .5) * N
                    k = int(v)
                    tip = rows[k][-1].lerp(rows[k+1][-1],v-k)
                    tip.y -= sy*.008
                    tip.z += .039
                    drop = length * (1 if j==0 else drops.uniform(.43,.84))
                    cylinder(tip,tip-Z*drop,drops.uniform(.013,.024),"Ice",3+tier,0)

    # The gable fascias meet below the crown. Snow hides the ridge flashing.
    for s in [-1, 1]:
        beam(
            p(s * 5.045, RIDGE - 0.22, 0.036),
            p(s * 5.045, RIDGE + 0.22, 0.036),
            0.185,
            0.114,
            "Shade",
        )
        beam(
            p(s * 4.107, EAVE + 0.461, -0.763),
            p(s * 4.107, EAVE + 1.014, -0.279),
            0.138,
            0.144,
            "Joinery",
            caps=False,
        )
    # Hold the two roofs on distinct rails. Small rafter heels emerge below
    # the fascia rather than being buried in its silhouette.
    for j in range(12):
        x = -4.796 + 9.592 * j / 11
        beam(
            p(x, EAVE + 0.019, -0.243),
            p(x, EAVE + 0.431, -0.203),
            0.129,
            0.131,
            "Shade",
            skip=(2,),
            caps=False,
        )
    # Folded apron with two inclined wings on the main roof planes.
    for s in [-1, 1]:
        a, b = RIDGE, RIDGE + s * 0.728
        begin, end = 3.865, 5.085
        top = [
            p(begin, a, 0.299),
            p(end, a, 0.299),
            p(end, b, 0.267),
            p(begin, b, 0.267),
        ]
        if s < 0:
            top.reverse()
        poly(top, "Lead")
        bottom = [q - Z * 0.137 for q in top]
        ringjoin(bottom, top, "Lead", X, skip=(0 if s > 0 else 2,))
        beam(p(begin, b, 0.269), p(end, b, 0.269), 0.052, 0.089, "Lead")
        if tier:
            for x in [begin, end]:
                beam(p(x, a, 0.308), p(x, b, 0.291), 0.053, 0.076, "Lead")
    box(X * 4.453 + Y * RIDGE + Z * 6.355, 1.006, 1.165, 0.319, "Lead")
    box(X * 4.453 + Y * RIDGE + Z * 6.538, 1.045, 1.194, 0.059, "Oxide")


def hearth():
    def rect(z, w, d, x=4.432):
        return [
            x * X + Y * RIDGE + Z * z + X * (i * w / 2) + Y * (j * d / 2)
            for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]

    levels = [
        (-1.0, 1.13, 2.519),
        (1.218, 1.13, 2.519),
        (1.29, 1.02, 2.173),
        (2.458, 1.02, 2.173),
        (2.683, 0.905, 1.171),
        (2.823, 0.884, 1.087),
        (7.309, 0.884, 1.087),
        (7.34, 1.035, 1.218),
        (7.458, 1.035, 1.218),
        (7.473, 0.993, 1.135),
        (7.543, 0.803, 0.979),
    ]
    rings = [rect(*x) for x in levels]
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        if i >= 8:
            ringjoin(a,b,"Snow",Z)
        elif i == 6:
            ringjoin(a,b,"Granite",Z)
        else:
            # Continue the existing courses over both sloping offsets. A
            # fresh face projection there would stretch the mortar into bands.
            for j, axis in enumerate((X,Y,-X,-Y)):
                k = (j+1)%4
                pts = [a[j],a[k],b[k],b[j]]
                uv = [(.21 + q.dot(axis)/3.09, .37 + q.z/3.08) for q in pts]
                poly(pts,"Stonework",uv=uv)
    poly(rings[-1], "Snow")
    poly(rings[0][::-1], "Stonework")
    # Stone cap drip reveal and narrow bevel beneath the apron.
    box(4.432 * X + RIDGE * Y + 7.29 * Z, 0.963, 1.18, 0.084, "Granite")
    if tier:
        for z, w, d in [(1.207, 1.136, 2.542), (2.412, 1.073, 2.206)]:
            box(4.432 * X + RIDGE * Y + Z * z, w, d, 0.093, "Stonework")
        # Shallow projecting headers follow the actual horizontal mortar courses.
        # Project UVs in the same coordinates as the backing chimney.
        for row in range(8):
            z = (row + 0.37) * 0.28
            a = 1.18 if z < 1.2 else 0.97
            extent = F.uniform(0.381, 0.594)
            t = F.uniform(-a + extent / 2, a - extent / 2)
            box(
                X * (4.959 if z < 1.2 else 4.905) + Y * (RIDGE + t) + Z * z,
                extent,
                0.115,
                0.239,
                "Stonework",
                Y,
            )
        if tier == 2:
            for row in [10, 13, 16, 18]:
                z = (row + 0.37) * 0.28
                box(
                    X * 4.851 + Y * (RIDGE + F.uniform(-0.191, 0.191)) + Z * z,
                    0.485,
                    0.086,
                    0.252,
                    "Stonework",
                    Y,
                )


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading, R, F
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["008", "008-medium", "008-high"].index(key)
    R = Random(433)
    F = Random(733)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    for part in [deck, walls, roof, hearth]:
        part()
        print(part.__name__, sum(len(f) - 2 for f in faces), flush=True)
    cap = int(SPEC["cap"] * (1 + tier * 0.5))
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
        dict(
            name="Alpine | Creekside cabin",
            vertices=points,
            faces=faces,
            uvs={"Cabin surface": uvs},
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
    assert (
        len(me.loop_triangles) == count and min(f.area for f in me.loop_triangles) > 0
    )
    assert len(bpy.context.scene.objects) == 1 and all(
        img.packed_file for img in bpy.data.images if img.source == "FILE"
    )
    result = op_mesh_quality(dict(object=ob.name, gameReady=True))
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
