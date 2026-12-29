"""Build the alpine refuge in local metres. Run from the Ironflare root via run.sh."""

import os, sys, json
from random import Random
from pathlib import Path
from math import sin, cos, pi
import bpy
from mathutils import Vector as V

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
scratch = Path(os.environ["TMPDIR"]) / "refuge_asset"
spec = json.loads((root / "spec.json").read_text())["031"]
Z = V((0, 0, 1))
X, Y = V((1, 0, 0)), V((0, 1, 0))
finishes = {
    "Lap": 0.87,
    "Dark": 0.82,
    "Pine": 0.82,
    "Heartwood": 0.78,
    "Trim": 0.73,
    "Gable": 0.84,
    "Door": 0.76,
    "Snow": 0.86,
    "Zinc": 0.39,
    "Iron": 0.61,
    "Glass": 0.26,
    "Sill": 0.90,
}


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = finishes[name]
    b.inputs["Specular IOR Level"].default_value = 0.15 if name == "Glass" else 0.28
    b.inputs["Metallic"].default_value = 0.45 if name in ("Zinc", "Iron") else 0
    t = tree.nodes.new("ShaderNodeTexImage")
    t.location = (-431, 296)
    t.image = bpy.data.images.load(str(scratch / (name + ".jpg")), check_existing=True)
    t.image.pack()
    tree.links.new(t.outputs[0], b.inputs["Base Color"])
    mesh.materials.append(m)
    return len(mesh.materials) - 1


def surface(pts, m, uv, normal=None, smooth=False, group=None):
    pts = list(map(V, pts))
    uv = list(uv)
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
    assert n.length > 1e-9
    if normal is not None and n.dot(normal) < 0:
        pts.reverse()
        uv.reverse()
    f = []
    for p in pts:
        key = (tuple(p), group)
        if key not in index:
            index[key] = len(vertices)
            vertices.append(tuple(p))
        f.append(index[key])
    faces.append(f)
    uvs.extend(uv)
    info.append((slots[m], smooth))


def quad(u, v, r, s):
    return [(u, v), (r, v), (r, s), (u, s)]


def panel(p, ax, side, out, m, uv=None):
    surface(
        [p - ax - side, p + ax - side, p + ax + side, p - ax + side], m, uv or quad(0, 0, 1, 1), out
    )


def beam(p, a, b, c, m="Trim", caps=True, skip_back=True):
    """A half-extent along the grain, across the face, and through its depth."""
    u = 0.012 + (0.38 * abs(p.x) + 0.21 * abs(p.y) + 0.34 * p.z) % 0.27
    v = 0.04 + (0.37 * abs(p.y) + 0.24 * p.z + 0.39 * p.x) % 0.58
    span = min(0.925 - u, a.length * 0.61 + 0.067)
    wide = min(0.97 - v, b.length * 1.55 + 0.06)
    uv = quad(u, v, u + span, v + wide)
    if m == "Sill":
        # One ashlar per tread. The timber UV sweep crossed an atlas joint.
        x0 = (1 if p.z < .2 else 2) / 3
        uv = quad(x0+.018, .806, x0+.314, .949)
    for side in [-1, 1]:
        if not (skip_back and side == -1):
            panel(p + c * side, a, b, c * side, m, uv)
        panel(p + b * side, a, c, b * side, m, uv)
        if caps:
            panel(p + a * side, b, c, a * side, m, uv if m=="Sill" else quad(0.24, 0.37, 0.45, 0.65))


def trunk(axis, out, at, start, end, r, key, open_left=True, open_right=True, purlin=False):
    # Slightly out-of-round but continuous trunks. Each exposed cut has a different checked grain.
    sides = [6, 8, 10][tier] if purlin else [6, 8, 11][tier]
    seed = Random(key + 181)
    spin = seed.uniform(-0.107, 0.092)
    rings = []
    row = (key * 5 + int(at.z * 3)) % 12
    shade = seed.uniform(0.945, 1.006)
    for j, d in enumerate([start, end]):
        ring = []
        for i in range(sides):
            rng = Random(key * 39 + i + 117)
            t = 2 * pi * i / sides + spin
            x, z = cos(t), sin(t)
            radius = r * rng.uniform(0.955, 1.03)
            u = 0.5 + d / (8.61 if abs(axis.y) > 0.1 else 7.12)
            if key % 3 == 0:
                u = 1 - u
            v = (row + 0.50 + 0.461 * z) / 12
            # Each end is sawn at a slight angle and shifted to account for the saddle below it.
            q = d + 0.015 * cos(t + key + j) + 0.007 * sin(3 * t + j)
            pt = at + axis * q + out * x * radius + Z * z * r * shade * (1.12 if sides == 6 else 1)
            ring.append((pt, (u, v), (x, z)))
        rings.append(ring)
    for i in range(sides):
        j = (i + 1) % sides
        pts, uv, _ = zip(rings[0][i], rings[0][j], rings[1][j], rings[1][i])
        normal = (pts[0] + pts[1]) * 0.5 - at - start * axis
        surface(pts, "Pine", uv, normal, True, key)
    for j, on in enumerate((open_left, open_right)):
        if on:
            tile = (key * 9 + j * 7) % 16
            pts, _, xz = zip(*rings[j])
            uv = [((tile % 4 + 0.5 + 0.462 * x) / 4, (tile // 4 + 0.5 + 0.462 * z) / 4) for x, z in xz]
            surface(pts, "Heartwood", uv, axis * (j * 2 - 1), False, key)


def fastener(p, out, r):
    axis = out.cross(Z)
    pts = [p + (axis * cos(i * pi / 3) + Z * sin(i * pi / 3)) * r for i in range(6)]
    surface(
        pts,
        "Iron",
        [(0.5 + 0.35 * cos(i * pi / 3), 0.5 + 0.35 * sin(i * pi / 3)) for i in range(6)],
        out,
    )


def window(right):
    out, axis, base, offset, w, z = (
        (X, Y, 2.693, -0.90, 0.488, 2.13) if right else (-X, -Y, 2.693, 0.30, 0.488, 2.13)
    )
    h = 0.433
    p = out * base + axis * offset + Z * z
    panel(p + out * 0.10, axis * (w + 0.03), Z * (h + 0.054), out, "Glass")
    for s in (-1, 1):
        beam(
            p + axis * s * (w + 0.044) + out * 0.128,
            Z * (h + 0.042),
            axis * 0.068,
            out * 0.167,
            "Dark",
            caps=False,
        )
        t = 0.205 if s < 0 else 0.166
        beam(p + Z * s * (h + 0.085) + out * 0.149, axis * (w + 0.155), Z * 0.09, out * t)
        if tier:
            beam(p + axis * s * (w - 0.031) + out * 0.166, Z * h, axis * 0.018, out * 0.057, caps=False)
            beam(p + Z * s * (h - 0.019) + out * 0.159, axis * w, Z * 0.02, out * 0.049, caps=False)
        if tier == 2:
            for t in (-1, 1):
                fastener(
                    p + out * (0.358 if s < 0 else 0.319) + Z * s * (h + 0.085) + axis * t * (w + 0.08),
                    out,
                    0.022,
                )
    beam(p + out * 0.193, Z * h, axis * 0.022, out * 0.071, "Dark", caps=False)
    beam(p + out * 0.174, axis * w, Z * 0.022, out * 0.059, "Dark", caps=False)


def walls():
    for end in (-1, 1):

        def wall(a, b, c, d, m):
            z = Z * (c + d) * 0.5
            uv = quad((a + 2.83) / 5.66, (c - 1) * 0.25, (b + 2.83) / 5.66, (d - 1) * 0.25)
            if m == "Lap":
                # Rotate the two narrow jambs into the unused top of the
                # existing lap atlas. Leave the side wall exposure alone.
                if c == 1:
                    start = .756 if a < 0 else .876
                    uv = [(.033+v, start+(u-(a+2.83)/5.66)) for u,v in uv]
                else:
                    uv = [(u+.223, .763+(v-.38025)) for u,v in uv]
            panel(
                X * (a + b) / 2 + Y * end * 2.83 + z, X * (b - a) / 2, Z * (d - c) / 2, Y * end, m, uv
            )

        if end == -1:
            for a, b in ((-2.83, -0.52), (1.56, 2.83)):
                wall(a, b, 1, 3.04, "Gable")
            for a, b in ((-0.52, -0.042), (1.08, 1.56)):
                wall(a, b, 1, 3.04, "Lap")
            wall(-0.05, 1.09, 2.521, 3.04, "Lap")
        else:
            panel(Y * 2.83 + Z * 2.02, X * 2.83, Z * 1.02, Y, "Lap", quad(0,0,1,8/11))
        p = Y * end * 2.83
        surface(
            [
                p - X * 2.83 + Z * 3.04,
                p + X * 2.83 + Z * 3.04,
                p + X * 2.83 + Z * 3.44,
                p + Z * 4.98,
                p - X * 2.83 + Z * 3.44,
            ],
            "Gable",
            [(0, 0.51), (1, 0.51), (1, 0.61), (0.5, .995), (0, .61)],
            Y * end,
        )
        offset = -0.9 if end == 1 else -0.30
        for a, b, c, d in (
            (-2.83, offset - 0.52, 1, 3.4),
            (offset + 0.52, 2.83, 1, 3.4),
            (offset - 0.52, offset + 0.52, 1, 1.7),
            (offset - 0.52, offset + 0.52, 2.56, 3.4),
        ):
            panel(
                X * end * 2.83 + Y * (a + b) / 2 + Z * (c + d) / 2,
                Y * (b - a) / 2,
                Z * (d - c) / 2,
                X * end,
                "Lap",
                quad((a + 2.83) / 5.66, (c - 1) / 2.4, (b + 2.83) / 5.66, (d - 1) / 2.4),
            )
        for side in (-1, 1):
            beam(
                X * side * 2.767 + Y * end * 2.778 + Z * 2.208,
                Z * 1.218,
                X * side * 0.091,
                Y * end * 0.125,
                "Trim",
                False,
                False,
            )
    for x in (-2.17, -1.4, -0.53, 1.572, 2.318):
        h = 4.92 - 0.541 * abs(x) - 1.014
        beam(X * x - Y * 2.866 + Z * (1.014 + h / 2), Z * h / 2, X * 0.071, -Y * 0.068, "Dark", False)
        if tier:
            for z in (1.134, 1 + h - 0.16):
                fastener(X * x - Y * 2.94 + Z * z, -Y, 0.022)
    if tier == 2:
        for x in (-2.54, -1.94, -1.16, -0.812, 1.885, 2.558):
            h = 4.902 - 0.54 * abs(x) - 1.03
            beam(
                X * x - Y * 2.833 + Z * (1.03 + h / 2), Z * h / 2, X * 0.014, -Y * 0.017, "Trim", False
            )
    for side in (-1, 1):
        if tier:
            for j in range(1, 9):
                z = 1 + 2.4 * j / 11
                offset = -0.9 if side == 1 else -0.3
                spans = (
                    [(-2.78, offset - 0.57), (offset + 0.57, 2.78)]
                    if 1.5 < z < 2.715
                    else [(-2.78, 2.78)]
                )
                for a, b in spans:
                    panel(
                        X * side * 2.84 + Y * (a + b) / 2 + Z * z,
                        Y * (b - a) / 2,
                        Z * 0.012 + X * side * 0.016,
                        X * side + Z,
                        "Dark",
                    )


def stones():
    # A recessed mortar bed behind hand-set staggered masonry. The buried footing keeps the source pivot.
    bottom = spec["lo"][2]
    for side, (axis, out) in enumerate(((X, -Y), (-X, Y), (Y, X), (-Y, -X))):

        def bed(a, b, lo, hi):
            panel(
                axis * (a + b) / 2 + out * 2.866 + Z * (lo + hi) / 2,
                axis * (b - a) / 2,
                Z * (hi - lo) / 2,
                out,
                "Dark",
            )

        if side == 0:
            bed(-2.866, 2.866, bottom, 0.24)
            bed(-2.866, -0.037, 0.24, 1.016)
            bed(1.077, 2.866, 0.24, 1.016)
        else:
            bed(-2.866, 2.866, bottom, 1.016)
        for row in range(2):
            run = ((-2.953, -0.17), (1.21, 2.953)) if side == 0 else ((-2.954, 2.954),)
            for a, b in run:
                rng = Random(2398 + 11 * side + row + int(a * 100))
                count = round((b - a) / 1.035) + row
                steps = (
                    [a]
                    + [
                        a
                        + (b - a)
                        * ((i + 0.12 * (rng.random() - 0.5) + (0.18 if row else -0.057)) / count)
                        for i in range(1, count)
                    ]
                    + [b]
                )
                for i, (left, right) in enumerate(zip(steps, steps[1:])):
                    lo, hi = row * 0.509 + 0.003, (row + 1) * 0.509 - 0.011
                    left += 0.012
                    right -= 0.012
                    depth = rng.uniform(2.928, 2.972)
                    skew = rng.uniform(-0.027, 0.027)
                    tile = 6 * row + rng.randrange(6)
                    x, y = tile % 3, tile // 3
                    outline = [(left, lo), (right, lo), (right + skew, hi), (left + skew, hi)]
                    if tier == 2:
                        outline = [
                            (left + 0.064, lo),
                            (right - 0.051, lo),
                            (right, lo + 0.054),
                            (right + skew, hi - 0.062),
                            (right + skew - 0.063, hi),
                            (left + skew + 0.045, hi),
                            (left + skew, hi - 0.048),
                            (left, lo + 0.046),
                        ]
                    v = [axis * u + out * depth + Z * z for u, z in outline]
                    uv = [
                        (
                            (x + 0.03 + 0.94 * (u - left) / (right - left)) / 3,
                            (y + 0.032 + 0.936 * (z - lo) / (hi - lo)) / 4,
                        )
                        for u, z in outline
                    ]
                    surface(v, "Sill", uv, out)
                    for k, p in enumerate(v):
                        q = v[(k + 1) % len(v)]
                        if tier == 0 and (k in (0, 2) or (k == 3 and i)):
                            continue
                        if tier == 1 and (k == 0 or (k == 3 and i)):
                            continue
                        if tier == 2 and (k in (0, 1, 3, 5, 7) or (i and k == 6)):
                            continue
                        normal = (q - p).cross(out)
                        surface(
                            [p, q, q - out * 0.135, p - out * 0.135],
                            "Sill",
                            quad((x + 0.09) / 3, (y + 0.08) / 4, (x + 0.89) / 3, (y + 0.26) / 4),
                            normal,
                        )
    beam(X * 0.52 - Y * 3.075 + Z * 0.112, X * 0.687, Y * 0.306, Z * 0.112, "Sill")
    if tier:
        beam(X * 0.52 - Y * 3.067 + Z * 0.213, X * 0.704, Y * 0.304, Z * 0.034, "Sill")


def entrance():
    panel(X * 0.52 - Y * 2.789 + Z * 1.386, X * 0.583, Z * 1.157, -Y, "Door")
    for x in (-0.082, 1.122):
        beam(X * x - Y * 2.848 + Z * 1.381, Z * 1.154, X * 0.079, -Y * 0.115, "Trim")
    for z in (0.719, 2.042):
        beam(X * 0.52 - Y * 2.839 + Z * z, X * 0.477, Z * 0.06, -Y * 0.052, "Trim")
        if tier:
            for x in (0.101, 0.945):
                fastener(X * x - Y * 2.9 + Z * z, -Y, 0.022)
    for z, h in ((2.584, 0.082), (2.964, 0.115)):
        beam(X * 0.52 - Y * 2.906 + Z * z, X * 0.727, Z * h, -Y * 0.084)
        if tier == 2:
            for x in (-0.096, 1.134):
                fastener(X * x - Y * 2.994 + Z * z, -Y, 0.018)
    beam(X * 0.854 - Y * 2.823 + Z * 1.34, Z * 0.105, X * 0.045, -Y * 0.038, "Iron")
    beam(X * 0.856 - Y * 2.914 + Z * 1.34, Z * 0.076, X * 0.019, -Y * 0.023, "Iron")
    for z in (1.29, 1.394):
        beam(X * 0.856 - Y * 2.882 + Z * z, Y * 0.046, X * 0.018, Z * 0.018, "Iron", False, False)
    # Garden bench let into the front plinth.
    beam(-X * 1.574 - Y * 3.146 + Z * 0.561, X * 0.804, Y * 0.188, Z * 0.06, "Trim", True, False)
    beam(-X * 1.574 - Y * 2.92 + Z * 1.12, X * 0.721, Z * 0.096, -Y * 0.069)
    for x in (-2.179, -0.994):
        beam(X * x - Y * 3.146 + Z * 0.26, Z * 0.26, X * 0.083, -Y * 0.109, "Dark", False, False)
        if tier:
            beam(X * x - Y * 3.144 + Z * 0.476, Y * 0.164, Z * 0.047, X * 0.086, "Trim", True, False)
    if tier == 2:
        beam(-X * 1.574 - Y * 3.144 + Z * 0.37, X * 0.578, Z * 0.049, Y * 0.055, "Dark", False, False)
    n = [8, 10, 14][tier]
    row = []
    for i in range(n):
        t = i * pi * 2 / n
        row.append(V((-2.013 + 0.337 * cos(t), -3.143 + 0.164 * sin(t), 0.618)))
    peak = V((-2.006, -3.153, 0.727))
    mid = [v.lerp(peak, 0.266) + Z * 0.043 for v in row]
    for i, p in enumerate(row):
        j = (i + 1) % n
        snow([p, row[j], mid[j], mid[i]])
        snow([mid[i], mid[j], peak])


def snow(pts, normal=Z):
    surface(
        pts, "Snow", [(p.y / 7.52 + 0.5, p.x / 8.14 + 0.5 + p.z * 0.013) for p in pts], normal, True
    )


def banks():
    for right in (False, True):
        axis, out = (Y, X) if right else (-X, Y)
        n = [9, 11, 14][tier]
        width = [3, 4, 4][tier]
        rows = []
        for i in range(n + 1):
            f = i / n
            u = (-1.83 + 4.54 * f) if right else (-2.53 + 4.07 * f)
            rnd = Random(32 + i + int(right) * 528)
            bell = max(0, sin(pi * f)) ** 0.78
            wave = 0.071 * cos(f * 11 + 0.43) + 0.029 * sin(f * 22) + rnd.uniform(-0.019, 0.022)
            h = (1.04 if right else 0.84) * bell * (0.81 + 0.28 * f + wave)
            extension = (0.968 if right else 0.635) * bell * (0.96 + wave)
            line = []
            for j in range(width + 1):
                t = j / width
                # Bury the first row behind the masonry. Keep the crest
                # outside the deepest block so the joints cannot split it.
                z = (.016 + h) * (1 if j == 1 else .81 if not j else (1-t)*1.26)
                z *= 1 + rnd.uniform(-.034,.035)
                if j == width or i in (0, n):
                    z = 0
                line.append(
                    axis * (u + rnd.uniform(-0.098, 0.098) * t)
                    + out * (2.78 if not j else 3.012 + min(.94, extension)*(j-1)/(width-1))
                    + Z * z
                )
            rows.append(line)
        for a, b in zip(rows, rows[1:]):
            for j in range(width):
                snow([a[j], b[j], b[j + 1], a[j + 1]], Z + out * 0.43)


def roof():
    for sign in (-1, 1):
        ridge = Z * 4.992
        lip = X * sign * 3.86 + Z * 2.9
        p = (ridge + lip) / 2
        slope = (ridge - lip) / 2
        up = V((0.476 * sign, 0, 0.879))
        beam(p, Y * 3.566, slope, up * 0.107, "Dark", True, False)
        beam(lip - Z * 0.027, Y * 3.614, Z * 0.109, X * sign * 0.089, "Dark", True, False)
        # A deep return under the fascia closes the gap over the wall.
        for end in (-1, 1):
            e = p + Y * end * 3.603
            beam(e - up * 0.026, slope * 1.017, up * 0.151, Y * end * 0.078, "Dark", True, False)
            beam(e + up * 0.092, slope * 1.021, up * 0.027, Y * end * 0.088, "Zinc")
            panel(e - up * .198 - Y * end * .158, slope * .943, up * .109, Y * end, "Dark")
            if tier:
                beam(e - up * 0.08 + Y * end * 0.08, slope * 1.015, up * 0.018, Y * end * 0.013, "Dark")
            if tier == 2:
                beam(
                    e - Y * end * 0.191 - up * 0.154,
                    slope,
                    up * 0.066,
                    Y * end * 0.061,
                    "Trim",
                    True,
                    False,
                )
    for i, x in enumerate((-3.39, -2.03, -0.864, 0, 0.864, 2.03, 3.39)):
        trunk(
            Y,
            X,
            X * x + Z * (4.712 - 0.542 * abs(x)),
            -3.615,
            3.615,
            0.137 if i != 3 else 0.145,
            51 + i,
            purlin=True,
        )
    # Close the mitre with a small ridge board under the snow.
    for end in (-1, 1):
        points = [V((x, end*3.699, z)) for x, z in (
            (-.22,4.963), (0,5.157), (.22,4.963), (.18,4.82), (0,4.947), (-.18,4.82))]
        surface(points,"Dark",[(.5+v.x*1.4,.1+(v.z-4.8)*2.1) for v in points],Y*end)
    rows = []
    n = [7, 9, 12][tier]
    for i in range(n + 1):
        y = -3.72 + 7.44 * i / n
        pts = []
        for side in (-1, 1):
            r = Random(side + i * 80 + 444)
            wave = r.uniform(-0.046, 0.071)
            w = 4.01207 if i == (3 if side == 1 else 5) else 3.959 + r.uniform(-0.025, 0.028)
            line = [(3.891, 3.012 + wave), (w, 3.088 + wave), (w - 0.13, 3.228 + wave)]
            if tier:
                line += [(3.218, 3.615 + r.uniform(-.034, .072))]
            if tier == 2:
                line += [(2.173, 4.18 + r.uniform(-.032, .059))]
            line += [(1.17, 4.746 + r.uniform(-.029, .048)), (0.253, 5.225 + wave * 0.7)]
            if side < 0:
                pts += [V((-a, y, b)) for a, b in line] + [V((0, y, 5.31 + wave * 0.68))]
            else:
                pts += [V((a, y, b)) for a, b in line[::-1]]
        rows.append(pts)
    # Irregular leading snow lip above the two verge boards. Keep the
    # exact ridge height and eave span, with softened drifts between them.
    for j in (0, -1):
        for q, v in enumerate(rows[j]):
            if .23 < abs(v.x) < 3.84:
                v.z += .036 * sin(v.x*4.63+j) + .017 * cos(8.7*v.x)
                v.y += (.041+.026*sin(q*4.52)) * (1 if j==0 else -1)
    # Let the verge break into short wind-packed shelves. Share each new
    # point with the end face so no daylight can come through the cornice.
    margins = {-1: {}, 1: {}}
    for side, row in ((-1, rows[0]), (1, rows[-1])):
        for i, (a, b) in enumerate(zip(row, row[1:])):
            if abs(a.x-b.x) < (.49 if tier else 1.6):
                continue
            r = Random(8851+side*19+i)
            mid = a.lerp(b, r.uniform(.34,.66))
            mid.z += r.uniform(.018,.071) * (1 if i % 2 else -.6)
            mid.y = side*(3.714-r.uniform(0,.043))
            margins[side][i] = mid
    for j,(a,b) in enumerate(zip(rows,rows[1:])):
        for i in range(len(a)-1):
            patch = [a[i],a[i+1],b[i+1],b[i]]
            if j == 0 and i in margins[-1]:
                patch.insert(1,margins[-1][i])
            if j == len(rows)-2 and i in margins[1]:
                patch.insert(3,margins[1][i])
            snow(patch,Z+X*a[i].x*.16)
    for side, edge in ((-1, rows[0]), (1, rows[-1])):
        row = []
        for i, pt in enumerate(edge):
            row.append(pt)
            if i in margins[side]:
                row.append(margins[side][i])
        n = len(row) // 2
        root = V((0, 3.72 * side, 5.091))
        for data in [row[: n + 1] + [root], [root] + row[n:]]:
            surface(data, "Snow", [(v.x * 0.193, v.z * 0.188) for v in data], Y * side)


def flue():
    n = [9, 11, 14][tier]
    center = X * 1.25 + Y * 0.55

    def shell(rows, m, cap=False, smooth=False):
        old = None
        for k, (r, z, tilt) in enumerate(rows):
            ring = []
            for j in range(n):
                c, s = cos(j * 2 * pi / n), sin(j * 2 * pi / n)
                ring.append(center + X * c * r + Y * s * r + Z * (z - c * r * tilt))
            if old:
                for i, p in enumerate(old):
                    t = 2 * pi * (i + 0.5) / n
                    j = (i + 1) % n
                    r0, z0, _ = rows[k - 1]
                    normal = (X * cos(t) + Y * sin(t)) * (z - z0) + Z * (r0 - r)
                    surface(
                        [p, old[j], ring[j], ring[i]], m, quad(i / n, 0, (i + 1) / n, 1), normal, smooth
                    )
            old = ring
        if cap:
            surface(
                ring,
                m,
                [
                    (0.5 + 0.46 * cos(j * 2 * pi / n), 0.5 + 0.46 * sin(j * 2 * pi / n))
                    for j in range(n)
                ],
                Z,
            )

    # Stepped flashing pressed on the pitch and rolled over a small storm collar.
    shell(
        [(0.423, 4.534, 0.542), (0.403, 4.761, 0.542), (0.338, 4.816, 0.542), (0.156, 4.842, 0.542)],
        "Zinc",
    )
    shell([(0.145, 4.68, 0), (0.145, 5.592, 0)], "Iron", True, True)
    shell([(0.171, 4.824, 0.542), (0.172, 4.907, 0.542), (0.135, 4.949, 0.542)], "Iron")
    shell([(0.174, 5.54, 0), (0.174, 5.588, 0)], "Iron")
    for i in range(3):
        p = center + X * (0.109 * cos(2 * pi * i / 3)) + Y * (0.109 * sin(2 * pi * i / 3)) + Z * 5.644
        beam(p, Z * 0.061, X * 0.012, Y * 0.012, "Iron", False, False)
    shell([(0.235, 5.694, 0), (0.235, 5.722, 0), (0.103, 5.73, 0)], "Iron", True)
    if tier:
        shell([(0.412, 4.735, 0.542), (0.416, 4.766, 0.542), (0.36, 4.80, 0.542)], "Iron")
    if tier == 2:
        shell([(0.152, 5.066, 0), (0.155, 5.105, 0)], "Zinc")
        shell([(0.415, 4.627, 0.542), (0.423, 4.655, 0.542)], "Iron")


def refuge():
    walls()
    stones()
    entrance()
    window(False)
    window(True)
    banks()
    roof()
    flue()


def main(name):
    global mesh, vertices, uvs, info, faces, index, slots, tier
    tier = ["031", "031-medium", "031-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new("Alpine refuge")
    vertices = []
    uvs = []
    info = []
    faces = []
    index = {}
    slots = {m: material(m) for m in finishes}
    refuge()
    mesh.from_pydata(vertices, [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Alpine refuge")
    uv.data.foreach_set("uv", [v for pair in uvs for v in pair])
    for p, (m, smooth) in zip(mesh.polygons, info):
        p.material_index = m
        p.use_smooth = smooth
    mesh.update()
    mesh.calc_loop_triangles()
    cap = int(spec["cap"] * (1 + 0.5 * tier))
    print(name, len(mesh.loop_triangles), "cap", cap, flush=True)
    assert len(mesh.loop_triangles) <= cap
    obj = bpy.data.objects.new("Alpine refuge", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / (name + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(folder / (name + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
    )


for name in sys.argv[sys.argv.index("--") + 1 :]:
    main(name)
