"""Four alternately keyed rotomolded modules with two independent amber beacons."""

from math import cos, pi, sin, tau

from mesh import Mesh, V
from paint import FEMALE, FITTINGS, MALE, RED, WHITE


def trim(q):
    return min(0.998, max(0.002, q))


def front_uv(x, z):
    return (trim(0.5 + x / 1.02), trim(0.011 + z / 1.065))


def strip(i):
    a = (i + 0.061) / 4
    b = (i + 0.939) / 4
    return [(0.01, a), (0.99, a), (0.99, b), (0.01, b)]


def unit(m, i, tier):
    center = i - 1.5
    red = i % 2 == 0
    panel = RED if red else WHITE

    def surface(pts, material, uv, normals=None):
        if material == panel:
            # Keep all rims, fork openings and their returns on one tile.
            # The opposite face takes the other impression with UVs reversed.
            back = sum(p.y for p in pts) > 0
            tile = (i // 2) ^ int(back)
            uv = [(0.5 * (tile + (1 - u if back else u)), v) for u, v in uv]
        m.face(pts, material, uv, normals)

    # Overlapping lips shift together, alternating across the hinge line.
    def interval(step):
        left = -0.475 if not i else -0.5 + step
        right = 0.475 if i == 3 else 0.5 + step
        return left, right

    sections = [
        (0, 0.304, 0.012),
        (0.223, 0.304, 0.012),
        (0.399, 0.191, -0.02),
        (1.006, 0.123, -0.02),
        (1.04, 0.094, -0.02),
    ]
    rows = []
    for row, (z, r, shift) in enumerate(sections):
        a, b = interval(shift)
        c = 0.031 if row < 4 else 0.0001
        ring = [
            (a + c, -r),
            (b - c, -r),
            (b, -r + c),
            (b, r - c),
            (b - c, r),
            (a + c, r),
            (a, r - c),
            (a, -r + c),
        ]
        if row == 4:
            a += 0.025 if not i else 0
            b -= 0.025 if i == 3 else 0
            ring = [(a, -r), (b, -r), (b, r), (a, r)]
        rows.append([V((center + x, y, z)) for x, y in ring])

    def coords(vs, side=False):
        if side:
            return [(trim(0.5 + p.y / 0.64), trim(0.011 + p.z / 1.065)) for p in vs]
        return [front_uv(p.x - center, p.z) for p in vs]

    def recess(outside, side, mode, sgn=0):
        # The wide sheet is below the molded lip. Returns on both sides
        # terminate at the same UV edge as the surrounding panel.
        if mode == "reflector":
            x, z, w, h, depth = 0.0, 0.735, 0.806, 0.229, 0.024
        elif mode == "grip":
            x, z, w, h, depth = 0.211 * sgn, 0.52, 0.341, 0.115, 0.026
        else:
            x, z, w, h, depth = 0.233 * sgn, 0.135, 0.254, 0.153, 0.069

        def ring(cut, retraction):
            pts = []
            for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
                Z = z + b * (h * 0.5 - cut)
                R = 0.304 if mode == "fork" else 0.191 - (Z - 0.399) * 0.068 / 0.607
                pts.append(V((center + x + a * (w * 0.5 - cut), side * (R - retraction), Z)))
            return pts

        outer = ring(0, 0)
        inner = ring(0.016 if mode != "grip" else 0.012, depth)

        def emit(vs):
            if side > 0:
                vs = vs[::-1]
            surface(vs, panel, coords(vs))

        def connect(a, b, inside):
            for j in range(4):
                k = (j + 1) % 4
                patch = [a[j], a[k], b[k], b[j]]
                if mode == "reflector" and not inside and j == 0 and tier == 2:
                    twin(patch, side, "grip")
                else:
                    emit(patch)

        connect(outside, outer, False)
        connect(outer, inner, True)
        emit(inner)

    def twin(vs, side, kind):
        a, b, c, d = vs
        p = a.lerp(b, 0.5)
        q = d.lerp(c, 0.5)
        recess([a, p, q, d], side, kind, -1)
        recess([p, b, c, q], side, kind, 1)

    for level in range(3):
        row, nxt = rows[level : level + 2]
        for j in range(8):
            k = (j + 1) % 8
            vs = [row[j], row[k], nxt[k], nxt[j]]
            if j in (0, 4):
                sign = -1 if not j else 1
                if sign > 0:
                    vs = [vs[1], vs[0], vs[3], vs[2]]
                if level == 2:
                    recess(vs, sign, "reflector")
                elif not level and tier:
                    twin(vs, sign, "fork")
                else:
                    if sign > 0:
                        vs = vs[::-1]
                    surface(vs, panel, coords(vs))
            elif j in (2, 6):
                # Shared end patches inside each locked pair disappear.
                # Retain only the two outward-facing end plates.
                if (i, j) in ((0, 6), (3, 2)):
                    surface(vs, MALE if red else FEMALE, coords(vs, True))
            else:
                sy = 1 if j in (3, 5) else -1
                sx = 1 if j in (1, 3) else -1
                n1, n2 = V((0, sy, 0.12)).normalized(), V((sx, 0, 0))
                if j in (3, 7):
                    n1, n2 = n2, n1
                # Sample just the corresponding face edge, including the
                # street grime around the base.
                uv = [front_uv(sx * (0.442 + 0.021 * abs(n.x)), p.z) for n, p in zip((n1, n2, n2, n1), vs)]
                surface(vs, panel, uv, [n1, n2, n2, n1])

    def plain(vs, material=panel, band=0):
        u = (
            [(0.423, 0.909), (0.573, 0.909), (0.573, 0.964), (0.423, 0.964)]
            if material == panel
            else strip(band)
        )
        surface(vs, material, u[: len(vs)])

    for j in range(4):
        a, b, c = rows[3][2 * j], rows[3][2 * j + 1], rows[3][(2 * j + 2) % 8]
        e, f = rows[4][j], rows[4][(j + 1) % 4]
        if (j not in (1, 3)) or (i, j) in ((0, 3), (3, 1)):
            plain([a, b, f, e])
        plain([b, c, f])
    plain(rows[-1])

    # Crown blocks have an eased inside wall and radiused outer shoulder.
    for sign in (-1, 1):
        x = center + sign * 0.23
        shape = [(-0.092, 1.039), (0.092, 1.039), (0.092, 1.124), (0.065, 1.153), (-0.073, 1.153)]
        if sign < 0:
            shape = [(-u, z) for u, z in shape[::-1]]
        front = [V((x + u, -0.07 + 0.105 * (z - 1.04), z)) for u, z in shape]
        rear = [V((p.x, -p.y, p.z)) for p in front]
        for side in (front, rear[::-1]):
            surface(side, panel, [(0.49 + 0.76 * (p.x - x), 0.86 + 0.74 * (p.z - 1.035)) for p in side])
        for k in range(5):
            h = (k + 1) % 5
            if max(front[k].z, front[h].z) < 1.04:
                continue
            pts = [front[k], rear[k], rear[h], front[h]]
            plain(pts)

    def lens():
        stack = []
        for z, trim in [(1.134, 0), (1.212, 0), (1.235, 0.018)] if tier else [(1.134, 0), (1.235, 0.007)]:
            nxt = [
                V((center + sx * (0.073 - trim), sy * (0.061 - trim), z))
                for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))
            ]
            if stack:
                prev = stack[-1]
                for j in range(4):
                    k = (j + 1) % 4
                    plain([prev[j], prev[k], nxt[k], nxt[j]], FITTINGS, 2)
            stack.append(nxt)
        plain(stack[0][::-1], FITTINGS, 3)
        plain(stack[-1], FITTINGS, 3)

    # Black filler boss and the socket under each amber lens.
    N = 4 if red else 5
    a, b = [
        [V((center + r * cos(tau * j / N), r * sin(tau * j / N), z)) for j in range(N)]
        for z, r in ((1.04, 0.055), (1.134 if red else 1.085, 0.038 if red else 0.053))
    ]
    for j in range(N):
        k = (j + 1) % N
        plain([a[j], a[k], b[k], b[j]], FITTINGS)
    if not red:
        surface(b, FITTINGS, [(0.5 + (p.x - center) * 6, 0.125 + 1.7 * p.y) for p in b])
    else:
        lens()


def build(spec, tier):
    m = Mesh()
    for i in range(4):
        unit(m, i, tier)
    # One pin end across the exposed shoulder at each side of every joint.
    for x in (-1, 0, 1):
        for s in (-1, 1):
            pin = []
            prev = None
            for j in range(3):
                t = j * 0.5
                z = 0.297 + 0.046 * t
                y = s * (0.304 - (z - 0.223) * 0.113 / 0.176 - 0.008 + 0.032 * sin(t * pi))
                pair = [V((x + dx, y, z)) for dx in (-0.053, 0.053)]
                if prev:
                    pts = [*prev, *pair[::-1]]
                    m.face(pts if s < 0 else pts[::-1], FITTINGS, strip(1))
                prev = pair
                pin.append(pair)
            for edge in (0, 1):
                pts = [row[edge] for row in pin]
                if (s > 0) != bool(edge):
                    pts.reverse()
                m.face(pts, FITTINGS, strip(1)[:3])
    return m.finish(spec, tier)
