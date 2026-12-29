"""Alpine weather station, in metres. The original three ground eyes, equipment
heights and measuring pole fix the footprint. Front is -Y and Z is up.
"""

from itertools import pairwise
from math import cos, sin, tau

import bpy
import numpy as np
from mathutils import Vector as V
from paint import border, materials, paint, regions, size

X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
vertices, polygons, uv_map, split, colors = {}, [], [], [], []
unit = [(0, 0), (1, 0), (1, 1), (0, 1)]


def face(points, normal, mat, uv=None, normals=None):
    pts = list(map(V, points))
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
    if uv is None:
        a = max((b - a for a, b in zip(pts, pts[1:] + pts[:1])), key=lambda x: x.length)
        b = n.cross(a).normalized()
        a = b.cross(n)
        st = np.array([(p.dot(a), p.dot(b)) for p in pts])
        uv = (st - st.min(0)) / np.maximum(0.0001, np.ptp(st, axis=0))
    if n.dot(normal) < 0:
        pts.reverse()
        uv = uv[::-1]
        n.negate()
        if normals is not None:
            normals = normals[::-1]
    polygons.append(tuple(vertices.setdefault(tuple(p), len(vertices)) for p in pts))
    m, u, v = regions[mat]
    tile = size + 2 * border
    uv_map.extend(((np.array(uv) * size + border) / tile + (u, v)) / (4, 2))
    split.extend(normals if normals is not None else [n] * len(pts))
    colors.append(m)


def box(p, q, mat, front=None, back=None, skip=""):
    x, y, z = p
    a, b, c = q
    bottom = [V(t) for t in [(x, y, z), (a, y, z), (a, b, z), (x, b, z)]]
    top = [k + (c - z) * Z for k in bottom]
    for i, n in enumerate((-Y, X, Y, -X)):
        j = (i + 1) % 4
        key = [front, None, back, None][i] or mat
        face([bottom[i], bottom[j], top[j], top[i]], n, key, unit)
    if "b" not in skip:
        face(bottom, -Z, mat)
    if "t" not in skip:
        face(top, Z, mat)


def circle(axis, count, ref=None):
    if ref is None:
        ref = X if abs(axis.x) < 0.75 else Y
    b = axis.cross(ref).normalized()
    a = b.cross(axis).normalized()
    return [a * cos(i * tau / count) + b * sin(i * tau / count) for i in range(count)]


def tube(p, q, r, n, key, caps="", smooth=True, ref=None):
    p, q = V(p), V(q)
    axis = (q - p).normalized()
    rim = circle(axis, n, ref)
    a = [p + x * r for x in rim]
    b = [q + x * r for x in rim]
    for i in range(n):
        j = (i + 1) % n
        st = [(i / n, 0), ((i + 1) / n, 0), ((i + 1) / n, 1), (i / n, 1)]
        normals = [rim[i], rim[j], rim[j], rim[i]] if smooth else None
        face([a[i], a[j], b[j], b[i]], rim[i] + rim[j], key, st, normals)
    if "p" in caps:
        face(a, -axis, key)
    if "q" in caps:
        face(b, axis, "Leg" if key == "Stake" else key)


def leg(i, z):
    theta = 0.52 + i * tau / 3
    return V((cos(theta), sin(theta), 0)) * (0.27 - 0.1 * z / 4.2) + z * Z


def tower():
    # Looking through the triangular truss the alternating front webbing
    # frames a complete series of crosses on the rear face.
    for i in range(3):
        j = (i + 1) % 3
        tube(leg(i, 0.19), leg(i, 4.14), 0.034, 6 + 2 * tier, "Leg")
        for k in range(6):
            z = 0.4 + k * 0.62
            tube(leg(i, z), leg(j, z), 0.026, 3 + (tier == 2), "Zinc", smooth=False, ref=Z)
            if k == 5:
                continue
            p, q = (i, j) if k % 2 else (j, i)
            tube(leg(p, z), leg(q, z + 0.62), 0.018, 3 + (tier == 2), "Brace", smooth=False)
            if i == 0:
                tube(leg(q, z), leg(p, z + 0.62), 0.018, 3 + (tier == 2), "Brace", smooth=False)
        if tier == 2:
            tube(leg(i, 0.231), leg(i, 0.419), 0.05, 5 + 2 * tier, "Leg", "q")
            tube(leg(i, 3.473), leg(i, 3.527), 0.044, 5, "Iron", "pq")


def cup(a):
    # Cup axes are tangential, with a concave inner bowl and a rounded back.
    radial = V((cos(a), sin(a), 0))
    axis = Z.cross(radial)
    p = Z * (hi.z - 0.077)
    c = p + radial * 0.30
    tube(p, c, 0.014, 3 + bool(tier), "Leg")
    count = 6 + 2 * tier
    rim = circle(axis, count, Z)
    lip = [c + 0.077 * d + axis * 0.029 for d in rim]
    outside = [c + 0.062 * d - axis * 0.022 for d in rim]
    inner = c - axis * 0.045
    end = c - axis * 0.054
    for i, u in enumerate(rim):
        j = (i + 1) % count
        v = rim[j]
        ni, nj = (u - axis * 0.65).normalized(), (v - axis * 0.65).normalized()
        face([lip[i], lip[j], outside[j], outside[i]], u + v, "Cup", normals=[u, v, nj, ni])
        face([outside[i], outside[j], end], -axis, "Cup", normals=[ni, nj, -axis])
        if tier:
            s, t = lip[i] - u * 0.011, lip[j] - v * 0.011
            face([lip[i], lip[j], t, s], axis, "Leg")
        else:
            s, t = lip[i], lip[j]
        face([s, t, inner], axis, "Black")


def head():
    # Keep a real gap below each skirt, with only the smaller metal neck
    # in the gap. The overhanging drip lip and sloped shoulder catch light.
    tube(Z * 4.101, Z * 4.48, 0.103, 6 + 2 * tier, "Black", "pq")
    n = (8, 10, 13)[tier]
    rim = circle(Z, n)
    for k in range(3):
        z = 4.085 + k * 0.145
        r = 0.285 - k * 0.003
        profile = [(r, 0), (r - 0.009, 0.061), (r - 0.056, 0.101)]
        if tier:
            profile.insert(0, (r - 0.016, -0.013))
        rings = [[Z * (z + dz) + radius * u for u in rim] for radius, dz in profile]
        for p, q in pairwise(rings):
            for i, u in enumerate(rim):
                j = (i + 1) % n
                v = rim[j]
                slope = (p[i] - q[i]).dot(u) / (q[i].z - p[i].z)
                a, b = (u + Z * slope).normalized(), (v + Z * slope).normalized()
                lo_v, hi_v = (0.012, 0.13) if slope < 0 else ((0.57, 0.97) if slope > 0.45 else (0.042, 0.88))
                uv = [(i / n, lo_v), ((i + 1) / n, lo_v), ((i + 1) / n, hi_v), (i / n, hi_v)]
                face([p[i], p[j], q[j], q[i]], a + b, "Ceramic", uv, [a, b, b, a])
        face(rings[0], -Z, "White")
        face(rings[-1], Z, "Ceramic", [(0.5 + 0.42 * u.x, 0.65 + 0.28 * u.y) for u in rim])
    tube(Z * 4.45, Z * (hi.z - 0.04), 0.031, 6 + 2 * tier, "Leg", "q")
    tube(Z * 4.588, Z * 4.655, 0.05, 5 + tier, "Leg", "pq")
    if tier:
        tube(Z * 4.758, Z * 4.861, 0.055, 6 + tier, "Cup", "pq")
    for k in range(3):
        cup(0.33 + k * tau / 3)
    # The existing vane points partly towards the camera on the panel side.
    along = V((0.36, -0.165, 0)).normalized()
    front = along.cross(Z)
    tail = [x * along + z * Z for x, z in ((0.206, 4.597), (0.403, 4.534), (0.403, 4.744), (0.206, 4.681))]
    f, b = [v + 0.009 * front for v in tail], [v - 0.009 * front for v in tail]
    face(f, front, "Vane", unit)
    face(b, -front, "Vane", unit)
    for i, d in enumerate((-Z, along, Z, -along)):
        j = (i + 1) % 4
        face([f[i], f[j], b[j], b[i]], d, "Vane")
    tube(Z * 4.621, Z * 4.621 + along * 0.394, 0.013, 3 + tier, "Leg")


def instruments():
    box((-0.301, -0.307, 0.90), (0.049, -0.116, 1.40), "Zinc", "Door")
    for z in (1.19, 1.255, 1.32):
        x, y = -0.254, -0.306
        w = 0.256
        a = V((x, y, z + 0.022))
        b = V((x, y - 0.038, z - 0.008))
        face([a, b, b + w * X, a + w * X], Z, "Zinc")
        face([b, b + w * X, b + w * X - 0.013 * Z, b - 0.013 * Z], -Y, "Leg")
        if tier:
            face([a, b, b - 0.013 * Z, a - 0.044 * Z], -X, "Iron")
            face([a + w * X, b + w * X, b - 0.013 * Z + w * X, a - 0.044 * Z + w * X], X, "Iron")
    box((0.22, -0.326, 1.50), (0.66, -0.288, 2.10), "Iron", "Panel", "Panel")
    for z in (1.697, 1.903):
        # A pair of cantilevered arms run from the front spar to the back
        # of the plate, extending beyond both attachment points.
        tube(leg(2, z), V((0.466, -0.269, z)), 0.031, 4, "Zinc", "q", smooth=False, ref=Z)
        if tier:
            tube((0.439, -0.277, z), (0.439, -0.226, z), 0.021, 5, "Leg", "q")
    if tier:
        for z in (0.965, 1.318):
            tube((-0.303, -0.296, z - 0.035), (-0.303, -0.296, z + 0.035), 0.016, 4, "Leg", "pq")
        box((-0.305, -0.311, 1.393), (0.052, -0.11, 1.416), "White", skip="b")


def eye(p, axis):
    # A forged loop rises through the snow on each anchor. The wire's low
    # end passes through its crown, then the white sleeve and tensioner.
    u = (X + (0.32 if axis.x > 0 else -0.32) * Y).normalized()
    v = Z.cross(u)
    count = (4, 6, 8)[tier]
    rows = []
    for i in range(count + 1):
        theta = tau * (0.5 * i / count)
        r = u * cos(theta) + Z * sin(theta)
        rows.append([p + 0.053 * r + 0.019 * (r * cos(a * tau / 3) + v * sin(a * tau / 3)) for a in range(3)])
    for a, b in pairwise(rows):
        for i in range(3):
            j = (i + 1) % 3
            face([a[i], a[j], b[j], b[i]], a[i] + a[j] - 2 * sum(a, V()) / 3, "Leg")


def guy_lines():
    for i in range(3):
        theta = tau / 12 + i * tau / 3
        p = 0.99 * V((cos(theta), sin(theta), 0))
        w = 0.11244 * (X + Y)
        box(p - w, p + w + Z * 0.207, "Iron", skip="bt")
        box(p - w + Z * 0.207, p + w + Z * 0.232, "Snow", skip="b")
        q = leg(i, 3.7)
        tube(leg(i, 3.632), leg(i, 3.729), 0.051, 5 + tier, "Iron", "pq")
        a = p + 0.226 * Z
        d = (q - a).normalized()
        eye(a, d)
        # The turnbuckle has an open centre between the threaded jaws.
        if tier:
            tube(a + d * 0.043, a + d * 0.293, 0.015, 3, "Black")
            tube(a + d * 0.464, q, 0.015, 3 + tier, "Black")
        else:
            tube(a + d * 0.043, q, 0.015, 3, "Black")
        tube(a + d * 0.088, a + d * 0.244, 0.026, 4 + tier, "Sleeve", "pq" if not tier else "")
        if not tier:
            tube(a + d * 0.26, a + d * 0.464, 0.023, 4, "Leg")
        else:
            u = d.cross(Z).normalized()
            for s in (-1, 1):
                tube(a + d * 0.287 + u * 0.023 * s, a + d * 0.463 + u * 0.023 * s, 0.011, 3, "Leg")
            for t in (0.28, 0.456):
                tube(a + d * t, a + d * (t + 0.022), 0.033, 5, "Zinc", "p" if t < 0.4 else "q")
            if tier == 2:
                tube(q - d * 0.133, q - d * 0.045, 0.025, 5, "Zinc")


def foundation():
    box((-0.42, -0.42, 0), (0.42, 0.42, 0.19), "Timber", skip="b")
    # Irregular packed lip. Snow hangs farther over the shaded side.
    corners = [
        (-0.411, -0.36),
        (-0.363, -0.427),
        (0.357, -0.412),
        (0.422, -0.331),
        (0.411, 0.368),
        (0.345, 0.414),
        (-0.384, 0.421),
        (-0.424, 0.332),
    ]
    lower = [V((x, y, 0.151 + 0.032 * sin(16.711 * j))) for j, (x, y) in enumerate(corners)]
    upper = [V((x * 0.95, y * 0.95, 0.237 + 0.011 * cos(11.53 * j))) for j, (x, y) in enumerate(corners)]
    for i, f in enumerate(lower):
        j = (i + 1) % len(lower)
        face([f, lower[j], upper[j], upper[i]], f + lower[j] - 0.312 * Z, "Snow")
        face([upper[i], upper[j], Z * 0.269], Z, "Snow")

    for i in range(3):
        p = leg(i, 0.212)
        w = (X + Y) * 0.084
        box(p - w, p + w + Z * 0.079, "Leg", skip="b")
    pole = V((-0.68, -0.55, 0))
    tube(pole, pole + Z * 1.3, 0.039, 6 + tier * 2, "Stake", "q")
    # The drift, not a fourth stay, defines the outer left and front limits.
    n = 8 + tier * 4
    rim = circle(Z, n)
    rows = []
    stages = [(1, 0), (0.545, 0.287)]
    if tier:
        stages.insert(1, (0.814, 0.177))
    if tier == 2:
        stages.append((0.26, 0.374))
    for k, (scale, h) in enumerate(stages):
        row = []
        for j, u in enumerate(rim):
            v = V((u.x * (pole.x - lo.x), u.y * (pole.y - lo.y), 0))
            f = scale * (1 - 0.119 * abs(sin(18.2 * j + k)) if j % (n // 4) else 1)
            z = h * (1 + 0.10 * cos(j * 15.3 + k))
            row.append(pole + f * v + z * Z)
        rows.append(row)
    apex = pole + 0.439 * Z + 0.032 * X
    for i, u in enumerate(rim):
        j = (i + 1) % n
        v = rim[j]
        for k, (a, b) in enumerate(pairwise(rows)):
            na = [(x + Z * (0.59 + 0.45 * (k + l))).normalized() for x, l in [(u, 0), (v, 0), (v, 1), (u, 1)]]
            face([a[i], a[j], b[j], b[i]], u + v + Z, "Snow", normals=na)
        face([rows[-1][i], rows[-1][j], apex], Z, "Snow", normals=[na[3], na[2], Z])


def build(spec, level):
    global lo, hi, tier
    lo, hi = V(spec["lo"]), V(spec["hi"])
    tier = level
    for store in (vertices, polygons, uv_map, split, colors):
        store.clear()
    cap = spec["cap"] * (2 + tier) // 2
    for part in [tower, head, instruments, guy_lines, foundation]:
        part()
        print(part.__name__, sum(len(p) - 2 for p in polygons))
    mesh = bpy.data.meshes.new("Weather mast")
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
    uv = mesh.uv_layers.new(name="Station")
    uv.data.foreach_set("uv", np.array(uv_map, dtype=np.float32).ravel())
    mesh.normals_split_custom_set(split)
    obj = bpy.data.objects.new("Alpine weather station", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return {"triangles": count, "materials": materials}
