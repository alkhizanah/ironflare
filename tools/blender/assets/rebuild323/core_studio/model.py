"""Two concrete pours with blind, tapered tie sockets. Metres in the original wall's frame."""

from mathutils.geometry import delaunay_2d_cdt

PBR = {"cement": (0.88, 0), "steel": (0.65, 0.36)}
atlas(1024)
anchors = (-1.5, 0, 1.5)
rods = [-1.82 + i * 0.455 for i in range(9)]
ties = [
    (bay + dx, start + dz)
    for bay in (-2, -1, 0, 1)
    for start in (0, 3.31)
    for dx, dz in ((0.25, 0.7), (0.75, 2.4))
]
H = 6.4


def paint(rgb, u, v, g, noise, key):
    def tint(col, m):
        w = np.clip(m, 0, 1)[:, :, None]
        rgb[:] = rgb * (1 - w) + np.array(col) * w

    edge = np.minimum.reduce([u, 1 - u, v, 1 - v])
    cloud = noise(7, 15) * 0.42 + noise(19, 23) * 0.29 + noise(52, 69) * 0.28 + noise(132, 159) * 0.21
    if key in ("front", "back", "left", "right"):
        side = key in ("left", "right")
        # Shutter grain, patches of laitance and narrow bleed-water tracks under the forms.
        x, z = (u - 0.5) * (0.3 if side else 4), v * H
        stream = noise(15 if side else 112, 6) * 0.56 + noise(32 if side else 211, 18) * 0.41
        grit = cloud * 0.75 + g * 0.42
        rgb[:] += (cloud * 10 + g * 5.25 + stream * 4 + noise(6, 4) * 2.4)[:, :, None]

        def joint(d):
            s = d + grit * 0.0039
            rgb[:] *= (
                1
                - 0.31 * np.exp(-abs(s) * 123)
                + 0.137 * np.exp(-abs(s - 0.017) * 113)
                - 0.06 * np.exp(-abs(s + 0.019) * 67)
            )[:, :, None]

        joint(z - 3.28)
        if not side:
            bay = np.clip((x + 2).astype(int), 0, 3)
            ranks = np.array([[2, -2, 2, -4], [-3, 1, -2, 3]])
            rgb[:] += ranks[(z > 3.28).astype(int), bay, None]
            for cx in (-1, 0, 1):
                joint(x - cx)
            for cx in rods:
                dx = x - cx + 0.005 * stream
                trail = np.exp(-abs(dx) * 53 - (H - z) * 7)
                tint([129, 81, 47], trail * (0.64 + 0.19 * grit))
            for cx, cz in ties:
                # The projection is shared over the face and rolled edge of every physical cavity.
                dist = np.hypot(x - cx, z - cz) + 0.002 * grit
                rim = np.exp(-abs(dist - 0.055) * 162)
                rgb[:] += (rim * (cz - z) * 755 - 16 * np.exp(-abs(dist - 0.064) * 57))[:, :, None]
                tint([90, 84, 73], np.clip((0.053 - dist) * 105, 0, 1) * (0.78 + 0.07 * grit))
                tint([118, 108, 82], np.exp(-abs(cx - x) * 42 - abs(cz - z) * 7) * (z < cz) * 0.27)
            for cx in anchors:
                dx = np.maximum(0, abs(x - cx) - 0.14)
                dz = np.maximum(0, abs(z - 3.11) - 0.09)
                tint([116, 81, 51], np.exp(-dx * 54 - dz * 54) * 0.5)
                tint(
                    [134, 101, 69],
                    np.exp(-abs(x - cx - 0.108) * 48 - abs(z - 3.02) * 6) * (z < 3.02) * 0.21,
                )
        # Sparse small bugholes with a brighter chipped lower lip.
        pores = noise(33 if side else 284, 506) * 0.72 + g * 0.45 + cloud * 0.17
        pore = pores > 2.09
        rgb[np.roll(pore, -1, axis=0)] += 25
        rgb[pore] -= rng.uniform(39, 94, (pore.sum(), 1))
        tint((101, 81, 59), np.exp(-z * 9) * (0.72 + grit * 0.49 + stream * 0.22))
        tint((86, 72, 57), np.exp(-z * 3.8) * (g < -1.55) * 0.79)
        rgb[:] *= (1 - 0.12 * np.exp(-edge * (83 if side else 236)))[:, :, None]
    elif key == "rebar":
        t = (v * 10 + np.sin(tau * u) * 0.13) % 1
        rgb[:] += (17 * cloud + 8 * g + np.sin(tau * t) * 10 - (t < 0.22) * 34 + (t > 0.85) * 27)[
            :, :, None
        ]
    elif key.startswith("plate"):
        rgb[:] += (g * 7 + cloud * 12)[:, :, None]
        tint([117, 72, 39], np.exp(-edge * 24) * (0.8 + 0.4 * cloud))
        rgb[:] += ((v > 0.94) * 22 - (v < 0.042) * 20)[:, :, None]
    else:
        rgb[:] += (g * 11 + cloud * 13)[:, :, None]


for k, x, y, w, h, c, group in (
    ("front", 0, 0, 448, 896, "9b9a85", "cement"),
    ("back", 448, 0, 448, 896, "aea79b", "cement"),
    ("left", 896, 0, 64, 896, "999683", "cement"),
    ("right", 960, 0, 64, 896, "b0aba1", "cement"),
    ("plate", 0, 896, 96, 128, "a8835c", "steel"),
    ("plate2", 96, 896, 96, 128, "bf9469", "steel"),
    ("rebar", 192, 896, 128, 128, "764323", "steel"),
    ("crown", 320, 896, 704, 128, "ada696", "cement"),
):
    chart(k, x, y, w, h, c, group, paint)


# A constrained triangulation spans the wall around all sixteen holes on a side.
# Each socket then descends from its actual cut edge to a dark, recessed bed.
def skin(s):
    n = (6, 8, 12)[tier]
    key = "front" if s < 0 else "back"
    w = 2 if tier == 0 else 1.983
    high = H if tier == 0 else H - 0.014
    corners = [(-w, 0), (w, 0), (w, high), (-w, high)]
    nodes = list(corners)
    edges = [(i - 1 if i > 0 else 3, i) for i in range(4)]

    def stamp(p, depth=0):
        return (p[0], s * (0.15 - depth), p[1])

    def uv(p):
        return (0.5 + p[0] / 4, p[1] / H)

    for cx, cz in ties:
        m = len(nodes)
        rim = [
            (cx + 0.056 * cos(tau * i / n + 0.13), cz + 0.056 * sin(tau * i / n + 0.13))
            for i in range(n)
        ]
        nodes.extend(rim)
        for i, p in enumerate(rim):
            edges.append((m + i, m + (i + 1) % n))
            a, b = rim[i - 1], p
            face(
                [stamp(a), stamp(b), stamp((cx, cz), 0.043)],
                key,
                Y * s,
                [uv(a), uv(b), uv((cx, cz))],
                True,
            )
    points, _, triangles, *_ = delaunay_2d_cdt([V(p) for p in nodes], edges, [], 0, 1e-7)
    surface_area = 0
    for tri in triangles:
        a, b, c = p = [points[i] for i in tri]
        center = (a + b + c) / 3
        if any((center.x - x) ** 2 + (center.y - z) ** 2 < 0.056**2 for x, z in ties):
            continue
        surface_area += abs((b - a).cross(c - a)) * 0.5
        face([stamp(q) for q in p], key, Y * s, [uv(q) for q in p])
    assert abs(surface_area - (2 * w * high - len(ties) * n * 0.056**2 * sin(tau / n) * 0.5)) < 1e-4
    if tier:
        # Narrow bevels on the vertical arrises and the upper casting edge.
        outer = [(-2, 0), (2, 0), (2, H), (-2, H)]
        for j in (1, 2, 3):
            a, b = corners[j], corners[(j + 1) % 4]
            c, d = outer[(j + 1) % 4], outer[j]
            face(
                [stamp(a), stamp(b), stamp(c, 0.015), stamp(d, 0.015)],
                key,
                Y * s,
                [uv(q) for q in (a, b, c, d)],
            )


for s in (-1, 1):
    skin(s)
    for x in anchors:
        hidden = "b" if s < 0 else "f"
        plate = "plate" if s < 0 else "plate2"
        if tier:
            block((x, s * 0.1535, 3.11), (0.28, 0.009, 0.18), plate, hidden)
        else:
            # A flush lower edge and two tapered returns keep the pressed patch closed.
            a, b, c, d = [
                (x + (u - 0.5) * 0.28, s * (0.15 + 0.008 * v), 3.02 + 0.18 * v) for u, v in QUAD
            ]
            e, f = (x - 0.14, s * 0.15, 3.2), (x + 0.14, s * 0.15, 3.2)
            face([a, b, c, d], plate, s * Y)
            face([d, c, f, e], plate, Z)
            face([a, d, e], plate, -X)
            face([b, c, f], plate, X)
    if tier:
        face(
            [(-2, s * 0.135, 0), (2, s * 0.135, 0), (1.983, s * 0.15, 0), (-1.983, s * 0.15, 0)],
            "crown",
            -Z,
        )
half = 0.15 if tier == 0 else 0.135
block((0, 0, H * 0.5), (4, 2 * half, H), "crown", "fb", {"w": "left", "e": "right"})

# Two row centres retain the baseline 160 mm spacing and keep the starter bars separate.
heights = (0.23199, 0.178, 0.201, 0.225, 0.218, 0.207, 0.165, 0.183, 0.229)
for sy in (-1, 1):
    y = 0.08 * sy
    for j, x in enumerate(rods):
        n = (3, 5, 6)[tier]
        h = H + heights[j if sy < 0 else (j + 3) % 9]
        top = [
            (x + 0.021 * cos(i * tau / n + 0.4), y + 0.021 * sin(i * tau / n + 0.4), h)
            for i in range(n)
        ]
        for i, (a, b, z) in enumerate(top):
            c, d, _ = top[(i + 1) % n]
            face(
                [(a, b, H - 0.003), (c, d, H - 0.003), (c, d, z), (a, b, z)],
                "rebar",
                uv=[((i + u) / n, v) for u, v in QUAD],
                soft=tier > 0,
            )
        face(top, "rebar", Z)
    tube((-1.88, y + sy * 0.024, 6.50), (1.88, y + sy * 0.024, 6.50), 0.014, (3, 4, 5)[tier], "rebar")
