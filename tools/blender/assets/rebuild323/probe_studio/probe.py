"""A scoop of compacted snow alongside an avalanche probe and shovel."""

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
    if mat in ("Snow", "Chip"):
        if mat == "Chip":
            # A small local cylindrical projection avoids stretching the
            # crushed crystals on steep sides or on the facets of the crest.
            along = Z.cross(n).normalized() if abs(n.z) < 0.985 else X
            up = n.cross(along).normalized()
            mid = sum(pts, V()) / len(pts)
            uv_map.extend(
                [
                    (
                        0.51 + (v - mid).dot(along) * 0.88 + mid.x * 0.29,
                        0.014 + 0.53 * mid.z + (v - mid).dot(up) * 0.53,
                    )
                    for v in pts
                ]
            )
        else:
            # A separate front projection for the excavation prevents the cut
            # wall from collapsing onto the small plan area beneath its lip.
            # Fold the map round the return with a tangent plane at the corner.
            mid = sum(pts, V()) / len(pts)
            if -0.425 < mid.y < -0.203 and -0.174 < mid.x < 0.373 and mid.z > 0.045 and n.z < 0.79:
                along = Z.cross(n).normalized()
                up = n.cross(along)
                for v in pts:
                    d = v - mid
                    uv_map.append((0.39 + mid.x * 0.92 + d.dot(along) * 0.91,
                                   0.759 + mid.z * 0.59 + d.dot(up) * 0.59))
            else:
                uv_map.extend([(0.50 + v.x * (1 - 0.64 * v.z) / 1.5,
                                0.427 + v.y * (1 - 0.73 * v.z) * 0.49) for v in pts])
        split.extend(normals if normals is not None else [n] * len(pts))
        colors.append(0)
        return
    m, u, v = regions[mat]
    tile = size + 2 * border
    uv_map.extend(((np.array(uv) * size + border) / tile + (u, v)) / (4, 2))
    split.extend(normals if normals is not None else [n] * len(pts))
    colors.append(m)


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
        face(b, axis, key)


def probe():
    mount = V((-0.06, 0.02, 0))
    tube(mount + 0.329 * Z, mount + 1.526 * Z, 0.019, 7 + 2 * tier, "Aluminum")
    for i, z in enumerate((0.62, 0.92, 1.22, 1.52)):
        tube(
            mount + (z - 0.022) * Z,
            mount + (z + 0.022) * Z,
            0.029 if i < 3 else 0.025,
            5 + tier,
            "Collar" if i % 2 == 0 else "Steel",
            "pq",
        )
    major, minor = 0.051, 0.017
    c = mount + Z * (hi.z - major - minor)
    steps = (12, 16, 16)[tier]
    n = (4, 5, 6)[tier]
    rows = []
    for k in range(steps):
        a = k * tau / steps
        u = X * sin(a) + Z * cos(a)
        rows.append(
            [
                (c + u * major + minor * w, w)
                for w in [u * cos(i * tau / n) + Y * sin(i * tau / n) for i in range(n)]
            ]
        )
    for p, q in pairwise(rows + [rows[0]]):
        for i in range(n):
            points, ns = zip(p[i - 1], p[i], q[i], q[i - 1])
            face(points, ns[0] + ns[1], "Steel", normals=ns)


def shovel():
    angle = tau * 13 / 360
    axis = Z * cos(angle) + X * sin(angle)
    span = X * cos(angle) - Z * sin(angle)
    p = V((0.22, -0.20, 0.22))

    def point(x, z, y=0):
        return p + x * span + z * axis + y * Y

    n = (6, 8, 10)[tier]
    tube(point(0, 0.301), point(0, 0.531), 0.028, n, "Orange")
    tube(point(0, 0.531), point(0, 0.738), 0.030, n, "Grip", "q")
    for k in (-1, 1):
        tube(point(0, 0.717), point(0.10 * k, 0.879), 0.025, n - 1, "Orange")
    tube(point(-0.110, 0.88), point(0.110, 0.88), 0.025, n, "Orange", "pq")
    # Pressed channel scoop, the lower third sits inside the cut. The folded
    # sides are slightly deeper than the crown running up the middle.
    outline = [(-0.131, 0), (-0.15, 0.22), (-0.1, 0.3), (0.1, 0.3), (0.15, 0.22), (0.131, 0)]
    f = [point(x, z, -0.016) for x, z in outline]
    b = [point(x, z, 0.012) for x, z in outline]
    uv = [(0.5 + x / 0.301, z / 0.3) for x, z in outline]
    face(f, -Y, "Blade", uv)
    face(b, Y, "Blade", uv)
    for i in range(6):
        j = i - 1
        face([f[i], b[i], b[j], f[j]], (f[i] + f[j]) / 2 - point(0, 0.15), "Steel")
    for k in (-1, 1):
        inner = point(k * 0.072, 0.075, -0.015)
        # Narrow pressed stiffeners ending in a tapered stamped ridge.
        a, b = inner - 0.011 * span, inner + 0.011 * span
        c = inner - 0.013 * Y
        d = point(0.072 * k, 0.219, -0.015)
        face([a, c, d], -Y, "Bolt")
        face([b, c, d], -Y, "Steel")
        tube(point(k * 0.093, 0.259, -0.014), point(k * 0.093, 0.259, -0.029), 0.015, n - 1, "Bolt", "q")
        if tier:
            a, b, c = [point(k * x, z, -0.016) for x, z in ((0.131, 0.009), (0.15, 0.22), (0.10, 0.30))]
            d, e = [point(k * x, z, -0.039) for x, z in ((0.12, 0.048), (0.134, 0.215))]
            face([a, b, e, d], span * k, "Steel")
            face([d, e, c], -Y, "Steel")
            face([b, c, e], -Y, "Steel")
            face([a, d, c], -Y, "Steel")
    tube(point(0, 0.092, -0.016), point(0, 0.31, -0.004), 0.035, n, "Fitting", "q")
    if tier == 2:
        for z in (0.559, 0.622, 0.685):
            tube(point(0, z - 0.005), point(0, z + 0.005), 0.033, 6, "Grip")


def snow():
    # Corresponding contours run round the inside cut as well as the outside
    # bank. The near-vertical back of the notch is in front of the blade.
    contours = [
        [
            (-0.6616, 0.00, -0.009),
            (-0.574, -0.27, -0.009),
            (-0.447, -0.486, -0.009),
            (-0.276, -0.565, -0.009),
            (-0.147, -0.602, -0.009),
            (-0.067, -0.54, -0.009),
            (0.051, -0.588, -0.009),
            (0.241, -0.502, -0.009),
            (0.327, -0.52, -0.009),
            (0.495, -0.387, -0.009),
            (0.555, -0.177, -0.009),
            (0.511, 0.103, -0.009),
            (0.385, 0.394, -0.009),
            (0.178, 0.511, -0.009),
            (-0.101, 0.62828, -0.009),
            (-0.324, 0.503, -0.009),
            (-0.536, 0.309, -0.009),
        ],
        [
            (-0.579, 0.015, 0.161),
            (-0.443, -0.226, 0.138),
            (-0.383, -0.359, 0.222),
            (-0.214, -0.43, 0.204),
            (-0.151, -0.415, 0.166),
            (-0.145, -0.348, 0.039),
            (0.003, -0.305, 0.022),
            (0.181, -0.302, 0.022),
            (0.337, -0.352, 0.057),
            (0.416, -0.284, 0.151),
            (0.47, -0.133, 0.19),
            (0.366, 0.069, 0.283),
            (0.313, 0.296, 0.177),
            (0.14, 0.42, 0.252),
            (-0.049, 0.475, 0.139),
            (-0.376, 0.345, 0.245),
            (-0.452, 0.208, 0.153),
        ],
        [
            (-0.433, -0.019, 0.278),
            (-0.352, -0.141, 0.351),
            (-0.245, -0.237, 0.335),
            (-0.166, -0.281, 0.317),
            (-0.119, -0.267, 0.272),
            (-0.072, -0.249, 0.253),
            (0.068, -0.245, 0.278),
            (0.212, -0.265, 0.313),
            (0.287, -0.263, 0.261),
            (0.36, -0.248, 0.246),
            (0.416, -0.171, 0.251),
            (0.349, -0.016, 0.314),
            (0.239, 0.128, 0.332),
            (0.107, 0.241, 0.396),
            (-0.061, 0.283, 0.348),
            (-0.177, 0.205, 0.377),
            (-0.321, 0.128, 0.295),
        ],
        [
            (-0.213, -0.01, 0.382),
            (-0.196, -0.072, 0.401),
            (-0.162, -0.133, 0.369),
            (-0.116, -0.187, 0.371),
            (-0.084, -0.178, 0.339),
            (-0.031, -0.155, 0.351),
            (0.056, -0.16, 0.355),
            (0.185, -0.156, 0.335),
            (0.239, -0.164, 0.333),
            (0.28, -0.141, 0.313),
            (0.301, -0.088, 0.323),
            (0.257, 0.00, 0.368),
            (0.163, 0.069, 0.389),
            (0.076, 0.108, 0.423),
            (-0.038, 0.148, 0.414),
            (-0.11, 0.111, 0.438),
            (-0.17, 0.066, 0.411),
        ],
    ]
    rng = np.random.default_rng(328)
    rows = []
    for k, row in enumerate(contours):
        r = []
        for i, a in enumerate(row):
            v = V(a)
            r.append(v)
            if tier and i % (3 - tier) == 0:
                w = V(row[(i + 1) % len(row)])
                t = v.lerp(w, 0.49)
                t += V(
                    (
                        rng.uniform(-0.024, 0.024),
                        rng.uniform(-0.025, 0.025),
                        rng.uniform(-0.027, 0.027) if k else 0,
                    )
                )
                t.x = max(lo.x, t.x)
                t.y = min(hi.y, t.y)
                r.append(t)
        rows.append(r)
    # Blend area weighted normals within the snow pile but keep some crisp
    # shadow breaks at the lip where a slab has just been pried out.
    tris = []
    for k, (a, b) in enumerate(pairwise(rows)):
        for i in range(len(a)):
            j = i - 1
            tris += [(a[j], a[i], b[i]), (a[j], b[i], b[j])]
    apex = V((-0.034, 0.019, 0.422))
    for i, a in enumerate(rows[-1]):
        tris.append((rows[-1][i - 1], a, apex))
    sums = {}
    for a, b, c in tris:
        n = (b - a).cross(c - a).normalized()
        for v in (a, b, c):
            sums[tuple(v)] = sums.get(tuple(v), V()) + n
    for a, b, c in tris:
        n = (b - a).cross(c - a).normalized()
        ns = []
        for v in (a, b, c):
            normal = sums[tuple(v)].normalized()
            ns.append(n.lerp(normal, 0.67 if n.dot(normal) > 0.34 else 0.30).normalized())
        face([a, b, c], n, "Snow", normals=ns)
    # Return the buried perimeter to the original underground pivot depth.
    for i, v in enumerate(rows[0]):
        face([v, rows[0][i - 1], V((0, 0, lo.z))], -Z, "Snow")


def fragments():
    # Interrupt the edge of the blade with clods left by the last scoop.
    ridges = [(0.161, -0.247, 0.297, 0.064, 0.026),
              (0.273, -0.238, 0.278, 0.056, 0.034),
              (0.376, -0.232, 0.236, 0.043, 0.022)]
    if tier:
        ridges += [(0.101, -0.238, 0.280, 0.046, 0.024),
                   (0.325, -0.237, 0.254, 0.041, 0.025)]
    for i, (x, y, z, r, h) in enumerate(ridges[:3 + tier]):
        c = V((x, y, z))
        # Anchor all four corners behind the vertical face of the scoop.
        # The exposed crest should be the only part that casts a shadow.
        edge = [
            c + V((r, 0.015, -0.056)),
            c + V((0, 0.051, -0.048)),
            c + V((-r, 0.009, -0.057)),
            c + V((0, -0.006, -0.061)),
        ]
        crest = c + V((0.012 * cos(4 * i), 0, h))
        for j in range(4):
            a, b = edge[j - 1], edge[j]
            face([a, b, crest], Z, "Snow", normals=[
                (a - c + Z * 0.075).normalized(), (b - c + Z * 0.075).normalized(), Z])
    # Fist-sized compacted snow, broken off the right edge of the cut.
    blocks = [
        (0.413, -0.423, 0.143, 0.119, 0.184),
        (0.151, -0.56899, 0.104, 0.088, 0.115),
        (0.6748, -0.096, 0.090, 0.097, 0.093),
        (0.554, 0.229, 0.099, 0.086, 0.154),
    ]
    if tier:
        blocks.extend([(0.323, -0.568, 0.046, 0.035, 0.041), (0.619, -0.275, 0.039, 0.044, 0.032)])
    if tier == 2:
        blocks.extend(
            [
                (0.441, -0.594, 0.021, 0.017, 0.027),
                (0.096, -0.485, 0.029, 0.022, 0.035),
                (0.531, -0.305, 0.027, 0.023, 0.026),
            ]
        )
    rng = np.random.default_rng(2808)
    for m, (x, y, rx, ry, h) in enumerate(blocks):
        n = 4 + tier if m < 4 else 4
        lower = []
        upper = []
        c = V((x, y, 0))
        for i in range(n):
            # The forward and rightmost shards fix the footprint. Turn the
            # others independently so the detached faces do not align.
            theta = i * tau / n + (-tau / 4 if m == 1 else 0 if m == 2 else 0.42 + m * 0.41)
            r = V((rx * cos(theta), ry * sin(theta), 0))
            lower.append(c + r - 0.004 * Z)
            upper.append(c + r * rng.uniform(0.60, 1.00) + Z * h * rng.uniform(0.42, 0.97))
        tip = c + V((rx * (0.34 if m % 2 else -0.32), -ry * 0.16, h))
        for i, v in enumerate(lower):
            j = i - 1
            for tri in [
                (lower[j], v, upper[i]),
                (lower[j], upper[i], upper[j]),
                (upper[j], upper[i], tip),
            ]:
                ns = [(p - c + Z * h * 0.19).normalized() for p in tri]
                normal = (tri[1] - tri[0]).cross(tri[2] - tri[0]).normalized()
                face(tri, normal, "Chip", normals=[normal.lerp(a, 0.57).normalized() for a in ns])


def build(spec, level):
    global lo, hi, tier
    lo, hi = V(spec["lo"]), V(spec["hi"])
    tier = level
    for store in (vertices, polygons, uv_map, split, colors):
        store.clear()
    cap = spec["cap"] * (2 + tier) // 2
    for part in [probe, shovel, snow, fragments]:
        part()
        print(part.__name__, sum(len(p) - 2 for p in polygons))
    mesh = bpy.data.meshes.new("Avalanche shovel")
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
    uv = mesh.uv_layers.new(name="Probe")
    uv.data.foreach_set("uv", np.array(uv_map, dtype=np.float32).ravel())
    mesh.normals_split_custom_set(split)
    obj = bpy.data.objects.new("Avalanche rescue tools", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return {"triangles": count, "materials": materials}
