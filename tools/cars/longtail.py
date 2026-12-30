from pathlib import Path
import math
import numpy as np
import veloce_wheels as wheels
from veloce import Model, sample, curved, closepath, lerp, unit, up, down, front, rear, side, colors

out = Path(__file__).resolve().parents[2] / "src/client/assets/cars/longtail"
V = np.asarray
pi, cs, sn = math.pi, math.cos, math.sin
paint = list(colors)
paint[0] = ("Midnight Violet", "493072", 0.64, 0.205)
paint[2] = ("Champagne", "b49b7f", 0.84, 0.24)
paint[4] = ("Tantalum", "76706a", 0.76, 0.355)
paint[5] = ("Palladium", "e2d3b9", 0.9, 0.21)
paint[6] = ("Forged Alloy", "4b4340", 0.68, 0.31)
paint[7] = ("Smoked Carbon", "302b2b", 0.46, 0.36)
paint[8] = ("Ice", "fff4dd", 0.14, 0.1)
paint[9] = ("Saffron", "e8a953", 0.53, 0.31)
paint[10] = ("Vermilion", "ff251b", 0.19, 0.145)
paint[11] = ("Solar", "30383e", 0.37, 0.13)
save_opts = dict(folder=out, palette=paint, model="Longtail", brand="Midnight Violet", uv_span=4.96)


def wheel(back, far):
    w = wheels.Wheel()
    pt = wheels.point
    vertex = wheels.vertex
    n = 20 if far else 44
    sections = [
        (0.288, 0.13, -0.45, 0.67),
        (0.335, 0.142, 0.25, 1),
        (0.36, 0.106, 1.36, 0.81),
        (0.36, -0.106, 1.81, 0.69),
        (0.335, -0.142, 2.82, 0.54),
    ]
    vs = (0, 0.112, 0.225, 0.775, 1)
    for i in range(4):
        w.ring(1, n, sections[i], sections[i + 1], (vs[i], vs[i + 1]))
    w.disc(3, n, 0.335, -0.142, 0.58, 0.9, True)
    w.ring(2, n, (0.278, 0.13, -0.52, 0.66), (0.288, 0.13, 0.50, 1))
    if not far:
        w.ring(5, n, (0.282, 0.131, -0.36, 0.62), (0.284, 0.131, 0.27, 1.0))
        w.ring(6, n, (0.269, 0.062, -1.57, 0.22), (0.278, 0.13, -1.3, 0.76))
    w.disc(3, n, 0.278, 0.049, 0.68, 0.53)
    w.disc(4, 16 if far else 32, 0.206 if back else 0.224, 0.063, 0.18, 0.45)
    w.disc(3, 16, 0.099, 0.067, 0.38, 1)
    if not far:
        for i in range(20):
            a = i * 2 * pi / 20
            r = 0.176 if back else 0.197
            w.face(
                3,
                *[
                    vertex(pt(r + dr, 0.064, a, dt), (-1, 0, 0), 0.42)
                    for dr, dt in [(-0.003, -0.003), (-0.003, 0.003), (0.003, 0.003), (0.003, -0.003)]
                ],
            )
        for j in range(4):
            a = -0.56 + j * 0.265 + pi / 2
            b = a + 0.265
            w.face(
                9,
                *[
                    vertex(pt(r, 0.085, t), (-1, 0, 0), light)
                    for r, t, light in [(0.142, a, 0.63), (0.142, b, 0.64), (0.226, b, 0.88), (0.226, a, 0.925)]
                ],
            )
    for i in range(10):
        a = i * pi / 5 + pi / 10
        for sign in (-1, 1):
            rings = []
            for radius, offset, width, depth in (
                [(0.047, 0, 0.007, 0.132), (0.277, 0.056, 0.006, 0.127)]
                if far
                else [(0.043, 0.003, 0.010, 0.131), (0.159, 0.012, 0.0068, 0.116), (0.275, 0.056, 0.0053, 0.127)]
            ):
                verts = []
                for f, delta, light in (
                    [(-1, 0, 0.66), (1, 0, 0.96)]
                    if far
                    else [(-1, -0.019, 0.36), (-0.68, 0, 0.95), (0.57, 0, 0.8), (1, -0.019, 0.29)]
                ):
                    verts.append(
                        vertex(
                            pt(radius, depth + delta, a, f * width + sign * offset),
                            wheels.normal(a, 0, f * 0.86),
                            light,
                        )
                    )
                rings.append(verts)
            for p, q in zip(rings, rings[1:]):
                for k in range(len(p) - 1):
                    w.face(2, p[k], p[k + 1], q[k + 1], q[k])
    count = 12 if far else 20
    w.ring(2, count, (0.04, 0.139, -0.42, 1), (0.062, 0.13, 0.78, 0.59))
    w.disc(3, count, 0.04, 0.139, 0.87, 0.75)
    if not far:
        w.ring(5, count, (0.026, 0.140, -0.42, 0.6), (0.03, 0.14, 0.51, 0.92))
        for j in range(5):
            a = j * 2 * pi / 5
            w.face(
                5,
                *[
                    vertex(pt(0.05 + dr, 0.137, a, dt), (-1, 0, 0), 0.95)
                    for dr, dt in [(-0.004, -0.005), (-0.004, 0.005), (0.004, 0.005), (0.004, -0.005)]
                ],
            )
    name = ("wheelR" if back else "wheel") + (".far" if far else "") + ".glb"
    w.write(out / name, 1300 if not far else 435)
    return sum(map(len, w.faces.values()))


def tube(path, r, m, axis=up, k=4, mirror=True):
    path = V(path, float)
    radius = np.broadcast_to(r, (len(path),))[:, None]
    tang = unit(np.gradient(path, axis=0))
    x = unit(np.cross(tang, axis))
    y = np.cross(tang, x)
    rows = V([path + radius * (x * cs(t) - y * sn(t)) for t in np.linspace(0, 2 * pi, k + 1)])
    grid(rows.transpose(1, 0, 2), m, None, mirror, join=True)


def stripe(path, axis, r, m, d, mirror=True):
    offset = V(axis) * V(r).reshape(-1, 1)
    grid([V(path) - offset, V(path) + offset], m, d, mirror)


def strip(path, width, m, axis=front):
    v = unit(np.cross(np.gradient(path, axis=0), axis)) * V(width).reshape(-1, 1)
    grid([path - v, path + v], m, axis)


def projector(axis):
    dims = [j for j in range(3) if j != axis]
    tris = np.vstack([p[ix] for p, n, ix in body.parts[0] if p[:, 0].max() > 0])
    origin, b, c = tris.transpose(1, 0, 2)
    b -= origin
    c -= origin

    def cross(x, y):
        return x[:, dims[0]] * y[:, dims[1]] - x[:, dims[1]] * y[:, dims[0]]

    scales = cross(b, c)
    mask = abs(scales) > 1.0e-8
    scales[~mask] = 1.0

    def push(points, margin=0.004):
        result = V(points, float).copy()
        for p in result:
            offset = p - origin
            u = cross(offset, c) / scales
            v = cross(b, offset) / scales
            hits = mask & (u >= -0.0003) & (v >= -0.0003) & (u + v <= 1.0003)
            if np.any(hits):
                near = (origin[:, axis] + u * b[:, axis] + v * c[:, axis])[hits].max()
                if near > p[axis] - 0.1:
                    p[axis] = near + margin
        return result

    return push


def label(name):
    global last
    print(name, body.count() - last, end=" ")
    last = body.count()


profile = [
    (2.45, 0.907, 0.389, 0.493, 0.509, 0.299, 0.37),
    (2.384, 0.934, 0.457, 0.544, 0.551, 0.313, 0.38),
    (2.232, 0.962, 0.531, 0.641, 0.592, 0.305, 0.346),
    (2.074, 0.979, 0.607, 0.701, 0.631, 0.31, 0.339),
    (1.975, 0.99, 0.638, 0.737, 0.677, 0.346, 0.416),
    (1.792, 1, 0.695, 0.779, 0.709, 0.42, 0.531),
    (1.61, 1.006, 0.748, 0.814, 0.759, 0.503, 0.584),
    (1.394, 1.01, 0.786, 0.844, 0.801, 0.568, 0.597),
    (1.207, 1.004, 0.812, 0.834, 0.786, 0.606, 0.675),
    (1, 0.989, 0.81, 0.811, 0.746, 0.663, 0.733),
    (0.81, 0.963, 0.806, 0.795, 0.706, 0.728, 0.745),
    (0.615, 0.944, 0.81, 0.785, 0.704, 0.753, 0.786),
    (0.36, 0.916, 0.817, 0.792, 0.732, 0.766, 0.832),
    (0.08, 0.912, 0.83, 0.818, 0.768, 0.742, 0.816),
    (-0.199, 0.931, 0.847, 0.855, 0.802, 0.717, 0.799),
    (-0.334, 0.954, 0.852, 0.874, 0.829, 0.711, 0.75),
    (-0.449, 0.965, 0.854, 0.89, 0.843, 0.676, 0.72),
    (-0.779, 0.982, 0.865, 0.918, 0.863, 0.62, 0.713),
    (-1.067, 1.002, 0.867, 0.937, 0.875, 0.565, 0.698),
    (-1.35, 1.01, 0.851, 0.943, 0.86, 0.5, 0.665),
    (-1.544, 1.007, 0.816, 0.929, 0.829, 0.452, 0.609),
    (-1.746, 0.997, 0.769, 0.907, 0.801, 0.404, 0.562),
    (-1.976, 0.965, 0.732, 0.87, 0.767, 0.35, 0.511),
    (-2.18, 0.917, 0.7, 0.809, 0.713, 0.276, 0.462),
    (-2.347, 0.866, 0.698, 0.754, 0.687, 0.201, 0.409),
    (-2.45, 0.817, 0.708, 0.718, 0.681, 0.169, 0.357),
]
front_z, rear_z = 1.39, -1.35
radius = 0.399


def row(z):
    w, h, peak, e, li, ro = sample(profile, z)
    w = min(1.01, w)
    crest = max(0.793 * w, ro + 0.41 * (w - ro))

    def y(x):
        u = x / crest
        return h + (peak - h) * u * u + 0.013 * sn(pi * u) - 0.018 * sn(pi * u) ** 4

    def sweep(x):
        return (
            z
            - 0.36 * max(0, (z - 1.789) / 0.661) ** 1.82 * (x / 0.907) ** 2.6
            + 0.226 * max(0, (-z - 1.749) / 0.701) ** 1.18 * (x / w) ** 2.89
        )

    shape = [
        (0, h),
        (0.50 * li, y(0.50 * li)),
        (0.85 * li, y(0.85 * li)),
        (li, y(li)),
        (ro, y(ro)),
        ((ro + crest) * 0.5, y(0.5 * (ro + crest)) + 0.006),
        (crest, peak),
        (0.58 * crest + 0.42 * w, peak * 0.91 + e * 0.09),
        (0.16 * crest + 0.84 * w, peak * 0.49 + e * 0.51),
        (w, e),
    ]
    return V([(x, y, sweep(x)) for x, y in shape])


def shell():
    global zs, deck, env
    n = [32, 16, 10, 7][lod]

    def arch(z):
        return [z + radius * cs(pi * j / n) for j in range(n + 1)]

    def samples(a):
        if hd:
            return [*curved(a, 2)]
        return a if lod == 1 else a[::2]

    zs = (
        samples([2.45, 2.387, 2.316, 2.23, 2.065, 1.976, 1.88])
        + arch(front_z)
        + samples(
            [
                0.893,
                0.789,
                0.721,
                0.622,
                0.50,
                0.35,
                0.23,
                0.106,
                0,
                -0.106,
                -0.217,
                -0.333,
                -0.46,
                -0.57,
                -0.694,
                -0.808,
                -0.89,
            ]
        )
        + arch(rear_z)
        + samples([-1.87, -1.97, -2.088, -2.2, -2.306, -2.39, -2.45])
    )
    deck = V([row(z) for z in zs])
    env = deck[:, -1]
    indices = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [0, 2, 3, 4, 6, 7, 9], [0, 3, 4, 6, 9]][
        lod
    ]

    def cut(z):
        return lod != 3 and (1.394 < z < 2.077 or -0.356 < z < 0.812)

    def skip(i, j):
        z = (zs[i] + zs[i + 1]) * 0.5
        return (indices[j] == 3 and cut(z)) or (abs(z) < 0.81 and indices[j] < 2 and lod < 2)

    if hd:
        loft = curved(deck.transpose(1, 0, 2)).transpose(1, 0, 2)
        for i in [0, -1]:
            loft[i, 1::2] = 0.5 * (deck[i, :-1] + deck[i, 1:])
        keep = [0, 1, 2, 4, 6, 8, 10, 11, 12, 13, 14, 15, 16, 17, 18]
        indices = [j // 2 for j in keep]
        grid(loft[:, keep], 0, up, skip=skip)
    else:
        grid(deck[:, indices], 0, up, skip=skip)
    ports = []
    for j in range(len(zs) - 1):
        if cut((zs[j] + zs[j + 1]) * 0.5):
            if ports and ports[-1][-1] == j:
                ports[-1].append(j + 1)
            else:
                ports.append([j, j + 1])
    for seg in ports:
        rim = closepath([*deck[seg, 3], *deck[seg, 4][::-1]])
        avg = rim[:-1].mean(0)
        bevel = lerp(rim, avg, 0.045) - [0, 0.013, 0]
        base = lerp(rim, avg, 0.143) - [0, 0.084, 0]
        grid([rim, bevel], 0, up)
        grid([bevel, base], 3, up)
        grid([base, np.tile(avg - [0, 0.122, 0], (len(rim), 1))], 3, up)
        if hd and zs[seg[0]] > 1:
            for i in seg[len(seg) // 3 : -2 : 5]:
                blade = deck[i, 3:5] - [0, 0.034, 0]
                grid([blade, blade - [0, 0.019, 0.035]], 6, up)
    label("bonnet")
    for c in (front_z, rear_z):
        ids = [i for i, z in enumerate(zs) if abs(z - c) < radius + 0.00001]
        lip = V([[1.006 + 0.004 * sn(pi * i / n), 0.36 + radius * sn(pi * i / n), zs[j]] for i, j in enumerate(ids)])
        upper = env[ids]
        shoulder = lip + [-0.005, 0.023, 0]
        mid = lerp(upper, shoulder, 0.5)
        mid[:, 0] = np.minimum(1.01, mid[:, 0] + 0.004 * np.sin(np.linspace(0, pi, len(ids))))
        grid([upper, mid, shoulder] if lod < 2 else [upper, shoulder], 0, side)
        grid([shoulder, lerp(shoulder, lip, 0.73) + [0.001, 0, 0], lip] if hd else [shoulder, lip], 0, side)
        back = lip - [0.307, 0, 0]
        grid([lip, back], 3, down)
        grid([back, np.tile([0.7, 0.35, c], (len(back), 1))], 1, side)
        grid([[back[0], back[-1]], [[0.701, 0.11, c + radius], [0.701, 0.11, c - radius]]], 3, side)
        for k, sg in [(0, 1), (-1, -1)]:
            end = lip[k] + [-0.013, -0.235, -0.028 * sg]
            grid([[lip[k], end], [back[k], end - [0.293, 0, 0]]], 3, (0, 0, -sg))
    label("arches")


def sidewalls():
    global face, tail
    face = V(
        [
            deck[0, -1],
            [0.91, 0.455, 2.113],
            [0.884, 0.333, 2.146],
            [0.854, 0.224, 2.172],
            [0.825, 0.166, 2.197],
            [0.812, 0.135, 2.22],
        ]
    )
    tail = V(
        [
            deck[-1, -1],
            [0.856, 0.65, -2.223],
            [0.911, 0.539, -2.148],
            [0.94, 0.403, -2.041],
            [0.964, 0.282, -1.932],
            [0.961, 0.193, -1.849],
        ]
    )
    for sg, edge in [(1, face), (-1, tail)]:
        ids = (
            [i for i, z in enumerate(zs) if z >= 1.78899]
            if sg == 1
            else [i for i, z in enumerate(zs) if z <= -1.74899][::-1]
        )
        E = env[ids]
        z = E[-1, -1]
        border = V(
            [
                E[-1],
                lerp(E[-1], [1.001, 0.383, z], 0.5),
                [1.001, 0.383, z],
                [1.006, 0.36, z],
                [1, 0.264, z - 0.011 * sg],
                [0.993, 0.125, z - 0.028 * sg],
            ]
        )
        rows = []
        for i, t in enumerate(np.linspace(0, 1, len(ids))):
            line = lerp(edge, border, t)
            line[0] = E[i]
            bump = sn(pi * t)
            line[1:, 0] += bump * V(
                [0.042, 0.042, 0.039, 0.032, 0.016] if sg == 1 else [0.074, 0.054, 0.028, 0.015, 0.008]
            )
            line[1:, 0] = np.minimum(line[1:, 0], 1.009)
            line[1:, 1] += bump * V([0.107, 0.102, 0.044, 0.007, 0] if sg == 1 else [0.109, 0.081, 0.044, 0.006, 0])
            line[1, 1] = min(line[1, 1], E[i, 1] - 0.017)
            line[2, 1] = min(line[2, 1], line[1, 1] - 0.029)
            rows.append(line)
        grid(rows, 0, side)
        low = V(rows)[:, -1]
        grid([low, low - [0.019, 0.021, 0], low - [0.18, 0.024, 0]], 7, side)
        if sg == 1:
            fin = V(
                [
                    [0.993, 0.11, 1.761],
                    [1.004, 0.255, 1.824],
                    [0.997, 0.25, 1.91],
                    [0.969, 0.151, 2.039],
                    [0.935, 0.111, 2.121],
                ]
            )
            grid([fin, fin * [1, 0, 1] + [0, 0.103, 0]], 7, side)
            stripe(fin, up, 0.004, 2, side)
    ids = [i for i, z in enumerate(zs) if -0.95101 <= z <= 0.99101]
    ridge = env[ids]
    upper = [
        (0.991, 1.001, 0.383),
        (0.88, 0.983, 0.646),
        (0.63, 0.97, 0.616),
        (0.35, 0.942, 0.647),
        (0.08, 0.931, 0.681),
        (-0.199, 0.943, 0.718),
        (-0.42, 0.964, 0.758),
        (-0.695, 0.978, 0.765),
        (-0.83, 0.992, 0.632),
        (-0.951, 1.001, 0.383),
    ]
    top = V([[*sample(upper, z), z] for z in ridge[:, 2]])
    middle = lerp(ridge, top, 0.51)
    middle[:, 0] += 0.009 * np.sin(np.linspace(0, pi, len(top)))
    grid([ridge, middle, top], 0, side)
    lower = [
        (0.991, 0.993, 0.125),
        (0.87, 0.991, 0.168),
        (0.612, 0.946, 0.194),
        (0.397, 0.902, 0.208),
        (0.124, 0.868, 0.255),
        (-0.22, 0.865, 0.306),
        (-0.462, 0.91, 0.326),
        (-0.607, 0.953, 0.279),
        (-0.799, 0.988, 0.243),
        (-0.951, 0.993, 0.125),
    ]
    bottom = V([[*sample(lower, z), z] for z in ridge[:, 2]])
    bottom[0, 2] += 0.028
    bottom[-1, 2] -= 0.028
    weight = np.sin(np.linspace(0, pi, len(top))) ** 0.56

    def curve(t, d, zoff=0):
        v = lerp(top, bottom, t)
        v[:, 0] += weight * d
        v[:, 2] += weight * zoff
        return v

    shoulder = curve(0.052, 0.001)
    inset = curve(0.147, -0.032, 0.023)
    mid = curve(0.66, -0.112, 0.049)
    line = curve(0.766, -0.083, 0.024)
    returnedge = curve(0.9, -0.033, 0.009)
    shell = V([top, shoulder, inset, mid, line, returnedge, bottom])
    grid(curved(shell) if hd else (shell if lod == 1 else shell[::2]), 0, side)
    if lod < 2:
        if hd:
            k = np.argmin(abs(top[:, 2] + 0.333))
            path = V(
                [
                    *deck[ids[k], 4:],
                    middle[k],
                    top[k],
                    shoulder[k],
                    inset[k],
                    mid[k - 1],
                    line[k - 2],
                    returnedge[k - 3],
                    bottom[k - 4],
                ]
            )
            tube(path + [0.0015, 0.001, 0], 0.002, 3, front, 4)
            tube(shoulder[4:-4] + [0.001, 0, 0], 0.0015, 6, side, 4)
    vent = V(
        [
            [0.98, 0.597, 0.899],
            [0.966, 0.604, 0.85],
            [0.931, 0.62, 0.658],
            [0.95, 0.579, 0.715],
            [0.942, 0.523, 0.83],
            [0.969, 0.57, 0.86],
        ]
    )
    push = projector(0)
    vent = push(vent, 0.009)
    opening = closepath(vent)
    recess = lerp(opening, [0.825, 0.559, 0.766], 0.48)
    grid([opening, recess], 3, side)
    grid([recess, np.tile([0.77, 0.539, 0.778], (len(recess), 1))], 3, side)
    stripe(push([[0.979, 0.584, 0.881], [0.962, 0.592, 0.815], [0.938, 0.601, 0.687]], 0.012), up, 0.005, 6, side)
    grid(
        [
            opening,
            push(lerp(opening, opening.mean(0), 0.48), 0.012),
            np.tile(push([opening.mean(0)], 0.015)[0], (len(opening), 1)),
        ],
        3,
        side,
    )
    edge = V(
        [
            [0.979, 0.571, 0.868],
            [0.963, 0.531, 0.827],
            [0.929, 0.493, 0.798],
            [0.896, 0.405, 0.72],
            [0.881, 0.319, 0.636],
            [0.897, 0.261, 0.564],
        ]
    )
    wing = V(
        [
            [0.979, 0.571, 0.868],
            [0.988, 0.54, 0.896],
            [0.991, 0.486, 0.93],
            [0.998, 0.372, 0.961],
            [0.996, 0.197, 0.95],
            [0.991, 0.143, 0.923],
        ]
    )
    edge = push(edge, 0.005)
    wing = push(wing, 0.003)
    lead = lerp(edge, wing, 0.439)
    lead[:, 0] = np.minimum(1.009, lead[:, 0] + 0.008)
    grid([edge, lead, wing], 0, side)
    grid([edge, edge - [0.087, 0.007, 0.017]], 3, rear)
    grid([wing, wing - [0.039, 0.001, 0]], 0, front)
    cut = V(
        [
            [0.994, 0.124, 1.012],
            [0.985, 0.136, 0.797],
            [0.942, 0.177, 0.569],
            [0.892, 0.209, 0.398],
            [0.868, 0.251, 0.121],
            [0.873, 0.302, -0.219],
            [0.917, 0.321, -0.459],
            [0.975, 0.261, -0.663],
            [0.995, 0.123, -0.977],
        ]
    )
    if hd:
        cut = curved(cut)
    base = cut.copy()
    base[:, 1] = 0.118
    base[:, 0] += 0.014 * np.sin(np.linspace(0, pi, len(base)))
    crown = lerp(cut, base, 0.46) + [0.017, 0, 0]
    crown[:, 0] = np.minimum(crown[:, 0], 1.01)
    grid([cut, crown, base], 7, side)
    grid([cut, cut - [0.166, 0.006, 0]], 3, up)
    grid([base, base - [0.027, 0.018, 0], base - [0.303, 0.02, 0]], 7, side)
    stripe(base, up, 0.005, 2, side)
    fin = V(
        [
            [0.883, 0.123, -0.466],
            [0.939, 0.183, -0.607],
            [0.992, 0.266, -0.786],
            [1.005, 0.283, -0.927],
            [0.995, 0.119, -0.976],
        ]
    )
    grid([fin, fin * [1, 0, 1] + [0, 0.117, 0]], 7, side)
    stripe(fin, up, 0.004, 2, side)
    grid([bottom, bottom * [1, 0, 1] + [0, 0.114, 0]], 3, side)
    label("sides")


canopy = [
    (1.56, 0.134, 0.766, 0.727),
    (1.48, 0.303, 0.805, 0.756),
    (1.328, 0.466, 0.863, 0.784),
    (1.163, 0.562, 0.94, 0.81),
    (0.944, 0.625, 1.047, 0.808),
    (0.738, 0.661, 1.141, 0.819),
    (0.547, 0.683, 1.194, 0.836),
    (0.335, 0.70, 1.216, 0.85),
    (0.148, 0.702, 1.22, 0.864),
    (-0.079, 0.686, 1.211, 0.879),
    (-0.241, 0.663, 1.195, 0.894),
    (-0.426, 0.642, 1.172, 0.91),
    (-0.617, 0.609, 1.144, 0.92),
    (-0.822, 0.569, 1.103, 0.931),
    (-1.033, 0.519, 1.059, 0.931),
    (-1.286, 0.436, 1.004, 0.921),
    (-1.509, 0.365, 0.947, 0.891),
    (-1.659, 0.29, 0.909, 0.861),
    (-1.752, 0.222, 0.888, 0.838),
    (-1.799, 0.123, 0.859, 0.81),
    (-1.804, 0, 0.844, 0.82),
]


def canopy_row(z):
    w, h, e = sample(canopy, z)
    return V(
        [
            [w * sn(t * pi / 2), e + (h - e) * cs(t * pi / 2) ** 0.86, z]
            for t in [0, 0.156, 0.31, 0.469, 0.603, 0.704, 0.81, 0.896, 0.958, 1]
        ]
    )


def roof():
    shell = V([canopy_row(z[0]) for z in canopy])
    if lod == 1:
        glass.grid(shell[:16], 11, up)
    lining = shell[:16].copy()
    lining[:, :, 0] *= 0.982
    lining[:, :, 1] -= 0.012
    if lod < 2:
        lining[2:7, :5, 1] -= V([0.018, 0.038, 0.105, 0.10, 0.061])[:, None]
        grid(lining[:, [0, 3, 5, 7, 9]], 3, up)
        grid(shell[15:], 7, up)
    else:
        grid(shell[::2, [0, 2, 4, 6, 8, 9]], 3, up)
    outer = shell[:, -1]
    bridge = outer.copy()
    for i, (x, y, z) in enumerate(outer):
        p = row(z)
        bridge[i] = [x + (0.035 if i < len(outer) - 1 else 0), np.interp(x + 0.035, p[:, 0], p[:, 1]) - 0.016, z]
    grid([outer, lerp(outer, bridge, 0.172)], 6, up)
    grid([shell[0], shell[0] - [0, 0.06, 0]], 3, front)
    grid([shell[15], shell[15] - [0, 0.06, 0]], 7, rear)
    grid([lerp(outer, bridge, 0.172), bridge], 0, side)
    if lod < 2:
        seal = shell[1:, -1] + [0.001, 0.002, 0]
        tube(seal, 0.0065, 2, up, 5 if hd else 3)
        p = V(
            [
                shell[i, j]
                for i, j in [
                    (3, 9),
                    (4, 8),
                    (5, 7),
                    (6, 6),
                    (7, 6),
                    (8, 6),
                    (9, 6),
                    (10, 6),
                    (11, 6),
                    (12, 6),
                    (13, 6),
                    (14, 6),
                    (15, 6),
                ]
            ]
        )
        tube(p, 0.012, 3, up, 6 if hd else 3)
        stripe(shell[10, 5:] + [0.004, 0.003, 0], rear, 0.023, 3, side)
        hoop = V([shell[i, j] for i, j in [(4, 9), (5, 8), (6, 7), (7, 6), (8, 5)]])
        tube(hoop, 0.011, 6, up, 4)
        fin = shell[11:20, 0] + [0, 0.004, 0]
        stripe(fin, side, [0.008, 0.01, 0.011, 0.01, 0.009, 0.007, 0.005, 0.003, 0.001], 2, up, False)
        grid(shell[14:, 0:5] + [0, 0.004, 0], 7, up)
        if hd:
            for i in range(14, 18):
                ribbon = shell[i, 1:5] + [0, 0.009, 0]
                grid([ribbon, ribbon - [0, 0.006, 0.038]], 6, up)
            for i in (10,):
                tube(shell[i, :6] + [0.001, 0.003, 0], 0.0019, 6, front)
            wiper = V([[0.05, 0.797, 1.486], [0.215, 0.799, 1.472], [0.421, 0.812, 1.358]])
            tube(wiper, 0.007, 3, up)
        cross = V(
            [
                [-0.167, 0.072],
                [-0.152, 0.023],
                [-0.107, -0.018],
                [0, -0.047],
                [0.107, -0.018],
                [0.152, 0.023],
                [0.167, 0.072],
            ]
        )
        p = V(
            [
                [[0.286 + x * s, y, z + dz] for x, dz in cross]
                for y, z, s in [
                    (0.432, 0.18, 0.91),
                    (0.48, 0.015, 1),
                    (0.545, -0.182, 0.98),
                    (0.821, -0.273, 1.10),
                    (0.924, -0.317, 0.69),
                    (0.996, -0.333, 0.61),
                ]
            ]
        )
        grid(p, 1, front)
        grid([p[:, 0], p[:, 0] - [0, 0.032, 0.057]], 7, (-1, 0, 0))
        grid([p[:, -1], p[:, -1] - [0, 0.032, 0.057]], 7, side)
        dash = V(
            [
                [[x, y, z - 0.111 * x * x] for x in [0, 0.296, 0.543]]
                for y, z in [(0.422, 0.732), (0.694, 0.591), (0.757, 0.612), (0.773, 0.811)]
            ]
        )
        grid(dash, 3, rear)
        grid([dash[0], dash[0] - [0, 0, 0.91]], 3, up)
        if hd:
            wheelrim = V(
                [
                    [0.282 + 0.129 * cs(t), 0.76 + 0.093 * sn(t), 0.374 + 0.023 * sn(t)]
                    for t in np.linspace(0, 2 * pi, 21)
                ]
            )
            tube(wheelrim, 0.015, 7, front, 6, False)
    label("canopy")


def lamps():
    f = V(
        [
            [0.416, 0.379, 2.425],
            [0.54, 0.396, 2.389],
            [0.679, 0.416, 2.315],
            [0.781, 0.438, 2.241],
            [0.824, 0.454, 2.203],
            [0.852, 0.487, 2.155],
            [0.876, 0.529, 2.105],
            [0.898, 0.579, 2.042],
        ]
    )
    g = V(
        [
            [0.902, 0.477, 2.128],
            [0.857, 0.463, 2.171],
            [0.828, 0.452, 2.201],
            [0.845, 0.439, 2.193],
            [0.865, 0.414, 2.174],
            [0.884, 0.371, 2.157],
        ]
    )
    edge = V(
        [
            [0.528, 0.449, 2.324],
            [0.667, 0.513, 2.253],
            [0.813, 0.575, 2.121],
            [0.881, 0.595, 2.05],
            [0.913, 0.581, 2.026],
            [0.918, 0.53, 2.054],
            [0.914, 0.469, 2.098],
        ]
    )
    push = projector(2)
    upper = V(
        [[0.54, 0.452, 2.32], [0.636, 0.51, 2.284], [0.738, 0.557, 2.21], [0.84, 0.591, 2.109], [0.898, 0.594, 2.066]]
    )
    lower = V(
        [[0.54, 0.451, 2.32], [0.626, 0.472, 2.31], [0.736, 0.499, 2.228], [0.829, 0.523, 2.162], [0.884, 0.552, 2.102]]
    )
    if hd:
        upper, lower = curved(upper, 3), curved(lower, 3)
    upper = push(upper, 0.007)
    lower = push(lower, 0.007)
    grid([upper, push(lerp(upper, lower, 0.55), 0.008), lower], 3, front)
    edge = push(edge, 0.003)
    p = closepath([*edge, *g[-1:1:-1], *f[2::-1]])
    center = [0.766, 0.47, 2.19]
    grid([p, lerp(p, center, 0.111) - [0, 0, 0.009], np.tile(center, (len(p), 1))], 3, front)
    lens = V([[0.599, 0.484, 2.313], [0.714, 0.525, 2.224], [0.831, 0.563, 2.112], [0.868, 0.573, 2.073]])
    lens = push(lens, 0.015)
    strip(lens, [0.002, 0.012, 0.015, 0.005], 6)
    if lod < 2:
        strip(push(lerp(upper, lower, 0.425), 0.014), 0.006, 6)
        strip(push(lerp(upper, lower, 0.826), 0.01), 0.0019, 4)
    if hd:
        for i in range(8):
            path = curved(lens, 4)
            k = i + 2
            stripe(path[k : k + 2] + [0, 0, 0.004], up, 0.007, 5, front)
        tube(upper, 0.0025, 6, front)
    for i, (path, w) in enumerate(
        [(f, [0.003, 0.007, 0.009, 0.01, 0.012, 0.012, 0.011, 0.006]), (g, [0.003, 0.008, 0.010, 0.008, 0.007, 0.003])]
    ):
        if hd:
            path = curved(path, 3)
            w = curved(w, 3)
        path = np.maximum(path, push(path, 0.011))
        if i == 1:
            path[:, 2] = np.maximum(path[:, 2], 2.21 - 0.706 * (path[:, 0] - 0.829))
        strip(path - [0, 0, 0.007], V(w) * 2.16, 3)
        tube(path, w, 8, front, [7, 4, 3, 3][lod])
    if hd:
        housing = V([[0.601, 0.48, 2.32], [0.691, 0.516, 2.255], [0.777, 0.545, 2.17], [0.839, 0.56, 2.12]])
        for pt in curved(housing, 3)[1:]:
            loc = push([pt], 0.019)[0]
            lens = V(
                [[0.011 * cs(t), 0.008 * sn(t) + 0.004 * cs(t), -0.009 * cs(t)] for t in np.linspace(0, 2 * pi, 9)]
            )
            grid([loc + lens, loc + 0.64 * lens + [0, 0, 0.003]], 4, front)
            grid([loc + 0.64 * lens + [0, 0, 0.003], np.tile(loc + [0, 0, 0.004], (len(lens), 1))], 6, front)
    if lod < 2:
        stripe(f[2:5] + [0, 0.011, -0.002], up, 0.0017, 9, front)


def nose():
    upper = deck[0]
    lip = V(
        [
            [0, 0.32, 2.399],
            [0.115, 0.324, 2.392],
            [0.257, 0.334, 2.369],
            [0.327, 0.339, 2.358],
            [0.413, 0.346, 2.339],
            [0.57, 0.365, 2.306],
            [0.694, 0.391, 2.246],
            [0.795, 0.41, 2.187],
            [0.854, 0.444, 2.142],
            face[1],
        ]
    )
    grid([upper, lerp(upper, lip, 0.46) + [0, 0, 0.008], lip], 0, front)
    root = V(
        [
            [0, 0.27, 2.379],
            [0.19, 0.283, 2.362],
            [0.334, 0.303, 2.311],
            [0.395, 0.293, 2.287],
            [0.476, 0.29, 2.281],
            [0.598, 0.299, 2.263],
            [0.723, 0.333, 2.228],
            [0.813, 0.373, 2.173],
            [0.847, 0.406, 2.155],
            face[1],
        ]
    )
    grid([lip, root], 7, front)
    bulk = V(
        [
            [0, 0.087, 2.288],
            [0.178, 0.088, 2.286],
            [0.303, 0.088, 2.273],
            [0.38, 0.09, 2.26],
            [0.454, 0.092, 2.234],
            [0.575, 0.093, 2.196],
            [0.704, 0.095, 2.14],
            [0.788, 0.11, 2.082],
            [0.841, 0.112, 2.065],
            [0.861, 0.133, 2.049],
        ]
    )
    grid([root, lerp(root, bulk, 0.24) - [0, 0, 0.048], bulk], 3, front)
    grid([bulk, bulk + [0, 0.008, -0.126]], 3, down)
    grille = V(
        [
            [0.452, 0.289, 2.333],
            [0.498, 0.312, 2.323],
            [0.639, 0.336, 2.282],
            [0.754, 0.365, 2.23],
            [0.797, 0.366, 2.199],
            [0.831, 0.342, 2.19],
            [0.827, 0.301, 2.2],
            [0.804, 0.231, 2.227],
            [0.778, 0.196, 2.252],
            [0.718, 0.178, 2.273],
            [0.54, 0.163, 2.334],
            [0.493, 0.168, 2.354],
            [0.459, 0.201, 2.358],
            [0.418, 0.259, 2.349],
        ]
    )
    grille = closepath(grille)
    if hd:
        grille = curved(grille)
    core = V([0.633, 0.257, 2.24])
    throat = lerp(grille, core, 0.157) - [0, 0, 0.024]
    throat[:, 2] = 2.333 - (throat[:, 0] - 0.46) * 0.485
    throat[:, 2] = np.minimum(throat[:, 2], grille[:, 2] - 0.004)
    grid([grille, lerp(grille, throat, 0.22) + [0, 0, 0.004], throat], 7, front)
    inner = lerp(throat, core, 0.195) - [0, 0, 0.056]
    grid([throat, inner], 3, front)
    backplate = np.tile([0.622, 0.254, 2.164], (len(inner), 1))
    grid([inner, backplate], 1, front)
    upper_edge = V(
        [
            face[1],
            face[2],
            face[3],
            face[4],
            face[5],
            [0.739, 0.136, 2.267],
            [0.565, 0.137, 2.324],
            [0.486, 0.139, 2.35],
        ]
    )
    border = V(
        [
            [0.872, 0.42, 2.186],
            [0.847, 0.307, 2.196],
            [0.814, 0.226, 2.222],
            [0.796, 0.194, 2.237],
            [0.772, 0.168, 2.258],
            [0.737, 0.155, 2.274],
            [0.561, 0.153, 2.328],
            [0.486, 0.155, 2.353],
        ]
    )
    grid([upper_edge, border], 0, front)
    grid([border, border - [0.053, 0, 0.074]], 3, front)
    grid([upper_edge[4:], upper_edge[4:] - [0, 0.016, 0.052]], 7, down)
    trim = border
    base = V(
        [
            [0, 0.099, 2.45],
            [0.196, 0.095, 2.432],
            [0.355, 0.094, 2.411],
            [0.488, 0.091, 2.385],
            [0.71, 0.092, 2.309],
            [0.861, 0.097, 2.226],
            [0.979, 0.108, 2.063],
            [0.997, 0.111, 1.898],
            [0.989, 0.11, 1.743],
        ]
    )
    grid([base, base - [0, 0.021, 0.009]], 7, front)
    grid([base, base - [0, 0.008, 0.254]], 7, up)
    grid([base, base - [0, 0.022, 0.254]], 3, down)
    throat = V(
        [
            [0, 0.289, 2.342],
            [0.173, 0.282, 2.324],
            [0.302, 0.258, 2.303],
            [0.361, 0.211, 2.32],
            [0.417, 0.131, 2.362],
            [0.448, 0.099, 2.387],
            [0.597, 0.097, 2.353],
            [0.778, 0.101, 2.284],
            [0.921, 0.113, 2.158],
        ]
    )
    grid([throat, throat - [0, 0.008, 0.114]], 7, up)
    grid([throat[4:], base[3:8]], 7, up)
    stripe(throat[2:] + [0, 0, 0.003], up, 0.004, 2, front)
    center_upper = V(
        [
            [0, 0.286, 2.384],
            [0.161, 0.287, 2.364],
            [0.298, 0.271, 2.34],
            [0.357, 0.234, 2.327],
            [0.416, 0.152, 2.36],
            [0.446, 0.095, 2.382],
        ]
    )
    center_low = V(
        [
            [0, 0.105, 2.383],
            [0.173, 0.105, 2.37],
            [0.288, 0.105, 2.356],
            [0.335, 0.105, 2.359],
            [0.403, 0.102, 2.379],
            [0.446, 0.095, 2.382],
        ]
    )
    grid([center_upper, lerp(center_upper, center_low, 0.45) - [0, 0, 0.039], center_low], 3, front)
    grid([center_upper, center_upper + [0, 0.018, -0.044]], 7, front)
    grid([center_low, center_low + [0, -0.011, 0.042]], 7, front)
    for j in range([14, 8, 3, 2][lod]):
        x = 0.019 + j * 0.271 / ([14, 8, 3, 2][lod] - 1)
        p = V([[x, 0.115, 2.368 - 0.094 * x], [x, 0.23, 2.344 - 0.094 * x]])
        grid([p, p + [0.004, 0, 0.002], p + [0.007, 0, -0.012]], 1, front)
    hood_seam = deck[np.argmin(abs(V(zs) - 2.065)), :4]
    if hd:
        tube(hood_seam + [0, 0.001, 0], 0.0015, 6, up, 4)
        tube(center_upper, 0.0028, 2, front, 5)
        tube(base + [0, 0.002, -0.0035], 0.0035, 2, up, 5)
        grid([center_low, center_low - [0, 0.017, 0.001]], 3, front)
    grid([base[2:6], base[2:6] + [0, 0.025, -0.038]], 7, front)
    grid([center_upper[2:], center_upper[2:] + [0.031, 0.003, -0.021]], 7, front)
    if lod < 2:
        emblem = projector(2)(
            [[0, 0.442, 2.411], [0.021, 0.461, 2.388], [0.025, 0.478, 2.371], [0, 0.48, 2.368]], 0.004
        )
        grid([emblem, np.tile(emblem.mean(0) + [0, 0, 0.002], (len(emblem), 1))], 6, up)
        tube(emblem, 0.002, 2, side, 3)
    if hd:
        for x in np.linspace(0.526, 0.732, 16):
            path = V(
                [[x, 0.207, 2.255 - 0.342 * (x - 0.53)], [x, 0.269 + 0.125 * (x - 0.53), 2.254 - 0.342 * (x - 0.53)]]
            )
            grid([path, path + [0.003, 0, 0.003], path + [0.007, 0, -0.01]], 1, front)
        tube(trim, 0.003, 6, front)
        tube(upper[1:6] + [0, 0.002, 0.001], 0.0015, 6, up)
    lamps()
    label("nose")


def exhaust():
    n = [36, 18, 12, 8][lod]

    def ring(r, z):
        return V([[0.092 + r * cs(a), 0.573 + r * sn(a), z] for a in np.linspace(0, 2 * pi, n + 1)])

    outer = ring(0.073, -2.383)
    lip = ring(0.062, -2.397)
    throat = ring(0.045, -2.399)
    grid([ring(0.081, -2.314), outer, lip], 3, rear)
    grid([lip, ring(0.057, -2.401), throat] if hd else [lip, throat], 2, rear)
    grid([throat, ring(0.043, -2.354), np.tile([0.092, 0.573, -2.338], (n + 1, 1))], 3, rear)
    if hd:
        grid([ring(0.056, -2.402), ring(0.053, -2.403)], 5, rear)
        grid([ring(0.048, -2.402), ring(0.046, -2.403)], 7, rear)


def taillamps():
    path = V(
        [
            [0.334, 0.607, -2.412],
            [0.353, 0.614, -2.412],
            [0.452, 0.616, -2.407],
            [0.591, 0.616, -2.381],
            [0.727, 0.615, -2.339],
            [0.796, 0.614, -2.303],
            [0.817, 0.61, -2.283],
        ]
    )
    stroke = V([0.003, 0.008, 0.009, 0.009, 0.009, 0.008, 0.003])
    if hd:
        path, stroke = curved(path, 3), curved(stroke, 3)
    strip(path + [0, 0, 0.01], stroke * 3.9, 3, rear)
    tube(path, stroke, 10, up, [8, 5, 3, 3][lod])
    if lod < 2:
        stripe(path + [0, 0.001, -0.008], up, 0.0021, 9, rear)
        stripe(path + [0, -0.014, 0.004], up, stroke * 0.48, 10, rear)
        bar = V([[0.559, 0.558, -2.39], [0.615, 0.557, -2.378], [0.738, 0.557, -2.333], [0.776, 0.558, -2.31]])
        stripe(bar, up, 0.013, 3, rear)
        stripe(bar + [0, 0, -0.002], up, [0.001, 0.005, 0.005, 0.001], 6, rear)


def back():
    lid = deck[-1]
    lip = V(
        [
            [0, 0.677, -2.438],
            [0.091, 0.677, -2.434],
            [0.153, 0.678, -2.432],
            [0.227, 0.678, -2.427],
            [0.331, 0.676, -2.417],
            [0.502, 0.673, -2.393],
            [0.695, 0.664, -2.339],
            [0.762, 0.659, -2.301],
            [0.82, 0.652, -2.257],
            tail[1],
        ]
    )
    grid([lid, lerp(lid, lip, 0.435) - [0, 0, 0.003], lip], 0, rear)
    lower = V(
        [
            [0, 0.515, -2.363],
            [0.095, 0.514, -2.363],
            [0.158, 0.514, -2.362],
            [0.242, 0.518, -2.36],
            [0.366, 0.52, -2.357],
            [0.467, 0.525, -2.348],
            [0.659, 0.526, -2.303],
            [0.774, 0.525, -2.25],
            [0.811, 0.52, -2.208],
            [0.851, 0.487, -2.189],
        ]
    )
    mid = lerp(lip, lower, 0.49) + [0, 0, 0.043]
    grid([lip, mid], 3, rear)
    grid([mid, lower], 7, rear)
    backplate = lower.copy()
    backplate[:, 2] += 0.105
    backplate[:, 1] = 0.136
    grid([lower, backplate], 3, rear)
    grid([lower + [0, 0.021, -0.01], lower + [0, -0.031, -0.018]], 7, rear)
    arc = V(
        [
            [0.298, 0.133, -2.342],
            [0.328, 0.174, -2.355],
            [0.344, 0.286, -2.361],
            [0.362, 0.415, -2.371],
            [0.387, 0.466, -2.374],
            [0.428, 0.482, -2.364],
            [0.517, 0.484, -2.347],
            [0.694, 0.482, -2.307],
            [0.757, 0.47, -2.29],
            [0.806, 0.434, -2.268],
            [0.838, 0.358, -2.242],
            [0.873, 0.248, -2.186],
            [0.91, 0.186, -2.145],
            [0.974, 0.162, -2.075],
        ]
    )
    if hd:
        arc = curved(arc)
    center = V([0.609, 0.294, -2.268])
    inner = lerp(arc, center, 0.141) + [0, 0, 0.016]
    outer = lerp(arc, center, -0.098) + [0, 0, 0.04]
    grid([outer, arc], 7, rear)
    grid([arc, inner], 6, rear)
    tunnel = lerp(inner, center, 0.276) + [0, 0, 0.214]
    grid([inner, tunnel], 3, rear)
    grid([tunnel, np.tile([0.6, 0.297, -1.957], (len(tunnel), 1))], 3, rear)
    tube(arc, 0.0058, 2, front, [5, 3, 3, 3][lod])
    outeredge = V([tail[1], tail[2], tail[3], tail[4], tail[5], [0.963, 0.154, -2.042]])
    line = V(
        [
            [0.805, 0.633, -2.3],
            [0.822, 0.555, -2.249],
            [0.873, 0.423, -2.178],
            [0.916, 0.32, -2.077],
            [0.939, 0.223, -2.015],
            [0.938, 0.167, -2.086],
        ]
    )
    grid([outeredge, line], 0, rear)
    grid([line, line - [0.062, 0, -0.098]], 3, rear)
    grid([outeredge[2:], outeredge[2:] - [0.107, 0.013, 0]], 7, down)
    grid([outeredge[-2:], V([[0.877, 0.162, -1.916], [0.893, 0.15, -2.056]])], 7, rear)
    bezel = V(
        [
            [0.817, 0.614, -2.246],
            [0.791, 0.544, -2.238],
            [0.814, 0.444, -2.222],
            [0.875, 0.282, -2.16],
            [0.91, 0.197, -2.135],
            [0.928, 0.173, -2.126],
        ]
    )
    grid([line, bezel], 3, rear)
    inneredge = V(
        [
            [0, 0.512, -2.379],
            [0.157, 0.513, -2.377],
            [0.284, 0.51, -2.373],
            [0.353, 0.515, -2.37],
            [0.455, 0.519, -2.363],
            [0.569, 0.52, -2.336],
            [0.724, 0.513, -2.285],
            [0.788, 0.488, -2.248],
            [0.827, 0.438, -2.21],
        ]
    )
    backing = V(
        [
            [0, 0.449, -2.378],
            [0.143, 0.449, -2.375],
            [0.309, 0.445, -2.373],
            [0.348, 0.425, -2.36],
            [0.436, 0.456, -2.352],
            [0.58, 0.459, -2.324],
            [0.711, 0.459, -2.281],
            [0.759, 0.45, -2.265],
            [0.799, 0.417, -2.24],
        ]
    )
    grid([inneredge, backing], 7, rear)
    grid([backing[:4], backing[:4] + [0, -0.019, 0.045]], 6, rear)
    centerpanel = V(
        [
            [[x, y, z + 0.061 * x] for x in [0, 0.173, 0.343]]
            for y, z in [
                (0.454, -2.346),
                (0.438, -2.343),
                (0.416, -2.313),
                (0.315, -2.309),
                (0.294, -2.313),
                (0.27, -2.387),
                (0.161, -2.316),
                (0.134, -2.25),
            ]
        ]
    )
    grid(centerpanel, 7, rear)

    grid([centerpanel[:, -1], centerpanel[:, -1] + [0.044, 0, 0.196]], 3, side)
    plateau = V([[0, 0.167, -2.329], [0.167, 0.157, -2.319], [0.322, 0.136, -2.324]])
    grid([plateau, plateau + [0, -0.035, 0.17]], 7, rear)
    grid([plateau, plateau + [0, 0.032, -0.016]], 7, rear)
    grid([arc, lerp(arc, center, 0.235) + [0, 0, 0.125]], 3, rear)
    for m, z, x, w, y in [
        (2, -2.382, 0.139, 0.028, 0.466),
        (3, -2.38, 0.003, 0.013, 0.471),
        (6, -2.393, 0.057, 0.05, 0.254),
    ]:
        stripe([[max(0, x - w), y, z], [x + w, y, z + 0.001]], up, 0.006, m, rear)
    bottom = V(
        [
            [0.289, 0.126, -2.346],
            [0.371, 0.121, -2.35],
            [0.463, 0.121, -2.337],
            [0.611, 0.121, -2.305],
            [0.776, 0.153, -2.239],
            [0.882, 0.167, -2.143],
            [0.976, 0.169, -2.071],
        ]
    )
    shelf = V(
        [
            [0.312, 0.247, -2.26],
            [0.389, 0.251, -2.267],
            [0.487, 0.252, -2.253],
            [0.618, 0.254, -2.233],
            [0.774, 0.253, -2.174],
            [0.817, 0.232, -2.141],
            [0.903, 0.17, -2.066],
        ]
    )
    grid([bottom, shelf], 3, rear)
    grid([shelf, shelf + [0, -0.006, 0.28]], 3, up)
    grid([bottom, bottom + [0, -0.013, 0.302]], 7, down)
    rudder = V(
        [
            [0.61, 0.115, -2.313],
            [0.619, 0.146, -2.323],
            [0.621, 0.244, -2.319],
            [0.614, 0.401, -2.30],
            [0.609, 0.432, -2.289],
        ]
    )
    grid([rudder, rudder + [0, 0, 0.282]], 7, side)
    grid([rudder, rudder - [0.013, 0, 0]], 6, rear)
    grid([bottom, bottom + [0, 0.007, 0.016]], 3, rear)
    grid([rudder - [0.013, 0, 0], rudder + [-0.013, 0, 0.282]], 7, (-1, 0, 0))
    if lod < 2:
        coarse = V(
            [
                [0.37, 0.446, -2.342],
                [0.423, 0.443, -2.355],
                [0.574, 0.449, -2.337],
                [0.718, 0.442, -2.297],
                [0.762, 0.423, -2.267],
            ]
        )
        stripe(coarse, up, 0.011, 6, rear)
        grid([coarse, coarse + [0, -0.015, 0.12]], 3, down)
    if hd:
        for i in range(2):
            for j in range(19):
                x = 0.181 + 0.031 * j + 0.0155 * (i % 2)
                center = V([x, 0.638 + 0.023 * i, -2.409 + 0.168 * x * x])
                ring = V([[0.0172 * sn(a), 0.0149 * cs(a), 0.005 * x * sn(a)] for a in np.linspace(0, 2 * pi, 7)])
                grid([center + ring, center + 0.82 * ring + [0, 0, 0.0014]], 6, rear)
        for x in [0.421, 0.743]:
            c = V([x, 0.456, -2.35 + 0.069 * (x - 0.4) / 0.32])
            ring = V([[0.014 * cs(t), 0.014 * sn(t), 0] for t in np.linspace(0, 2 * pi, 11)])
            grid([c + ring, c + 0.64 * ring + [0, 0, 0.001]], 2, rear)
            grid([c + 0.64 * ring, np.tile(c + [0, 0, 0.008], (len(ring), 1))], 3, rear)
        for j in range(3):
            for i in range(10):
                x = 0.423 + 0.031 * i + 0.015 * (j % 2)
                y = 0.355 + 0.023 * j
                center = V([x, y, -2.286 + 0.15 * (x - 0.422)])
                ring = V([[0.0177 * sn(a), 0.0149 * cs(a), 0.0027 * sn(a)] for a in np.linspace(0, 2 * pi, 7)])
                grid([center + ring, center + 0.845 * ring + [0, 0, 0.0014]], 7, rear)
        tube(shelf, 0.003, 2, up)
        tube(rudder, 0.003, 2, front)
    if hd:
        stripline = V([[-0.093, 0.259, -2.387], [0.093, 0.259, -2.387]])
        stripe(stripline, up, 0.003, 5, rear, False)
        tube(lip + [0, 0.001, -0.002], 0.0025, 6, up, 3)
        frame = V(
            [
                [0, 0.281, -2.39],
                [0.089, 0.281, -2.389],
                [0.114, 0.278, -2.388],
                [0.122, 0.27, -2.389],
                [0.115, 0.255, -2.388],
                [0.106, 0.247, -2.389],
                [0.084, 0.243, -2.389],
                [0.052, 0.243, -2.39],
                [0, 0.243, -2.39],
            ]
        )
        tube(frame, 0.0033, 6, front, 4)
        for x in [0.126, 0.302]:
            center = V([x, 0.467, -2.39])
            ring = V([[0.009 * cs(a), 0.009 * sn(a), 0] for a in np.linspace(0, 2 * pi, 10)])
            grid([center + ring, center + 0.577 * ring + [0, 0, 0.003]], 4, rear)
        for x in np.linspace(0.005, 0.089, 10):
            stripe([[x - 0.003, 0.263, -2.391], [x + 0.003, 0.263, -2.391]], up, 0.004, 4, rear)

    taillamps()
    exhaust()
    label("rear")


def pan():
    points = [
        (2.398, 0.449, 0.082),
        (2.255, 0.81, 0.084),
        (2.03, 0.941, 0.094),
        (1.779, 0.986, 0.099),
        (1.738, 0.675, 0.103),
        (1.071, 0.672, 0.105),
        (0.973, 0.977, 0.1),
        (0.67, 0.929, 0.096),
        (0.06, 0.824, 0.094),
        (-0.52, 0.894, 0.097),
        (-0.949, 0.948, 0.102),
        (-0.97, 0.699, 0.108),
        (-1.737, 0.678, 0.11),
        (-1.762, 0.918, 0.119),
        (-1.922, 0.935, 0.124),
        (-2.119, 0.895, 0.14),
        (-2.288, 0.601, 0.126),
        (-2.344, 0.288, 0.133),
    ]
    rows = V([[[0, y, z], [0.71 * w, y, z], [w, y + 0.005, z]] for z, w, y in points])
    grid(rows, 7, down)
    grid([rows[:, -1], rows[:, -1] + [0, 0.104, 0]], 3, side)
    if lod < 2:
        for x, lo, hi in [
            (0.138, -1.31, 1.141),
            (0.332, -0.719, 0.825),
            (0.338, -2.34, -1.184),
            (0.604, -2.317, -1.73),
            (0.77, -2.207, -1.764),
        ]:
            y = 0.095 if hi > 0 else 0.126
            p = V([[x, y, hi], [x - 0.005, y - 0.017, (hi + lo) * 0.5], [x + 0.02, y, lo]])
            grid([p, p + [0.008, 0, 0], p + [0.013, 0.044, 0]], 6, down)
        for c in [front_z, rear_z]:
            for sg in [1, -1]:
                tube([[0.404, 0.124, c + 0.174 * sg], [0.749, 0.233, c + 0.041 * sg]], 0.023, 4, up, 4)
        if hd:
            for x, z in [(0.2, 1.74), (0.39, 0.69), (0.455, -0.575)]:
                port = closepath(
                    [[x - 0.071, 0.092, z - 0.143], [x + 0.062, 0.092, z - 0.155], [x + 0.021, 0.092, z + 0.104]]
                )
                grid([port, lerp(port, port.mean(0), 0.081) - [0, 0.009, 0]], 6, down)
                grid([port - [0, 0.002, 0], np.tile(port.mean(0) - [0, 0.011, 0], (len(port), 1))], 3, down)
    label("pan")


if __name__ == "__main__":
    out.mkdir(parents=True, exist_ok=True)
    wheels.FINISHES = paint[:10]
    wheelcount = 0
    for rearward in (False, True):
        wheelcount += 2 * wheel(rearward, False)
        wheel(rearward, True)
    for lod in [1, 0, 2, 3]:
        hd = lod == 0
        body = Model()
        grid = body.grid
        glass = Model()
        last = 0
        shell()
        sidewalls()
        roof()
        nose()
        back()
        pan()
        if lod == 1:
            panes = glass.count()
            glass.save("glass", True, **save_opts)
        total = body.count() + panes + wheelcount
        if hd:
            assert total == 30000
        else:
            assert total <= 15000
        body.save(["body", "body.phone", "body.lod1", "body.lod2"][lod], **save_opts)
        print("Total", body.count() + panes + wheelcount)
