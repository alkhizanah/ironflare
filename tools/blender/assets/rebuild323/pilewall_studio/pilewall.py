"""Steel piling, piles extruded from staggered rolled sections, nominal dimensions in metres."""

import itertools
from math import cos, sin, tau

from mesh import Mesh, V
from paint import BEAM, PILES, POST, SEAT

toe = -7.2
top = 0.356
pitch = 8 / 13


def prism(m, shape, a, b, uv, ends=None):
    # Shape vertices follow the positive sweep normal.
    for i in range(len(shape)):
        j = (i + 1) % len(shape)
        pts = [a(shape[i]), a(shape[j]), b(shape[j]), b(shape[i])]
        m.face(pts, *uv(pts, i))
    for indices in ends or [range(len(shape))]:
        for k, fn in enumerate((a, b)):
            pts = [fn(shape[i]) for i in indices]
            if not k:
                pts.reverse()
            m.face(pts, *uv(pts, -1))


def skin(m):
    path = [(-4, 0.074)]
    for i in range(13):
        ox = -4 + pitch * i
        # Flat back land, inclined web, front land, opposite web.
        bias = 0.016 * (-1) ** i
        path.extend(
            (ox + pitch * t, y)
            for t, y in [(0.166, 0.074), (0.332 + bias, -0.2), (0.668 + bias, -0.2), (0.833, 0.074)]
        )
        # Rolled front and rear lock around the common end of neighboring sections.
        if i < 12:
            end = ox + pitch
            path.extend(
                [(end - 0.019, 0.074), (end - 0.012, 0.101), (end + 0.013, 0.101), (end + 0.021, 0.074)]
            )
    path.append((4, 0.074))

    def uv(pts):
        return [(0.005 + 0.99 * (p.x + 4) / 8, 0.006 + 0.988 * (p.z - toe) / (top - toe)) for p in pts]

    for j in (0, 1):
        for k, ((x1, y1), (x2, y2)) in enumerate(itertools.pairwise(path)):
            pts = [
                V((x, y + j * 0.019, z))
                for x, y, z in [(x1, y1, toe), (x2, y2, toe), (x2, y2, top), (x1, y1, top)]
            ]
            if j:
                pts.reverse()
            m.face(pts, PILES, uv(pts))
    # Boxed end folds leave a full-width edge to receive the return lock.
    for sign in (-1, 1):
        x = sign * 3.965

        def edging(q, i, x=x):
            return PILES, [
                (0.392 + 0.09 * p.y + 0.237 * (p.x - x), 0.006 + (p.z - toe) * 0.128 + 0.15 * (p.x - x))
                for p in q
            ]

        prism(
            m,
            [(x - 0.028, -0.2), (x + 0.028, -0.2), (x + 0.028, 0.111), (x - 0.028, 0.111)],
            lambda p: V((*p, toe)),
            lambda p: V((*p, top)),
            edging,
        )

    def cap(q, i):
        return BEAM, [
            (0.5 + 0.122 * p.x, 0.883 + 0.23 * p.y + 0.31 * (p.z - 0.41)) for p in q
        ] if i != -1 else [(0.2 + 0.28 * p.y, 0.87 + 0.35 * (p.z - 0.41)) for p in q]

    prism(
        m,
        [(-0.213, 0.343), (0.12, 0.343), (0.12, 0.48), (-0.213, 0.48)],
        lambda p: V((-4, *p)),
        lambda p: V((4, *p)),
        cap,
    )


def fastener(m, x, y, z, r, n):
    if not n:
        return
    rows = []
    for h, rad in [(0, r), (0.031, r * 0.85)]:
        rows.append(
            [
                V((x + rad * cos(tau * k / n + 0.37), y - h, z + rad * sin(tau * k / n + 0.37)))
                for k in range(n)
            ]
        )
    a, b = rows
    for k in range(n):
        j = (k + 1) % n
        m.face([a[k], a[j], b[j], b[k]], BEAM, [(0.101, 0.12), (0.106, 0.12), (0.106, 0.133), (0.101, 0.133)])
    m.face(b, SEAT, [(0.5 + 2 * (p.x - x), 0.5 + 2 * (p.z - z)) for p in b])


def web(m, k, z, tier):
    # Twelve perimeter segments, three quads close each sawn end.
    shape = [
        (-0.55, -0.2),
        (-0.2, -0.2),
        (-0.2, -0.15),
        (-0.376, -0.15),
        (-0.376, 0.15),
        (-0.2, 0.15),
        (-0.2, 0.2),
        (-0.55, 0.2),
        (-0.55, 0.15),
        (-0.424, 0.15),
        (-0.424, -0.15),
        (-0.55, -0.15),
    ]

    def bar(q, i):
        if i == -1:
            return BEAM, [(0.72 + 0.11 * p.y, (k + 0.5 + 1.91 * (p.z - z)) / 4) for p in q]
        return BEAM, [(0.5 + 0.123 * p.x, (k + 0.5 + 1.99 * (p.z - z) + 0.187 * (p.y + 0.4)) / 4) for p in q]

    prism(
        m,
        shape,
        lambda p: V((-4, p[0], z + p[1])),
        lambda p: V((4, p[0], z + p[1])),
        bar,
        [(0, 1, 2, 11), (3, 4, 9, 10), (5, 6, 7, 8)],
    )
    for x in (-3.2, -0.6, 2, 3.5):

        def plate(q, i, x=x):
            if i == 0:
                return SEAT, [(0.5 + (p.x - x) / 0.41, 0.5 + (p.z - z) / 0.435) for p in q]
            return BEAM, [
                (
                    0.53 + 0.12 * (p.x - x) + 0.22 * (p.y + 0.55),
                    0.848 + 0.11 * (p.z - z) + 0.31 * (p.y + 0.55),
                )
                for p in q
            ]

        prism(
            m,
            [(x - 0.19, -0.598), (x + 0.19, -0.598), (x + 0.19, -0.54), (x - 0.19, -0.54)],
            lambda p: V((*p, z - 0.209)),
            lambda p: V((*p, z + 0.209)),
            plate,
        )
        for dx in (-0.096, 0.096):
            for dz in (-0.093, 0.093):
                fastener(m, x + dx, -0.598, z + dz, 0.044, (0, 4, 6)[tier])
        cx = pitch * round(x / pitch)

        def bracket(q, i, cx=cx):
            return BEAM, [
                (
                    0.55 + 0.45 * (p.x - cx) + 0.226 * (p.y + 0.4),
                    0.092 + 0.21 * (p.z - z + 0.3) + 0.087 * (p.y + 0.4),
                )
                for p in q
            ]

        prism(
            m,
            [(-0.516, z - 0.2), (-0.199, z - 0.548), (-0.199, z - 0.2)],
            lambda p, cx=cx: V((cx - 0.048, *p)),
            lambda p, cx=cx: V((cx + 0.048, *p)),
            bracket,
        )


def upright(m, x, tier):
    base = -3.7
    crown = -1.1
    y = -0.719 if tier else -0.75
    shape = [
        (-0.165, y),
        (0.165, y),
        (0.165, y + 0.028),
        (0.021, y + 0.028),
        (0.021, -0.578),
        (0.165, -0.578),
        (0.165, -0.55),
        (-0.165, -0.55),
        (-0.165, -0.578),
        (-0.021, -0.578),
        (-0.021, y + 0.028),
        (-0.165, y + 0.028),
    ]

    def post(q, i):
        if i == 0:
            return POST, [(0.5 + (p.x - x) / 0.344, 0.5 + (p.z + 2.4) / 2.68) for p in q]
        return BEAM, [
            (0.4 + 0.19 * (p.x - x) + 0.231 * (p.y + 0.6), 0.88 + 0.071 * (p.z + 2.4) + 0.084 * (p.y + 0.6))
            for p in q
        ]

    prism(
        m,
        shape,
        lambda p: V((x + p[0], p[1], base)),
        lambda p: V((x + p[0], p[1], crown)),
        post,
        [(0, 1, 2, 11), (3, 4, 9, 10), (5, 6, 7, 8)],
    )
    for dx in (-0.083, 0.083):
        for t in (-1.185, 1.075):
            fastener(m, x + dx, y, t - 2.4, 0.037, (0, 4, 6)[tier])


def lock(m, s, z, tier):
    # Folded hooked tabs on the two outside returns.
    line = [
        (0.003, 0.106),
        (0.062, 0.085),
        (0.061, -0.082),
        (-0.042, -0.087),
        (-0.052, 0.013),
        (0.006, 0.016),
    ]
    # Give every tier a legible hook in the end elevation.
    pts = [V((s * (3.991 if h > 0.1 else 4), y - 0.048, z + h)) for y, h in line]
    for i, (a, b) in enumerate(itertools.pairwise(pts)):
        d = (b - a).normalized()
        cross = 0.016 * V((0, -d.z, d.y))
        m.face(
            [a - cross, b - cross, b + cross, a + cross],
            BEAM,
            [(0.102, 0.215), (0.121, 0.215), (0.121, 0.236), (0.102, 0.236)],
        )
        if tier == 2 and i:
            base = V((s * 0.017, 0, 0))
            m.face(
                [a, b, b - base, a - base],
                BEAM,
                [(0.102, 0.174), (0.121, 0.174), (0.121, 0.196), (0.102, 0.196)],
            )
    # The visible heel curls over the outermost flange.
    q = [
        V((s * x, y, z + h))
        for x, y, h in [
            (3.911, -0.194, -0.044),
            (4, -0.204, -0.073),
            (4, -0.204, 0.071),
            (3.911, -0.194, 0.039),
        ]
    ]
    m.face(q, BEAM, [(0.212, 0.215), (0.224, 0.215), (0.224, 0.231), (0.212, 0.231)])


def build(spec, tier):
    m = Mesh()
    skin(m)
    for k, z in enumerate((-1, -3.4, -5.8)):
        web(m, k, z, tier)
    for x in (-2.48, 1.52):
        upright(m, x, tier)
    for sign in (-1, 1):
        for k in range(7):
            lock(m, sign, -0.11 - 1.131 * k, tier)
    return m.finish(spec, tier)
