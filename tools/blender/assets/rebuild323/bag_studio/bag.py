"""Sewn FIBC, metre dimensions. Four tapes turn from one panel to the next.
Each band starts and finishes at sewn tails on two adjacent faces."""

from math import cos, pi, sin

from mesh import Mesh, V
from paint import CANVAS, SAND, WEB


def rotate(i, x, y, z):
    for _ in range(i % 4):
        x, y = -y, x
    return V((x, y, z))


def build(spec, tier):
    m = Mesh()
    # z, half-width at stitching, depth at stitching, mid-panel depth, warp UV
    profile = [
        (0, 0.356, 0.38, 0.405, 0),
        (0.057, 0.381, 0.415, 0.45, 0.068),
        (0.14, 0.387, 0.427, 0.473, 0.16),
        (0.366, 0.362, 0.435, 0.490, 0.425),
        (0.649, 0.35, 0.407, 0.455, 0.741),
        (0.899, 0.33, 0.393, 0.428, 1),
    ]
    rows = [profile[j] for j in ((0, 2, 3, 5), (0, 2, 3, 4, 5), (0, 1, 2, 3, 4, 5))[tier]]
    stations = ((-1, 0, 1), (-1, -0.30, 0.30, 1), (-1, -0.46, 0, 0.46, 1))[tier]
    N = len(stations)
    section = []
    for i in range(4):
        for t in stations:
            side = []
            for z, a, b, r, v in rows:
                bulge = (1 - abs(t) ** 2.25) / (1 - (0.30**2.25 if tier == 1 else 0))
                h = z
                if z:
                    h += 0.006 * sin(1.863 * i + 3 * t + v * 5.45)
                    h -= bulge * (0.079 * v**3.3)
                p = rotate(i, a * t, -(b + (r - b) * bulge), h)
                if z == 0:
                    p.z = 0
                drift = 0.0065 * sin(i * 4.4 + t * 5.3 + z * 9.12) * sin(pi * v)
                p += rotate(i, drift, 0, 0)
                # Smooth-loaded cloth between the seam ridges, pinched foot.
                side_normal = 0.33 * t + 0.29 * t**7
                nz = -0.92 if not z else -0.26 if z < 0.22 else 0.025 if z < 0.45 else 0.18
                n = rotate(i, side_normal, -1, nz).normalized()
                side.append((p, n, v))
            section.append(side)
    count = len(section)
    inner = []
    for j, side in enumerate(section):
        p = side[-1][0]
        inner.append(V((p.x * 0.969, p.y * 0.969, 0.755 + 0.008 * sin(j * 2.9))))
    middle = V((0.048, -0.026, 0.821))

    def sand_uv(p):
        return (0.5 + p.x, 0.5 + p.y)

    def uv(x, y):
        return (0.007 + 0.986 * x, 0.014 + 0.831 * y)

    for j, side in enumerate(section):
        k = (j + 1) % count
        t = j % N
        u0 = 0.103 + 0.788 * (stations[t] + 1) * 0.5
        u1 = 0.103 + 0.788 * (stations[t + 1] + 1) * 0.5 if t < N - 1 else 0.998
        other = section[k]
        for h in range(len(rows) - 1):
            pts, ns, vv = zip(side[h], other[h], other[h + 1], side[h + 1])
            m.face(pts, CANVAS, [uv(u, v) for u, v in zip([u0, u1, u1, u0], vv)], ns)
        m.face(
            [side[-1][0], other[-1][0], inner[k], inner[j]],
            CANVAS,
            [(u0, 0.995), (u1, 0.995), (u1, 0.863), (u0, 0.863)],
        )
        pts = [inner[j], inner[k], middle]
        m.face(pts, SAND, [sand_uv(p) for p in pts], [V((p.x * 0.3, p.y * 0.3, 1)).normalized() for p in pts])
    for i in range(4):
        # A 90 degree tape twist connects the two adjacent seams. Vary the
        # free arc and lean away from the sidewall a little over the hem.
        j = i * N + N - 1
        right = section[j]
        other = section[(j + 1) % count]

        def anchor(sec, out):
            f = (0.710 - sec[-2][0].z) / (sec[-1][0].z - sec[-2][0].z)
            return sec[-2][0].lerp(sec[-1][0], f) + out

        x = rotate(i, 1, 0, 0)
        y = rotate(i, 0, 1, 0)
        a = right[-1][0] - y * 0.005
        b = other[-1][0] + x * 0.005
        ta = anchor(right, -y * 0.002)
        tb = anchor(other, x * 0.002)
        face = (x - y).normalized()
        mid = (a + b) * 0.5 + face * (-0.011 + 0.013 * sin(1.8 * i))
        top = spec["hi"][2] - (0, 0.009, 0.017, 0.003)[i]
        arc = [(ta, x, 0.0), (a, x, 0.23)]
        n = (5, 7, 8)[tier]
        for l in range(n + 1):
            t = l / n
            p = mid - (x + y) * (0.059 * cos(pi * t))
            p.z = top - 0.100 * (1 - sin(pi * t) / sin(pi * (n // 2) / n))
            p += face * (0.009 * sin(i + 2 * t))
            # The webbing rolls partway through the handle. Both edges
            # remain visible above the crown, including in profile.
            roll = 0.105 + 0.285 * sin(pi * t)
            axis = face * cos(roll) + (V((0, 0, sin(pi * t))) - (x + y).normalized() * cos(pi * t)) * sin(
                roll
            )
            p.z -= abs(axis.z) * 0.028

            arc.append((p, axis, 0.36 + t * 0.28))
        arc.extend([(b, -y, 0.77), (tb, -y, 1)])
        prev = None
        for l, (p, axis, v) in enumerate(arc):
            tangent = arc[min(l + 1, len(arc) - 1)][0] - arc[max(l - 1, 0)][0]
            normal = axis.cross(tangent).normalized()
            row = [p - axis * 0.028, p + axis * 0.028]
            if prev:
                q, w, last_n = prev
                m.face(
                    [*q, *row[::-1]],
                    WEB,
                    [(0.006, w), (0.994, w), (0.994, v), (0.006, v)],
                    [last_n, last_n, normal, normal],
                )
            prev = (row, v, normal)
    return m.finish(spec, tier)
