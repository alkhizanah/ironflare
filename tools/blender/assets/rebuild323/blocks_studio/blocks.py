"""Five cast retaining blocks. Distances in metres, stack interface at 790 mm."""

from math import cos, sin, tau
from random import Random

from mesh import Mesh, V
from paint import PANEL, STONE


def rect(a, b, c, d, cut=0):
    if not cut:
        return [(a, b), (c, b), (c, d), (a, d)]
    return [
        (a + cut, b),
        (c - cut, b),
        (c, b + cut),
        (c, d - cut),
        (c - cut, d),
        (a + cut, d),
        (a, d - cut),
        (a, b + cut),
    ]


def block(m, index, x, z, tier):
    rng = Random(60871 + index)
    rr = rng.uniform
    cast = index

    def wall(q, s):
        return [(0.5 + s * (p.x - x) / 1.6, (cast + (p.z - z + 0.025) / 0.84) / 5) for p in q]

    def end(q, f):
        return [(0.25 + f * 0.5 + (-1 if index > 2 else 1) * p.y / 1.72, (p.z - z + 0.025) / 1.68) for p in q]

    def lid(q):
        return [(0.343 + (-1 if index % 2 else 1) * (p.x - x) / 2.37, 0.804 + p.y / 2.21) for p in q]

    rows = []
    for a, b, h, c in [
        (0.761, 0.392, 0, 0.018),
        (0.78, 0.41, 0.018, 0.034),
        (0.78, 0.41, 0.756, 0.035),
        (0.747, 0.377, 0.79, 0.013),
    ]:
        row = []
        for k, (u, v) in enumerate(rect(-a, -b, a, b, c)):
            if k % 4 in (0, 1):
                u += rr(-0.009, 0.009)
            else:
                v += rr(-0.008, 0.008)
                # Inside each vertical joint the cast lands project 16 mm
                # beyond the arris, leaving a clear 8 mm dry joint.
                if 0 < h < 0.79:
                    if u > 0 and index not in (2, 4):
                        u += 0.016
                    if u < 0 and index not in (0, 3):
                        u -= 0.016
            level = h + rr(-0.006, 0.007) if 0.001 < h < 0.789 else h
            row.append(V((x + u, v, z + level)))
        rows.append(row)

    def broad(q, s):
        def push(pts, key=PANEL, uv=None):
            uv = uv if uv else wall(pts, -s)
            if s == 1:
                pts, uv = pts[::-1], uv[::-1]
            m.face(pts, key, uv)

        def skin(a, b):
            if len(a) == len(b):
                for i in range(len(a)):
                    j = (i + 1) % len(a)
                    push([a[i], a[j], b[j], b[i]])
            else:
                for k in range(4):
                    j = (k + 1) % 4
                    push([a[k], a[j], b[2 * k + 1], b[2 * k]])
                    push([a[j], b[2 * j], b[2 * k + 1]])

        def profile(a, b, h, y, cut=0, worn=0):
            return [
                V((x + u + rr(-worn, worn), s * y, z + v + rr(-worn, worn)))
                for u, v in rect(-a, h - b, a, h + b, cut)
            ]

        if tier == 2:
            # Recess the form batten where geometry can carry the detail.
            L = q[0].lerp(q[3], 0.55)
            R = q[1].lerp(q[2], 0.55)
            batten = profile(0.638, 0.022, 0.568, 0.41)
            inner = profile(0.63, 0.014, 0.568, 0.401)
            skin([L, R, q[2], q[3]], batten)
            skin(batten, inner)
            push(inner)
            q = [q[0], q[1], R, L]
        mouth = profile(0.104, 0.075, 0.262, 0.410, 0.016 if tier else 0, 0.0055)
        edge = profile(0.087, 0.058, 0.262, 0.391, 0.009 if tier else 0, 0.0023)
        back = profile(0.077, 0.054, 0.261, 0.214, 0.007 if tier else 0)
        skin(q, mouth)
        skin(mouth, edge)
        for j in range(len(edge)):
            k = (j + 1) % len(edge)
            pts = [edge[j], edge[k], back[k], back[j]]
            push(pts, STONE, [(0.701, 0.64), (0.701, 0.958), (0.958, 0.958), (0.958, 0.64)])
        push(back, STONE, [(0.966 + (p.x - x) * 0.11, 0.824 + (p.z - z - 0.262) * 1.57) for p in back])

    for level in range(3):
        a, b = rows[level : level + 2]
        for i in range(8):
            j = (i + 1) % 8
            pts = [a[i], a[j], b[j], b[i]]
            if i in (0, 4) and level == 1:
                broad(pts if not i else [pts[1], pts[0], pts[3], pts[2]], -1 if not i else 1)
            elif i % 4 == 2:
                m.face(pts, STONE, end(pts, i // 4))
            else:
                m.face(pts, PANEL, wall(pts, 1 if i in (0, 1, 7) else -1))
    m.face(rows[-1], STONE, lid(rows[-1]))
    if index < 3:
        m.face(rows[0][::-1], STONE, lid(rows[0][::-1]))
    if index >= 3:
        # Flat underside with two blind sockets, 20 mm deeper than the
        # hidden tenons. The female centers are 440 mm from the midpoint.
        outer = rows[0]
        for a in (-1, 1):
            u = 0.44 * a
            rim = [V((x + u + dx, y, z)) for dx, y in rect(-0.212, -0.212, 0.212, 0.212)]
            heel = [p + V((0, 0, 0.11)) for p in rim]
            if a < 0:
                sides = [outer[0], V((x, outer[0].y, z)), V((x, outer[5].y, z)), outer[5]]
                m.face(
                    [outer[0], outer[7], outer[6], outer[5]],
                    STONE,
                    lid([outer[0], outer[7], outer[6], outer[5]]),
                )
            else:
                sides = [V((x, outer[1].y, z)), outer[1], outer[4], V((x, outer[4].y, z))]
                m.face(
                    [outer[4], outer[3], outer[2], outer[1]],
                    STONE,
                    lid([outer[4], outer[3], outer[2], outer[1]]),
                )
            for k in range(4):
                j = (k + 1) % 4
                face = [sides[k], sides[j], rim[j], rim[k]][::-1]
                m.face(face, STONE, lid(face))
                m.face(
                    [rim[j], rim[k], heel[k], heel[j]],
                    STONE,
                    [(0.7, 0.7), (0.9, 0.7), (0.9, 0.9), (0.7, 0.9)],
                )
            m.face(heel[::-1], STONE, lid(heel[::-1]))

    def boss(side):
        hidden = index < 3 and not ((index == 0 and side < 0) or (index == 2 and side > 0))
        n = 6 if hidden else (8, 12, 17)[tier]
        center = x + 0.36 * side
        angle = rr(0.08, 0.25)
        off = rr(0.145, 0.536)
        rays = [angle + tau * k / n for k in range(n)]
        shape = [(0.18, 0.79), (0.148, 0.88)] if hidden else [(0.178, 0.79), (0.157, 0.86), (0.138, 0.88)]
        prev = None
        for j, (r, h) in enumerate(shape):
            ring = []
            for k, bearing in enumerate(rays):
                radius = r + rr(-0.008, 0.004)
                if k == index % n and j == 1:
                    radius -= 0.008
                level = h + (rr(-0.005, 0.004) if j == 1 and not hidden else 0)
                ring.append(V((center + radius * cos(bearing), radius * sin(bearing), z + level)))
            if prev:
                for k in range(n):
                    next_idx = (k + 1) % n
                    v = 0.508 + 0.094 * (j - 1) / (len(shape) - 1)
                    w = 0.508 + 0.094 * j / (len(shape) - 1)
                    u = 0.015 + 0.926 * k / n
                    t = 0.015 + 0.926 * (k + 1) / n
                    m.face(
                        [prev[k], prev[next_idx], ring[next_idx], ring[k]],
                        STONE,
                        [(u, v), (t, v), (t, w), (u, w)],
                    )
            prev = ring
        m.face(ring, STONE, [(off + (p.x - center) * 0.83, 0.807 + p.y * 0.872) for p in ring])

    for s in (-1, 1):
        boss(s)


def tongue(m, x, z):
    """Cast key across the 8 mm dry joint, recessed behind the bevels.

    The raised rib ends bed in both blocks under their top and bottom
    chamfers. Those buried end faces are omitted.
    """
    lower = [V((x + dx, dy, z + 0.001)) for dx, dy in rect(-0.055, -0.182, 0.055, 0.182)]
    upper = [V((p.x, p.y, z + 0.789)) for p in lower]
    for a, b in ((0, 1), (2, 3)):
        m.face(
            [lower[a], lower[b], upper[b], upper[a]],
            STONE,
            [(0.718, 0.633), (0.751, 0.633), (0.751, 0.976), (0.718, 0.976)],
        )
    for face in (lower[::-1], upper):
        m.face(face, STONE, [(0.390 + (p.x - x) * 0.42, 0.81 + p.y * 0.42) for p in face])


def build(spec, tier):
    m = Mesh()
    for i, c in enumerate((-1.6, 0, 1.6, -0.8, 0.8)):
        block(m, i, c, 0.79 if i > 2 else 0, tier)
    for x, z in ((-0.8, 0), (0.8, 0), (0, 0.79)):
        tongue(m, x, z)
    return m.finish(spec, tier)
