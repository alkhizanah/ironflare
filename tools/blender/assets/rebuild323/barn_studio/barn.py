"""Saddle-notched winter storehouse. Z-up metres, front entrance at -Y.

The four elevations show seven interleaved courses, a low stepped plinth,
a single planked entrance and three equal inset sashes. Retain the existing
game envelope, including the metre of masonry that can sink into terrain.
"""

import random
from math import cos, pi, sin, tau

import bpy
import numpy as np
from mathutils import Vector as V
from paint import paint

X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
sides = (-1, 1)

materials = ("Timber", "Roundwood", "Planks", "Cut", "Stone", "Snow", "Iron", "Glass", "Ice")
vertices, polygons, uv_map, split, colors = {}, [], [], [], []
span_x, span_y = 2.785, 4.004
rise, pitch = 5.32, 0.537
eave = rise - 3.93 * pitch


def hash01(*args):
    return random.Random(":".join(map(str, args))).random()


def face(points, normal, mat="Timber", uv=None, normals=None, grain=None, strip=0):
    pts = list(map(V, points))
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
    if uv is None:
        # Cut all the boards lengthwise, including vertical door boards and the rakes.
        along = (
            V(grain)
            if grain is not None
            else max((q - p for p, q in zip(pts, pts[1:] + pts[:1])), key=lambda p: p.length)
        )
        if along.normalized().cross(n).length < 0.05:
            along = pts[1] - pts[0]
        across = n.cross(along).normalized()
        along = across.cross(n)
        uv = np.array([(p.dot(along), p.dot(across)) for p in pts])
        width = np.maximum(0.001, np.ptp(uv, axis=0))
        uv = (uv - uv.min(0)) / width
        rand = hash01(*tuple(pts[0]))
        if mat == "Timber":
            extent = np.minimum([0.942, 0.212], width / [8.3, 2.4])
            uv = uv * extent + [(0.99 - extent[0]) * rand, 0.25 * strip + 0.014 + (0.219 - extent[1]) * rand]
        if mat == "Planks":
            uv = np.array([((p.dot(U) + 1.621) / 1.59, (p.z - 0.839) / 2.236) for p in pts])
        if mat == "Stone":
            uv = uv * [0.23, 0.286] + [0.69 * rand, 0.08]
        if mat == "Snow":
            uv = [(p.dot(along) * 0.33, p.dot(across) * 0.33) for p in pts]
            if abs(n.z) > 0.63:
                uv = [(p.x * 0.209 + abs(p.z) * 0.049, p.y * 0.195) for p in pts]
    if n.dot(normal) < 0:
        pts.reverse()
        uv = uv[::-1]
        n.negate()
        if normals is not None:
            normals = normals[::-1]
    polygons.append(tuple(vertices.setdefault(tuple(p), len(vertices)) for p in pts))
    uv_map.extend(uv)
    split.extend(normals if normals is not None else [n] * len(pts))
    colors.append(materials.index(mat))


def wall(out):
    global N, U
    N = out
    U = Z.cross(N)


def q(x, z, d):
    return U * x + Z * z + N * d


def beam(a, b, low, high, near, far, mat="Timber", strip=1, skip="b", slope=0, grain=None):
    def point(k):
        x = b if k & 1 else a
        return q(x, (high if k & 2 else low) + x * slope, far if k & 4 else near)

    for f, indices, axis in (
        ("f", (4, 5, 7, 6), N),
        ("b", (0, 1, 3, 2), -N),
        ("l", (0, 2, 6, 4), -U),
        ("r", (1, 3, 7, 5), U),
        ("t", (2, 3, 7, 6), Z),
        ("d", (0, 1, 5, 4), -Z),
    ):
        if f not in skip:
            key = "Timber" if mat == "Planks" and f != "f" else mat
            face([point(i) for i in indices], axis, key, strip=strip, grain=grain)


def log(a, b, h, d, key, ends, scribe=False):
    count = (7, 9, 10)[tier]
    # The two clean sawn faces have their own end-grain map. The highest
    # tier shows the small radial shoulder left by the drawknife.
    phase = pi / count if count % 4 == 0 else 0
    angles = [j * tau / count + phase for j in range(count)]
    radius = 0.218 + 0.011 * hash01(key)
    rings = []
    direction = [Z * sin(t) + N * cos(t) for t in angles]
    for side, u in enumerate((a, b)):
        ring = []
        for t in angles:
            z = h + radius * sin(t)
            x = u
            if scribe:
                x = sides[side] * (5.194 - z) / pitch
            ring.append(q(x, z, d + radius * cos(t)))
        rings.append(ring)
    width = (b - a) / (10.17 + 2.38 * hash01(key, 138))
    start = 0.005 + min(0.46, 0.985 - width) * hash01(key, 9)
    if key % 2:
        start, width = start + width, -width
    # Change sapwood and heartwood brightness without rotating the grain.
    strip = (0, 2, 3, 1, 2, 0, 3, 2, 1, 0, 1, 3, 0)[key % 13]
    # Roll each trunk a few degrees to vary the grain at its crown.
    roll = (hash01(key, 660) - 0.5) * 0.031
    if not scribe and N.x and not key % 18:
        strip = 3
    A, B = rings
    for j in range(count):
        i = j - 1
        axis = direction[i] + direction[j]
        if axis.dot(N) < -0.05 and not ends:
            continue
        # Keep the longitudinal check at the crown for every cross-section.
        t = ((angles[i] / tau + 0.5) % 1) - 0.5
        v0 = (strip + 4 * int(scribe) + 0.5 + roll - 0.908 * t) / 8
        v1 = v0 - 0.908 / (count * 8)
        # Project onto the actual raked cut so the grain stays horizontal.
        pts = [A[i], B[i], B[j], A[j]]
        coords = [(start + width * (p.dot(U) - a) / (b - a), v) for p, v in zip(pts, (v0, v0, v1, v1))]
        face(
            pts,
            axis,
            "Roundwood",
            uv=coords,
            normals=[direction[i], direction[i], direction[j], direction[j]],
        )
    for idx in ends:
        s = sides[idx]
        ring = rings[idx]
        rot = hash01(key, idx) * tau
        uv = [(0.5 + 0.47 * cos(t + rot), 0.5 + 0.47 * sin(t + rot)) for t in angles]
        if tier == 2 and not scribe and 1.04 < h < 2.9:
            center = q((a, b)[idx], h, d)
            lip = [center + (p - center) * 0.91 + U * (s * 0.023) for p in ring]
            for j in range(count):
                face(
                    [ring[j - 1], ring[j], lip[j], lip[j - 1]],
                    direction[j] + s * U,
                    "Cut",
                    [
                        uv[j - 1],
                        uv[j],
                        (0.5 + 0.41 * cos(angles[j] + rot), 0.5 + 0.41 * sin(angles[j] + rot)),
                        (0.5 + 0.41 * cos(angles[j - 1] + rot), 0.5 + 0.41 * sin(angles[j - 1] + rot)),
                    ],
                )
            ring = lip
        face(ring, U * s, "Cut", uv)


def windows(d, z):
    # Each window fits exactly three courses, capped with a slab sill and ice.
    a = 0.604
    y0, y1 = z - 0.557, z + 0.557
    glass = d + 0.059
    face(
        [q(u, v, glass) for u, v in [(-a, y0), (a, y0), (a, y1), (-a, y1)]],
        N,
        "Glass",
        [(0.006, 0.006), (0.994, 0.006), (0.994, 0.994), (0.006, 0.994)],
    )
    for s in sides:
        beam(
            0.645 * s - 0.074,
            0.645 * s + 0.074,
            y0 - 0.03,
            y1 + 0.043,
            d - 0.021,
            d + 0.263,
            strip=2,
            skip="btd",
        )
    for h in (y0, y1):
        beam(-0.791, 0.791, h - 0.072, h + 0.08, d + 0.02, d + 0.314, strip=1)
    beam(-0.028, 0.028, y0, y1, glass, glass + 0.063, skip="btd")
    beam(-a, a, z - 0.029, z + 0.029, glass, glass + 0.061, skip="blr")
    if tier:
        for s in sides:
            beam(
                s * 0.55 - 0.018,
                s * 0.55 + 0.018,
                y0 + 0.035,
                y1 - 0.035,
                glass,
                glass + 0.065,
                strip=1,
                skip="btd",
            )
        for h in (y0 + 0.083, y1 - 0.083):
            beam(-0.56, 0.56, h - 0.016, h + 0.016, glass, glass + 0.079, strip=1, skip="blr")
    prev = None
    for j in range(5 + tier * 2):
        u = -0.72 + 1.44 * j / (4 + tier * 2)
        h = y0 + 0.085 + 0.038 * hash01(j, 6)
        row = [q(u, y0 + 0.067, d + 0.211), q(u, h, d + 0.254), q(u, y0 + 0.074, d + 0.323)]
        if prev:
            for i in range(2):
                face([prev[i], row[i], row[i + 1], prev[i + 1]], Z, "Snow")
        prev = row


def entry(d):
    # The original opening and hinge side are retained. The plank reveals are
    # narrower at the base where the wood has swollen near the snow.
    center = -0.826
    a, b = center - 0.795, center + 0.795
    z0, z1 = 0.839, 3.075
    for i in range(6):
        x = a + (b - a) * i / 6
        depth = d + 0.127 + 0.017 * hash01(i, 1)
        beam(
            x + 0.005,
            x + (b - a) / 6 - 0.005,
            z0,
            z1,
            d + 0.02,
            depth,
            mat="Planks",
            strip=(i + 2) % 4,
            skip="btd" if tier else "btdlr",
            grain=Z,
        )
    for x in (a, b):
        beam(x - 0.084, x + 0.084, z0, z1, d - 0.09, d + 0.286, strip=2, skip="btd")
    beam(a - 0.211, b + 0.211, z1 - 0.037, z1 + 0.18, d - 0.036, d + 0.355, strip=1)
    for z in (1.351, 2.558):
        beam(a + 0.051, a + 0.879, z - 0.061, z + 0.065, d + 0.124, d + 0.177, "Iron")
        if tier:
            beam(a + 0.046, a + 0.104, z - 0.112, z + 0.112, d + 0.154, d + 0.219, "Iron")
            for x in (a + 0.235, a + 0.74):
                pin(x, z, d + 0.177, 0.031)
    beam(b - 0.324, b - 0.181, 1.946, 2.089, d + 0.129, d + 0.187, "Iron")
    beam(b - 0.46, b - 0.135, 1.979, 2.026, d + 0.17, d + 0.25, "Iron")
    # Bent iron pull suspended from the latch. Its dark backing plate
    # stops above the bottom arc so the loop reads clearly at a distance.
    def ring(t, r, depth):
        return q(b - 0.251 + r * cos(t), 1.901 + r * sin(t) * 1.22, d + depth - 0.013 * sin(t))

    for i in range(8):
        low, high = i * tau / 8, (i + 1) * tau / 8
        a0, b0 = ring(low, 0.049, 0.248), ring(low, 0.075, 0.248)
        c, e = ring(high, 0.075, 0.248), ring(high, 0.049, 0.248)
        if tier:
            p, r = ring(low, 0.062, 0.264), ring(high, 0.062, 0.264)
            face([a0, p, r, e], N, "Iron")
            face([p, b0, c, r], N, "Iron")
            face([a0, b0, c, e], -N, "Iron")
        else:
            face([a0, b0, c, e], N, "Iron")
    for i in range(3):
        h0 = lo.z if i == 0 else i * 0.28 - 0.018
        beam(
            a - 0.208 + 0.04 * i,
            b + 0.208 - 0.04 * i,
            h0,
            0.28 * (i + 1),
            d + 0.113,
            d + 1.08 - 0.295 * i,
            "Stone",
            skip="bd",
        )
        if tier:
            beam(
                a - 0.212 + 0.04 * i,
                b + 0.212 - 0.04 * i,
                0.28 * (i + 1) - 0.051,
                0.28 * (i + 1) + 0.008,
                d + 1.004 - 0.295 * i,
                d + 1.116 - 0.295 * i,
                "Stone",
                skip="bd",
            )

        # Frost hugs the tread nosing. The middle is thinner where boots pass.
        pieces = (4, 7, 10)[tier]
        prev = None
        for j in range(pieces + 1):
            r = j / pieces
            x = a - 0.195 + 0.04 * i + r * (b - a + 0.39 - 0.08 * i)
            z = 0.28 * (i + 1) + (0.008 if tier else 0)
            y = d + (1.116 if tier else 1.08) - 0.295 * i
            f = hash01(i, j, 18)
            height = 0.002 + 0.036 * f + 0.043 * abs(r - 0.5)
            row = [
                q(x, z - 0.013 - 0.033 * f * f, y + 0.011),
                q(x, z + height, y - 0.019 - 0.045 * f),
                q(x, z - 0.01, y - 0.10 - 0.08 * f),
            ]
            if prev:
                for k in (0, 1):
                    face([prev[k], row[k], row[k + 1], prev[k + 1]], Z + N * 0.36, "Snow")
            prev = row


def pin(u, z, d, r):
    rim = [q(u + r * cos(j * pi / 2), z + r * sin(j * pi / 2), d) for j in range(4)]
    for j in range(4):
        face([rim[j - 1], rim[j], q(u, z, d + r * 0.63)], N, "Iron")


def shell():
    for side, out in enumerate((-Y, Y, -X, X)):
        wall(out)
        end = side < 2
        door = side == 0
        a, d = (span_x, span_y) if end else (span_y, span_x)
        bottom = 0.816 if end else 0.709
        center = -0.826 if door else 0
        half = 0.824 if door else 0.639
        beam(-a, a, 0.64, 3.548, d - 0.134, d + 0.008, strip=3, skip="bdtlr")
        for i in range(7):
            h = bottom + 0.195 + 0.385 * i
            key = side * 18 + i
            left = -a - 0.375 - 0.112 * hash01(key, 1)
            right = a + 0.377 + 0.111 * hash01(key, 2)
            gap = i < 6 if door else i in ((3, 4, 5) if end else (2, 3, 4))
            if gap:
                log(left, center - half, h, d, key, [0])
                log(center + half, right, h, d, key + 77, [1])
            else:
                log(left, right, h, d, key, [0, 1])
        if end:
            face([q(-span_x, 3.39, d), q(span_x, 3.39, d), q(0, 5.207, d)], N, strip=3)
            for i in range(4):
                h = 3.69 + 0.38 * i
                a = (5.194 - h) / pitch
                log(-a, a, h, d, 103 + i + side * 4, [], True)
        if door:
            entry(d)
        else:
            windows(d, bottom + 0.195 + (4 if end else 3) * 0.385)


def foundation():
    for side, out in enumerate((-Y, Y, -X, X)):
        wall(out)
        half, d = (3.153, 4.345) if side < 2 else (4.345, 3.153)
        # Continuous two-course fieldstone plinth, including its buried skirt.
        n = (7, 10, 11)[tier]
        # A continuous buried strip backs a relief surface. Stone courses
        # push forward where the faces proud of the mortar catch the light.
        face([q(-half, lo.z, d), q(half, lo.z, d), q(half, 0.025, d), q(-half, 0.025, d)],
             N, "Stone", [(0, 0.032), (1, 0.032), (1, 0.515), (0, 0.515)])
        lastuv = prev = None
        for j in range(n + 1):
            x = half * (2 * j / n - 1)
            edge = j == 0 or j == n
            offset = 0 if edge else 0.041 + hash01(side, j, 18) * 0.059
            shift = 0.0 if edge else (hash01(j, side, 2) - 0.5) * 0.217
            height = 0.391 + 0.117 * hash01(side, j, 33)
            row = [
                q(x, 0.025, d),
                q(x + shift, height - 0.043, d + offset * 1.05),
                q(x, 0.802 + offset * 0.37, d + offset * 0.62),
                q(x, 0.811 + offset * 0.08 + 0.061 * hash01(side, j, 92), d - 0.022),
                q(x, 0.816, d - 0.601),
            ]
            u = x / 9.39 + 0.53 + 0.223 * side + 0.009 * sin(x * 2.1 + side)
            uv = [(u, 0.512), (u + shift * 0.07, 0.697), (u, 0.968), (u, 0.917), (u, 0.811)]
            if tier:
                row.insert(2, q(x + shift * 0.83, height + 0.053, d + offset * 0.29))
                uv.insert(2, (u + shift * 0.05, 0.746))
            if prev:
                for k in range(len(row) - 1):
                    stone = k < len(row) - 3
                    face([prev[k], row[k], row[k + 1], prev[k + 1]],
                         N if stone else Z, "Stone" if stone else "Snow",
                         [lastuv[k], uv[k], uv[k + 1], lastuv[k + 1]])
            lastuv, prev = uv, row
        prev = None
        count = (8, 13, 16)[tier]
        for j in range(count + 1):
            x = half * (2 * j / count - 1)
            h = 0.054 + 0.149 * hash01(j, 23, side) + 0.131 * cos(1.34 * x + side) ** 4
            reach = 0.184 + 0.32 * hash01(j, 27, side)
            if j in (0, count):
                h, reach = 0.062, 0.009
            row = [q(x, h, d - 0.07), q(x, h * 0.68, d + reach * 0.52), q(x, -0.043, d + reach)]
            if prev and not (side == 0 and -1.37 < x < 0.15):
                for k in range(2):
                    face(
                        [prev[k], row[k], row[k + 1], prev[k + 1]],
                        Z,
                        "Snow",
                        uv=[(p.dot(U) * 0.38, p.dot(N) * 0.47 - p.z * 0.29)
                            for p in (prev[k], row[k], row[k + 1], prev[k + 1])],
                        normals=([Z, Z, (Z + N * 0.29).normalized(), (Z + N * 0.29).normalized()]
                                 if not k else [(Z + N * 0.29).normalized(), (Z + N * 0.29).normalized(),
                                                (Z + N * 0.56).normalized(), (Z + N * 0.56).normalized()]),
                    )
            prev = row


def roof():
    wall(-Y)
    for s in sides:
        a, b = sorted((0, s * 3.933))
        beam(a, b, rise - 0.189, rise, -5.089, 5.074, strip=3, slope=-s * pitch, skip="tl" if s > 0 else "tr")
        for sign in sides:
            q0, q1 = sorted((sign * 5.06, sign * 5.178))
            beam(
                a,
                b,
                rise - 0.207,
                rise + 0.046,
                q0,
                q1,
                strip=1,
                skip=("b" if sign > 0 else "f") + ("r" if s < 0 else "l"),
                slope=-s * pitch,
            )
            if tier:
                q0, q1 = sorted((sign * 5.178, sign * 5.201))
                beam(
                    a,
                    b,
                    rise - 0.122,
                    rise - 0.076,
                    q0,
                    q1,
                    strip=2,
                    skip=("btd" if sign > 0 else "ftd") + ("r" if s < 0 else "l"),
                    slope=-s * pitch,
                )
            for k in range(1, 4 if tier else 3):
                x = s * (0.81 * k + 0.134)
                h = rise - abs(x) * pitch - 0.265
                endgrain(x, h, sign, 5.09, 0.109, 6 + tier * 2)
        # Exposed tails support the lip. The fascia sits inside the rolled edge.
        for z in np.linspace(-4.92, 4.92, (10, 12, 14)[tier]):
            l, r = sorted((s * 2.754, s * 3.962))
            beam(
                l,
                r,
                rise - 0.342,
                rise - 0.175,
                z - 0.08,
                z + 0.08,
                strip=2,
                skip="tl" if s > 0 else "tr",
                slope=-s * pitch,
            )
        wall(X * s)
        beam(-5.084, 5.086, eave - 0.131, eave + 0.042, 3.823, 3.942, strip=3, skip="bt")
        wall(-Y)
        cover(s)
    # A short ridge pole runs proud of the bargeboards. Upper snow is kept
    # independent of the cuts, with its highest point at the original bound.
    for s in sides:
        endgrain(0, 5.354, s, hi.y - 0.003 if s < 0 else -lo.y - 0.003, 0.143, 8 + 2 * tier)
        # Small runnels down the leading edge of the rake, in front of the
        # bargeboard. The remaining clusters are tucked under each long eave.
        for side in sides:
            for j in range((2, 3, 4)[tier]):
                x = side * (3.821 - 0.087 * j if j < 2 else 3.06 - 0.067 * (j - 2))
                v = V((x, s * (5.199 if tier else 5.18), rise - abs(x) * pitch + 0.031))
                ice(v, 0.013 + 0.006 * hash01(side, s, j), 0.296 + 0.209 * hash01(j, s, side), 3)
    # Leave the seasoned sides of the ridge log visible between its
    # wind-packed cap and the thinner snow cover on the slopes.
    beam(-0.128, 0.128, 5.304, 5.461, -5.174, 5.174, strip=1, skip="fbtd", grain=Y)
    prev = None
    for j in range(6 + 2 * tier):
        y = lo.y + (hi.y - lo.y) * j / (5 + 2 * tier)
        h = hi.z if j == 2 else hi.z - 0.036 * hash01(j, 6)
        # The snow lip shadows the top edge of the projecting ridge pole.
        row = [V((x, y, h - z)) for x, z in ((-0.162, 0.135), (-0.081, 0), (0.072, 0.008), (0.157, 0.136))]
        if prev:
            for k in range(3):
                a = (Z + X * (k - 1.49)).normalized()
                b = (Z + X * (k - 0.52)).normalized()
                face([prev[k], row[k], row[k + 1], prev[k + 1]], Z, "Snow", normals=[a, a, b, b])
        if j in (0, 5 + 2 * tier):
            face(row, Y * y, "Snow")
        prev = row


def endgrain(x, h, sign, end, r, n):
    # The cap and longitudinal grain meet on separate smoothing islands.
    a, b = [], []
    uv = []
    for j in range(n):
        t = j * tau / n
        u = x + cos(t) * r
        z = h + sin(t) * r
        a.append(q(u, z, sign * 3.96))
        b.append(q(u, z, sign * end))
        uv.append((0.5 + 0.474 * cos(t), 0.5 + 0.474 * sin(t)))
    for j in range(n):
        v = (j - 0.5) * tau / n
        if sin(v) > 0.64:
            continue  # Buried in the roof decking.
        face([a[j - 1], a[j], b[j], b[j - 1]], X * cos(v) + Z * sin(v), strip=3)
    face(b, sign * N, "Cut", uv)


def cover(s):
    n = (13, 21, 23)[tier]
    prev = None
    for j in range(n + 1):
        y = -5.185 + 10.37 * j / n
        wind = 0.49 + 0.29 * sin(y * 1.58 + s) + 0.18 * cos(y * 3.97 - s * 2.3)
        r = hash01(j, s, 3)
        edge = min(3.998, 3.879 + 0.111 * wind + 0.071 * r)
        if j in (0, n):
            edge = 3.893
        if j == n // 2:
            edge = hi.x
        depth = 0.114 + 0.112 * wind + 0.039 * r
        # Rolled undercut and irregular break along the eave, no white slab.
        profile = [
            (0, 0.091),
            (2.02, 0.135 + 0.054 * sin(y * 0.95 + s) + 0.026 * r),
            (edge - 0.164, depth),
            (edge, depth * 0.471),
            (edge - 0.012, 0.016 - 0.114 * r * r),
        ]
        if tier:
            profile.insert(3, (edge - 0.047, depth * 0.86))
        # The outer roll breaks in wind-scoured sections of the eave.
        row = [V((s * x, y, rise - x * pitch + z)) for x, z in profile]
        fn = [(Z + s * X * (pitch + 0.014 * cos(y + x))).normalized() for x, _ in profile]
        fn[-3] = (Z + X * s * 1.08).normalized()
        fn[-2] = (Z * 0.24 + X * s).normalized()
        fn[-1] = (X * s - Z * 0.29).normalized()
        if prev:
            for k in range(len(row) - 1):
                axis = (Z + s * X * pitch).normalized() if k < len(row) - 2 else X * s
                points = [prev[k], row[k], row[k + 1], prev[k + 1]]
                # Keep the snow continuous across both slopes. Per-face
                # projections flip at a change in pitch near the eaves.
                uv = [(p.y * 0.183, abs(p.x) * 0.119 - p.z * 0.121) for p in points]
                face(points, axis, "Snow", uv, normals=[pn[k], fn[k], fn[k + 1], pn[k + 1]])
        if j in (0, n):
            for k in range(len(row) - 2):
                a, b = row[k : k + 2]
                c = V((b.x, y, rise - abs(b.x) * pitch - 0.041))
                d = V((a.x, y, rise - abs(a.x) * pitch - 0.041))
                face([a, b, c, d], Y * y, "Snow")
        prev, pn = row, fn
    for j, u in enumerate(
        (
            -4.796,
            -4.65,
            -3.1,
            -2.991,
            -2.922,
            -2.84,
            -1.66,
            -0.511,
            -0.4,
            0.85,
            2.19,
            2.311,
            2.387,
            3.68,
            4.74,
        )
    ):
        origin = V((s * 3.947, u * s, eave + 0.014))
        length = 0.236 + 0.448 * hash01(j, s)
        radius = 0.021 + 0.019 * hash01(j, 77)
        ice(origin, radius, length, 3 + tier)


def ice(origin, radius, length, nk):
    end = origin - Z * length + (X * 0.009 if abs(origin.y) < 5 else Y * (0.017 if origin.y > 0 else -0.017))
    rim = [origin + radius * (cos(i * tau / nk) * X + sin(i * tau / nk) * Y) for i in range(nk)]
    for i in range(nk):
        face(
            [rim[i - 1], rim[i], end],
            rim[i - 1] + rim[i] - origin * 2,
            "Ice",
            [(0, 1), (1, 1), (0.42, 0)],
        )


def build(spec, level):
    global lo, hi, tier
    lo, hi = V(spec["lo"]), V(spec["hi"])
    tier = level
    for store in (vertices, polygons, uv_map, split, colors):
        store.clear()
    cap = spec["cap"] * (2 + tier) // 2
    for part in [shell, foundation, roof]:
        part()
        print(part.__name__, sum(len(p) - 2 for p in polygons))
    mesh = bpy.data.meshes.new("Alpine log barn")
    mesh.from_pydata(list(vertices), [], polygons)
    mesh.update()
    assert not mesh.validate(verbose=True), (
        len(mesh.polygons),
        len(polygons),
        sum(len(p) - 2 for p in polygons),
    )
    count = sum(len(p) - 2 for p in polygons)
    assert count <= cap, (count, cap)
    xyz = np.asarray(list(vertices))
    assert np.max(abs(xyz.min(0) - lo)) < 0.001, (xyz.min(0), lo)
    assert np.max(abs(xyz.max(0) - hi)) < 0.001, (xyz.max(0), hi)
    for key in materials:
        mesh.materials.append(paint(key))
    mesh.polygons.foreach_set("material_index", np.asarray(colors, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(colors), dtype=bool))
    uv = mesh.uv_layers.new(name="Barn joinery")
    uv.data.foreach_set("uv", np.array(uv_map, dtype=np.float32).ravel())
    mesh.normals_split_custom_set(split)
    obj = bpy.data.objects.new("Alpine barn", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return {"triangles": count, "materials": materials}
