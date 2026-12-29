"""Open snow fort with three interlocking courses and a packed threshold.

The plan follows the game's 280 degree sweep starting at -50 degrees. Each
course is swept through a shared sequence of cross-sections. Neighbours
share all vertices along their contact, and each bed sits inside the one
below. The two exposed ends of the wall step back half a block per course.
"""

import random
from math import cos, radians, sin, tau

import bpy
import numpy as np
from mathutils import Vector as V
from paint import paint

X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
materials = ("Tamped", "Powder", "Floor", "Bank")
vertices, polygons, uv_map, split, colors = {}, [], [], [], []


def rand(*keys):
    return random.Random(":".join(map(str, keys))).random()


def face(points, normal, mat, uv=None, normals=None):
    pts = list(map(V, points))
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
    if uv is None:
        uv = [(p.x * 0.855, p.y * 0.855) for p in pts]
    if n.dot(normal) < 0:
        pts.reverse()
        uv = uv[::-1]
        n.negate()
        if normals is not None:
            normals = normals[::-1]
    polygons.append(tuple(vertices.setdefault(tuple(p), len(vertices)) for p in pts))
    uv_map.extend(uv)
    split.extend(normals if normals is not None else [n] * len(pts))
    colors.append(materials.index(mat))


def uv_cell(which, u, v):
    return ((which % 2 + 0.008 + 0.984 * u) * 0.5, (which // 2 % 4 + 0.008 + 0.984 * v) * 0.25)


def section(k, j):
    # A shallow taper on both faces and a broad fillet on the outside of
    # the lowest blocks account for the weight of the courses above.
    half = j % 1 != 0
    a = radians(-50 + (280 / 6) * (j + 0.5 * k) + 3.7 * (rand(k, j, 51) - 0.5))
    radial = X * cos(a) + Y * sin(a)
    tangent = Z.cross(radial)
    offset = rand(k, j, 11) - 0.5
    terminal = j in (0, 6-k)
    # Lay the upper two beds into the soft shoulders of the course below.
    bottom = (-0.06643, 0.288, 0.638)[k]
    top = (0.366, 0.727, 1.039)[k] + 0.045 * offset
    if not half:
        top -= (0.012, 0.016, 0.029)[k]
    if k == 2:
        top = min(top, hi.z)
        if (tier and half and 1 < j < 2) or (not tier and j == 2):
            top = hi.z
    roll = 0.068 + 0.033 * rand(k, j, 1)
    rx = 1.357 - 0.043 * k
    ry = 1.176 - 0.026 * k
    # The centre of each face bows away from its two compressed joints.
    taper = 0.028 if half else -0.019
    rx += taper + 0.047 * offset
    ry += taper + 0.053 * offset
    ix = 0.813 + 0.018 * k + 0.015 * offset - 0.5 * taper
    iy = 0.644 + 0.024 * k + 0.022 * offset - 0.5 * taper
    profile = []
    if k == 0:
        profile.append((1.436, 1.302, bottom, 1, 0.72, 0))
        bottom = 0.034 + 0.056 * rand(j, 37)
    else:
        profile.append((rx - 0.057, ry - 0.056, bottom, 1, -0.39, 0))
        if tier == 2:
            bottom += 0.099 + 0.029 * rand(k, j, 95)
    if k == 0 or tier == 2:
        profile.append((rx + 0.015, ry + 0.018, bottom, 1, -0.09, 0.187))
    profile.extend(
        [
            (rx - 0.012, ry - 0.014, top - roll, 1, 0.31, 0.807),
            (rx - roll - 0.014, ry - roll - 0.011, top, 0.49, 1, 1),
            (ix + roll, iy + roll, top - 0.002 - 0.025 * rand(k, j, 2), -0.442, 1, 1),
            (ix + 0.009, iy + 0.012, top - roll * 1.03, -1, 0.32, 0.81),
            (ix + 0.011, iy + 0.008, (-0.025, 0.289, 0.638)[k], -1, -0.22, 0),
        ]
    )
    row = []
    for i, (x, y, z, side, lift, v) in enumerate(profile):
        p = V((cos(a) * x, sin(a) * y, z))
        # One shared hand-cut joint between neighbours. At the exposed ends
        # lean the cap gently back into the block without folding the face.
        if terminal:
            p += tangent * (1 if j == 0 else -1) * (0.018 + 0.047 * v)
        else:
            p += tangent * ((v - 0.5) * 0.059 * offset + 0.018 * (rand(k, j, i, 6) - 0.5))
        if k == 0 and i == 0:
            if j == 1:
                p.x = hi.x
            elif j == 5:
                p.x = lo.x
        p.x = max(lo.x, min(hi.x, p.x))
        norm = (radial * side + Z * lift + tangent * (0.225 * (rand(k, j, i) - 0.5))).normalized()
        row.append((p, norm, v))
    return row, radial, tangent


def walls():
    for k, n in enumerate((6, 5, 4)):
        prev, radial, tangent = section(k, 0)
        cap(prev, -tangent, 0, radial)
        for block in range(n):
            split_at_mid = tier == 2 or (tier == 1 and (k != 1 or block in (0, 4)))
            stations = (0.476 + 0.068 * (rand(k, block, 83) - 0.5), 1.0) if split_at_mid else (1.0,)
            u0 = 0
            for u1 in stations:
                row, radial, tangent = section(k, block + u1)
                for i in range(len(row) - 1):
                    indices = [(prev, i, u0), (row, i, u1), (row, i + 1, u1), (prev, i + 1, u0)]
                    points = [sample[index][0] for sample, index, u in indices]
                    # Each block has its own rolled shoulders, including at a
                    # shared vertex. Split normals preserve the compressed joint.
                    normals = []
                    for sample, index, u in indices:
                        pt, normal, v = sample[index]
                        along = V((-pt.y, pt.x, 0)).normalized()
                        lip = 0.55 if v == 1 else 0.39
                        if index >= len(row)-3:
                            lip *= 0.58
                        normals.append((normal + along * ((u * 2 - 1) * lip)).normalized())
                    axis = sum(normals, V())
                    if i == len(row) - 4:
                        crown = [(u0, 0.045), (u1, 0.045), (u1, 0.955), (u0, 0.955)]
                        if tier == 0 and k == 2:
                            # The top of a block retains a small ridge of loose snow.
                            center = sum(points, V()) * 0.25 + Z * 0.017
                            center.z = min(center.z, hi.z)
                            for a in range(4):
                                face(
                                    [points[a - 1], points[a], center],
                                    Z,
                                    "Powder",
                                    uv=[crown[a - 1], crown[a], (0.5, 0.5)],
                                    normals=[normals[a - 1], normals[a], Z],
                                )
                        else:
                            face(points, Z, "Powder", uv=crown, normals=normals)
                    else:
                        inside = i >= len(row) - 3
                        key = (6 if inside else 2) + block % 2
                        if (inside and k == 2) or (not inside and k == 0):
                            key = 4 + block % 2
                        coords = [
                            uv_cell(key, u if key % 3 else 1 - u, sample[index][2])
                            for sample, index, u in indices
                        ]
                        face(points, axis, "Tamped", coords, normals)
                if k:
                    face([prev[0][0], row[0][0], row[-1][0], prev[-1][0]], -Z, "Floor")
                prev = row
                u0 = u1
        cap(prev, tangent, 1, radial)


def cap(row, normal, which, radial):
    points = [p for p, n, v in row]
    span = [p.dot(radial) for p in points]
    heights = [p.z for p in points]
    uv = [
        uv_cell(
            which,
            (x - min(span)) / (max(span) - min(span)),
            (z - min(heights)) / (max(heights) - min(heights)),
        )
        for x, z in zip(span, heights)
    ]
    normals = [(normal + 0.65 * n).normalized() for _, n, _ in row]
    # A sloping toe can be concave. Fan from the exposed upper shoulder
    # rather than making orientation depend on the three lowest vertices.
    anchor = len(points) - 4
    for i in range(1, len(points) - 1):
        ids = [(anchor + j) % len(points) for j in (0, i, i + 1)]
        face([points[j] for j in ids], normal, "Tamped", [uv[j] for j in ids], [normals[j] for j in ids])


def banks():
    # Both banks penetrate the loaded part of the wall. Front-left and
    # rear-right when viewed from outside, as in the original footprint.
    for bank, (x, y, rx, ry, height) in enumerate(
        ((-0.690, -0.914, 0.532, 0.47954, 0.344), (-0.161, 1.043, 0.655, 0.45304, 0.332))
    ):
        count = (8, 8, 12)[tier]
        center = V((x, y, 0))
        peak = center + V((0.043 if bank else -0.049, 0.052 if bank else 0.059, height))
        rows = []
        for j in range(count):
            a = j * tau / count
            out = X * cos(a) + Y * sin(a)
            r = V((rx * cos(a), ry * sin(a), 0))
            scale = 0.871 + 0.127 * rand(bank, j, 27)
            foot = center + r * scale - Z * 0.026
            if (not bank and j == 3 * count // 4) or (bank and j == count // 4):
                foot.y = hi.y if bank else lo.y
            h = (0.533 + 0.198 * rand(bank, j, 4)) * height
            crest = center + r * (0.501 + 0.192 * rand(j, bank, 3)) + Z * h
            rows.append((foot, crest, (out + 0.95 * Z).normalized(), (0.644 * out + Z).normalized()))
        for j, (f, g, n, m) in enumerate(rows):
            a, b, c, d = rows[j - 1]
            # A radial strip keeps the grains round down the steepest slopes.
            u0, u1 = 3 * (j - 1) / count, 3 * j / count
            uv = [(u0, 0), (u1, 0), (u1, 0.421), (u0, 0.398)]
            face([a, f, g, b], n + c, "Bank", normals=[c, n, m, d], uv=uv)
            face([b, g, peak], Z, "Bank", normals=[d, m, Z])


def crumbs():
    if tier < 2:
        return
    # A few larger clods remain along the two shovelled edges.
    for j, (x, y) in enumerate(
        (
            (-0.954, -1.21),
            (-0.89, -1.28),
            (-0.282, -1.26),
            (-0.224, -1.213),
            (0.572, -0.754),
            (0.683, -0.807),
            (0.727, -0.822),
            (0.193, 1.339),
            (0.276, 1.296),
        )
    ):
        p = V((x, y, -0.015))
        width = 0.046 + 0.034 * rand(j, 144)
        tip = p + Z * (0.042 + 0.026 * rand(j, 21))
        rim = [p + width * (X * cos(k * tau / 4 + j) + Y * sin(k * tau / 4 + j)) for k in range(4)]
        for i, q in enumerate(rim):
            face(
                [rim[i - 1], q, tip],
                Z,
                "Bank",
                normals=[(rim[i - 1] - p + Z * 0.017).normalized(), (q - p + Z * 0.017).normalized(), Z],
            )


def floor():
    count = (12, 12, 18)[tier]
    center = V((-0.047, -0.161, 0.039))
    ring = []
    for i in range(count):
        a = tau * i / count
        z = 0.024 + 0.022 * rand(i, 57)
        if sin(a) < -0.23:
            z = -0.017
        ring.append(V((0.967 * cos(a), -0.121 + 0.956 * sin(a), z)))
    for i, p in enumerate(ring):
        face([ring[i - 1], p, center], Z, "Floor", normals=[Z, Z, Z])


def build(spec, level):
    global lo, hi, tier
    lo, hi = V(spec["lo"]), V(spec["hi"])
    tier = level
    for store in (vertices, polygons, uv_map, split, colors):
        store.clear()
    cap = spec["cap"] * (2 + tier) // 2
    for part in [walls, banks, floor, crumbs]:
        part()
        print(part.__name__, sum(len(p) - 2 for p in polygons))
    mesh = bpy.data.meshes.new("Alpine fort")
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
    uv = mesh.uv_layers.new(name="Snow masonry")
    uv.data.foreach_set("uv", np.array(uv_map, dtype=np.float32).ravel())
    mesh.normals_split_custom_set(split)
    obj = bpy.data.objects.new("Packed snow fort", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return {"triangles": count, "materials": materials}
