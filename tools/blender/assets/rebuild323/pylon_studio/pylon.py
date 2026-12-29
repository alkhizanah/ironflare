"""Tapered tower, seen from the climbing side at -Y. All working dimensions in metres."""

OPEN = (-1, -2)
S = (-1, 1)


def disc(a, b, r, m, k):
    face(
        [a + V((0, cos(tau * i / k) * r, sin(tau * i / k) * r)) for i in range(k)][::b],
        m,
        uv=[(0.5 + 0.498 * cos(tau * i / k), 0.5 + 0.498 * sin(tau * i / k)) for i in range(k)][::b],
    )


def sheave(sign, y):
    center = V((sign * 1.82, y, 8.9))
    n = (10, 14, 14)[tier]
    rays = [V((0, sin(tau * i / n), -cos(tau * i / n))) for i in range(n)]
    # src/client/alpinelift.zig uses 1.82 * 1.3 and 9.115 * 1.3.
    # The cable rides on a 187 mm radius seat between 221 mm flanges.
    r = 0.187
    assert abs(center.z + r + 0.028 - 9.115) < 0.00001
    profile = [(-0.092, 0.221), (-0.034, r), (0.034, r), (0.092, 0.221)]
    if tier == 2:
        profile = [
            (-0.087, 0.204),
            (-0.093, 0.221),
            (-0.05, 0.221),
            (-0.034, r),
            (0.034, r),
            (0.05, 0.221),
            (0.093, 0.221),
            (0.087, 0.204),
        ]
    bands = [[center + X * d + ray * a for ray in rays] for d, a in profile]
    for i, (a, b) in enumerate(zip(bands, bands[1:])):
        key = "rubber" if i == len(profile) // 2 - 1 else "roller"
        skin(a, b, key, soft=False)
    for s in S:
        shaft = profile[-1][0] * s
        radius = profile[-1][1]
        sides = [center + X * shaft + ray * radius for ray in rays]
        tex = [(0.5 + 0.498 * ray.y, 0.5 + 0.498 * ray.z) for ray in rays]
        if tier and s == sign:
            rim = [center + X * s * 0.052 + ray * 0.061 for ray in rays]
            for i in range(n):
                f = [sides[i - 1], sides[i], rim[i], rim[i - 1]]
                uv = [
                    (0.5 + (pt.y - center.y) * 0.498 / radius, 0.5 + (pt.z - center.z) * 0.498 / radius)
                    for pt in f
                ]
                face(f[::s], "dish", uv=uv[::s])
            disc(center + X * 0.052 * s, s, 0.061, "iron", n)
        else:
            face(sides[::s], "dish", uv=tex[::s])
    pipe(center - X * 0.148, center + X * 0.148, 0.052, "backer", (6, 7, 8)[tier], ends="zinc")
    x = sign * (1.82 - 0.122)
    bar((x, y, 8.862), (x, y, 9.255), 0.05, 0.112, "flange", skip=(-2,))


def crosshead():
    # Girder deliberately stops inboard of the cable paths.
    box((0, 0, 9.245), (3.385, 0.376, 0.355), "mast")
    for s in S:
        bar((s * 0.183, 0, 8.301), (s * 1.234, 0, 9.112), 0.13, 0.134, "flange", skip=OPEN)
        x = 1.82 * s
        box((x, 0, 9.324), (0.30918, 1.96018, 0.285), "flange")
        bar((1.639 * s, -0.862, 8.958), (1.639 * s, 0.862, 8.958), 0.064, 0.091, "iron")
        for y in [-0.72, -0.25, 0.25, 0.72]:
            sheave(s, y)
        if tier:
            box((x, 0, 9.192), (0.307, 1.886, 0.045), "mast")
            box((s * 1.20, 0, 9.064), (0.302, 0.228, 0.04), "flange", skip=(-2,))

    # Short discontinuous drifts stop at the upper weld.
    for x, y, z, rx, ry, h in [
        (-0.518, 0, 9.412, 1.053, 0.161, 0.11),
        (0.88, 0.008, 9.413, 0.465, 0.13, 0.076),
        (-1.82, 0.07, 9.45, 0.139, 0.771, 0.088),
        (1.82, -0.06, 9.45, 0.13, 0.761, 0.09966),
    ]:
        drift((x, y, z), rx, ry, h, (6, 8, 9)[tier])


def shaft():
    n = (10, 16, 18)[tier]
    circle = [X * cos(tau * i / n) + Y * sin(tau * i / n) for i in range(n)]
    foot = [ray * 0.363 + Z * 0.59 for ray in circle]
    top = [ray * 0.232 + Z * 9.124 for ray in circle]
    for i in range(n):
        j = (i + 1) % n
        u = i / n
        v = (i + 1) / n
        face(
            [foot[i], foot[j], top[j], top[i]],
            "mast",
            uv=[(u, 0), (v, 0), (v, 4.65), (u, 4.65)],
            soft=True,
        )
    for z, r in [(0.618, 0.526), (3.5, 0.411), (6.4, 0.354)]:
        pipe((0, 0, z - 0.067), (0, 0, z + 0.067), r, "flange", n, soft=False)
        if tier == 2:
            pipe((0, 0, z + 0.007), (0, 0, z + 0.044), r + 0.009, "iron", n, closed=False)
        m = (6, 8, 8)[tier]
        for i in range(m):
            d = V((cos(tau * i / m), sin(tau * i / m), 0))
            p = Z * z + d * (r - (0.063 if z < 1 else 0.037))
            if tier < 2 or z > 1:
                box(p + Z * 0.086, (0.056, 0.056, 0.052), "zinc", skip=(-1,))
            else:
                pipe(p + Z * 0.061, p + Z * 0.114, 0.031, "zinc", 5)
            if z < 1:
                side = Z.cross(d) * 0.011
                pts = [Z * 0.679 + d * 0.465, Z * 0.679 + d * 0.34, Z * 0.99 + d * 0.338]
                solid([v - side for v in pts], [v + side for v in pts], "flange", skip=(0, 1))
    for s in S:
        drift((0.713 * s, 0.698 * s, 0.324), 0.302, 0.25, 0.165, (7, 10, 12)[tier])

    def plinth(x, y, z, h):
        ring = [
            V((a, b, z))
            for a, b in [
                (-x + 0.11, -y),
                (x - 0.11, -y),
                (x, -y + 0.11),
                (x, y - 0.11),
                (x - 0.11, y),
                (-x + 0.11, y),
                (-x, y - 0.11),
                (-x, -y + 0.11),
            ]
        ]
        edge = [pt + Z * (h - 0.034) for pt in ring]
        top = [V((pt.x * 0.956, pt.y * 0.956, z + h)) for pt in ring]
        skin(ring, edge, "shoe")
        skin(edge, top, "shoe")
        face(top, "shoe")

    plinth(1.06, 0.98, 0, 0.34)
    plinth(0.589, 0.589, 0.336, 0.222)


def service():
    # Deck wraps around the three closed sides. Leave a real hatch between the rails.
    for s in S:
        box((s * 0.506, -0.105, 7.235), (0.512, 1.248, 0.131), "mesh")
        box((s * 0.506, -0.714, 7.247), (0.512, 0.066, 0.118), "flange")
        for y in (-0.69, 0.478):
            bar((s * 0.72, y, 7.287), (s * 0.72, y, 8.055), 0.059, 0.052, "backer", skip=(-1,))
        for z in [7.658, 8.025]:
            bar((s * 0.72, -0.69, z), (s * 0.72, 0.48, z), 0.055, 0.054, "backer", skip=OPEN)
            bar((s * 0.217, -0.69, z), (s * 0.725, -0.69, z), 0.058, 0.057, "backer", skip=OPEN)
        bar((s * 0.221, -0.69, 7.23), (s * 0.221, -0.69, 8.05), 0.056, 0.056, "flange", skip=(-1,))
        bar((s * 0.221, -0.69, 7.24), (s * 0.221, -0.439, 7.24), 0.057, 0.061, "zinc", skip=OPEN)
        if tier:
            box((s * 0.756, -0.099, 7.245), (0.042, 1.231, 0.125), "flange")
    for z in [7.658, 8.025]:
        bar((-0.72, 0.478, z), (0.72, 0.478, z), 0.055, 0.055, "backer", skip=OPEN)
    box((0, 0.115, 7.235), (0.501, 0.81, 0.131), "mesh")

    def ly(z):
        return -0.62 + 0.181 * (z - 0.6) / 6.64

    for s in S:
        bar((s * 0.221, ly(0.556), 0.556), (s * 0.221, ly(7.25), 7.25), 0.05, 0.056, "backer", skip=(-2,))
    for i in range(17):
        z = 0.861 + i * 0.38
        y = ly(z)
        if tier == 2:
            pipe((-0.221, y, z), (0.221, y, z), 0.023, "zinc", 6, closed=False)
        else:
            bar((-0.221, y, z), (0.221, y, z), 0.042, 0.042, "zinc", skip=OPEN)
        if i % 4 == 0:
            for s in S:
                bar((s * 0.221, y, z), (s * 0.118, -0.182, z), 0.037, 0.041, "flange", skip=OPEN)
    box((0, ly(2.19) - 0.03, 2.19), (0.361, 0.037, 0.344), "warning")
    if tier:
        for s in S:
            for z in (2.049, 2.327):
                box((s * 0.15, ly(2.19) - 0.053, z), (0.026, 0.018, 0.026), "zinc", skip=(-1,))


def pylon():
    for part in (crosshead, shaft, service):
        part()
        print(part.__name__, sum(len(f) - 2 for f in faces))
