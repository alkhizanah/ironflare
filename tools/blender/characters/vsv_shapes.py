import math

from mathutils import Vector

import opkit as ok

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
SIDES = (("L", 1.0), ("R", -1.0))
AXIS_Y = 0.012

LEG = (
    (0.962, 0.092, 0.094, 0.088, 0.074, 0.082, 0.004, 0.0, 0.0, 0.00),
    (0.912, 0.102, 0.114, 0.106, 0.084, 0.090, 0.000, 0.0, 0.0, 0.00),
    (0.855, 0.102, 0.108, 0.112, 0.083, 0.097, -0.002, 0.5, 0.010, 0.04),
    (0.805, 0.098, 0.100, 0.108, 0.080, 0.099, -0.002, 0.0, 0.006, 0.02),
    (0.760, 0.105, 0.098, 0.113, 0.082, 0.101, -0.003, 0.5, 0.016, 0.06),
    (0.722, 0.090, 0.088, 0.098, 0.074, 0.099, 0.000, 0.0, -0.012, 0.02),
    (0.680, 0.108, 0.098, 0.112, 0.084, 0.100, -0.004, 0.5, 0.022, 0.07),
    (0.642, 0.084, 0.082, 0.090, 0.070, 0.098, 0.000, 0.0, -0.014, 0.03),
    (0.605, 0.104, 0.092, 0.108, 0.084, 0.101, -0.004, 0.5, 0.020, 0.08),
    (0.568, 0.080, 0.070, 0.086, 0.070, 0.098, 0.000, 0.0, -0.006, 0.02),
    (0.532, 0.080, 0.072, 0.083, 0.069, 0.098, 0.002, 0.5, 0.000, 0.01),
    (0.494, 0.078, 0.086, 0.088, 0.072, 0.099, 0.004, 0.0, 0.006, 0.03),
    (0.458, 0.070, 0.080, 0.078, 0.064, 0.100, 0.006, 0.5, -0.016, 0.04),
    (0.420, 0.092, 0.108, 0.105, 0.080, 0.103, 0.010, 0.0, 0.022, 0.08),
    (0.382, 0.074, 0.088, 0.084, 0.068, 0.101, 0.014, 0.5, -0.018, 0.04),
    (0.348, 0.100, 0.108, 0.114, 0.086, 0.104, 0.018, 0.0, 0.020, 0.09),
    (0.312, 0.098, 0.104, 0.110, 0.084, 0.102, 0.022, 0.5, -0.016, 0.06),
    (0.288, 0.070, 0.080, 0.076, 0.064, 0.100, 0.028, 0.0, 0.006, 0.02),
    (0.262, 0.056, 0.064, 0.056, 0.052, 0.098, 0.030, 0.0, 0.000, 0.00),
)

TORSO = (
    (0.985, 0.156, 0.118, 0.120, 0.0),
    (1.040, 0.158, 0.122, 0.122, 0.5),
    (1.085, 0.160, 0.122, 0.122, 0.0),
    (1.150, 0.158, 0.120, 0.120, 0.0),
    (1.230, 0.170, 0.130, 0.128, 0.0),
    (1.310, 0.184, 0.132, 0.132, 0.0),
    (1.385, 0.190, 0.122, 0.126, 0.0),
    (1.440, 0.168, 0.100, 0.108, 0.0),
    (1.478, 0.112, 0.078, 0.086, 0.0),
    (1.492, 0.070, 0.064, 0.070, 0.0),
)

PELVIS = ((1.015, 0.152, 0.112, 0.116), (0.972, 0.162, 0.114, 0.122), (0.925, 0.168, 0.102, 0.124), (0.878, 0.132, 0.088, 0.108), (0.840, 0.074, 0.060, 0.078), (0.815, 0.028, 0.034, 0.042))
COLLAR = ((1.452, 0.108, 0.098, 0.100, 0.0), (1.500, 0.088, 0.084, 0.092, 0.014), (1.534, 0.082, 0.078, 0.088, 0.022))

COLLAR = ((1.452, 0.108, 0.098, 0.100, 0.0), (1.500, 0.088, 0.084, 0.092, 0.014), (1.534, 0.082, 0.078, 0.088, 0.022))

ARM = (
    (0.118, 0.060, 0.060, 0.060, 0.060, 0.0, 0.000, 0.00),
    (0.162, 0.084, 0.086, 0.088, 0.078, 0.0, 0.000, 0.00),
    (0.208, 0.090, 0.092, 0.096, 0.082, 0.0, 0.004, 0.02),
    (0.252, 0.080, 0.084, 0.086, 0.078, 0.5, -0.008, 0.03),
    (0.296, 0.090, 0.092, 0.092, 0.090, 0.0, 0.016, 0.07),
    (0.340, 0.074, 0.076, 0.076, 0.072, 0.5, -0.012, 0.03),
    (0.382, 0.082, 0.086, 0.082, 0.088, 0.0, 0.016, 0.07),
    (0.418, 0.062, 0.068, 0.066, 0.064, 0.5, -0.012, 0.03),
    (0.450, 0.080, 0.086, 0.078, 0.092, 0.0, 0.016, 0.09),
    (0.486, 0.062, 0.068, 0.064, 0.066, 0.5, -0.012, 0.03),
    (0.522, 0.082, 0.082, 0.078, 0.088, 0.0, 0.018, 0.08),
    (0.566, 0.068, 0.068, 0.068, 0.068, 0.5, -0.010, 0.04),
    (0.608, 0.072, 0.072, 0.068, 0.076, 0.0, 0.014, 0.07),
    (0.640, 0.055, 0.056, 0.054, 0.058, 0.5, -0.006, 0.03),
    (0.660, 0.067, 0.067, 0.064, 0.070, 0.0, 0.006, 0.05),
    (0.678, 0.052, 0.052, 0.050, 0.052, 0.0, 0.000, 0.00),
    (0.681, 0.062, 0.062, 0.059, 0.061, 0.0, 0.000, 0.00),
    (0.718, 0.059, 0.059, 0.056, 0.058, 0.0, 0.000, 0.00),
    (0.722, 0.040, 0.040, 0.036, 0.036, 0.0, 0.000, 0.00),
)


def frame(axis, hint=None):
    d = Vector(axis).normalized()
    h = Vector(hint) if hint is not None else (Z if abs(d.z) < 0.9 else Y)
    u = h.cross(d).normalized()
    v = d.cross(u).normalized()

    return u, v, d


def lathe(name, origin, axis, rows, n, weight, cap0=True, cap1=True, squash=(1.0, 1.0), hint=None, sharp=40, phase=0.5):
    u, v, d = frame(axis, hint)
    origin = Vector(origin)
    rings = []

    for h, r in rows:
        ring = []

        for i in range(n):
            a = math.tau * (i + phase) / n
            ring.append(origin + d * h + u * (math.cos(a) * r * squash[0]) + v * (math.sin(a) * r * squash[1]))

        rings.append(ring)

    return projected(ok.tube(name, rings, [0] * len(rings), weight, cap0, cap1, True, sharp))


def projected(ob):
    ob["unwrapped"] = False

    return ob


def sweep(name, pts, radii, n, weight, caps=True, hint=None, power=2.0, sharp=50):
    pts = [Vector(p) for p in pts]
    rings = []
    u = None

    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()

        if u is None:
            u = frame(t, hint)[0]
        else:
            u = (u - t * u.dot(t)).normalized()

        v = t.cross(u).normalized()
        rx, ry = radii[i] if isinstance(radii, list) else radii
        ring = []

        for j in range(n):
            a = math.tau * (j + 0.5) / n
            ring.append(p + u * (ok.spow(math.cos(a), 2 / power) * rx) + v * (ok.spow(math.sin(a), 2 / power) * ry))

        rings.append(ring)

    return projected(ok.tube(name, rings, [0] * len(rings), weight, caps, caps, True, sharp))


def smooth_path(pts, steps):
    pts = [Vector(p) for p in pts]
    out = []

    for i in range(len(pts) - 1):
        a, b, c, d = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]

        for s in range(steps):
            t = s / steps
            t2, t3 = t * t, t * t * t
            out.append((b * 2 + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * t2 + (b * 3 - a - c * 3 + d) * t3) * 0.5)

    out.append(pts[-1])

    return out


def loft(name, rows, n, weight, power=2.2, cap0=True, cap1=True, sharp=40, phase=0.0, jitter=0.0, seed=1):
    rings = []

    for j, row in enumerate(rows):
        z, rx, rf, rb = row[:4]
        cy = row[4] if len(row) > 4 else 0.01
        rings.append(ok.limb_ring(Vector((0, cy, z)), X, -Y, rf, rb, rx, rx, n, phase + (0.5 if j % 2 and jitter else 0.0), power, 0.0, 0.0, None, jitter, (), seed, j))

    return ok.tube(name, rings, [phase + (0.5 if j % 2 and jitter else 0.0) for j in range(len(rows))], weight, cap0, cap1, True, sharp)


def skin(tree, th, z, gap, centre=None, fallback=0.1):
    c = Vector((0, AXIS_Y, z)) if centre is None else centre
    d = Vector((math.sin(th), -math.cos(th), 0))
    best = max((r for r in (ok.reach(tree, c + Z * dz, d, 0.5) for dz in (-0.012, 0.0, 0.012)) if r is not None), default=fallback)

    return c + d * (best + gap), d


def conform(name, tree, rows, nu, thick, gap, weight, centre=0.0, sharp=38, inset=0.007):
    grid, normals = [], []

    for z, span in rows:
        pts = [skin(tree, math.radians(centre + ok.lerp(-span, span, i / nu)), z, gap) for i in range(nu + 1)]
        grid.append([p for p, _ in pts])
        normals.append([d for _, d in pts])

    return ok.slab(name, grid, normals, thick, weight, sharp, inset)


def arc(name, rows, n, span, weight, centre=0.0, cy=0.006, sharp=40, power=2.0):
    rings = []

    for row in rows:
        z, rx, ry = row[:3]
        y = row[3] if len(row) > 3 else cy
        ring = []

        for i in range(n + 1):
            a = math.radians(centre + ok.lerp(-span, span, i / n))
            ring.append(Vector((ok.spow(math.sin(a), 2 / power) * rx, y - ok.spow(math.cos(a), 2 / power) * ry, z)))

        rings.append(ring)

    return ok.tube(name, rings, [0] * len(rows), weight, False, False, False, sharp)


def wrap(name, centre, axis, along, radius, width, thick, tilt, n, weight, phase=0.0, squash=(1.0, 1.0), sharp=40):
    u, v, d = frame(axis)
    centre = Vector(centre)
    rows = [[], [], [], []]

    for i in range(n):
        a = math.tau * (i + 0.5) / n + phase
        radial = u * (math.cos(a) * squash[0]) + v * (math.sin(a) * squash[1])
        lift = along + tilt * math.cos(a - phase * 2)

        for row, (h, r) in enumerate(((-width / 2, radius - thick), (-width / 2 + thick * 0.4, radius + thick * 0.5), (width / 2 - thick * 0.4, radius + thick * 0.5), (width / 2, radius - thick))):
            rows[row].append(centre + d * (lift + h) + radial * r)

    return ok.tube(name, rows, [0] * 4, weight, False, False, True, sharp)


def reshape(rows, scale, soften=0.0, columns=(1, 2, 3, 4)):
    out = []

    for j, row in enumerate(rows):
        a, c = rows[max(j - 1, 0)], rows[min(j + 1, len(rows) - 1)]
        new = list(row)

        for n in columns:
            base = row[n] * (1 - soften) + (a[n] + c[n]) / 2 * soften
            new[n] = base * scale(row[0], n)

        out.append(tuple(new))

    return tuple(out)


def curve(points):
    def at(z):
        rows = sorted(points)

        if z <= rows[0][0]:
            return rows[0][1]

        for (a, va), (b, vb) in zip(rows, rows[1:]):
            if z <= b:
                return va + (vb - va) * (z - a) / (b - a)

        return rows[-1][1]

    return at
