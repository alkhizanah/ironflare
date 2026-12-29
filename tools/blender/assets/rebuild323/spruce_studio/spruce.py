"""Uneven crown of a young Norway spruce. Heights and reaches are metres."""

from itertools import pairwise
from math import cos, pi, radians, sin, tau
from random import Random

import bpy
import numpy as np
from mathutils import Vector as V
from paint import BARK, LEAF, materials, paint

X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
vertices, polygons, uv_map, split, colors = {}, [], [], [], []
stem = [
    (-0.287, 0.174, 0, 0.124),
    (-0.285, 0.173, 0.184, 0.111),
    (-0.28, 0.179, 0.821, 0.101),
    (-0.279, 0.168, 1.641, 0.092),
    (-0.264, 0.182, 2.435, 0.077),
    (-0.258, 0.191, 3.280, 0.062),
    (-0.25, 0.214, 4.121, 0.04),
    (-0.218, 0.209, 4.606, 0.031),
    (-0.202, 0.161, 5.115, 0.022),
    (-0.135, 0.095, 5.42, 0.017),
    (-0.086, 0.043, 5.711, 0.015),
    (-0.026, -0.032, 6.012, 0.009),
]
# Branch collars, azimuth, reach, drop, snow load (0–3).
limbs = [
    (0.86, -79, 1.85, 0.412, 2),
    (0.975, -128, 1.588, 0.579, 0),
    (0.94, 48, 1.821, 0.588, 1),
    (1.036, 126, 1.573, 0.654, 1),
    (1.125, 179, 1.749, 0.65, 2),
    (1.189, -15, 1.735, 0.797, 1),
    (1.226, 94, 1.694, 0.658, 1),
    (1.338, -47, 1.548, 0.664, 2),
    (1.426, -109, 1.604, 0.602, 0),
    (1.54, 29, 1.418, 0.634, 1),
    (1.632, 151, 1.547, 0.578, 1),
    (1.666, -82, 1.605, 0.698, 3),
    (1.727, -159, 1.43, 0.393, 1),
    (1.799, 74, 1.437, 0.715, 2),
    (1.982, -28, 1.522, 0.612, 2),
    (2.047, 166, 1.89, 0.563, 3),
    (2.164, 116, 1.43, 0.661, 0),
    (2.246, -124, 1.557, 0.625, 2),
    (2.31, -73, 1.254, 0.561, 1),
    (2.448, 24, 1.227, 0.654, 1),
    (2.55, 83, 1.397, 0.458, 1),
    (2.632, -174, 1.71, 0.473, 2),
    (2.784, -16, 1.305, 0.624, 1),
    (2.894, -104, 1.184, 0.664, 2),
    (2.981, 141, 1.029, 0.532, 0),
    (3.089, 54, 1.073, 0.395, 1),
    (3.212, -59, 1.179, 0.471, 3),
    (3.274, -152, 1.143, 0.368, 1),
    (3.429, 102, 1.166, 0.421, 2),
    (3.677, 17, 1.152, 0.26, 1),
    (3.75, 154, 0.997, 0.312, 1),
    (3.809, -112, 1.01, 0.518, 3),
    (3.872, -44, 0.859, 0.441, 1),
    (3.971, 73, 0.900, 0.341, 0),
    (4.045, -169, 0.897, 0.261, 2),
    (4.194, -81, 0.781, 0.302, 1),
    (4.273, 125, 0.797, 0.351, 2),
    (4.32, 14, 0.808, 0.261, 1),
    (4.448, -146, 0.71, 0.308, 1),
    (4.515, 65, 0.77, 0.21, 2),
    (4.614, -32, 0.682, 0.268, 0),
    (4.688, -101, 0.546, 0.206, 1),
    (4.747, 153, 0.647, -0.023, 1),
    (4.838, 39, 0.61, 0.194, 0),
    (4.931, -62, 0.489, 0.187, 1),
    (5.075, -159, 0.498, 0.143, 0),
    (5.184, 15, 0.504, 0.182, 1),
    (5.259, 122, 0.42, 0.173, 0),
    (5.345, -64, 0.40, 0.16, 0),
    (5.42, 17, 0.364, -0.116, 0),
    (5.466, -137, 0.252, -0.155, 0),
    (5.566, 95, 0.235, -0.155, 0),
    (5.654, -28, 0.224, -0.121, 0),
    (5.739, 168, 0.171, -0.105, 0),
    (5.801, 42, 0.189, -0.125, 0),
    (5.874, -108, 0.109, -0.069, 0),
]


def collar(z):
    for a, b in pairwise(stem):
        if a[2] <= z <= b[2]:
            return V(a[:3]).lerp(V(b[:3]), (z - a[2]) / (b[2] - a[2]))
    raise ValueError(z)


def face(pts, uv, key=LEAF, ns=None):
    polygons.append(tuple(vertices.setdefault(tuple(p), len(vertices)) for p in pts))
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
    split.extend(ns if ns else [n] * len(pts))
    uv_map.extend(uv)
    colors.append(materials.index(key))


def wood(path, radii, n, vertical=False):
    prev = pn = None
    distance = 0
    radial = Y
    for j, p in enumerate(path):
        d = (path[min(len(path) - 1, j + 1)] - path[max(0, j - 1)]).normalized()
        if vertical:
            u, v = X, Y
        else:
            if not j:
                radial = d.cross(Z).normalized()
            v = d.cross(radial).normalized()
            u = v.cross(d).normalized()
            radial = u
        rays = [cos(i * tau / n) * u + sin(i * tau / n) * v for i in range(n)]
        ring = [p + radii[j] * w * (1 + 0.043 * sin(7.4 * i + j)) for i, w in enumerate(rays)]
        if j:
            arc = distance + (p - path[j - 1]).length / 1.452
            for i in range(n):
                a = (i + 1) % n
                uv = [(i / n, distance), ((i + 1) / n, distance), ((i + 1) / n, arc), (i / n, arc)]
                face([prev[i], prev[a], ring[a], ring[i]], uv, BARK, [pn[i], pn[a], rays[a], rays[i]])
            distance = arc
        prev, pn = ring, rays


def spray(path, width, up, tile):
    # Keep the branch on the painted spine, even when the sprig bends.
    center = 0.735 if tile % 4 < 2 else 0.5
    start = tile % 2
    row = tile // 2
    prev = None
    for j, p in enumerate(path):
        t = j / (len(path) - 1)
        d = (path[min(j + 1, len(path) - 1)] - path[max(j - 1, 0)]).normalized()
        axis = (up - d * d.dot(up)).normalized()
        points = [p + axis * width * (a - center) for a in (0, 1)]
        uv = [((start + 0.007 + t * 0.986) / 2, (row + v) / 4) for v in (0.012, 0.988)]
        if prev:
            p0, p1, u0, u1 = prev
            a, b = points
            # Split the fold with its own geometric normals on each triangle.
            face([p0, a, b], [u0, *uv])
            face([p0, b, p1], [u0, uv[1], u1])
        prev = (*points, *uv)


def branch(i, params):
    z, bearing, length, drop, load = params
    direction = radians(bearing)
    d = V((cos(direction), sin(direction), 0))
    side = Z.cross(d)
    rng = Random(360845 + i * 1229)
    rr = rng.uniform
    p = collar(z)
    sweep = rr(-0.117, 0.104) * length
    lift = rr(0.037, 0.129) * min(1, length)
    thickness = min(0.036, 0.022 * length)
    count = (3 + tier if length > 1 else 2 + int(tier > 0)) if z < 5.3 else 1

    def curve(t):
        return (
            p
            + d * length * t
            + side * (sweep * sin(t * pi) + 0.017 * length * sin(9 * t))
            + Z * (lift * sin(t * pi) - drop * t**1.3)
        )

    ts = [j / count for j in range(count + 1)]
    path = [curve(t) for t in ts]
    wood(path, [thickness * (1 - 0.886 * t) ** 1.12 for t in ts], 3 + int(tier == 2 and z < 4.6))

    def station(t):
        k = min(count - 1, int(t * count))
        return path[k].lerp(path[k + 1], t * count - k)

    if z > 5.31:
        for up in (side, Z):
            spray([p, path[-1]], length * 0.45, up, 2 + i % 2)
        return
    scale = min(0.92, length * 0.56)
    start = rr(0.15, 0.301) if z < 4.54 else rr(0.035, 0.137)
    # Hanging combs on both sides of the leader, underneath a lighter fan.
    for s in (-1, 1):
        raised = Z + side * (s * rr(0.36, 0.69))
        segs = (2, 3, 4)[tier]
        line = [station(start + (1 - start) * k / segs) for k in range(segs + 1)]
        spray(line, scale * rr(0.64, 0.927), raised, (i + int(s > 0)) % 2 + (4 if load >= 2 and s > 0 else 0))
    forks = round(2 + length * 3.87)
    for k in range(forks):
        t = start + (k + rr(-0.24, 0.23)) * (0.93 - start) / forks
        root = station(t)
        s = (-1) ** (k + i)
        size = scale * rr(0.68, 1.08) * (1.12 - 0.5 * t)
        dx = 0.73 if z < 4.548 else 0.93
        hang = rr(0.529, 1.107) if z < 3.75 else rr(0.304, 0.84)
        towards = (d * dx + side * s * rr(0.47, 0.832) - Z * hang).normalized()
        tip = root + size * towards
        elbow = root.lerp(tip, 0.477) + Z * (size * rr(0.077, 0.171))
        panel = 2 + (k + i) % 2 + (4 if (k + 2 * i) % 6 < load and t > 0.29 else 0)
        roll = side * s + Z * rr(-0.77, 0.08)
        span = size * rr(0.391, 0.662)
        folded = tier > 0 or k % 2 == 0
        spray([root, elbow, tip] if folded else [root, tip], span, roll, panel)
        amount = rr(0.362, 0.516)
        if z < 4.85 and (k % 3 != 2 or tier > 0):
            extra = tip + Z * (-size * 0.096) + side * s * 0.017 * length
            spray(
                [root, elbow, extra] if tier == 2 else [root, extra],
                size * amount,
                Z - side * s * 0.37,
                (k + i) % 2,
            )
        if tier > 0 and k % 3 == 0 and z < 4.05:
            wood([root, elbow], [thickness * 0.5, thickness * 0.15], 3)
        if tier == 2 and k % 2 == 0:
            spray([elbow, tip - Z * size * 0.17], span * 0.74, side - Z * 0.38, 2 + (k + i) % 2)
    # Light terminal growth spreading beyond the downward curtain of needles.
    for sign in (-1, 1):
        root = station(0.814)
        tip = path[-1] + scale * (d * (0.09 if sign > 0 else 0.19) + side * sign * 0.147 - Z * 0.133)
        spray([root, tip], scale * 0.22, side * sign - Z * 0.84, 2 + (i + sign) % 2)
    # Snow clings to the upper fork, with the dark needles still visible below.
    t = start - 0.05
    branch_top = [station(t + (1 - t) * j / 3) + Z * (0.047 * scale) for j in range(4)]
    spray(branch_top, scale * rr(0.47, 0.792), side + 0.2 * Z, (6 if load > 0 else 2) + i % 2)
    spray([station(0.74), path[-1] + d * 0.091 * length - Z * 0.074 * length], scale * 0.324, Z, 2 + i % 2)


def tree():
    wood([V(p[:3]) for p in stem], [p[3] for p in stem], (8, 10, 12)[tier], True)
    for i, item in enumerate(limbs):
        branch(i, item)
    for up in [X, Y]:
        spray([collar(5.802), V(stem[-1][:3])], 0.064, up, 2)
    # Keep the actual off-center trunk and put the branch silhouette inside
    # the original asymmetric envelope. Only the outer crown is reshaped.
    pts = np.array(list(vertices))
    for a in (0, 1):
        center = stem[0][a]
        for side in (-1, 1):
            q = (pts[:, a] - center) * side
            clip = 0.28
            target = hi[a] - center if side == 1 else center - lo[a]
            w = np.clip((q - clip) / (q.max() - clip), 0, 1)
            pts[:, a] += w * (target - q.max()) * side
    ids = np.arange(len(pts)) >= (8, 10, 12)[tier] * len(stem)
    if pts[ids, 2].min() < 0.03:
        delta = 0.03 - pts[ids, 2].min()
        pts[ids, 2] += delta * np.clip(1 - pts[ids, 2], 0, 1)
    pts[:, 2] *= hi.z / pts[:, 2].max()
    vertices.clear()
    vertices.update((tuple(p), j) for j, p in enumerate(pts))


def build(spec, level):
    global lo, hi, tier
    lo, hi = V(spec["lo"]), V(spec["hi"])
    tier = level
    for store in (vertices, polygons, uv_map, split, colors):
        store.clear()
    cap = spec["cap"] * (2 + tier) // 2
    for part in [tree]:
        part()
        print(part.__name__, sum(len(p) - 2 for p in polygons))
    mesh = bpy.data.meshes.new("Norway spruce")
    mesh.from_pydata(list(vertices), [], polygons)
    mesh.update()
    assert not mesh.validate(verbose=True), (
        len(mesh.polygons),
        len(polygons),
        sum(len(p) - 2 for p in polygons),
    )
    count = sum(len(p) - 2 for p in polygons)
    assert count <= cap, (count, cap)
    xyz = np.asarray(list(vertices))
    assert np.max(abs(xyz.min(0) - lo)) < 0.001, (xyz.min(0), lo)
    assert np.max(abs(xyz.max(0) - hi)) < 0.001, (xyz.max(0), hi)
    for key in materials:
        mesh.materials.append(paint(key))
    mesh.polygons.foreach_set("material_index", np.asarray(colors, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(colors), dtype=bool))
    uv = mesh.uv_layers.new(name="Boughs")
    uv.data.foreach_set("uv", np.array(uv_map, dtype=np.float32).ravel())
    mesh.normals_split_custom_set(split)
    obj = bpy.data.objects.new("Alpine spruce", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return {"triangles": count, "materials": materials}
