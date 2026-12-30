"""Build the Bio-Manta barchetta, in metres, with the nose along positive Z."""

import itertools
import json
import math
import struct
from pathlib import Path

import numpy as np
from veloce import Model, curved, down, front, glmat, lerp, rear, sample, side, unit, up
from veloce_wheels import Wheel, normal, point, vertex

out = Path(__file__).resolve().parents[2] / "src/client/assets/cars/biomanta"
colors = [
    ("Lagoon", "209db2", 0.66, 0.175),
    ("Rubber", "232529", 0.0, 0.68),
    ("Ice", "67ddeb", 0.84, 0.255),
    ("Obsidian", "0e131a", 0.24, 0.46),
    ("Titanium", "928e8b", 0.79, 0.33),
    ("Nickel", "d6dbe0", 0.92, 0.16),
    ("Tungsten", "414349", 0.72, 0.27),
    ("Carbon", "242930", 0.42, 0.405),
    ("Diamond", "ddfaff", 0.13, 0.12),
    ("Ion", "5ceeff", 0.19, 0.20),
    ("Ruby", "ff2717", 0.21, 0.16),
    ("Eclipse", "324557", 0.42, 0.105),
]
pi = math.pi
cs, sn = math.cos, math.sin
V = np.asarray


def finish(path, glass=False):
    data = path.read_bytes()
    offset = struct.unpack_from("<I", data, 12)[0] + 20
    doc = json.loads(data[20:offset])
    if glass:
        doc["materials"][0]["pbrMetallicRoughness"]["baseColorFactor"][3] = 0.46
    else:
        doc["asset"]["generator"] = "Ironflare Bio-Manta"
        doc["materials"] = [glmat(i, colors) for i in range(7)]
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += bytes([32]) * (-len(meta) % 4)
    rest = data[offset:]
    path.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 20 + len(meta) + len(rest), len(meta), b"JSON") + meta + rest
    )


def strip(path, axis, width, m, d, mirror=True):
    vec = V(axis) * V(width).reshape(-1, 1)
    grid([V(path) - vec, V(path) + vec], m, d, mirror)


def pipe(path, radius, m, k=5, axis=up, mirror=True, steps=1):
    p = V(path, float)
    if steps > 1:
        p = curved(p, steps)
        if np.ndim(radius):
            radius = curved(radius, steps)
    tang = unit(np.gradient(p, axis=0))
    a = unit(np.cross(tang, axis))
    b = np.cross(tang, a)
    r = np.broadcast_to(radius, (len(p),))[:, None]
    rows = [p + r * (a * cs(t) + b * sn(t)) for t in np.linspace(0, -2 * pi, k + 1)]
    grid(V(rows).transpose(1, 0, 2), m, None, mirror, join=True)


def panel(points, m, d, mirror=True, center=None):
    p = V(points)
    if center is None:
        center = p.mean(axis=0)
    p = np.vstack([p, p[0]])
    grid([p, np.tile(center, (len(p), 1))], m, d, mirror)


def rect(c, h, m, mirror=True):
    for i in range(3):
        for f in [-1, 1]:
            d = np.eye(3)[i] * f
            a, b = np.eye(3)[i - 1], np.eye(3)[i - 2]
            grid([[c + V(h) * (d + a * u + b * v) for u in [-1, 1]] for v in [-1, 1]], m, d, mirror)


def smooth(x, a, b):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def oval(x, y, z, w, h, number, rake=0, roll=0):
    return V(
        [
            (x + w * cs(a), y + h * sn(a) + roll * cs(a), z + w * rake * cs(a))
            for a in np.linspace(0, 2 * pi, number + 1)
        ]
    )


def stage(name):
    global last
    print(name, body.count() - last, end=" ")
    last = body.count()


class MantaWheel(Wheel):
    def build(self, far, is_rear):
        n = 16 if far else 40
        self.tyre(n)
        self.ring(6, n, (0.228, 0.112, -0.52, 0.50), (0.307, 0.135, 0.49, 0.95))
        self.ring(2, n, (0.239, 0.126, -0.08, 0.95), (0.247, 0.127, 0.12, 1))
        self.disc(3, n, 0.228, 0.056, 0.38, 0.75)
        if not far:
            self.ring(5, n, (0.294, 0.139, -0.1, 0.78), (0.303, 0.138, 0.64, 1))
            self.ring(3, n, (0.212, 0.060, -1.54, 0.24), (0.228, 0.112, -0.92, 0.68))
            self.brake(is_rear)
            self.ring(6, 18, (0.049, 0.139, 0.15, 0.98), (0.077, 0.115, 1.05, 0.54))
            self.ring(2, 18, (0.038, 0.141, -0.1, 0.7), (0.044, 0.14, 0.38, 1.0))
        self.disc(6, 12, 0.05, 0.139, 0.45, 0.9)
        for i in range(6):
            ang = i * pi / 3
            profile = [(-1, -0.024, -1.1, 0.30), (-0.73, 0, -0.3, 1), (0.73, 0, 0.3, 1), (1, -0.024, 1.1, 0.36)]
            rings = [(0.044, 0.027, 0.13), (0.183, 0.017, 0.124), (0.286, 0.027, 0.146)]
            if far:
                rings = rings[::2]
                profile = [(-1, 0, -0.25, 0.95), (1, 0, 0.25, 0.88)]

            def row(section, ang=ang, profile=profile):
                r, width, d = section
                return [
                    vertex(point(r, d + off, ang, v * width), normal(ang, 0, tw), lit)
                    for v, off, tw, lit in profile
                ]

            for q, (low, high) in enumerate(itertools.pairwise(rings)):
                a, b = row(low), row(high)
                for j in range(len(a) - 1):
                    self.face(6 if q == 0 else (3 if j == 1 else 5), a[j], a[j + 1], b[j + 1], b[j])
            if not far:
                for sign in [-1, 1]:

                    def tip(r, w, d, ang=ang, sign=sign):
                        return vertex(point(r, d, ang, w * sign), (-1, 0, 0), 0.94)

                    edge = [
                        tip(0.19, 0.013, 0.127),
                        tip(0.19, 0.017, 0.127),
                        tip(0.28, 0.02, 0.148),
                        tip(0.28, 0.015, 0.148),
                    ]
                    self.face(5, *(edge if sign == 1 else edge[::-1]))
        if is_rear:
            for material, faces in self.faces.items():
                self.faces[material] = [
                    tuple(
                        ((p[0] * 1.09, p[1], p[2]), tuple(unit(V(norm) / [1.09, 1, 1])), uv, c)
                        for p, norm, uv, c in face
                    )
                    for face in faces
                ]

    def export(self, name):
        path = out / (name + ".glb")
        self.write(path, 270 if ".far" in name else 1120)
        finish(path)
        return sum(len(f) for f in self.faces.values())


# Station, shoulder width, upper spine, fender crown and break line.
sections = [
    (-2.33, 0.991, 0.661, 0.757, 0.642),
    (-2.22, 1.022, 0.703, 0.819, 0.687),
    (-1.993, 1.036, 0.780, 0.908, 0.724),
    (-1.785, 1.04, 0.818, 0.939, 0.793),
    (-1.585, 1.039, 0.847, 0.954, 0.817),
    (-1.374, 1.033, 0.871, 0.947, 0.794),
    (-1.177, 1.014, 0.889, 0.925, 0.705),
    (-0.95, 0.979, 0.908, 0.912, 0.648),
    (-0.66, 0.926, 0.931, 0.883, 0.627),
    (-0.474, 0.91, 0.924, 0.861, 0.72),
    (-0.22, 0.873, 0.862, 0.845, 0.758),
    (0.12, 0.835, 0.849, 0.831, 0.742),
    (0.385, 0.872, 0.838, 0.810, 0.788),
    (0.56, 0.913, 0.823, 0.805, 0.771),
    (0.795, 0.963, 0.809, 0.813, 0.728),
    (0.967, 1.007, 0.804, 0.849, 0.693),
    (1.18, 1.022, 0.792, 0.892, 0.768),
    (1.375, 1.025, 0.761, 0.901, 0.806),
    (1.585, 1.019, 0.702, 0.876, 0.765),
    (1.783, 1.003, 0.632, 0.825, 0.603),
    (1.98, 0.996, 0.546, 0.762, 0.555),
    (2.175, 0.976, 0.441, 0.695, 0.51),
    (2.33, 0.94, 0.351, 0.599, 0.458),
]
FR, RR = 1.375, -1.585
R = 0.409


def edge(z, x):
    return z - 0.488 * x * x * max(0, (z - 1.784) / 0.546) + 0.332 * x * x * max(0, (-z - 1.994) / 0.336)


def surface(z, u, s):
    w, c, h, e = s
    x = w * u
    rise = smooth(u, 0.30, 0.814)
    y = c * (1 - rise) + h * rise
    y += 0.011 * (1 - u * u) * math.exp(-(((u - 0.065) / 0.058) ** 2))
    y -= 0.058 * math.exp(-(((u - 0.54) / 0.131) ** 2)) * smooth(z, 0.46, 1.25) * smooth(z, 2.32, 1.55)
    y += 0.019 * math.exp(-(((u - 0.73) / 0.085) ** 2)) * smooth(z, -0.28, -1.25)
    if u > 0.81:
        y = h + (e - h) * (1 - math.sqrt(max(0, 1 - ((u - 0.81) / 0.19) ** 2)))
    return (x, y, edge(z, x))


def shell():
    arcsteps = (24, 13, 9, 6)[level]
    coords = []
    for center in [RR, FR]:
        coords.extend(center - R * cs(a) for a in np.linspace(0, pi, arcsteps + 1))
    for a, b, n in [
        (-2.33, RR - R, 5),
        (RR + R, -0.49, 7),
        (-0.49, 0.56, 10),
        (0.56, FR - R, 5),
        (FR + R, 2.33, 8),
    ]:
        coords.extend(np.linspace(a, b, max(2, round(n * quality) + 1)))
    coords = sorted({round(x, 7) for x in coords})
    top = []
    shoulders = []
    for z in coords:
        s = sample(sections, z)
        limit = 0.583 + 0.031 * cs((z - 0.01) * 3.33)
        rows = []
        for u in [
            *np.linspace(0, limit / s[0], n_inner + 1),
            *np.linspace(limit / s[0], 0.81, n_outer + 1)[1:],
            *(0.81 + 0.19 * np.sin(np.linspace(0, pi / 2, n_lip + 1)[1:])),
        ]:
            rows.append(surface(z, u, s))
        top.append(rows)
        shoulders.append(rows[-1])
    grid(top, 0, up, skip=lambda i, j: j < n_inner and -0.49 < 0.5 * (coords[i] + coords[i + 1]) < 0.56)

    def margin(z):
        gap = min(abs(z - FR), abs(z - RR))
        return 0.366 + math.sqrt(max(0, R * R - gap * gap))

    flank = []
    for z, p in zip(coords, shoulders):
        x, y, v = p
        if RR + R <= z <= FR - R:
            end = sample(
                [
                    (-1.176, 0.366),
                    (-1.075, 0.226),
                    (-0.94, 0.236),
                    (-0.72, 0.415),
                    (-0.37, 0.624),
                    (-0.04, 0.698),
                    (0.29, 0.733),
                    (0.55, 0.738),
                    (0.84, 0.618),
                    (0.966, 0.366),
                ],
                z,
            )[0]
        else:
            end = margin(z)
        if z > FR + R:
            end = 0.366 + 0.041 * smooth(z, FR + R, 2.33)
        if z < RR - R:
            end = 0.366 - 0.123 * smooth(z, RR - R, -2.33)
        y = max(y, end + 0.012)
        path = [p, (x + 0.002, 0.65 * y + 0.35 * end, v), (x - 0.008, end + 0.012, v), (x - 0.023, end, v)]
        if level > 1:
            path = path[::3]
        flank.append(path)
    grid(flank, 0, side)
    for center in [RR, FR]:
        cen = [V(row[-1]) for row, zz in zip(flank, coords) if abs(zz - center) < R + 0.0001]
        trim = V(cen)
        grid([trim, trim - [0.025, 0.003, 0]], 6, down)
        lip = trim.copy()
        lip[:, 0] = 0.674
        grid([trim - [0.025, 0.003, 0], lip], 3, down)
        inner = lip.copy()
        inner[:, 1] = 0.175
        grid([lip, inner], 3, side)
    for ahead in (True, False):
        rows = []
        for row, z in zip(flank, coords):
            if (ahead and z < FR + R - 0.0001) or (not ahead and z > RR - R + 0.0001):
                continue
            x, y, v = row[-1]
            if ahead:
                t = (z - FR - R) / 0.546
                xb = 0.982 - 0.134 * t**2
                vb = 1.784 + 0.301 * t
                yb = 0.145 + 0.016 * t
                rake = 0.022
            else:
                t = (RR - R - z) / 0.336
                xb = 0.987 - 0.09 * t
                vb = -1.994 - 0.115 * t
                yb = 0.135 + 0.101 * t * t
                rake = -0.018
            m = V([xb, yb, vb])
            q = lerp(row[-1], m, 0.43) + [0.022, 0, rake * t]
            rows.append([row[-1], q, lerp(q, m, 0.86) + [0.003, 0, 0], m, m + [-0.101, 0.002, -rake]])
        grid(rows, 0, side)
        a = V(rows[-1 if ahead else 0])
        if ahead:
            outline = V(
                [
                    (0.940, 0.449, 1.909),
                    (0.935, 0.312, 1.957),
                    (0.875, 0.18, 2.055),
                    (0.841, 0.155, 2.08),
                    (0.743, 0.154, 2.073),
                ]
            )
            grid([a, outline, outline - [0.032, 0.008, 0.011]], 0, front)
        else:
            outline = V(
                [
                    (0.985, 0.32, -2.01),
                    (0.968, 0.302, -2.031),
                    (0.946, 0.251, -2.067),
                    (0.889, 0.226, -2.098),
                    (0.783, 0.221, -2.126),
                ]
            )
            grid([a, outline, outline - [0.133, 0.02, 0.043]], 0, rear)
        b = V(rows[0 if ahead else -1])
        grid([b, b * [0, 1, 1] + [0.678, 0, 0]], 3, rear if ahead else front)
    stage("shell")
    sidecurve = V([row[-1] for row, z in zip(flank, coords) if RR + R - 0.0001 <= z <= FR - R + 0.0001])
    rows = []
    for a in sidecurve:
        x, y, z = a
        w = sample([(-1.176, 0.956), (-0.72, 0.905), (0.02, 0.827), (0.55, 0.902), (0.966, 0.982)], z)[0]
        edge = 0.17 + 0.04 * smooth(z, -0.35, -0.9)
        outer = w - 0.113 + 0.117 * smooth(z, 0.43, 0.953) + 0.063 * smooth(z, -0.54, -1.12)
        rows.append(
            [
                a,
                (x - 0.042, y - 0.014, z),
                (outer, 0.67 * y + 0.33 * edge, z),
                (outer - 0.012, 0.32 * y + 0.68 * edge, z),
                (w - 0.07, edge, z),
                (w, 0.137, z),
                (w - 0.023, 0.105, z),
            ]
        )
    grid(rows, 7, side)
    grid([sidecurve, sidecurve + [0, -0.012, 0]], 3, side)
    for z, sign in [(FR - R, 1), (RR + R, -1)]:
        w = sample(sections, z)[0]
        grid([[(x, y, z) for y in (0.105, 0.366)] for x in (0.675, w - 0.029)], 3, (0, 0, sign))
    stage("haunches")


def sides():
    # Swept lower spear and return on the forward sill.
    def blade(keys, m=0, puff=0.042):
        rows = []
        for z, x, lo, hi in curved(keys, steps):
            rows.append(
                [
                    (x - 0.075, lo + 0.014, z),
                    (x, lo, z),
                    (x + puff, (hi + 2 * lo) / 3, z),
                    (x + puff * 0.7, (2 * hi + lo) / 3, z),
                    (x - 0.004, hi, z),
                    (x - 0.094, hi - 0.015, z),
                ]
            )
        grid(rows, m, side)

    blade(
        [
            (0.966, 0.96, 0.132, 0.549),
            (0.853, 0.966, 0.137, 0.544),
            (0.739, 0.957, 0.140, 0.519),
            (0.59, 0.93, 0.15, 0.393),
            (0.471, 0.912, 0.175, 0.282),
            (0.397, 0.879, 0.21, 0.223),
        ]
    )
    blade(
        [
            (0.966, 0.97, 0.569, 0.705),
            (0.788, 0.952, 0.61, 0.748),
            (0.58, 0.902, 0.655, 0.753),
            (0.413, 0.864, 0.699, 0.716),
        ],
        puff=0.029,
    )
    trim = curved(
        [
            (0.973, 0.146, 0.973),
            (0.967, 0.127, 0.648),
            (0.933, 0.119, 0.384),
            (0.872, 0.12, 0.014),
            (0.927, 0.158, -0.501),
            (0.982, 0.212, -0.94),
            (0.996, 0.245, -1.176),
        ],
        steps,
    )
    grid([trim + [0, 0.04, 0], trim, trim - [0.029, 0.024, 0], trim * [0.68, 0, 1] + [0, 0.092, 0]], 7, side)
    wind = curved(
        [
            (0.878, 0.147, 0.342),
            (0.848, 0.179, 0.11),
            (0.835, 0.208, -0.119),
            (0.833, 0.237, -0.446),
            (0.863, 0.293, -0.686),
            (0.898, 0.33, -0.801),
        ],
        steps,
    )
    grid([wind - [0.101, 0.004, 0], wind, wind + [0.002, 0.017, 0], wind + [-0.043, 0.037, 0]], 6, side)
    if level < 2:
        pipe(curved([(0.995, 0.56, 0.959), (0.962, 0.563, 0.832), (0.931, 0.57, 0.695)], steps), 0.005, 5, 4)
    stage("blades")


def cockpit():
    # The cockpit is an actual opening between the cowl and the twin nacelles.
    cockpitwall = []
    for z in np.linspace(-0.49, 0.56, max(2, round(10 * quality) + 1)):
        s = sample(sections, z)
        x = 0.583 + 0.031 * cs((z - 0.01) * 3.33)
        q = surface(z, x / s[0], s)
        cockpitwall.append(
            [
                q,
                (x - 0.013, q[1] + 0.001, z),
                (x - 0.037, q[1] - 0.048, z),
                (x - 0.055, 0.51, z),
                (x - 0.12, 0.229, z),
            ]
        )
    grid(cockpitwall, 3, (-1, 0, 0))
    for z, d in [(-0.49, front), (0.56, rear)]:
        s = sample(sections, z)
        x = 0.583 + 0.031 * cs((z - 0.01) * 3.33)
        p = [surface(z, u, s) for u in np.linspace(0, x / s[0], n_inner + 1)]
        grid([p, [(t[0], 0.18, z) for t in p]], 3, d)
    grid([[(x, 0.225, z) for x in (0, 0.562)] for z in (-0.5, 0.57)], 3, up)
    # Raked wraparound flyscreen.
    windshield = []
    for a in np.linspace(0, pi / 2, 19):
        x = 0.606 * sn(a)
        z = 0.404 + 0.82 * cs(a)
        s = sample(sections, z)
        y = surface(z, x / s[0], s)[1]
        windshield.append(
            [
                (x, y - 0.008, z),
                (x * 0.99, 0.48 * y + 0.52 * (0.979 - 0.132 * sn(a) ** 2), z - 0.168 * cs(a) - 0.023),
                (x * 0.977, 0.981 - 0.143 * sn(a) ** 2, z - 0.346 * cs(a) - 0.039),
            ]
        )
    pane = V(windshield)
    glass.grid(pane, 11, (0, 1, 1))
    cowl = []
    for row in pane:
        x, y, z = row[0]
        line = []
        for t in np.linspace(0, 1, 5 if level == 0 else 3):
            u = 0.555 + (z - 0.555) * t
            s = sample(sections, u)
            line.append((x, surface(u, x / s[0], s)[1] + 0.009, u))
        cowl.append(line)
    grid(cowl, 7, up)
    pipe(pane[:, 0] + [0, 0.008, 0], 0.019, 3, 6 if level == 0 else 3)
    pipe(pane[:, -1], 0.008, 6, 5 if level == 0 else 3)
    pipe(pane[-1], 0.011, 7, 4, side)
    dash = []
    for x in np.linspace(0, 0.567, 8 if level < 2 else 4):
        crest = 0.75 + 0.044 * math.exp(-(((x - 0.288) / 0.124) ** 2))
        dash.append(
            [(x, 0.48, 0.532), (x, 0.694, 0.454), (x, crest, 0.438), (x, crest + 0.013, 0.53), (x, 0.81, 0.591)]
        )
    grid(dash, 7, rear)
    grid(
        [
            [(x, y, z) for x in (0, w)]
            for y, z, w in [
                (0.474, -0.51, 0.058),
                (0.426, -0.344, 0.063),
                (0.411, 0.13, 0.058),
                (0.53, 0.319, 0.079),
                (0.777, 0.508, 0.091),
            ]
        ],
        6,
        up,
    )
    grid(
        [
            [(w, y, z), (w, 0.221, z)]
            for y, z, w in [
                (0.474, -0.51, 0.058),
                (0.426, -0.344, 0.063),
                (0.411, 0.13, 0.058),
                (0.53, 0.319, 0.079),
                (0.777, 0.508, 0.091),
            ]
        ],
        7,
        side,
    )
    head = [
        (0.21, 0.233, 0.304, 0.014),
        (0.12, 0.241, 0.322, 0.034),
        (-0.094, 0.22, 0.301, 0.041),
        (-0.21, 0.211, 0.326, 0.053),
        (-0.243, 0.226, 0.435, 0.047),
        (-0.29, 0.222, 0.586, 0.051),
        (-0.323, 0.234, 0.737, 0.054),
        (-0.341, 0.214, 0.827, 0.037),
        (-0.357, 0.148, 0.918, 0.043),
        (-0.376, 0.117, 1.018, 0.031),
        (-0.39, 0.099, 1.056, 0.001),
    ]
    rows = []
    for z, width, y, pad in curved(head, min(steps, 2)):
        row = []
        for u in np.linspace(-1, 1, [13, 9, 7, 5][level]):
            bol = abs(u) ** 3 * pad
            seat = smooth(y, 0.32, 0.54)
            row.append((0.289 + u * width, y + bol * (1 - seat), z + bol * seat))
        rows.append(row)
    seat = V(rows)
    grid(rows, 1, (0, 1, 1))
    for a in [0, -1]:
        p = seat[:, a]
        outwards = 1 if a else -1
        flank = p + [outwards * 0.012, -0.024, -0.041]
        grid([p, flank, flank + [-outwards * 0.061, -0.046, -0.056]], 7, (outwards, 0, 0))
        if level < 2:
            pipe(p, 0.007, 6, 4, side)
    grid([seat[:, 0] + [0, -0.043, -0.05], seat[:, -1] + [0, -0.043, -0.05]], 3, rear)
    for a in [-1, 1]:
        hoop = curved(
            [
                (0.289 + a * 0.193, 0.792, -0.438),
                (0.289 + a * 0.153, 0.977, -0.449),
                (0.289 + a * 0.098, 1.104, -0.466),
                (0.289 + a * 0.047, 1.127, -0.466),
                (0.289, 1.129, -0.466),
            ],
            steps,
        )
        pipe(hoop, 0.029, 7, [8, 6, 5, 4][level], front)
        if level == 0:
            pipe(hoop + [0, 0.012, 0.023], 0.004, 4, 4, front)
    if level < 2:
        for y, z, width in [
            (0.47, -0.244, 0.133),
            (0.558, -0.27, 0.153),
            (0.645, -0.29, 0.145),
            (0.731, -0.312, 0.153),
        ]:
            grid(
                [
                    [(0.289 + width * u, y + dy, z - 0.005 + 0.021 * u * u) for u in [-1, 0, 1]]
                    for dy in [-0.003, 0.003]
                ],
                3,
                front,
            )
        for off in [-0.106, 0.106]:
            pip = V(
                [
                    (0.289 + off * 0.6, 0.744, -0.309),
                    (0.289 + off, 0.785, -0.31),
                    (0.289 + off * 1.17, 0.831, -0.322),
                    (0.289 + off * 0.63, 0.809, -0.315),
                ]
            )
            panel(pip, 3, front)
            pipe(np.vstack([pip, pip[0]]), 0.005, 6, 4, front)
        rect([0.297, 0.653, 0.444], [0.119, 0.042, 0.018], 3)
        strip([(0.2, 0.664, 0.423), (0.297, 0.672, 0.423), (0.39, 0.664, 0.423)], up, 0.003, 9, rear)
        rect([0.29, 0.647, 0.388], [0.023, 0.022, 0.075], 3, False)
        for z in [0.14, 0.19, 0.24]:
            rect([0.026, 0.428 + 1.0 * (z - 0.137), z], [0.015, 0.012, 0.015], 4)
    steering = V(
        [
            (0.29 + 0.135 * sn(a), 0.663 + 0.115 * cs(a), 0.332 + 0.035 * cs(a))
            for a in np.linspace(0, 2 * pi, [29, 21, 13, 9][level])
        ]
    )
    pipe(steering, 0.015, 1, 6 if level == 0 else 4, front, False)
    for a in [-1, 1]:
        strip([(0.29, 0.659, 0.323), (0.29 + a * 0.118, 0.677, 0.336)], up, [0.029, 0.009], 6, rear, False)
    rect([0.29, 0.656, 0.325], [0.043, 0.032, 0.018], 3, False)
    panel(
        [(0.29, 0.635, 0.304), (0.269, 0.665, 0.304), (0.29, 0.677, 0.304), (0.311, 0.665, 0.304)], 2, rear, False
    )
    stage("cabin")


def deck():
    # Twin streamliners terminate ahead of the continuous tail wing.
    fairing = []
    profile = [
        (-0.473, 0.295, 0.19, 1.12),
        (-0.517, 0.294, 0.228, 1.15),
        (-0.575, 0.302, 0.234, 1.159),
        (-0.733, 0.311, 0.237, 1.143),
        (-1.036, 0.335, 0.217, 1.087),
        (-1.36, 0.352, 0.193, 1.001),
        (-1.681, 0.364, 0.146, 0.904),
        (-1.987, 0.402, 0.052, 0.773),
    ]
    for z, x, w, h in curved(profile, steps):
        base = sample(sections, z)[1] - 0.044
        fairing.append(
            [
                (x + w * sn(a), base + (h - base) * cs(a) ** 1.12, z)
                for a in np.linspace(-pi / 2, pi / 2, [17, 11, 7, 5][level])
            ]
        )
    grid(fairing, 0, up)
    panel(fairing[0], 3, front)
    grid([fairing[0], V(fairing[0]) * [0.873, 0.832, 1] + [0.037, 0.117, 0.003]], 7, front)
    profile = V(profile[::-1])
    port = []
    for a in np.linspace(0, 2 * pi, 21 if level == 0 else 13):
        x = 0.318 + 0.065 * cs(a)
        z = -0.903 + 0.133 * sn(a)
        mid, w, h = sample(profile, z)
        base = sample(sections, z)[1] - 0.044
        y = base + (h - base) * (1 - ((x - mid) / w) ** 2) ** 0.56
        port.append((x, y + 0.008, z))
    port = V(port)
    panel(port, 3, up, center=(0.318, 1.132, -0.903))
    if level < 2:
        pipe(port, 0.006, 6, 5 if level == 0 else 4, up)
    ridge = []
    for z, r in [(-0.704, 0.053), (-0.824, 0.1), (-1.22, 0.153), (-1.51, 0.175), (-1.90, 0.137), (-2.221, 0.161)]:
        c = sample(sections, z)[1]
        ridge.append([(0, c + 0.017, z), (0.73 * r, c + 0.025, z), (r, c + 0.018, z), (r + 0.012, c - 0.003, z)])
    grid(ridge, 7, up)
    if level < 2:
        for z in np.linspace(-1.891, -0.959, 11 if level == 0 else 6):
            c = sample(sections, z)[1]
            grid(
                [
                    [(x, c + y, z + v) for x in (0, 0.115)]
                    for y, v in [(0.022, -0.022), (0.043, 0.012), (0.036, 0.023)]
                ],
                6,
                up,
            )
    for rearward in [True, False]:
        path = (
            [
                (-2.068, 0.582, 0.017),
                (-1.98, 0.574, 0.061),
                (-1.822, 0.562, 0.099),
                (-1.651, 0.558, 0.095),
                (-1.51, 0.551, 0.063),
                (-1.472, 0.559, 0.012),
            ]
            if rearward
            else [
                (1.163, 0.578, 0.013),
                (1.228, 0.555, 0.064),
                (1.397, 0.54, 0.073),
                (1.56, 0.491, 0.06),
                (1.649, 0.451, 0.031),
                (1.666, 0.438, 0.006),
            ]
        )
        cut = []
        for z, x, w in curved(path, steps):
            sub = []
            s = sample(sections, z)
            for i in range(5):
                xx = x + w * (i - 2) / 2
                q = V(surface(z, xx / s[0], s))
                sub.append(q + [0, 0.011, 0])
            cut.append(sub)
        grid(cut, 3, up)
        if level < 2:
            v = V(cut)
            pipe(v[:, -1] + [0, 0.004, 0], 0.008, 6, 4)
            pipe(v[:, 0] + [0, 0.004, 0], 0.008, 3, 4)
            for row in v[2:-1:2]:
                strip(row + [0, 0.003, 0], front, 0.006, 6, up)
    stage("deck")


def aperture(line, point, m, direction, detail=1, recess=0.014):
    lip = V([point(x, y) for x, y in curved(line, detail)])
    base = lip - V(direction) * recess
    grid([lip, base], 6, direction)
    panel(base, m, direction)
    return lip


def frontwork():
    def at(x, y):
        return V((x, y, edge(2.33, x) + 0.009))

    s = sample(sections, 2.33)
    leading = []
    for x in np.linspace(0, s[0], count + 1):
        p = surface(2.33, x / s[0], s)
        low = sample([(0, 0.276), (0.285, 0.293), (0.498, 0.336), (0.79, 0.424), (0.91, 0.42), (0.94, 0.39)], x)[0]
        leading.append(
            [
                p,
                at(x, p[1] - 0.019),
                at(x, low + 0.018),
                at(x, low) - [0, 0, 0.025],
                at(x, low - 0.012) - [0, 0, 0.119],
            ]
        )
    grid(leading, 0, front)
    grille = curved(
        [
            (0, 0.32),
            (0.128, 0.332),
            (0.216, 0.342),
            (0.351, 0.355),
            (0.522, 0.396),
            (0.817, 0.447),
            (0.932, 0.391),
            (0.955, 0.199),
        ],
        steps,
    )
    grid([[at(x, y) - [0, 0, 0.117], at(x, 0.13) - [0, 0, 0.135]] for x, y in grille], 3, front)
    splitter = curved(
        [
            (0, 0.132, 2.306),
            (0.124, 0.121, 2.309),
            (0.226, 0.102, 2.375),
            (0.41, 0.098, 2.357),
            (0.766, 0.098, 2.181),
            (0.934, 0.106, 2.044),
            (1.003, 0.119, 1.887),
            (1.009, 0.134, 1.785),
        ],
        steps,
    )
    grid(
        [
            splitter * [1, 0.84, 1] - [0, 0, 0.012],
            splitter,
            splitter + [0, 0.017, -0.014],
            [(x, 0.135, max(1.784, z - 0.275)) for x, y, z in splitter],
        ],
        7,
        (0, 1, 1),
    )
    air = curved(
        [
            (0.272, 0.292, 2.223),
            (0.19, 0.264, 2.228),
            (0.134, 0.183, 2.28),
            (0.196, 0.125, 2.332),
            (0.268, 0.109, 2.366),
            (0.417, 0.106, 2.349),
        ],
        steps,
    )
    grid([air, air + [0.026, 0.007, -0.119], air + [0.126, 0.029, -0.496]], 7, front)
    pipe(air, 0.006, 4 if level < 2 else 6, 4, front)
    blades = curved(
        [
            (0.39, 0.154, 2.275),
            (0.607, 0.158, 2.174),
            (0.786, 0.167, 2.099),
            (0.848, 0.181, 2.082),
            (0.866, 0.244, 2.032),
            (0.902, 0.347, 1.966),
            (0.917, 0.408, 1.899),
        ],
        steps,
    )
    lower = curved(
        [
            (0.397, 0.138, 2.241),
            (0.603, 0.134, 2.137),
            (0.799, 0.126, 2.01),
            (0.913, 0.134, 1.978),
            (0.957, 0.191, 1.945),
            (0.965, 0.303, 1.92),
            (0.94, 0.43, 1.91),
        ],
        steps,
    )
    grid(
        [
            blades - [0.019, 0.001, 0.116],
            blades,
            lerp(blades, lower, 0.4) + [0, 0, 0.007],
            lower,
            lower - [0, 0, 0.039],
        ],
        0,
        (0.45, 0.15, 1),
    )
    vane = curved(
        [(0.996, 0.134, 1.785), (1.014, 0.125, 1.865), (0.987, 0.124, 1.98), (0.922, 0.115, 2.039)], steps
    )
    h = np.linspace(0, 1, len(vane))
    grid(
        [
            vane - [0.055, 0.006, 0],
            vane,
            vane + np.column_stack([h * -0.011, 0.092 * (1 - h) ** 2 + 0.016, h * 0.004]),
        ],
        7,
        (1, 0.3, 0),
    )
    eye = [
        (0.457, 0.354),
        (0.54, 0.402),
        (0.74, 0.499),
        (0.846, 0.571),
        (0.902, 0.571),
        (0.884, 0.468),
        (0.772, 0.445),
        (0.566, 0.371),
        (0.457, 0.354),
    ]

    # Projector buckets follow the swept nose, with a fork of two light guides.
    def lens(x, y):
        return at(x, y) + [0, 0, 0.036]

    edgepath = aperture(eye, lens, 3, front, steps, 0.008)
    pipe(edgepath, 0.008, 6, 5, front)
    for path, t in [
        ([(0.472, 0.36), (0.579, 0.386), (0.771, 0.441), (0.884, 0.502)], 0.011),
        ([(0.779, 0.448), (0.825, 0.492), (0.881, 0.521)], 0.006),
    ]:
        pipe([lens(x, y) + [0, 0, 0.009] for x, y in path], t, 8, 6 if level < 2 else 4, front, steps=steps)
    if level < 2:
        for x, y, r in [(0.738, 0.486, 0.045), (0.862, 0.546, 0.023)]:
            p = oval(x, y, lens(x, y)[2] + 0.01, r, 0.012, 12, -0.85, r * 0.58)
            panel(p, 6, front)
            pipe(p, 0.003, 5, 4, front)
        for v in range(3):
            r = curved(
                [
                    (0.409, 0.176 + 0.033 * v, 2.153),
                    (0.635, 0.197 + 0.037 * v, 2.01),
                    (0.811, 0.229 + 0.035 * v, 1.911),
                ],
                steps,
            )
            strip(r, up, 0.005, 6, front)
    for q in [0.066, 0.095]:
        x = 0.305 + q
        panel([at(x, 0.296), at(x + 0.065, 0.304), at(x + 0.029, 0.268)], 7, front)
    badge = [(0, 0.393, 2.296), (0.032, 0.389, 2.291), (0, 0.365, 2.327)]
    panel(badge, 5, (0, 1, 1))
    pipe([(0, 0.393, 2.296), (0.03, 0.389, 2.291), (0, 0.365, 2.327)], 0.003, 4, 4, side)
    stage("face")


def aft():
    def at(x, y):
        return V((x, y, edge(-2.33, x) - 0.005))

    s = sample(sections, -2.33)
    rows = []
    for x in np.linspace(0, s[0], count + 1):
        p = surface(-2.33, x / s[0], s)
        low = sample(
            [(0, 0.463), (0.357, 0.457), (0.478, 0.43), (0.636, 0.348), (0.831, 0.314), (0.991, 0.221)], x
        )[0]
        rows.append(
            [
                p,
                at(x, p[1] - 0.015),
                at(x, 0.607),
                at(x, 0.577) + [0, 0, 0.018],
                at(x, low + 0.032) + [0, 0, 0.028],
                at(x, low) + [0, 0, 0.074],
                at(x, low - 0.087) + [0, 0, 0.179],
            ]
        )
    grid(rows, 0, rear)
    apron = V([row[-2] for row in rows])
    grid([apron, apron + [0, -0.078, -0.012], [(x, 0.13, z + 0.031) for x, y, z in apron]], 7, rear)
    # Full-width rear aero bridge and the recessed transverse light ribbon.
    wing = []
    for x in np.linspace(0, 0.91, count + 1):
        y = 0.958 - 0.075 * smooth(x, 0.1, 0.818) - 0.117 * smooth(x, 0.72, 0.918)
        z = -2.351 + 0.367 * x * x
        wing.append(
            [
                (x, y - 0.027, z + 0.19),
                (x, y + 0.002, z + 0.121),
                (x, y, z + 0.041),
                (x, y - 0.014, z),
                (x, y - 0.031, z + 0.004),
                (x, y - 0.048, z + 0.143),
                (x, y - 0.027, z + 0.19),
            ]
        )
    grid(V(wing)[:, :4], 0, up)
    grid(V(wing)[:, 3:], 7, down)
    panel(wing[-1], 6, side)
    for x in [0.331]:
        z = -2.276 + 0.305 * x * x
        pipe(
            [(x, 0.645, z + 0.02), (x, 0.776, z + 0.004), (x, 0.943, z)],
            [0.022, 0.014, 0.022],
            6,
            8 if level < 2 else 4,
            side,
        )

    def eye(x, y):
        return at(x, y) - [0, 0, 0.012]

    lamp = []
    for x, y1, y2 in curved(
        [
            (0, 0.599, 0.65),
            (0.343, 0.593, 0.655),
            (0.519, 0.568, 0.704),
            (0.721, 0.588, 0.743),
            (0.848, 0.602, 0.744),
            (0.895, 0.62, 0.71),
            (0.918, 0.659, 0.671),
        ],
        steps,
    ):
        lamp.append(
            [eye(x, y2) + [0, 0, 0.043], eye(x, y2), eye(x, (y1 + y2) * 0.5), eye(x, y1), eye(x, y1) + [0, 0, 0.05]]
        )
    grid(lamp, 3, rear)
    for guides, m, r in [
        (
            [
                (0, 0.626),
                (0.357, 0.627),
                (0.56, 0.636),
                (0.793, 0.653),
                (0.884, 0.662),
                (0.865, 0.7),
                (0.769, 0.717),
            ],
            10,
            0.0095,
        ),
        ([(0.485, 0.614), (0.561, 0.588), (0.694, 0.598), (0.846, 0.62), (0.888, 0.643)], 9, 0.007),
    ]:
        trace = [eye(x, y) - [0, 0, 0.019] for x, y in guides]
        pipe(trace, r * 1.75, 6, 5, rear, steps=steps)
        pipe(V(trace) - [0, 0, 0.012], r, m, 7 if level < 2 else 4, rear, steps=steps)
    vent = [
        (0.645, 0.496),
        (0.698, 0.531),
        (0.883, 0.579),
        (0.878, 0.473),
        (0.84, 0.427),
        (0.758, 0.412),
        (0.645, 0.496),
    ]
    aperture(vent, lambda x, y: at(x, y) - [0, 0, 0.019], 3, rear, steps, 0.015)
    for y in [0.457, 0.486]:
        strip([at(0.717, y) - [0, 0, 0.025], at(0.852, y) - [0, 0, 0.025]], up, 0.006, 6, rear)
    # Carbon diffuser tunnels, cut-through rhombus exhausts, and vertical strakes.
    rearline = curved(
        [
            (0, 0.456, -2.306),
            (0.256, 0.447, -2.288),
            (0.448, 0.435, -2.234),
            (0.55, 0.375, -2.21),
            (0.66, 0.315, -2.171),
            (0.738, 0.184, -2.151),
            (0.836, 0.165, -2.125),
            (0.95, 0.209, -2.024),
        ],
        steps,
    )
    grid(
        [
            rearline,
            rearline + [0, -0.026, -0.013],
            [(x, 0.125 + 0.05 * smooth(x, 0.43, 0.88), z + 0.084) for x, y, z in rearline],
            [(x, 0.096, -1.99) for x, y, z in rearline],
        ],
        7,
        rear,
    )
    for x in [0.209, 0.431, 0.734]:
        grid(
            [
                [(x + dx, y, z) for dx in [-0.008, 0.008]]
                for y, z in [(0.352, -2.145), (0.304, -2.248), (0.102, -2.272), (0.102, -1.99)]
            ],
            6,
            rear,
        )
        for sign in [1, -1]:
            panel(
                [
                    (x + sign * 0.008, y, z)
                    for y, z in [(0.335, -2.14), (0.304, -2.25), (0.1, -2.272), (0.1, -1.948)]
                ],
                7,
                (sign, 0, 0),
            )
    tips = [
        (0.285, 0.459),
        (0.429, 0.45),
        (0.483, 0.425),
        (0.471, 0.4),
        (0.328, 0.399),
        (0.286, 0.447),
        (0.285, 0.459),
    ]
    p = V([(x, y, -2.279 + 0.31 * (x - 0.397)) for x, y in curved(tips, steps)])
    c = V([0.397, 0.426, -2.279])
    q = lerp(c, p, 0.814)
    grid([p + [0, 0, 0.061], p, p + [0, 0, -0.009], q + [0, 0, -0.01]], 4, rear)
    panel(q, 3, rear)
    if level < 2:
        pipe(p, 0.004, 6, 5, rear)
    bridge = curved(
        [
            (0, 0.375, -2.307),
            (0.163, 0.373, -2.297),
            (0.208, 0.36, -2.274),
            (0.276, 0.347, -2.267),
            (0.45, 0.339, -2.234),
            (0.56, 0.317, -2.215),
            (0.687, 0.222, -2.168),
            (0.727, 0.142, -2.16),
        ],
        steps,
    )
    grid([bridge, bridge + [0, -0.016, -0.004], bridge + [0, -0.036, 0.017]], 6, rear)
    inlet = V([(0, 0.283, -2.305), (0.19, 0.285, -2.282), (0.149, 0.212, -2.28), (0, 0.209, -2.296)])
    panel(inlet, 3, rear)
    pipe(inlet, 0.009, 6, 4, rear)
    rocker = curved(
        [(0.688, 0.146, -2.134), (0.843, 0.147, -2.104), (0.934, 0.17, -2.072), (0.987, 0.237, -2.028)], steps
    )
    grid(
        [rocker - [0.029, 0.027, 0], rocker, rocker + [0.008, 0.012, 0.009], rocker + [0, 0.021, 0.117]],
        6,
        (0, 1, -1),
    )
    if level == 0:
        pipe(
            curved(
                [(0.698, 0.148, -2.143), (0.847, 0.153, -2.121), (0.917, 0.177, -2.097), (0.986, 0.235, -2.049)], 3
            ),
            0.006,
            6,
            4,
            up,
        )
    stage("stern")


def underside():
    outline = [
        (2.37, 0.236),
        (2.193, 0.735),
        (2.055, 0.94),
        (1.784, 1.003),
        (1.767, 0.663),
        (0.982, 0.663),
        (0.961, 0.983),
        (0.485, 0.929),
        (-0.05, 0.84),
        (-0.721, 0.934),
        (-1.173, 0.963),
        (-1.179, 0.655),
        (-1.997, 0.655),
        (-2.013, 0.934),
        (-2.159, 0.743),
        (-2.243, 0.44),
        (-2.289, 0.174),
    ]
    grid(
        [
            [(0, 0.099, z), (x * 0.63, 0.098, z), (x, 0.109 + 0.055 * smooth(z, -1.95, -2.25), z)]
            for z, x in outline
        ],
        7,
        down,
    )
    grid([[(x, 0.106, z), (x, 0.163, z)] for z, x in outline], 7, side)
    if level < 3:
        grid(
            [
                [(0, 0.096, z), (x, 0.096, z), (x, 0.105, z)]
                for z, x in [
                    (1.6, 0.138),
                    (0.932, 0.202),
                    (-0.49, 0.202),
                    (-0.826, 0.242),
                    (-1.284, 0.241),
                    (-1.321, 0.166),
                ]
            ],
            4,
            down,
        )
        for z in [FR, RR]:
            for sg in [-1, 1]:
                pipe(
                    [(0.382, 0.125, z + 0.228 * sg), (0.738, 0.273, z + 0.025 * sg)],
                    0.022,
                    4,
                    5 if level < 2 else 3,
                    up,
                )
        for x in [0.354, 0.661]:
            strip(
                [(x, 0.102, 2.275 - 0.32 * x), (x, 0.078, 2.176 - 0.32 * x), (x, 0.082, 1.847)],
                side,
                0.009,
                6,
                down,
            )
    if level == 0:
        for x in [0.167, 0.603]:
            for z in np.linspace(-1.116, 0.994, 13):
                panel([(x + 0.006 * cs(a), 0.094, z + 0.006 * sn(a)) for a in np.linspace(0, 2 * pi, 6)], 6, down)
    stage("undertray")


def build():
    global level, steps, quality, grid, body, glass, last, n_inner, n_outer, n_lip, count
    out.mkdir(exist_ok=True, parents=True)
    wheel_total = 0
    for is_rear in (False, True):
        for far in (False, True):
            w = MantaWheel()
            w.build(far, is_rear)
            tris = w.export(("wheelR" if is_rear else "wheel") + (".far" if far else ""))
            if not far:
                wheel_total += 2 * tris
    for level, name in enumerate(["body", "body.phone", "body.lod1", "body.lod2"]):
        steps = [3, 1, 1, 1][level]
        quality = [1, 0.58, 0.39, 0.26][level]
        n_inner, n_outer, n_lip, count = [(7, 4, 5, 27), (4, 2, 3, 13), (4, 2, 3, 12), (3, 2, 2, 9)][level]
        body, glass = Model(), Model()
        grid = body.grid
        last = 0
        shell()
        sides()
        cockpit()
        deck()
        frontwork()
        aft()
        underside()
        total = body.count() + glass.count() + wheel_total
        print("total", total)
        assert total == 30000 if level == 0 else total <= 15000
        options = {"folder": out, "palette": colors, "model": "Bio-Manta"}
        if level == 0:
            glass.save("glass", True, **options)
            finish(out / "glass.glb", glass=True)
        body.save(name, **options)


if __name__ == "__main__":
    build()
