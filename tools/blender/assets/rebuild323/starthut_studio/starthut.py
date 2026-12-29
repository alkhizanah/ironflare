"""Alpine racing start. The rear stays closed, staging and gate are out on -Y."""

S = (-1, 1)
OPEN = (-1, -2)


def bolt(c, n, r=0.016):
    c = V(c)
    k = (5, 6, 8)[tier]
    a = Z.cross(n).normalized()
    points = [r * (a * cos(tau * i / k) + Z * sin(tau * i / k)) for i in range(k)]
    if tier:
        skin([c + p - 0.005 * n for p in points], [c + p * 0.963 + 0.006 * n for p in points], "hinge")
    end = c + n * (0.007 if tier else 0.001)
    face([end + p * 0.93 for p in points], "rivet")


def course(n, d, x0, x1, z, h, i, inside=False):
    # Sloping clapboards and a narrow return lip that casts a shadow on the next board.
    u = Z.cross(n)
    left, right = u * x0, u * x1
    a = n * (d + 0.027) + Z * z
    b = n * d + Z * (z + h)
    layer = "weather"
    v0 = (i + 0.021) / 10
    v1 = (i + 0.981) / 10
    face(
        [left + a, right + a, right + b, left + b],
        layer,
        uv=[(0.5 + x / 2.26, v) for x, v in [(x0, v0), (x1, v0), (x1, v1), (x0, v1)]],
    )
    face([left + a, left + a - 0.045 * n, right + a - 0.045 * n, right + a], "frame", axis=u)
    if tier:
        for p, s in ((left, -1), (right, 1)):
            face([p + a, p + b, p + b - 0.036 * n, p + a - 0.045 * n][::-s], "frame")


def walls():
    for s in S:
        for y in [-0.46, 1.58]:
            box((s * 0.95, y, 1.553), (0.194, 0.197, 2.689), "frame", skip=OPEN)
        # Blue-green interior lining. Fully modelled on the visible inside.
        box((s * 0.918, 0.551, 1.527), (0.081, 2.087, 2.63), "internal", Z, skip=OPEN)
        for i in range(10):
            z = 0.222 + i * 0.263
            sections = [(-0.461, 1.543)] if s > 0 else [(-1.55, 0.46)]
            if s > 0 and 4 <= i <= 8:
                sections = [(-0.465, -0.207), (0.524, 1.54)]
            for a, b in sections:
                course(X * s, 0.963, a, b, z, 0.267, (i + 2 * s) % 10)
        box((s * 0.876, -0.573, 1.506), (0.143, 0.092, 2.547), "door", Z, skip=OPEN)
        bolt((0.877 * s, -0.631, 2.81), -Y, 0.024)
    box((0, -0.521, 2.808), (2.002, 0.221, 0.16), "door")
    box((0, 1.54, 1.539), (1.92, 0.081, 2.65), "plain", X, skip=OPEN)
    for i in range(10):
        course(Y, 1.581, -0.913, 0.913, 0.221 + i * 0.263, 0.267, i)
    # The waiting shelf and unscripted cloth panel sit in the back of the recess.
    box((0, 1.242, 1.014), (1.78, 0.52, 0.091), "post")
    box((0, 1.479, 2.425), (1.427, 0.056, 0.414), "canvas")
    for s in S:
        box((s * 0.65, 1.332, 0.873), (0.07, 0.315, 0.24), "frame")
    for s, y in [(-1, -0.518), (1, 1.627)]:
        for i in range(4):
            z = 2.832 + i * 0.21
            span = min(1.041, (3.702 - z) / 0.691)
            nxt = (3.702 - z - 0.211) / 0.691 if i < 3 else 0
            pts = [(-span, z), (span, z), (nxt, z + 0.211)]
            if nxt:
                pts.append((-nxt, z + 0.211))
            v0 = i / 10
            face(
                [(a, y, b) for a, b in pts][::-s],
                "weather",
                uv=[(0.5 + a / 2.27, v0 + 0.002 + (b - z) * 0.45) for a, b in pts][::-s],
            )
    # Boarded inner roof reveals prevent sky appearing above the beams.
    box((0, 0.547, 2.856), (1.922, 1.99, 0.087), "frame", Y, skip=(-2,))


def window():
    x = 1.017
    y = 0.16
    face(
        [(x, y + u, z) for u, z in [(-0.369, 1.228), (0.369, 1.228), (0.369, 2.613), (-0.369, 2.613)]],
        "glass",
        uv=[(0, 0), (1, 0), (1, 1), (0, 1)],
    )
    for s in S:
        box((x, y + s * 0.365, 1.925), (0.149, 0.077, 1.369), "post", Z, skip=OPEN)
        box((1.062, y + s * 0.327, 1.112), (0.129, 0.084, 0.192), "post", skip=(-2,))
        if tier:
            bar(
                (1.002, y + s * 0.327, 1.038),
                (1.165, y + s * 0.327, 1.212),
                0.059,
                0.07,
                "frame",
                skip=OPEN,
            )
    box((1.057, y, 1.9), (0.07, 0.043, 1.32), "post", skip=OPEN)
    box((1.058, y, 1.88), (0.071, 0.736, 0.054), "post")
    box((1.049, y, 2.611), (0.187, 0.898, 0.109), "frame")
    box((1.086, y, 1.218), (0.257, 0.915, 0.086), "post")
    drift((1.14, y, 1.253), 0.074, 0.452, 0.083, (7, 10, 15)[tier])


def roof():
    def pitch(x):
        return 3.621 - 0.691 * abs(x)

    for s in S:
        # Solid timber roof and projecting paired verge boards.
        for y, amount, m in [(0.528, 2.487, "frame"), (-0.731, 0.102, "post"), (1.789, 0.106, "post")]:
            shift = 0 if m == "frame" else -0.039
            a, b = sorted([0, s * 1.231])
            pts = [
                (a, pitch(a) + shift),
                (b, pitch(b) + shift),
                (b, pitch(b) + 0.143),
                (a, pitch(a) + 0.143),
            ]
            beam(pts, y, amount, m, axis=(X - 0.691 * s * Z).normalized())
        if tier:
            for y in (-0.774, 1.842):
                bar((0, y, 3.627), (1.229 * s, y, 2.784), 0.046, 0.046, "frame")

        # Mirrored centreline stations meet under a shallow rolled crown.
        def puff(i, t):
            rng = Random(93 * i + 1245 * s)
            z = 4.04160 if i == count // 2 else 4.012 + 0.019 * sin(5 * t)
            return [
                V((s * x, t, h))
                for x, h in [
                    (0, z),
                    (0.265, 3.875 + rng.uniform(-0.02, 0.034)),
                    (1.075, 3.298 + rng.uniform(-0.033, 0.041)),
                    (1.26411, 3.023 + rng.uniform(-0.024, 0.028)),
                    (1.233, 2.836 + rng.uniform(-0.043, 0.034)),
                ]
            ]

        count = (7, 12, 17)[tier]
        sections = [puff(i, -0.807 + i * 2.679 / count) for i in range(count + 1)]
        for a, b in zip(sections, sections[1:]):
            for j in range(1, 5):
                face([a[j - 1], a[j], b[j], b[j - 1]][::s], "snow", soft=True)
        for idx, k in [(0, 1), (-1, -1)]:
            e = sections[idx]
            points = e + [V((0, e[0].y, 3.743))]
            face(points[:: -s * k], "snow")
        if tier == 2:
            for x in (0.55, 1.06):
                bar(
                    (s * x, -0.721, pitch(x) - 0.032),
                    (s * x, 1.778, pitch(x) - 0.032),
                    0.088,
                    0.091,
                    "frame",
                    skip=OPEN,
                )


def clockface():
    c = V((0, -0.713, 3.155))
    r = 0.24
    n = (20, 26, 32)[tier]
    p = [X * cos(tau * i / n) + Z * sin(tau * i / n) for i in range(n)]
    box((0, -0.573, 3.155), (0.352, 0.132, 0.297), "frame", skip=(0, 2))
    skin([c + Y * 0.098 + r * d for d in p], [c + r * d for d in p], "post")
    face([c + Y * 0.098 + r * d for d in p[::-1]], "frame")
    skin([c + r * d for d in p], [c + 0.872 * r * d - Y * 0.015 for d in p], "hinge")
    face(
        [c + 0.872 * r * d - Y * 0.015 for d in p],
        "dial",
        uv=[(0.5 + d.x * 0.495, 0.5 + d.z * 0.495) for d in p],
    )
    for a, l in [(pi / 3, 0.134), (-35 * pi / 180, 0.173)]:
        v = X * cos(a) + Z * sin(a)
        bar(c - Y * 0.028 - v * 0.022, c - Y * 0.028 + v * l, 0.019, 0.019, "iron", ref=Y)
    pipe(c - Y * 0.014, c - Y * 0.041, 0.019, "iron", 6 if tier else 4)


def edge_bank(center, run, norm, width, depth, height):
    # A long snowbank on the side rim, with no snow across the actual exit.
    count = (5, 8, 13)[tier]
    prev = None
    for i in range(count + 1):
        t = i / count
        h = height * (0.45 + 0.55 * sin(t * pi) ** 0.41) * rand(0.85, 1.13)
        w = width * rand(0.929, 1.01)
        row = [
            center + depth * (t - 0.5) * run + norm * w * x + Z * z
            for x, z in [(-1, 0), (-0.69, h * 0.79), (0.42, h), (0.97, 0)]
        ]
        if prev:
            for j in range(3):
                face([prev[j], row[j], row[j + 1], prev[j + 1]], "snow", soft=True)
        else:
            face(row, "snow")
        prev = row
    face(prev[::-1], "snow")


def deck():
    # Set the isolated footings below the launch edge so the travel surface reads as a thin deck.
    for x in (-0.939, 1.08302):
        for y in (-1.939, 1.989):
            pad = [
                V((x + u * 0.247, y + v * 0.2445, -0.99998))
                for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))
            ]
            collar = [
                V((0.82 * x + u * 0.183, y + v * 0.183, 0.068))
                for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))
            ]
            skin(pad, collar, "foots")
    box((0, 0, 0.122), (2.283, 4.538, 0.2), "post", Y)
    box((0, 0, 0.027), (2.31, 4.56012, 0.055), "frame", Y, skip=OPEN)
    box((0, 0.55, 0.233), (1.805, 2.12, 0.03), "internal", Y)
    for i in range(9):
        a = -2.266 + i * 0.2
        b = a + 0.194
        lo, hi = i / 9, (i + 1) / 9
        face(
            [(x, y, 0.247) for x, y in [(-0.953, a), (0.953, a), (0.953, b), (-0.953, b)]],
            "launch",
            uv=[(0, lo), (1, lo), (1, hi), (0, hi)],
        )
        for y, s in [(a, 1), (b, -1)]:
            face(
                [(-0.953, y, 0.219), (0.953, y, 0.219), (0.953, y, 0.247), (-0.953, y, 0.247)][::s],
                "frame",
                X,
            )
    for s in S:
        edge_bank(V((s * 1.015, -1.349, 0.212)), Y, -X, 0.135, 1.778, 0.117)
    edge_bank(V((0, 1.952, 0.211)), X, Y, 0.296, 2.255, 0.226)
    box((0, -2.249, 0.179), (2.204, 0.04412, 0.089), "steel", X)
    # Rolled steel edge extends over the abraded final plank.
    bar((-1.09, -2.254, 0.229), (1.09, -2.254, 0.229), 0.035, 0.018, "steel")
    if tier:
        box((0, -2.232, 0.244), (1.907, 0.058, 0.011), "hinge", skip=(-1,))
    if tier == 2:
        for i in range(7):
            pipe(
                (-1.016 + 0.338 * i, -2.266, 0.183),
                (-1.016 + 0.338 * i, -2.275, 0.183),
                0.028,
                "hinge",
                8,
            )
    for i in range(7):
        bolt((-1.016 + 0.338 * i, -2.271, 0.183), -Y, 0.021)
    if tier:
        bar((-1.086, -2.26, 0.22), (1.086, -2.26, 0.22), 0.027, 0.01, "rivet")


def starting_gate():
    for s in S:
        x = 0.82 * s
        box((x, -1.91, 0.712), (0.149, 0.151, 0.976), "post", Z, skip=OPEN)
        box((x, -1.91, 0.284), (0.193, 0.181, 0.093), "hinge", skip=(-1,))
        box((x, -1.998, 0.326), (0.164, 0.027, 0.161), "steel")
        bolt((x, -2.012, 0.333), -Y, 0.021)
        a = [
            V((x + 0.094 * i, -1.91 + 0.097 * j, 1.192)) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]
        b = [p + Z * 0.107 for p in a]
        c = [V((x + (p.x - x) * 0.695, -1.91 + (p.y + 1.91) * 0.695, 1.341)) for p in b]
        skin(a, b, "amber")
        skin(b, c, "amber")
        face(c, "amber")
    box((0, -1.91, 0.867), (1.534, 0.089, 0.12), "gate", X)
    box((-0.174, -1.91, 0.867), (0.35, 0.097, 0.127), "flag", X)
    for x in [-0.769, 0.761]:
        box((x, -1.966, 0.859), (0.113, 0.059, 0.244 if x < 0 else 0.187), "hinge")
        box((x, -1.994, 0.859), (0.087, 0.014, 0.218 if x < 0 else 0.157), "steel")
        for h in [-0.051, 0.051]:
            bolt((x, -2.001, 0.859 + h), -Y, 0.015)
    pipe((-0.723, -1.987, 0.741), (-0.723, -1.987, 0.984), 0.022, "hinge", 6)
    if tier:
        for z in [0.753, 0.969]:
            pipe((-0.723, -1.987, z - 0.018), (-0.723, -1.987, z + 0.018), 0.028, "rivet", 7)
    # Compact timing unit and its separate mast on the left.
    box((-1.03, -2.09, 0.886), (0.1, 0.102, 1.332), "post", Z)
    box((-1.03, -2.09, 1.084), (0.204, 0.211, 0.273), "steel")
    box((-1.03, -2.198, 1.084), (0.182, 0.018, 0.246), "hinge")
    box((-1.03, -2.209, 1.084), (0.164, 0.011, 0.227), "steel")
    if tier:
        for x in [-1.088, -0.972]:
            for z in [0.996, 1.172]:
                bolt((x, -2.215, z), -Y, 0.014)
        for x in [-0.82, 0.82]:
            box((x, -1.91, 1.21), (0.198, 0.199, 0.027), "amber")
            bar((x - 0.071, -1.991, 0.388), (x + 0.071, -1.991, 0.388), 0.019, 0.017, "hinge")
            if tier == 2:
                for k in S:
                    bolt((x + k * 0.041, -2.006, 1.259), -Y, 0.009)


def starthut():
    for part in [walls, window, roof, clockface, deck, starting_gate]:
        part()
        print(part.__name__, sum(len(f) - 2 for f in faces))
