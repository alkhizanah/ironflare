import numpy as np

from scene import CELL, CUTOUT, GROUND, SOLID

CONCRETE, PAINT, METAL, RUBBER, CORRUGATED, WINDOWS, SEATS, BARK, BANNER = range(9)
BRANCH, SPRUCE, BIRCH, SHRUB, FENCE = range(5)
BROAD = 6
LEAFY = False
GROUND_ROCK, ROCK_TILE = 6, 0.22

WHITE = (0.80, 0.79, 0.75)
BLUE = (0.07, 0.30, 0.58)
RED = (0.62, 0.10, 0.07)
CONCRETE_TINT = (0.62, 0.60, 0.56)
STEEL = (0.52, 0.54, 0.57)
DARK = (0.17, 0.18, 0.19)
ALL = (0, 1, 2)


def cell_of(x, z):
    return (int(np.floor(x / CELL)), int(np.floor(z / CELL)))


def strip(rows):
    r, c = rows.shape[:2]
    pos = rows.reshape(-1, 3)
    i = np.arange(r - 1)[:, None] * c + np.arange(c - 1)[None, :]
    i = i.reshape(-1)
    tris = np.concatenate([np.stack([i, i + 1, i + c + 1], 1), np.stack([i, i + c + 1, i + c], 1)])

    return pos, tris


def quads(corners):
    n = len(corners)
    base = np.arange(n)[:, None] * 4
    tris = np.concatenate([base + [0, 1, 2], base + [0, 2, 3]])

    return corners.reshape(-1, 3), tris


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


class Frame:
    def __init__(self, x, y, z, ax, az):
        d = unit(np.array([ax, 0.0, az]))
        self.o = np.array([x, y, z], float)
        self.u = d
        self.v = np.array([-d[2], 0.0, d[0]])
        self.up = np.array([0.0, 1.0, 0.0])

    def at(self, u, h, v):
        return self.o + self.u * u + self.up * h + self.v * v


def face(scene, corners, normal, layer, tint, tile=2.0, lods=ALL, uv=None, ao=1.0, glow=False, key=None, kind=SOLID):
    c = np.asarray(corners, float)

    if uv is None:
        a = unit(c[1] - c[0])
        b = unit(c[3] - c[0])
        origin = c[0] @ a, c[0] @ b
        uv = np.stack([(c @ a - origin[0]) / tile + (origin[0] / tile) % 1, (c @ b - origin[1]) / tile + (origin[1] / tile) % 1], 1)

    ao = np.broadcast_to(np.asarray(ao, float), (4,))
    scene.add(kind, lods, c, [[0, 1, 2], [0, 2, 3]], uv, tint, normal, layer, ao=ao, glow=glow, key=key)


def box(scene, frame, u0, u1, h0, h1, v0, v1, layer, tint, tile=2.0, lods=ALL, sides="udlrfb", ground_ao=False, key=None):
    p = frame.at
    shade = np.array([0.72, 0.72, 1.0, 1.0]) if ground_ao else 1.0
    table = {
        "f": ([p(u0, h0, v0), p(u1, h0, v0), p(u1, h1, v0), p(u0, h1, v0)], -frame.v),
        "b": ([p(u1, h0, v1), p(u0, h0, v1), p(u0, h1, v1), p(u1, h1, v1)], frame.v),
        "l": ([p(u0, h0, v1), p(u0, h0, v0), p(u0, h1, v0), p(u0, h1, v1)], -frame.u),
        "r": ([p(u1, h0, v0), p(u1, h0, v1), p(u1, h1, v1), p(u1, h1, v0)], frame.u),
        "u": ([p(u0, h1, v0), p(u1, h1, v0), p(u1, h1, v1), p(u0, h1, v1)], frame.up),
        "d": ([p(u0, h0, v1), p(u1, h0, v1), p(u1, h0, v0), p(u0, h0, v0)], -frame.up),
    }

    for name in sides:
        corners, normal = table[name]
        face(scene, corners, normal, layer, tint, tile, lods, ao=shade if name not in "ud" else 1.0, key=key)


def beam(scene, a, b, width, layer, tint, lods=ALL, sides=4):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    d = unit(b - a)
    side = unit(np.cross(d, [0.0, 1.0, 0.0] if abs(d[1]) < 0.9 else [1.0, 0.0, 0.0]))
    other = np.cross(d, side)
    angle = np.arange(sides + 1) * 2 * np.pi / sides + np.pi / sides
    ring = (side[None] * np.cos(angle)[:, None] + other[None] * np.sin(angle)[:, None]) * width * 0.5 / np.cos(np.pi / sides)
    corners = []
    normals = []

    for k in range(sides):
        corners.append([a + ring[k], a + ring[k + 1], b + ring[k + 1], b + ring[k]])
        normals.extend([unit(ring[k] + ring[k + 1])] * 4)

    pos, tris = quads(np.array(corners))
    length = np.linalg.norm(b - a)
    uv = np.tile(np.array([[0, 0], [0.15, 0], [0.15, length], [0, length]]), (sides, 1))
    scene.add(SOLID, lods, pos, tris, uv, tint, np.array(normals), layer)


def resample(line, spacing):
    seg = np.linalg.norm(np.diff(line, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])

    if cum[-1] < 0.5:
        return line[:0]

    n = max(int(round(cum[-1] / spacing)), 1)
    s = np.linspace(0, cum[-1], n + 1)

    return np.stack([np.interp(s, cum, line[:, k]) for k in range(line.shape[1])], 1)


def inward(line, toward):
    t = np.gradient(line, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    n = np.stack([-t[:, 1], t[:, 0]], 1)

    if (n * toward).sum() < 0:
        n = -n

    return n


def extrude(scene, line, normal, ground, profile, layer, tints, lods, tile=2.0, offset=0.0, ao=None):
    heights = ground(line[:, 0], line[:, 1])
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]) + offset

    for k in range(len(profile) - 1):
        (d0, h0), (d1, h1) = profile[k], profile[k + 1]
        rows = np.stack(
            [
                np.stack([line[:, 0] - normal[:, 0] * d0, heights + h0, line[:, 1] - normal[:, 1] * d0], 1),
                np.stack([line[:, 0] - normal[:, 0] * d1, heights + h1, line[:, 1] - normal[:, 1] * d1], 1),
            ],
            1,
        )
        pos, tris = strip(rows)
        dd, dh = d1 - d0, h1 - h0
        n2 = unit(np.array([dh, dd]))
        nrm = np.stack([normal[:, 0] * n2[0], np.full(len(line), n2[1]), normal[:, 1] * n2[0]], 1)
        length = np.hypot(dd, dh)
        base = sum(np.hypot(profile[j + 1][0] - profile[j][0], profile[j + 1][1] - profile[j][1]) for j in range(k))
        uv = np.stack([np.stack([run / tile, np.full(len(line), base / tile)], 1), np.stack([run / tile, np.full(len(line), (base + length) / tile)], 1)], 1)
        shade = np.ones((len(line), 2))

        if ao is not None:
            shade[:, 0] = ao[k]
            shade[:, 1] = ao[k + 1]

        tint = tints[k] if isinstance(tints, list) else tints
        scene.add(SOLID, lods, pos, tris, uv.reshape(-1, 2), tint, np.repeat(nrm, 2, 0), layer, ao=shade.reshape(-1))


def wall(scene, occ, line, normal, ground, phase=0):
    block = 2.5
    pieces = resample(np.hstack([line, normal]), block)

    for i in range(len(pieces) - 1):
        a, b = pieces[i, :2], pieces[i + 1, :2]
        d = b - a
        length = np.linalg.norm(d)
        d /= max(length, 1e-9)
        pts = np.stack([a + d * 0.02, (a + b) / 2, b - d * 0.02])
        n = inward(pts, pieces[i, 2:] + pieces[i + 1, 2:])
        blue = ((i + phase) // 3) % 2 == 0
        stripe = BLUE if blue else WHITE
        body = [(0.0, -0.2), (0.0, 0.2), (0.13, 0.4), (0.15, 0.62)]
        grime = (0.60, 0.55, 0.47)
        extrude(scene, pts, n, ground, body, CONCRETE, [grime, CONCRETE_TINT, WHITE], (0,), offset=i * block, ao=[0.8, 0.9, 0.97, 1.0])
        extrude(scene, pts, n, ground, [(0.15, 0.62), (0.165, 0.9), (0.19, 0.93)], PAINT, stripe, (0,), offset=i * block)
        extrude(scene, pts, n, ground, [(0.19, 0.93), (0.42, 0.93), (0.52, -0.2)], CONCRETE, CONCRETE_TINT, (0,), offset=i * block)
        ends, en = pts[[0, 2]], n[[0, 2]]
        extrude(scene, ends, en, ground, [(0.0, -0.2), (0.15, 0.62)], CONCRETE, CONCRETE_TINT, (1,), offset=i * block)
        extrude(scene, ends, en, ground, [(0.15, 0.62), (0.19, 0.93), (0.45, 0.93)], PAINT, stripe, (1,), offset=i * block)
        h = ground(np.array([a[0], b[0]]), np.array([a[1], b[1]]))

        for end, p, hh, out in ((0, pts[0], h[0], -d), (1, pts[-1], h[1], d)):
            nn = n[0 if end == 0 else -1]
            corner = lambda depth, height: [p[0] - nn[0] * depth, hh + height, p[1] - nn[1] * depth]
            face(scene, [corner(0.0, -0.2), corner(0.52, -0.2), corner(0.42, 0.93), corner(0.16, 0.93)], [out[0], 0, out[1]], CONCRETE, CONCRETE_TINT, 1.5, (0,))

        occ.box((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, d[0], d[1], length / 2, 0.3, float(h.mean()) + 0.93)

    far = resample(np.hstack([line, normal]), 7.5)

    for i in range(len(far) - 1):
        pts = far[i : i + 2, :2]
        n = inward(pts, far[i, 2:] + far[i + 1, 2:])
        stripe = BLUE if ((i + phase) % 2) == 0 else WHITE
        extrude(scene, pts, n, ground, [(0.0, -0.2), (0.15, 0.6)], CONCRETE, CONCRETE_TINT, (2,))
        extrude(scene, pts, n, ground, [(0.15, 0.6), (0.19, 0.93), (0.45, 0.93)], PAINT, stripe, (2,))


def armco(scene, occ, line, normal, ground):
    fine = resample(np.hstack([line, normal]), 2.0)

    if len(fine) < 2:
        return

    for s in range(0, len(fine) - 1, 6):
        part = fine[s : s + 7]
        pts, n = part[:, :2], inward(part[:, :2], part[:, 2:].sum(0))
        profile = [(0.07, 0.40), (0.0, 0.47), (0.06, 0.55), (0.0, 0.63), (0.07, 0.72)]
        extrude(scene, pts, n, ground, profile, METAL, STEEL, (0,), offset=s * 2.0, ao=[0.8, 1.0, 0.75, 1.0, 1.0])
        extrude(scene, pts, n, ground, [(0.07, 0.72), (0.09, 0.72), (0.09, 0.40)], METAL, DARK, (0,), offset=s * 2.0)
        extrude(scene, pts, n, ground, [(0.04, 0.40), (0.01, 0.56), (0.05, 0.72)], METAL, STEEL, (1,), offset=s * 2.0)
        extrude(scene, pts[::2] if len(pts) % 2 else pts, n[::2] if len(pts) % 2 else n, ground, [(0.04, 0.40), (0.04, 0.72)], METAL, STEEL, (2,), offset=s * 2.0)
        extrude(scene, pts, n, ground, [(0.0, 0.10), (0.0, 0.26)], METAL, DARK, (0,), offset=s * 2.0)

    for i, row in enumerate(fine):
        x, z = row[0] - row[2] * 0.15, row[1] - row[3] * 0.15
        h = float(ground(np.array([x]), np.array([z]))[0])
        f = Frame(x, h, z, -row[3], row[2])
        box(scene, f, -0.05, 0.05, -0.15, 0.80, -0.06, 0.06, METAL, (0.40, 0.42, 0.44), 0.6, (0,), "flrbu")

        if i % 2 == 0:
            box(scene, f, -0.06, 0.06, -0.15, 0.80, -0.04, 0.04, METAL, (0.40, 0.42, 0.44), 0.6, (1,), "f")

        if i + 1 < len(fine):
            b = fine[i + 1, :2]
            a = row[:2]
            d = b - a
            length = np.linalg.norm(d)
            occ.box((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, d[0] / length, d[1] / length, length / 2, 0.15, h + 0.72)


def tyres(scene, occ, line, normal, ground, phase=0):
    radius = 0.31
    stacks = resample(np.hstack([line, normal]), 0.64)

    for i, row in enumerate(stacks):
        nx, nz = row[2:4] / max(np.linalg.norm(row[2:4]), 1e-9)
        x, z = row[0] - nx * radius, row[1] - nz * radius
        h = float(ground(np.array([x]), np.array([z]))[0])
        group = ((i + phase) // 7) % 3
        paint = BLUE if group == 1 else (WHITE if group == 2 else None)
        facing = np.arctan2(nz, nx)
        jitter = ((i * 37) % 11 - 5) * 0.004
        angle = facing + np.linspace(-2.0, 2.0, 6)
        circle = np.stack([np.cos(angle), np.sin(angle)], 1)

        for t in range(3):
            base = h + t * 0.29 + jitter
            profile = [(radius * 0.84, 0.0), (radius, 0.06), (radius, 0.22), (radius * 0.84, 0.285)]
            rows = np.array([[[x + c[0] * r + jitter * (t - 1) * 3, base + y, z + c[1] * r] for r, y in profile] for c in circle])
            pos, tris = strip(rows)
            tilt = np.array([-0.75, 0.05, 0.05, 0.75])
            nrm = np.array([[[c[0], k, c[1]] for k in tilt] for c in circle]).reshape(-1, 3)
            uv = np.array([[[j * 0.27 + i * 0.13, y * 1.7 + t * 0.5] for _, y in profile] for j in range(len(circle))]).reshape(-1, 2)
            tone = paint if paint and (t == 2 or group == 2) else (0.10, 0.10, 0.11)
            shade = np.tile(np.array([0.45, 0.95, 1.0, 0.6]) * (0.75 + 0.125 * t), len(circle))
            scene.add(SOLID, (0,), pos, tris, uv, tone, nrm, RUBBER, ao=shade)

        top = h + 0.875 + jitter
        full = np.linspace(0, 2 * np.pi, 9)[:-1]
        outer = np.stack([x + np.cos(full) * radius * 0.84, np.full(8, top), z + np.sin(full) * radius * 0.84], 1)
        inner = np.stack([x + np.cos(full) * radius * 0.45, np.full(8, top - 0.02), z + np.sin(full) * radius * 0.45], 1)
        ring = np.concatenate([outer, inner])
        tris = [[k, (k + 1) % 8, 8 + (k + 1) % 8] for k in range(8)] + [[k, 8 + (k + 1) % 8, 8 + k] for k in range(8)]
        uv = (ring[:, [0, 2]] - [x, z]) * 1.2
        scene.add(SOLID, (0,), ring, tris, uv, paint if paint else (0.13, 0.13, 0.14), None, RUBBER)
        hole = np.concatenate([inner, [[x, top - 0.2, z]]])
        scene.add(SOLID, (0,), hole, [[k, (k + 1) % 8, 8] for k in range(8)], (hole[:, [0, 2]] - [x, z]), (0.02, 0.02, 0.02), None, RUBBER)
        half = facing + np.linspace(-1.7, 1.7, 4)
        rows = np.array([[[x + np.cos(a) * radius, h - 0.05, z + np.sin(a) * radius], [x + np.cos(a) * radius, h + 0.88, z + np.sin(a) * radius]] for a in half])
        pos, tris = strip(rows)
        nrm = np.array([[[np.cos(a), 0.15, np.sin(a)]] * 2 for a in half]).reshape(-1, 3)
        uv = np.array([[[j * 0.4, 0], [j * 0.4, 1.5]] for j in range(4)]).reshape(-1, 2)
        tone = paint if paint else (0.10, 0.10, 0.11)
        scene.add(SOLID, (1,), pos, tris, uv, tone, nrm, RUBBER, ao=np.tile([0.6, 1.0], 4))
        face(scene, [[x - nz * 0.3, top, z + nx * 0.3], [x + nz * 0.3, top, z - nx * 0.3], [x + nz * 0.3 - nx * 0.3, top, z - nx * 0.3 - nz * 0.3], [x - nz * 0.3 - nx * 0.3, top, z + nx * 0.3 - nz * 0.3]], [0, 1, 0], RUBBER, tone, 0.6, (1,))
        occ.box(x, z, -nz, nx, 0.34, 0.34, h + 0.87)

    far = resample(np.hstack([line, normal]), 4.5)

    for i in range(len(far) - 1):
        pts = far[i : i + 2, :2]
        n = inward(pts, far[i, 2:] + far[i + 1, 2:])
        group = ((i * 7 + phase) // 7) % 3
        tone = BLUE if group == 1 else (WHITE if group == 2 else (0.10, 0.10, 0.11))
        extrude(scene, pts, n, ground, [(0.0, -0.05), (0.02, 0.88), (0.6, 0.88)], RUBBER, tone, (2,))


def fence(scene, line, normal, ground, low=0.9, high=3.1):
    pts = resample(np.hstack([line, normal]), 3.0)

    if len(pts) < 2:
        return

    x = pts[:, 0] - pts[:, 2] * 0.38
    z = pts[:, 1] - pts[:, 3] * 0.38
    h = ground(x, z)

    for i in range(len(pts)):
        beam(scene, [x[i], h[i], z[i]], [x[i], h[i] + high, z[i]], 0.08, METAL, STEEL, (0, 1), 3)
        beam(scene, [x[i], h[i] + high, z[i]], [x[i] + pts[i, 2] * 0.35, h[i] + high + 0.35, z[i] + pts[i, 3] * 0.35], 0.06, METAL, STEEL, (0,), 3)

    for s in range(0, len(pts) - 1, 5):
        e = min(s + 6, len(pts))
        rows = np.stack([np.stack([x[s:e], h[s:e] + low, z[s:e]], 1), np.stack([x[s:e], h[s:e] + high, z[s:e]], 1)], 1)
        pos, tris = strip(rows)
        run = np.arange(e - s) * 3.0
        uv = np.stack([np.stack([run / 1.5, np.full(e - s, (high - low) / 1.5)], 1), np.stack([run / 1.5, np.zeros(e - s)], 1)], 1)
        nrm = np.repeat(np.stack([pts[s:e, 2], np.zeros(e - s), pts[s:e, 3]], 1), 2, 0)
        scene.add(CUTOUT, (0, 1), pos, tris, uv.reshape(-1, 2), (0.9, 0.92, 0.95), nrm, FENCE)

    for i in range(len(pts) - 1):
        for height in (high, low + 0.05):
            beam(scene, [x[i], h[i] + height, z[i]], [x[i + 1], h[i + 1] + height, z[i + 1]], 0.045, METAL, STEEL, (0,), 3)


def card(scene, centre, angle, width, height, layer, tint, lods, key, base_ao=0.55, u=(0.0, 1.0)):
    c = np.asarray(centre, float)
    side = np.array([np.cos(angle), 0.0, np.sin(angle)]) * width / 2
    corners = np.array([c - side, c + side, c + side + [0, height, 0], c - side + [0, height, 0]])
    uv = [[u[0], 1], [u[1], 1], [u[1], 0], [u[0], 0]]
    out = np.array([-np.sin(angle), 0.0, np.cos(angle)])
    nrm = np.array([unit(-side / (width / 2) * 0.7 + out * 0.3 + [0, 0.5, 0]), unit(side / (width / 2) * 0.7 + out * 0.3 + [0, 0.5, 0]), unit(side / (width / 2) * 0.5 + [0, 0.9, 0]), unit(-side / (width / 2) * 0.5 + [0, 0.9, 0])])
    scene.add(CUTOUT, lods, corners, [[0, 1, 2], [0, 2, 3]], uv, tint, nrm, layer, ao=[base_ao, base_ao, 1.0, 1.0], key=key)


def spruce(scene, occ, x, y, z, height, rng, near=True):
    key = cell_of(x, z)
    spread = height * rng.uniform(0.23, 0.31)
    tone = np.array([1.05, 1.12, 0.95]) * rng.uniform(0.85, 1.15)
    turn = rng.uniform(0, np.pi)

    if near:
        trunk = height * 0.012 + 0.07
        angle = np.linspace(0, 2 * np.pi, 7)
        rows = np.array([[[x + np.cos(a) * trunk, y - 0.2, z + np.sin(a) * trunk], [x + np.cos(a) * trunk * 0.25, y + height * 0.86, z + np.sin(a) * trunk * 0.25]] for a in angle])
        pos, tris = strip(rows)
        nrm = np.array([[[np.cos(a), 0.1, np.sin(a)]] * 2 for a in angle]).reshape(-1, 3)
        uv = np.array([[[j / 3, 0], [j / 3, height]] for j in range(7)]).reshape(-1, 2)
        scene.add(SOLID, (0,), pos, tris, uv, (0.30, 0.25, 0.21), nrm, BARK, ao=np.tile([0.6, 0.8], 7), key=key)
        tiers = int(np.clip(height * 1.5, 7, 15))

        for t in range(tiers):
            f = t / tiers
            reach = spread * 1.15 * (1 - f * 0.86) * rng.uniform(0.85, 1.12)
            level = y + height * (0.14 + 0.8 * f)
            count = 5 if f < 0.6 else 4
            start = rng.uniform(0, 2 * np.pi)

            for k in range(count):
                a = start + k * 2 * np.pi / count + rng.uniform(-0.2, 0.2)
                d = np.array([np.cos(a), 0, np.sin(a)])
                s = np.array([-d[2], 0, d[0]]) * reach * 0.52
                root = np.array([x, level + reach * 0.22, z])
                tip = root + d * reach + [0, -reach * rng.uniform(0.34, 0.55), 0]
                corners = np.array([root - s * 0.5, root + s * 0.5, tip + s, tip - s])
                uv = [[0.15, 1], [0.85, 1], [1, 0], [0, 0]]
                nrm = np.array([unit(d * 0.2 + [0, 1, 0]), unit(d * 0.2 + [0, 1, 0]), unit(d * 0.75 + [0, 0.65, 0]), unit(d * 0.75 + [0, 0.65, 0])])
                shade = 0.5 + 0.35 * f
                scene.add(CUTOUT, (0,), corners, [[0, 1, 2], [0, 2, 3]], uv, tone * (0.9 + 0.2 * f), nrm, BRANCH, ao=[shade * 0.7, shade * 0.7, shade + 0.15, shade + 0.15], key=key)

        for k in range(2):
            card(scene, [x, y + height * 0.12, z], turn + k * np.pi / 2, spread * 1.55, height * 0.9, SPRUCE, tone * 0.85, (0,), key, 0.45)

    for k in range(3):
        card(scene, [x, y - 0.2, z], turn + k * np.pi / 3, spread * 2.15, height * 1.04, SPRUCE, tone, (1,) if near else (0, 1), key)

    for k in range(2):
        card(scene, [x, y - 0.2, z], turn + k * np.pi / 2, spread * 2.2, height * 1.04, SPRUCE, tone, (2,), key)

    occ.crown(x, z, spread, y + height * 0.25, y + height)


def birch(scene, occ, x, y, z, height, rng):
    key = cell_of(x, z)
    tone = np.array([1.05, 1.08, 1.02]) * rng.uniform(0.85, 1.15)
    turn = rng.uniform(0, np.pi)
    width = height * rng.uniform(0.62, 0.85)

    for lod, count in ((0, 4), (1, 3), (2, 2)):
        for k in range(count):
            card(scene, [x, y - 0.15, z], turn + k * np.pi / count, width, height * (1.0 - 0.04 * (k % 2)), BROAD if LEAFY else BIRCH, tone * (np.array([0.88, 0.96, 0.74]) if LEAFY else 1), (lod,), key, 0.7, (1, 0) if k % 2 else (0, 1))

    occ.crown(x, z, width * 0.3, y + height * 0.3, y + height * 0.8)


def shrub(scene, x, y, z, height, rng):
    key = cell_of(x, z)
    tone = np.array([0.95, 0.82, 0.55]) * rng.uniform(0.75, 1.1)
    turn = rng.uniform(0, np.pi)

    for lod, count in ((0, 3), (1, 2)):
        for k in range(count):
            card(scene, [x, y - 0.06, z], turn + k * np.pi / count, height * 1.5, height, SHRUB, tone, (lod,), key, 0.45)


def lamp(scene, occ, x, y, z, ax, az):
    f = Frame(x, y, z, ax, az)
    beam(scene, f.at(0, -0.2, 0), f.at(0, 6.4, 0), 0.14, METAL, STEEL, (0, 1))
    beam(scene, f.at(0, 6.3, 0), f.at(0, 6.55, 1.3), 0.09, METAL, STEEL, (0,))
    box(scene, f, -0.18, 0.18, 6.46, 6.62, 1.1, 1.75, METAL, DARK, 0.5, (0,))


def timing_tower(scene, occ, frame):
    f = frame
    box(scene, f, -3.0, 3.0, -0.4, 3.0, -2.2, 2.2, CONCRETE, WHITE, 2.5, ALL, "flrb", True)

    for u in (-2.0, 0.6):
        box(scene, f, u, u + 1.4, 1.1, 2.4, -2.26, -2.2, WINDOWS, (0.75, 0.78, 0.8), 1.4, (0, 1), "f")

    box(scene, f, -3.25, 3.25, 3.0, 3.35, -2.9, 2.5, PAINT, BLUE, 2.0)
    box(scene, f, -2.8, 2.8, 3.35, 5.5, -2.2, 2.0, CONCRETE, WHITE, 2.5, ALL, "b")

    for side, corners, normal in (
        ("f", [f.at(-2.8, 3.55, -2.5), f.at(2.8, 3.55, -2.5), f.at(2.8, 5.4, -2.75), f.at(-2.8, 5.4, -2.75)], -f.v),
        ("l", [f.at(-2.8, 3.55, 2.0), f.at(-2.8, 3.55, -2.5), f.at(-2.8, 5.4, -2.75), f.at(-2.8, 5.4, 2.0)], -f.u),
        ("r", [f.at(2.8, 3.55, -2.5), f.at(2.8, 3.55, 2.0), f.at(2.8, 5.4, 2.0), f.at(2.8, 5.4, -2.75)], f.u),
    ):
        length = np.linalg.norm(corners[1] - corners[0])
        n = round(length / 1.4) / 4
        face(scene, corners, normal, WINDOWS, (0.85, 0.9, 0.95), uv=[[0, 0.95], [n, 0.95], [n, 0.05], [0, 0.05]])

    box(scene, f, -3.3, 3.3, 5.5, 5.82, -3.2, 2.4, CORRUGATED, (0.72, 0.73, 0.74), 2.0)
    box(scene, f, -2.8, 2.8, 3.35, 3.55, -2.5, 2.0, CONCRETE, CONCRETE_TINT, 2.0, ALL, "flrb")

    for u in np.linspace(-3.2, 3.2, 7):
        beam(scene, f.at(u, 5.82, -3.1), f.at(u, 6.7, -3.1), 0.05, METAL, STEEL, (0,), 3)

    beam(scene, f.at(-3.2, 6.7, -3.1), f.at(3.2, 6.7, -3.1), 0.06, METAL, STEEL, (0,), 3)
    beam(scene, f.at(1.8, 5.8, 1.2), f.at(1.8, 9.4, 1.2), 0.09, METAL, DARK, (0, 1), 3)
    beam(scene, f.at(-1.5, 5.8, 0.8), f.at(-1.5, 8.1, 0.8), 0.06, METAL, DARK, (0,), 3)
    box(scene, f, -2.4, -0.9, 5.82, 6.45, -0.4, 1.4, METAL, STEEL, 1.0, (0, 1))
    occ.box(f.o[0], f.o[2], f.u[0], f.u[2], 3.2, 2.6, f.o[1] + 5.7)


def bay_interior(scene, occ, f, a, b, k):
    face(scene, [f.at(a, 0.02, 0.3), f.at(b, 0.02, 0.3), f.at(b, 0.02, 3.4), f.at(a, 0.02, 3.4)], f.up, CONCRETE, (0.50, 0.49, 0.47), 2.0, (0, 1), ao=[1.4, 1.4, 0.9, 0.9])
    face(scene, [f.at(a, 0.0, 3.4), f.at(b, 0.0, 3.4), f.at(b, 2.75, 3.4), f.at(a, 2.75, 3.4)], -f.v, CORRUGATED, (0.55, 0.57, 0.60), 1.6, (0, 1), ao=[0.8, 0.8, 1.5, 1.5])

    for u, n in ((a, f.u), (b, -f.u)):
        face(scene, [f.at(u, 0.0, 0.3), f.at(u, 0.0, 3.4), f.at(u, 2.75, 3.4), f.at(u, 2.75, 0.3)], n, CONCRETE, (0.44, 0.43, 0.42), 2.0, (0, 1))

    face(scene, [f.at(a + 0.3, 2.62, 1.6), f.at(b - 0.3, 2.62, 1.6), f.at(b - 0.3, 2.62, 1.95), f.at(a + 0.3, 2.62, 1.95)], -f.up, PAINT, (0.95, 0.93, 0.82), 1.0, (0, 1), glow=True)
    cabinet = RED if k % 3 == 0 else (BLUE if k % 3 == 1 else (0.75, 0.55, 0.06))
    box(scene, f, a + 0.15, a + 1.25, 0.0, 0.95, 2.7, 3.35, PAINT, cabinet, 0.8, (0,), "flru")
    box(scene, f, a + 0.15, a + 1.25, 0.95, 1.02, 2.65, 3.35, METAL, STEEL, 0.6, (0,), "flu")

    for h in (1.35, 1.95):
        box(scene, f, b - 1.7, b - 0.2, h, h + 0.05, 2.95, 3.35, METAL, DARK, 0.6, (0,), "fud")

        for j in range(3):
            box(scene, f, b - 1.6 + j * 0.48, b - 1.25 + j * 0.48, h + 0.05, h + 0.36, 3.0, 3.3, PAINT, WHITE if (j + k) % 2 else BLUE, 0.5, (0,), "flu")

    for j in range(2):
        for t in range(3):
            c = f.at(a + 1.9 + j * 0.75, t * 0.27, 2.85)
            ring = np.linspace(0, 2 * np.pi, 8)
            rows = np.array([[c + [np.cos(q) * 0.33, 0, np.sin(q) * 0.33], c + [np.cos(q) * 0.33, 0.25, np.sin(q) * 0.33]] for q in ring])
            pos, tris = strip(rows)
            nrm = np.array([[[np.cos(q), 0.2, np.sin(q)]] * 2 for q in ring]).reshape(-1, 3)
            uv = np.array([[[q, 0], [q, 0.4]] for q in ring]).reshape(-1, 2)
            scene.add(SOLID, (0,), pos, tris, uv, (0.12, 0.12, 0.13), nrm, RUBBER, ao=np.tile([0.8, 1.4], 8))


def garage(scene, occ, frame, bays):
    f = frame
    width = 4.2
    length = bays * width
    u0 = -length / 2
    box(scene, f, u0, -u0, -0.5, 3.3, 0.35, 6.0, CONCRETE, (0.66, 0.65, 0.62), 2.5, ALL, "lrb", True)

    for k in range(bays):
        a = u0 + k * width
        box(scene, f, a - 0.18, a + 0.18, -0.5, 3.3, 0.0, 0.4, PAINT, WHITE, 1.5, ALL, "flr", True)
        box(scene, f, a - 0.2, a + 0.2, 0.0, 1.1, -0.04, 0.0, PAINT, RED if k % 2 else BLUE, 0.8, (0, 1), "f")
        door = (0.52, 0.55, 0.60) if k % 4 != 2 else (0.16, 0.40, 0.68)
        raised = (0.0, 2.2, 0.0, 1.5, 2.45)[k % 5]
        face(scene, [f.at(a + 0.18, raised, 0.3), f.at(a + width - 0.18, raised, 0.3), f.at(a + width - 0.18, 2.75, 0.3), f.at(a + 0.18, 2.75, 0.3)], -f.v, CORRUGATED, door, uv=[[0, raised], [0, 2.75], [1.8, 2.75], [1.8, raised]] if False else [[raised, 0], [raised, 1.9], [2.75, 1.9], [2.75, 0]], ao=[1.0, 1.0, 0.82, 0.82])

        for h in np.arange(raised + 0.45, 2.7, 0.45):
            box(scene, f, a + 0.2, a + width - 0.2, h, h + 0.035, 0.27, 0.3, METAL, DARK, 1.0, (0,), "fu")

        if raised:
            bay_interior(scene, occ, f, a + 0.18, a + width - 0.18, k)

        box(scene, f, a + 0.18, a + width - 0.18, 2.75, 3.3, 0.05, 0.35, PAINT, WHITE, 1.5, ALL, "fd")
        box(scene, f, a + 1.5, a + 2.7, 2.86, 3.18, -0.02, 0.05, PAINT, BLUE if k % 2 else RED, 1.0, (0, 1), "f")

        for j in range(k % 9 + 1 if k % 9 < 3 else 2):
            box(scene, f, a + 1.65 + j * 0.22, a + 1.76 + j * 0.22, 2.91, 3.13, -0.035, -0.02, PAINT, WHITE, 0.4, (0,), "f")

        beam(scene, f.at(a + 0.02, 0.0, -0.08), f.at(a + 0.02, 3.4, -0.08), 0.09, METAL, DARK, (0,), 3)

    box(scene, f, -u0 - 0.18, -u0 + 0.18, -0.5, 3.3, 0.0, 0.4, PAINT, WHITE, 1.5, ALL, "flr", True)
    box(scene, f, u0 - 0.5, -u0 + 0.5, 3.3, 3.62, -1.1, 6.2, CONCRETE, (0.70, 0.69, 0.66), 2.0)
    box(scene, f, u0 - 0.5, -u0 + 0.5, 3.36, 3.56, -1.12, -1.1, PAINT, BLUE, 2.0, ALL, "f")
    n = round(length / 1.5) / 4
    face(scene, [f.at(u0, 3.62, 0.6), f.at(-u0, 3.62, 0.6), f.at(-u0, 5.9, 0.6), f.at(u0, 5.9, 0.6)], -f.v, WINDOWS, (0.85, 0.9, 0.95), uv=[[0, 0.97], [n, 0.97], [n, 0.03], [0, 0.03]])

    for u in np.arange(u0, -u0 + 0.1, width * 2):
        box(scene, f, u - 0.12, u + 0.12, 3.62, 5.9, 0.44, 0.6, PAINT, WHITE, 1.0, (0, 1), "flr")

    box(scene, f, u0, -u0, 3.62, 5.9, 0.6, 5.6, CONCRETE, WHITE, 2.5, ALL, "lrb")
    box(scene, f, u0 - 0.5, -u0 + 0.5, 5.9, 6.22, -0.9, 6.0, CORRUGATED, (0.74, 0.75, 0.76), 2.0)
    box(scene, f, u0 - 0.5, -u0 + 0.5, 5.96, 6.16, -0.92, -0.9, PAINT, RED, 2.0, (0, 1), "f")

    for u in np.arange(u0 - 0.4, -u0 + 0.41, 2.1):
        beam(scene, f.at(u, 3.62, -1.05), f.at(u, 4.6, -1.05), 0.05, METAL, STEEL, (0,), 3)

    for h in (4.6, 4.12):
        beam(scene, f.at(u0 - 0.4, h, -1.05), f.at(-u0 + 0.4, h, -1.05), 0.05, METAL, STEEL, (0, 1), 3)

    for k in range(max(bays // 3, 1)):
        a = u0 + 2.5 + k * 3 * width
        box(scene, f, a, a + 1.6, 6.22, 6.8, 2.4, 3.8, METAL, STEEL, 1.0, (0, 1))
        beam(scene, f.at(a + 2.6, 6.2, 4.8), f.at(a + 2.6, 8.6, 4.8), 0.07, METAL, DARK, (0, 1), 3)

    occ.box(f.o[0] + f.v[0] * 3.4, f.o[2] + f.v[2] * 3.4, f.u[0], f.u[2], length / 2, 2.6, f.o[1] + 6.0)


def grandstand(scene, occ, frame, length, tiers=7):
    f = frame
    u0, u1 = -length / 2, length / 2
    step, rise = 0.82, 0.42
    base = 0.9
    colours = [BLUE, WHITE, (0.68, 0.14, 0.09), WHITE, BLUE]
    sections = max(int(length // 5), 1)
    box(scene, f, u0, u1, -0.6, base, -0.05, 0.12, CONCRETE, CONCRETE_TINT, 2.0, ALL, "flru", True)

    for t in range(tiers):
        h = base + t * rise
        v = 0.1 + t * step
        box(scene, f, u0, u1, h - rise, h, v, v + 0.06, CONCRETE, (0.55, 0.54, 0.51), 2.0, ALL, "f")
        face(scene, [f.at(u0, h, v), f.at(u1, h, v), f.at(u1, h, v + step), f.at(u0, h, v + step)], f.up, CONCRETE, (0.60, 0.59, 0.56), 2.0, ao=[1.0, 1.0, 0.7, 0.7])

        for s in range(sections):
            a = u0 + 0.35 + s * length / sections
            b = a + length / sections - 0.7
            tone = colours[s % len(colours)]
            n = (b - a) / 4.0
            face(scene, [f.at(a, h + 0.04, v + 0.5), f.at(b, h + 0.04, v + 0.5), f.at(b, h + 0.5, v + 0.62), f.at(a, h + 0.5, v + 0.62)], unit(-f.v + f.up * 0.35), SEATS, tone, uv=[[0, 0.25 * (t % 4) + 0.2], [n, 0.25 * (t % 4) + 0.2], [n, 0.25 * (t % 4)], [0, 0.25 * (t % 4)]], lods=(0, 1))
            face(scene, [f.at(a, h + 0.26, v + 0.26), f.at(b, h + 0.26, v + 0.26), f.at(b, h + 0.26, v + 0.52), f.at(a, h + 0.26, v + 0.52)], f.up, SEATS, tone, uv=[[0, 0.1], [n, 0.1], [n, 0.04], [0, 0.04]], lods=(0, 1))

    depth = 0.1 + tiers * step
    top = base + tiers * rise

    for u in (u0, u1):
        face(scene, [f.at(u, -0.6, 0.1), f.at(u, -0.6, depth), f.at(u, top, depth), f.at(u, base, 0.1)], f.u * np.sign(u), CORRUGATED, (0.42, 0.45, 0.5), 1.6, ao=[0.6, 0.6, 1.0, 1.0])

    box(scene, f, u0, u1, -0.6, top + 2.4, depth, depth + 0.15, CORRUGATED, (0.46, 0.50, 0.56), 1.6, ALL, "fblru")
    span = length / 5.2
    face(scene, [f.at(u0, top + 0.75, depth - 0.02), f.at(u1, top + 0.75, depth - 0.02), f.at(u1, top + 1.9, depth - 0.02), f.at(u0, top + 1.9, depth - 0.02)], -f.v, BANNER, (0.95, 0.95, 0.95), uv=[[0, 0.5], [span, 0.5], [span, 0.25], [0, 0.25]], lods=(0, 1))
    roof = [f.at(u0 - 0.5, top + 2.9, 0.4), f.at(u1 + 0.5, top + 2.9, 0.4), f.at(u1 + 0.5, top + 2.45, depth + 0.5), f.at(u0 - 0.5, top + 2.45, depth + 0.5)]
    face(scene, roof, unit(f.up - f.v * 0.08), CORRUGATED, (0.74, 0.75, 0.77), 1.6)
    under = [r - np.array([0, 0.09, 0]) for r in roof]
    face(scene, under, -f.up, CORRUGATED, (0.5, 0.5, 0.52), 1.6)
    box(scene, f, u0 - 0.5, u1 + 0.5, top + 2.62, top + 2.98, 0.34, 0.42, PAINT, BLUE, 1.5, ALL, "fbu")

    for u in np.linspace(u0 + 0.2, u1 - 0.2, sections + 1):
        beam(scene, f.at(u, -0.4, 1.6 * step), f.at(u, top + 2.7, 1.6 * step), 0.14, METAL, STEEL, (0, 1))
        beam(scene, f.at(u, top + 1.4, depth), f.at(u, top + 2.55, depth - 2.4), 0.09, METAL, STEEL, (0,), 3)

    for u in np.arange(u0, u1 + 0.1, 1.9):
        beam(scene, f.at(u, base, 0.0), f.at(u, base + 1.0, 0.0), 0.05, METAL, STEEL, (0,), 3)

    beam(scene, f.at(u0, base + 1.0, 0.0), f.at(u1, base + 1.0, 0.0), 0.06, METAL, STEEL, (0, 1), 3)
    c = f.at(0, 0, depth / 2)
    occ.box(c[0], c[2], f.u[0], f.u[2], length / 2, depth / 2, f.o[1] + top)


def gantry(scene, occ, frame, span, clear=5.6):
    f = frame
    chord = (0.56, 0.58, 0.62)

    for end in (-1, 1):
        u = end * span / 2
        box(scene, f, u - 0.55, u + 0.55, -0.4, 0.5, -0.55, 0.55, CONCRETE, CONCRETE_TINT, 1.5, ALL, "flrbu", True)
        corners = [(u - 0.35, -0.35), (u + 0.35, -0.35), (u + 0.35, 0.35), (u - 0.35, 0.35)]

        for cu, cv in corners:
            beam(scene, f.at(cu, 0.4, cv), f.at(cu, clear + 1.1, cv), 0.11, METAL, chord)

        for k in range(5):
            h0 = 0.5 + k * (clear + 0.5) / 5
            h1 = h0 + (clear + 0.5) / 5

            for j in range(4):
                a = corners[j]
                b = corners[(j + 1) % 4]
                beam(scene, f.at(a[0], h0 if k % 2 else h1, a[1]), f.at(b[0], h1 if k % 2 else h0, b[1]), 0.05, METAL, chord, (0,), 3)

    for h in (clear, clear + 1.1):
        for v in (-0.35, 0.35):
            beam(scene, f.at(-span / 2, h, v), f.at(span / 2, h, v), 0.12, METAL, chord)

    n = int(span // 1.1)

    for k in range(n):
        a = -span / 2 + k * span / n
        b = a + span / n
        lo, hi = (clear, clear + 1.1) if k % 2 else (clear + 1.1, clear)

        for v in (-0.35, 0.35):
            beam(scene, f.at(a, lo, v), f.at(b, hi, v), 0.05, METAL, chord, (0,), 3)

        beam(scene, f.at(a, clear + 1.1, -0.35), f.at(b, clear + 1.1, 0.35), 0.05, METAL, chord, (0,), 3)

    half = span * 0.38

    for side, v in ((-1, -0.46), (1, 0.46)):
        us = (-half, half) if side < 0 else (half, -half)
        face(scene, [f.at(us[0], clear + 0.55, v), f.at(us[1], clear + 0.55, v), f.at(us[1], clear + 1.75, v), f.at(us[0], clear + 1.75, v)], f.v * side, BANNER, (0.9, 0.9, 0.9), uv=[[0, 0.5], [half / 2.6, 0.5], [half / 2.6, 0.25], [0, 0.25]])
        face(scene, [f.at(us[0], clear + 1.75, v), f.at(us[1], clear + 1.75, v), f.at(us[1], clear + 2.05, v), f.at(us[0], clear + 2.05, v)], f.v * side, BANNER, (0.85, 0.85, 0.85), uv=[[0, 0.248], [half / 2.4, 0.248], [half / 2.4, 0.13], [0, 0.13]])

    box(scene, f, -2.9, 2.9, clear - 0.75, clear + 0.05, -0.62, -0.44, METAL, (0.08, 0.08, 0.09), 1.0, ALL, "lrbud")
    face(scene, [f.at(-2.9, clear - 0.75, -0.63), f.at(2.9, clear - 0.75, -0.63), f.at(2.9, clear + 0.05, -0.63), f.at(-2.9, clear + 0.05, -0.63)], -f.v, BANNER, (0.92, 0.92, 0.92), uv=[[0, 1.0], [1, 1.0], [1, 0.751], [0, 0.751]], glow=True)


def house(scene, occ, frame, width, depth, height, wall, roof, footing=0.6):
    f = frame
    a, b = -width / 2, width / 2
    box(scene, f, a, b, 0.0, height, 0.0, depth, CONCRETE, wall, 2.5, ALL, "lrfb", True)
    box(scene, f, a - 0.04, b + 0.04, -footing, 0.45, -0.06, depth + 0.06, CONCRETE, (0.36, 0.35, 0.33), 2.0, ALL, "lrfbu")
    floors = max(int(height // 2.8), 1)

    for level in range(floors):
        h = 0.95 + level * 2.8
        u = a + 0.8

        while u + 1.9 < b - 0.4:
            for v, n in ((-0.03, -f.v), (depth + 0.03, f.v)):
                us = (u, u + 1.7) if n @ f.v < 0 else (u + 1.7, u)
                face(scene, [f.at(us[0], h, v), f.at(us[1], h, v), f.at(us[1], h + 1.35, v), f.at(us[0], h + 1.35, v)], n, WINDOWS, (0.85, 0.9, 0.95), uv=[[0, 0.95], [0.5, 0.95], [0.5, 0.05], [0, 0.05]], lods=(0, 1))

            box(scene, f, u - 0.08, u + 1.78, h - 0.1, h, -0.14, 0.0, PAINT, WHITE, 0.8, (0,), "fud")
            u += 2.7

        for v in np.arange(1.0, depth - 2.0, 2.9):
            for uu, n in ((a - 0.03, -f.u), (b + 0.03, f.u)):
                vs = (v + 1.6, v) if n @ f.u < 0 else (v, v + 1.6)
                face(scene, [f.at(uu, h, vs[0]), f.at(uu, h, vs[1]), f.at(uu, h + 1.35, vs[1]), f.at(uu, h + 1.35, vs[0])], n, WINDOWS, (0.85, 0.9, 0.95), uv=[[0, 0.95], [0.5, 0.95], [0.5, 0.05], [0, 0.05]], lods=(0, 1))

    ridge = height + depth * 0.22
    mid = depth / 2

    for v0, v1 in ((-0.6, mid), (depth + 0.6, mid)):
        corners = [f.at(a - 0.5, height - 0.12, v0), f.at(b + 0.5, height - 0.12, v0), f.at(b + 0.5, ridge, v1), f.at(a - 0.5, ridge, v1)]
        normal = unit(f.up * abs(v1 - v0) + f.v * np.sign(v0 - v1) * (ridge - height))
        face(scene, corners, normal, CORRUGATED, roof, 1.8)

    for uu, n in ((a, -f.u), (b, f.u)):
        scene.add(SOLID, ALL, [f.at(uu, height, 0), f.at(uu, height, depth), f.at(uu, ridge, mid)], [[0, 1, 2]], [[0, 0], [depth / 2.5, 0], [depth / 5.0, 1]], wall, n, CONCRETE)

    box(scene, f, -1.1, 1.1, 0.0, 2.5, -0.08, -0.04, CORRUGATED, (0.20, 0.30, 0.45), 1.0, (0, 1), "f")
    box(scene, f, -1.8, 1.8, 2.55, 2.72, -1.3, 0.0, CORRUGATED, roof, 1.0, (0, 1))

    for u in (-1.7, 1.7):
        beam(scene, f.at(u, 0.0, -1.2), f.at(u, 2.6, -1.2), 0.09, METAL, STEEL, (0,), 3)

    box(scene, f, a + 1.0, a + 2.2, ridge - 0.9, ridge + 0.5, mid + 0.8, mid + 1.8, CONCRETE, (0.50, 0.32, 0.26), 1.0, (0, 1))
    c = f.at(0, 0, depth / 2)
    occ.box(c[0], c[2], f.u[0], f.u[2], width / 2, depth / 2, f.o[1] + height + 1.0)


def board(scene, occ, frame, length, variant):
    f = frame
    a, b = -length / 2, length / 2

    for u in (a + 0.5, b - 0.5):
        beam(scene, f.at(u, -0.4, 0.12), f.at(u, 3.4, 0.12), 0.14, METAL, STEEL, (0, 1))
        beam(scene, f.at(u, 2.2, 0.12), f.at(u, -0.1, 1.2), 0.07, METAL, STEEL, (0,), 3)

    low, high = ((0.5, 0.25), (0.75, 0.5), (0.5, 0.25))[variant % 3]
    span = length / 5.0
    tint = ((0.95, 0.95, 0.95), (0.9, 0.95, 0.9), (1.0, 0.72, 0.45))[variant % 3]
    face(scene, [f.at(a, 1.5, 0.0), f.at(b, 1.5, 0.0), f.at(b, 3.35, 0.0), f.at(a, 3.35, 0.0)], -f.v, BANNER, tint, uv=[[0, low], [span, low], [span, high], [0, high]])
    face(scene, [f.at(b, 1.5, 0.03), f.at(a, 1.5, 0.03), f.at(a, 3.35, 0.03), f.at(b, 3.35, 0.03)], f.v, METAL, DARK, 2.0)
    box(scene, f, a - 0.08, b + 0.08, 3.35, 3.48, -0.05, 0.1, PAINT, WHITE, 1.0, (0, 1))
    occ.box(f.o[0], f.o[2], f.u[0], f.u[2], length / 2, 0.15, f.o[1] + 3.4)


def marshal_post(scene, occ, frame, variant):
    f = frame
    colour = (0.85, 0.38, 0.05) if variant % 2 else BLUE

    for u in (-1.1, 1.1):
        for v in (0.0, 1.6):
            beam(scene, f.at(u, -3.0, v), f.at(u, 3.5, v), 0.1, METAL, STEEL, (0, 1), 3)

    box(scene, f, -1.25, 1.25, 1.0, 1.15, -0.1, 1.75, CONCRETE, CONCRETE_TINT, 1.0)
    box(scene, f, -1.2, 1.2, 1.15, 2.0, -0.08, -0.02, PAINT, colour, 0.8)
    box(scene, f, -1.2, 1.2, 1.15, 2.0, 1.66, 1.72, CORRUGATED, WHITE, 0.8, (0, 1))
    box(scene, f, -1.2, 1.2, 1.55, 1.68, -0.1, -0.08, PAINT, WHITE, 0.8, (0,), "f")
    box(scene, f, -1.5, 1.5, 3.45, 3.65, -0.4, 2.0, CORRUGATED, colour, 1.0)
    beam(scene, f.at(1.35, 2.0, -0.1), f.at(2.0, 3.0, -0.5), 0.04, METAL, DARK, (0,), 3)
    box(scene, f, 1.75, 2.35, 2.75, 3.15, -0.52, -0.48, PAINT, (0.9, 0.72, 0.04), 0.5, (0,), "fb")
    occ.box(f.o[0] + f.v[0] * 0.8, f.o[2] + f.v[2] * 0.8, f.u[0], f.u[2], 1.3, 0.9, f.o[1] + 3.5)


def bridge(scene, occ, frame, span, ground, clear=5.4):
    f = frame
    a, b = -span / 2, span / 2
    box(scene, f, a, b, clear, clear + 0.35, -1.3, 1.3, CONCRETE, (0.66, 0.65, 0.62), 2.0)

    for v in (-1.32, 1.32):
        side = -f.v if v < 0 else f.v
        us = (a, b) if v < 0 else (b, a)
        w = span / 5.2
        face(scene, [f.at(us[0], clear + 0.35, v), f.at(us[1], clear + 0.35, v), f.at(us[1], clear + 1.5, v), f.at(us[0], clear + 1.5, v)], side, BANNER, (0.95, 0.95, 0.95), uv=[[0, 0.5], [w, 0.5], [w, 0.25], [0, 0.25]])
        beam(scene, f.at(a, clear + 2.5, v), f.at(b, clear + 2.5, v), 0.1, METAL, STEEL, (0, 1), 3)

        for u in np.linspace(a, b, int(span // 2.2) + 1):
            beam(scene, f.at(u, clear + 1.5, v), f.at(u, clear + 2.5, v), 0.06, METAL, STEEL, (0,), 3)

    box(scene, f, a - 0.2, b + 0.2, clear + 2.55, clear + 2.72, -1.5, 1.5, CORRUGATED, (0.30, 0.42, 0.62), 1.5)

    for end in (-1, 1):
        u = end * span / 2
        box(scene, f, u - 0.4, u + 0.4, -2.5, clear, -1.2, 1.2, CONCRETE, WHITE, 2.0, ALL, "lrfb", True)
        box(scene, f, u - 0.42, u + 0.42, 0.0, 1.1, -1.22, 1.22, PAINT, BLUE, 1.0, (0, 1), "lrfb")
        h = clear
        along = 0.4

        for k in range(40):
            h -= clear / 14
            u0 = u + end * along
            along += 0.42
            lo, hi = sorted((u0, u0 + end * 0.42))
            box(scene, f, lo, hi, h, h + 0.2, -1.0, 1.0, CONCRETE, CONCRETE_TINT, 1.0, (0, 1))
            spot = f.at(u0, 0, 0)
            floor = float(ground(np.array([spot[0]]), np.array([spot[2]]))[0]) - f.o[1]

            if h <= floor + 0.1:
                break

            if k % 4 == 3:
                for v in (-0.9, 0.9):
                    beam(scene, f.at(u0, floor - 0.4, v), f.at(u0, h, v), 0.1, METAL, STEEL, (0, 1), 3)

        for v in (-1.05, 1.05):
            beam(scene, f.at(u + end * 0.4, clear + 1.0, v), f.at(u + end * along, h + 1.0, v), 0.07, METAL, STEEL, (0, 1), 3)
            beam(scene, f.at(u + end * along, h - 0.4, v), f.at(u + end * along, h + 1.0, v), 0.1, METAL, STEEL, (0,), 3)

        occ.box(f.o[0] + f.u[0] * u, f.o[2] + f.u[2] * u, f.u[0], f.u[2], 0.5, 1.2, f.o[1] + clear)

    occ.box(f.o[0], f.o[2], f.u[0], f.u[2], span / 2, 1.3, f.o[1] - 100)


def broadleaf(scene, occ, x, y, z, height, rng, near=True):
    key = cell_of(x, z)
    tone = np.array([1.12, 1.16, 0.9]) * rng.uniform(0.8, 1.15)
    turn = rng.uniform(0, np.pi)
    width = height * rng.uniform(0.95, 1.2)

    if near:
        trunk = height * 0.014 + 0.07
        angle = np.linspace(0, 2 * np.pi, 6)
        rows = np.array([[[x + np.cos(a) * trunk, y - 0.3, z + np.sin(a) * trunk], [x + np.cos(a) * trunk * 0.4, y + height * 0.55, z + np.sin(a) * trunk * 0.4]] for a in angle])
        pos, tris = strip(rows)
        nrm = np.array([[[np.cos(a), 0.1, np.sin(a)]] * 2 for a in angle]).reshape(-1, 3)
        uv = np.array([[[j / 3, 0], [j / 3, height * 0.6]] for j in range(6)]).reshape(-1, 2)
        scene.add(SOLID, (0,), pos, tris, uv, (0.26, 0.22, 0.17), nrm, BARK, ao=np.tile([0.55, 0.75], 6), key=key)

        for k in range(4):
            a = turn + k * 1.7
            away = width * 0.2
            card(scene, [x + np.cos(a) * away, y + height * (0.22 + 0.09 * (k % 3)), z + np.sin(a) * away], a + 1.3, width * 0.7, height * 0.62, BROAD, tone * (0.9 + 0.08 * k), (0,), key, 0.55, (1, 0) if k % 2 else (0, 1))

    for lod, count in ((0, 2), (1, 3), (2, 2)):
        for k in range(count):
            card(scene, [x, y - 0.5, z], turn + k * np.pi / count + lod * 0.2, width, height * 1.05, BROAD, tone, (lod,), key, 0.45, (1, 0) if k % 2 else (0, 1))

    occ.crown(x, z, width * 0.42, y + height * 0.3, y + height)


def boulder(scene, x, y, z, size, rng, tint):
    golden = (1 + 5**0.5) / 2
    base = np.array([[-1, golden, 0], [1, golden, 0], [-1, -golden, 0], [1, -golden, 0], [0, -1, golden], [0, 1, golden], [0, -1, -golden], [0, 1, -golden], [golden, 0, -1], [golden, 0, 1], [-golden, 0, -1], [-golden, 0, 1]], float)
    base /= np.linalg.norm(base[0])
    faces = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]]
    verts = list(base)
    middle = {}

    def mid(a, b):
        k = (min(a, b), max(a, b))

        if k not in middle:
            p = verts[a] + verts[b]
            middle[k] = len(verts)
            verts.append(p / np.linalg.norm(p))

        return middle[k]

    fine = []

    for a, b, c in faces:
        ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
        fine += [[a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]]

    v = np.array(verts)
    squash = np.array([rng.uniform(0.8, 1.4), rng.uniform(0.55, 0.9), rng.uniform(0.8, 1.4)])
    v = v * (1 + rng.uniform(-0.32, 0.26, len(v)))[:, None] * squash * size
    turn = rng.uniform(0, 6.3)
    c, s = np.cos(turn), np.sin(turn)
    v = np.stack([v[:, 0] * c - v[:, 2] * s, v[:, 1], v[:, 0] * s + v[:, 2] * c], 1) + [x, y, z]
    tris = np.array(fine)
    key = cell_of(x, z)

    for lods, chosen in (((0,), tris), ((1,), np.array(faces))):
        corner = v[chosen]
        normal = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
        outward = ((corner.mean(1) - [x, y, z]) * normal).sum(1) < 0
        normal[outward] *= -1
        axis = np.argmax(np.abs(normal), axis=1)
        plane = np.array([[2, 1], [0, 2], [0, 1]])[axis]
        uv = np.take_along_axis(corner - [x, y, z], np.repeat(plane[:, None, :], 3, 1), 2) * ROCK_TILE * 1.6
        shade = np.clip(0.55 + (corner[:, :, 1] - y) / max(size, 0.1) * 0.5, 0.5, 1.0)
        count = len(chosen)
        scene.add(GROUND, lods, corner.reshape(-1, 3), np.arange(count * 3).reshape(-1, 3), (uv - np.floor(uv.reshape(-1, 2).min(0))).reshape(-1, 2), tint, np.repeat(normal, 3, 0), GROUND_ROCK, weight=0.0, ao=shade.reshape(-1), key=key, own=True)


def far_shrub(scene, x, y, z, height, rng, key):
    tone = np.array([0.82, 0.80, 0.55]) * rng.uniform(0.7, 1.05)
    turn = rng.uniform(0, np.pi)

    for k in range(2):
        card(scene, [x, y - height * 0.25, z], turn + k * np.pi / 2, height * 1.8, height, SHRUB, tone, (2,), key, 0.5)


def far_tree(scene, x, y, z, height, rng, key, birch_kind, broad=False):
    turn = rng.uniform(0, np.pi)
    layer = BROAD if broad or (birch_kind and LEAFY) else (BIRCH if birch_kind else SPRUCE)
    tone = np.array([1.05, 1.1, 0.98]) * rng.uniform(0.8, 1.15)
    spread = height * (rng.uniform(0.95, 1.2) if broad else (0.68 if birch_kind else rng.uniform(0.5, 0.62)))

    for k in range(2):
        card(scene, [x, y - 0.4, z], turn + k * np.pi / 2, spread, height, layer, tone, (2,), key, 0.5)
