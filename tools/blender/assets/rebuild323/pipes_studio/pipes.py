"""Five matching spun pipes. Both ends and all five bores are open."""

import itertools
from math import cos, sin, tau

from mesh import Mesh, V
from paint import BORE, EDGE, SHELL, WOOD

row = 1.13
R = 0.515
bell = 0.56


def supports(n):
    # The projected cast polygons touch at the front of the barrels and
    # at the shared socket shoulder. A shallow fall keeps both bearings.
    def rise(r):
        x = row / 4
        pts = [(r * cos(tau * i / n), r * sin(tau * i / n)) for i in range(n // 4 + 1)]
        for (a, b), (c, d) in itertools.pairwise(pts):
            if a >= x >= c:
                return 2 * (b + (d - b) * (a - x) / (a - c))
        raise AssertionError

    slope = (rise(bell) - rise(R)) / (0.96 + 1.113)
    base = 2.19 - bell - rise(bell) - slope * 0.24
    return base, slope


def pipe(m, k, x, start, n, tier, base, slope):
    upper = k > 2

    def level(y):
        return 1.63 + (y - (1.185 if tier == 2 else 1.2)) * slope if upper else base

    # Cross-section goes from the inner edge of the spigot to the exterior,
    # up the barrel, round the bell, into the rebate and back down the bore.
    profile = [(0.42, 0.016, EDGE)]
    if tier:
        profile.append((0.435, 0, EDGE))
    profile.extend([(0.501, 0, EDGE), (R, 0.017, SHELL), (R, 1.996, SHELL), (bell, 2.09, SHELL)])
    if tier == 2:
        profile.append((bell, 2.315, EDGE))
    profile.extend([(0.547 if tier == 2 else bell, 2.33, EDGE), (0.479, 2.33, EDGE)])
    if tier:
        profile.append((0.471, 2.272, EDGE))
    profile.append((0.42, 2.252, BORE))

    def point(r, t, j):
        a = tau * j / n
        return V((x + r * cos(a), start + t, level(start + t) + r * sin(a)))

    for i, (r, t, key) in enumerate(profile):
        rr, tt, _ = profile[(i + 1) % len(profile)]
        for j in range(n):
            # Increasing radius in the x-z plane cross increasing angle
            # points toward the spigot (-Y). Reverse angular sides for lining.
            corners = [(r, t, j), (rr, tt, j), (rr, tt, j + 1), (r, t, j + 1)]
            pts = []
            ns = []
            uv = []
            for radius, h, index in corners:
                pts.append(point(radius, h, index % n))
                a = tau * index / n
                radial = V((cos(a), 0, sin(a)))
                normal = (radial * (tt - t) - V((0, rr - r, 0))).normalized()
                if key == SHELL and t == 1.996:
                    normal = (radial * 0.52 + normal * 0.48).normalized()
                if key == BORE:
                    uv.append(
                        (
                            0.006 + 0.988 * (h - 0.016) / (2.252 - 0.016),
                            0.01 + 0.98 * ((j + 3 * k) % n + index - j) / n,
                        )
                    )
                elif key == SHELL:
                    uv.append((0.008 + 0.984 * h / 2.33, 0.004 + 0.992 * ((j + 5 * k) % n + index - j) / n))
                else:
                    # The spigot has no female socket step. Place its
                    # narrow face past the rebate stain on the lip atlas.
                    phase = 0.87 * k
                    rho = (0.485 + (radius - 0.42) * 0.72) if h < 0.1 else radius
                    uv.append((0.5 + 0.86 * rho * cos(a + phase), 0.5 + 0.86 * rho * sin(a + phase)))
                ns.append(normal)
            m.face(pts, key, uv, ns)


def sleepers(m, n, z, tier):
    deck = z - R
    slope = 1.24
    seat = row + max(R * (cos(tau * i / n) - sin(tau * i / n) / slope) for i in range(n)) - R / slope
    for j, y in enumerate((-0.75, 0.75)):

        def timber(outline, depth, y=y, j=j):
            # Face order is CCW viewed from -Y. The front and rear use
            # different sections of sawn grain and the ends expose rings.
            a, b = [[V((x, y + offset, h)) for x, h in outline] for offset in (-depth, depth)]
            for side in (a, b[::-1]):
                u = 0.49 if j else 0.11
                if depth < 0.085:
                    # The shorter offcut was sawn from a different end of the timber.
                    uv = [
                        (
                            0.31 + p.x * 0.104 + 0.13 * (p.z - deck),
                            0.221 + 0.55 * (p.z - deck) + 0.115 * (abs(p.x) - 1.39),
                        )
                        for p in side
                    ]
                else:
                    uv = [(0.5 + p.x * 0.265, u + p.z * 0.46) for p in side]
                m.face(side, WOOD, uv)
            for i, pt in enumerate(a):
                nxt = (i + 1) % len(a)
                pts = [a[nxt], pt, b[i], b[nxt]]
                if abs(a[nxt].z - pt.z) > 0.001:
                    uv = [
                        (
                            0.86 + (1 if j else -1) * 0.91 * (p.y - y),
                            (0.811 if depth < 0.085 else 0.775) + 0.466 * (p.z - min(pt.z, a[nxt].z)),
                        )
                        for p in pts
                    ]
                else:
                    uv = [(0.5 + p.x * 0.265, 0.336 + 0.594 * (p.y - y)) for p in pts]
                m.face(pts, WOOD, uv)

        if tier:
            c = 0.014
            timber(
                [
                    (-1.82 + c, 0),
                    (1.82 - c, 0),
                    (1.82, c),
                    (1.82, deck - c),
                    (1.82 - c, deck),
                    (-1.82 + c, deck),
                    (-1.82, deck - c),
                    (-1.82, c),
                ],
                0.09,
            )
        else:
            timber([(-1.82, 0), (1.82, 0), (1.82, deck), (-1.82, deck)], 0.09)
        for s in (-1, 1):
            crest = deck + 0.263
            edge = seat + 0.263 / slope
            profile = [(seat, deck), (1.814, deck), (edge, crest)]
            if tier:
                profile = [
                    (seat, deck),
                    (1.814, deck),
                    (1.814, deck + 0.018),
                    (edge + 0.021, crest),
                    (edge, crest),
                ]
            timber([(u * s, h) for u, h in (profile if s > 0 else profile[::-1])], 0.082)


def build(spec, tier):
    m = Mesh()
    n = (16, 20, 24)[tier]
    base, slope = supports(n)
    if tier == 2:
        base += 0.015 * slope
    for k, offset in enumerate((-1, 0, 1, -0.5, 0.5)):
        pipe(m, k, offset * row, -1.17 if k in (1, 3) else -1.13, n, tier, base, slope)
    sleepers(m, n, base, tier)
    return m.finish(spec, tier)
