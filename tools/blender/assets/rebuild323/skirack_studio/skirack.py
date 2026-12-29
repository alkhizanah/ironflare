"""A pair of splayed trestles with eight through fingers. Front faces -Y."""

S = (-1, 1)


def timber(a, b, x, y, w, h, c, key, seed=0, caps=False):
    # x cross y points down the longitudinal grain. Horizontal end cuts on legs.
    a, b = V(a), V(b)
    assert x.cross(y).dot(b - a) > 0
    w *= 0.5
    h *= 0.5
    profile = [
        (-w + c, -h),
        (w - c, -h),
        (w, -h + c),
        (w, h - c),
        (w - c, h),
        (-w + c, h),
        (-w, h - c),
        (-w, -h + c),
    ]
    if key == "Tooth" and tier == 0:
        profile = [(-w, -h), (w, -h)] + profile[3:7]
    if key == "Rail" and not tier:
        profile = [(-w, -h), (w, -h), (w, h), (-w, h)]
    points = [x * i + y * j for i, j in profile]
    rings = [(0, 1), (1, 1)]
    if (key == "Tooth" and tier == 2) or (key == "Head" and tier):
        run = 0.013 if key == "Head" else 0.011
        rings = [(0, 0.845), (run, 1), (1 - run, 1), (1, 0.845)]

    def rim(t, d):
        return [a.lerp(b, t) + v * d for v in points]

    for (l, f), (r, g) in zip(rings, rings[1:]):
        p, q = rim(l, f), rim(r, g)
        for i in range(len(points)):
            edge = (points[i] - points[i - 1]).normalized()
            lane = (seed + i * 3) % 4
            va, vb = (lane + 0.042) / 4, (lane + 0.958) / 4
            if abs(edge.dot(y)) > 0.8 and edge.dot(y) < 0:
                va, vb = vb, va
            if (points[i] - points[i - 1]).length < c * 1.61:
                vb = va + 0.009
            if key == "Head" and edge.dot(x) < -0.01:
                # The mortise shadows stop below the uncut upper arris.
                va, vb = (lane + 0.839) / 4, (lane + 0.943) / 4
            if key == "Rail" and edge.dot(x) < -0.92:
                va, vb = (lane + 0.866) / 4, (lane + 0.971) / 4
            u0, u1 = l, r
            if key == "Leg" and seed % 2 == 1:
                u0, u1 = 0.009 + 0.91 * l, 0.009 + 0.91 * r
            if key == "Rail" and seed > 1:
                u0, u1 = 0.27 + 0.44 * l, 0.27 + 0.44 * r
            face([p[i - 1], p[i], q[i], q[i - 1]], key, uv=[(u0, va), (u0, vb), (u1, vb), (u1, va)])
    if key == "Leg":
        face(rim(1, 1), "End", uv=[(0.5 + 0.466 * i / w, 0.5 + 0.464 * j / h) for i, j in profile])
    if caps:
        for s, (t, f) in zip(S, [rings[0], rings[-1]]):
            uv = [(0.5 + 0.466 * i / w, 0.5 + 0.464 * j / h) for i, j in profile]
            if key == "Tooth":
                uv = [((seed % 4 + u) / 4, (seed // 4 + v) / 2) for u, v in uv]
            face(rim(t, f)[::s], "Cut" if key == "Tooth" else "End", uv=uv[::s])


def drift_at(x, y, big):
    n = (6, 9, 11)[tier] + (2 if big else 0)
    base = []
    upper = []
    center = V((x, y, 0.0))
    if big:
        center += V((-0.09, 0.063, 0))
    rng = Random(660 + int(x * 91 + y * 127))
    h = 0.171 if big else 0.039
    for i in range(n):
        angle = tau * i / n
        dx, dy = cos(angle), sin(angle)
        extent = 0.223 if big else 0.132
        delta = V((dx * extent, dy * extent, 0)) * rng.uniform(0.88, 1.12)
        pt = center + delta
        pt.y = max(-0.57082, min(0.57082, pt.y))
        if i == n // 4 and y > 0:
            pt.y = 0.57082
        if i == 3 * n // 4 and y < 0:
            pt.y = -0.57082
        pt.z = -0.008
        base.append(pt)
        crown = center + delta * rng.uniform(0.46, 0.69) + Z * h * rng.uniform(0.45, 0.81)
        crown.y = max(-0.566, min(0.566, crown.y))
        upper.append(crown)
    skin(base, upper, "snow", soft=True)
    for i in range(n):
        face([upper[i - 1], upper[i], center + Z * h], "snow", soft=True)


def cover():
    n = (8, 10, 10)[tier]
    rng = Random(774)
    last = None
    for i in range(n + 1):
        x = -0.963 + 1.93 * i / n
        w = rng.uniform(0.084, 0.105)
        h = 1.50915 if i == n // 2 else rng.uniform(1.484, 1.506)
        if i in (0, n):
            h = 1.475
            w *= 0.81
        points = [
            V((x, y, z))
            for y, z in [(-w, rng.uniform(1.446, 1.456)), (-w * 0.83, h - 0.014), (0, h), (w * 0.84, h - 0.013), (w, rng.uniform(1.446, 1.456))]
        ]
        if last:
            for j in range(1, 5):
                face([last[j - 1], points[j - 1], points[j], last[j]], "snow", soft=True)
        else:
            face(points, "snow")
        last = points
    face(last[::-1], "snow")


def stud(p, axis):
    p = V(p)
    n = (5, 5, 6)[tier]
    a = Z.cross(axis).normalized()
    ring = [(a * cos(tau * i / n) + Z * sin(tau * i / n)) * 0.014 for i in range(n)]
    if not tier:
        for i in range(n):
            face([p + ring[i - 1], p + ring[i], p + axis * 0.007], "nail")
        return
    if tier:
        skin([p + r - axis * 0.003 for r in ring], [p + r * 0.881 + axis * 0.007 for r in ring], "strap")
    q = p + axis * (0.007 if tier else 0.002)
    face([q + r * (0.881 if tier else 1) for r in ring], "nail")


def skirack():
    timber((-0.99002, 0, 1.38), (1.02541, 0, 1.38), Y, Z, 0.231, 0.16, 0.029, "Head", caps=True)
    for i in range(8):
        x = -0.66 + 0.19 * i
        timber((x, -0.319, 1.342), (x, 0.319, 1.342), -X, Z, 0.079, 0.094, 0.011, "Tooth", i, True)
    print("Top and pegs", sum(len(f) - 2 for f in faces))
    for i, s in enumerate(S):
        x = s * 0.84
        timber((x, -0.318, 0.532), (x, 0.318, 0.532), -X, Z, 0.116, 0.094, 0.007, "Rail", i + 2)
        timber((-0.843, 0.316 * s, 0.53), (0.843, 0.316 * s, 0.53), Y, Z, 0.09, 0.102, 0.008, "Rail", i)
        for j, t in enumerate(S):
            timber(
                (x + 0.014*s, 0.495 * t, -0.04308),
                (x, 0.075 * t, 1.415),
                X,
                Y,
                0.119,
                0.124,
                0.012,
                "Leg",
                2 * i + j,
            )
            # Bent keeper catches the tie bolt on the outside of each A.
            bar(
                (x + s * 0.071, t * 0.345, 0.481),
                (x + s * 0.071, t * 0.316, 0.583),
                0.015,
                0.09,
                "strap",
                ref=Y,
            )
            stud((x + s * 0.078, t * 0.3305, 0.531), s * X)
            stud((x, t * 0.390, 0.532), t * Y)
            stud((x - s * 0.076, t * 0.360, 0.527), t * Y)
            drift_at(x + 0.012*s, t * 0.472, s > 0 and t < 0)
    print("Base", sum(len(f) - 2 for f in faces))
    cover()
