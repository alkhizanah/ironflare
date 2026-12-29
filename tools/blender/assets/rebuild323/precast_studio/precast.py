"""Six hollow-core units on stacked timber packers, all dimensions in metres."""

import itertools
from math import cos, pi, sin

from mathutils import Vector as V
from mesh import Mesh
from paint import CAST, CORE, CUT, OAK, STEEL


def profile(w, h, bevel):
    if not bevel:
        return [(-w, -h), (w, -h), (w, h), (-w, h)]
    a, b = w - bevel, h - bevel
    return [(-w, -b), (-a, -h), (a, -h), (w, -b), (w, b), (a, h), (-a, h), (-w, b)]


def bearing(m, x, z, index, tier, short=False):
    # The front top unit stops before the far bearer. Its second seat is
    # recessed into the shadow gap under the short plank alone.
    y0, y1 = (-0.562, -0.161) if short else (-0.72, 0.72)
    bevel = 0.005 if tier == 2 and not short else 0
    ring = profile(0.125 if not short else 0.086, 0.04, bevel)
    coords = [[(x + a, y, z + 0.04 + b) for a, b in ring] for y in [y0, y1]]
    off = ((index * 19) % 7) * 0.095
    for side, pts in enumerate(coords):
        order = pts[::-1] if side else pts
        m.face(
            order, OAK, [(0.155 + off + (a - x) * 0.833, 0.82 + (b - z - 0.04) * 1.82) for a, y, b in order]
        )
    for i, (a, b) in enumerate(ring):
        j = (i + 1) % len(ring)
        q, c = ring[j]
        if b == c and (short or (z == 0 and b < 0)):
            continue  # contact faces entirely covered by adjacent units or ground
        pts = [coords[0][i], coords[0][j], coords[1][j], coords[1][i]]
        start = 0.024 + 0.041 * ((i * 7 + index * 3) % 9)
        band = 0.218 if b == c else 0.082 if a == q else 0.012
        uv = [(0.024, start), (0.024, start + band), (0.976, start + band), (0.976, start)]
        m.face(pts, OAK, uv)


def wall(m, l, r, y, z, tier):
    # Circumscribe the masked opening, so the low-poly sleeve never intrudes
    # into the polished saw line. Keep the opposite end unobstructed.
    count = (5, 8, 11)[tier]
    radius = 0.0575 / cos(pi / count)
    ring = [V((0, cos(2 * pi * i / count), sin(2 * pi * i / count))) for i in range(count)]

    def point(x, i):
        return V((x, y, z)) + radius * ring[i]

    # Smooth the transition to each outward-facing cut lip.
    def normal(i, s):
        return (V((s * 0.27, 0, 0)) - ring[i]).normalized()

    for i in range(count):
        j = (i + 1) % count
        m.face(
            [point(l, i), point(r, i), point(r, j), point(l, j)],
            CORE,
            [
                (0, 0.024 + 0.70 * i / count),
                (1, 0.024 + 0.70 * i / count),
                (1, 0.024 + 0.70 * (i + 1) / count),
                (0, 0.024 + 0.70 * (i + 1) / count),
            ],
            [normal(i, -1), normal(i, 1), normal(j, 1), normal(j, -1)],
        )


def lifting_loop(m, tier, x, y):
    # Sweep a bent rod, mitring the rings at the knees. The two ends enter
    # the bottom of the cast-in lifting recess.
    n = (3, 4, 6)[tier]
    rod = 0.012
    crown = 0.84631 - rod
    path = (
        [(-0.086, 0.754), (-0.047, crown), (0.047, crown), (0.086, 0.754)]
        if tier == 0
        else [
            (-0.087, 0.754),
            (-0.057, 0.819),
            (-0.038, crown),
            (0.038, crown),
            (0.057, 0.819),
            (0.087, 0.754),
        ]
    )
    line = [V((x + a, y, b)) for a, b in path]
    segments = [(b - a).normalized() for a, b in itertools.pairwise(line)]

    def make_ring(i):
        axis = V((0, 1, 0))
        left = segments[max(0, i - 1)]
        right = segments[min(i, len(segments) - 1)]
        mid = (left + right).normalized()
        normal = mid.cross(axis)
        out = []
        for j in range(n):
            a = pi / 2 + 2 * pi * j / n
            nv = axis * cos(a) + normal * sin(a)
            offset = axis * cos(a) + normal * sin(a) / mid.dot(left)
            out.append((line[i] + rod * offset, nv))
        return out

    rings = [make_ring(i) for i in range(len(line))]
    for i in range(len(line) - 1):
        for j in range(n):
            corners = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            pts, ns = zip(*(rings[a][b % n] for a, b in corners))
            m.face(pts, STEEL, [(a / (len(line) - 1), b / n) for a, b in corners], ns)


def recess(m, tier, x, y, first, last, cast):
    # Bridge the four outer edges to the socket, with diagonal corner
    # facets on the larger LODs. The well is 18 mm deep.
    pts = [
        (first, y - 0.341, 0.78),
        (last, y - 0.341, 0.78),
        (last, y + 0.341, 0.78),
        (first, y + 0.341, 0.78),
    ]
    rim = profile(0.137, 0.058, 0.039 if tier else 0)
    outer = [(x + a, y + b, 0.78) for a, b in rim]
    inner = [(x + a * 0.864, y + b * 0.717, 0.762) for a, b in rim]
    for i in range(4):
        j = (i + 1) % 4
        a, b = (2 * i + 1, 2 * j) if tier else (i, j)
        cast([pts[i], pts[j], outer[b], outer[a]])
        if tier:
            cast([pts[i], outer[a], outer[2 * i]])
    for i in range(len(outer)):
        j = (i + 1) % len(outer)
        m.face(
            [outer[i], outer[j], inner[j], inner[i]],
            CORE,
            [(0.061, 0.79), (0.625, 0.79), (0.625, 0.875), (0.061, 0.875)],
        )
    m.face(inner, CORE, [(0.49 + (a - x), 0.925 + (b - y) * 1.15) for a, b, z in inner])
    lifting_loop(m, tier, x, y)


def plank(m, tier, index, l, r, y, z):
    shape = profile(0.36, 0.09, 0.019)
    caps = [[(x, y + b, z + c) for b, c in shape] for x in (l, r)]
    for k, points in enumerate(caps):
        face = points if k else points[::-1]
        sy = -1 if (index + k) % 2 else 1
        sz = -1 if index % 3 == 1 else 1
        row = index % 3 + 3 * k
        m.face(
            face, CUT, [(0.5 + sy * (b - y) / 0.75, (row + 0.5 + sz * (c - z) / 0.2) / 6) for a, b, c in face]
        )
    for delta in (-0.21, 0, 0.21):
        wall(m, l, r, y + delta, z, tier)

    def cast(face):
        def uv(a, b, c):
            u = (a - l) / (r - l)
            v = 0.173 + (b - y) * 0.416 + 0.009 * (index % 3)
            return (1 - u if index % 2 else u, 1 / 3 - v if index % 3 == 0 else v)

        m.face(face, CAST, [uv(*pt) for pt in face])

    for i in range(8):
        j = (i + 1) % 8
        pts = [caps[0][i], caps[0][j], caps[1][j], caps[1][i]]
        if i == 5 and index >= 4:
            centers = (-1.5, 0.5 if index == 4 else 1.4)
            mid = sum(centers) / 2
            recess(m, tier, centers[0], y, l, mid, cast)
            recess(m, tier, centers[1], y, mid, r, cast)
        elif i in (1, 5):
            cast(pts)
        else:
            row = index
            uv = []
            for a, b, c in pts:
                u = (a - l) / (r - l)
                v = 0.36 + 0.106 * (row + 0.5 + (c - z) / 0.185)
                uv.append((1 - u if index % 2 else u, v))
            m.face(pts, CAST, uv)


def build(spec, tier):
    m = Mesh()
    for layer in range(3):
        for k, x in enumerate((-1.325, 1.325)):
            index = layer * 2 + k
            bearing(m, x, 0.26 * layer, index, tier)
            l = -1.884 if layer == 1 else -2.004
            r = (1.904 if k else 1.004) if layer == 2 else 2.004
            plank(m, tier, index, l, r, 0.38 if k else -0.38, 0.17 + 0.26 * layer)
    bearing(m, 0.775, 0.52, 6, tier, short=True)
    return m.finish(spec, tier)
