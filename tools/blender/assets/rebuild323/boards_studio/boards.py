"""Three cambered snowboards stored in a steel rental rack, in metres.

Local +Y runs from the toe rail into the lattice. The board and binding
profiles use the same lean so that the pads sit on the sloping top sheets.
"""

from itertools import pairwise
from math import cos, sin, tau

import bpy
import numpy as np
from mathutils import Vector as V
from paint import enamel, paint

X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
materials = ("Steel", "Snow", "Strap", "Rubber", "Spring", "Core", "Cuff", *enamel)
vertices, polygons, uv_map, split, colors = {}, [], [], [], []
centers = (-0.531, 0.0, 0.531)


def face(points, normal, mat="Steel", uv=None, normals=None):
    pts = list(map(V, points))
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
    if uv is None:
        a = max((b - a for a, b in zip(pts, pts[1:] + pts[:1])), key=lambda x: x.length)
        b = n.cross(a).normalized()
        a = b.cross(n)
        st = np.array([(p.dot(a), p.dot(b)) for p in pts])
        size = np.maximum(0.0001, np.ptp(st, axis=0))
        uv = (st - st.min(0)) / size
        if mat == "Steel":
            scale = min(0.985, 0.138 * size[0] / size[1])
            seed = (sum(pts[0]) * 12.752) % 1
            uv[:, 0] = uv[:, 0] * scale + seed * (1 - scale)
        elif mat == "Snow":
            uv = st * 2.3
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


def rect(u0, u1, v0=0, v1=1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def tube(start, end, width, height, axis, skip="", bevel=0):
    # Hollow structural sections are closed at visible ends by welded caps.
    p, q = V(start), V(end)
    along = (q - p).normalized()
    a, b = axis, along.cross(axis)
    w, h = width / 2, height / 2
    r = bevel
    outline = [(-w, -h), (w, -h), (w, h), (-w, h)]
    if bevel:
        outline = [
            (-w + r, -h),
            (w - r, -h),
            (w, -h + r),
            (w, h - r),
            (w - r, h),
            (-w + r, h),
            (-w, h - r),
            (-w, -h + r),
        ]
    rim = [a * x + b * y for x, y in outline]
    for j, v in enumerate(rim):
        u = rim[j - 1]
        face([p + u, q + u, q + v, p + v], u + v)
    if "p" not in skip:
        face([p + v for v in rim], -along)
    if "q" not in skip:
        face([q + v for v in rim], along)


def drift(p, q, axis, radius, depth, steps, seed):
    p, q = V(p), V(q)
    along = (q - p).normalized()
    rng = np.random.default_rng(seed)
    # Taper the rolling crest towards each end while keeping the lip on the beam.
    rim = [(-0.984, -0.099), (-0.748, 0.798), (0.054, 1), (0.786, 0.737), (0.964, -0.099)]
    if steps <= 2 or radius < 0.033:
        rim = [(-1, -0.09), (0.022, 1), (1, -0.09)]
    prev = prevn = None
    for j in range(steps + 1):
        t = j / steps
        end = j in (0, steps)
        z = 0.39 if end else rng.uniform(0.706, 1)
        if steps == 2 and radius < 0.046 and end:
            z = 0.746
        if j == steps // 2:
            z = 1
        center = p.lerp(q, t)
        row = []
        normal = []
        for k, (u, v) in enumerate(rim):
            a = radius * u * (0.831 if end else rng.uniform(0.893, 1.038))
            b = depth * v * (z if v > 0 else 1)
            row.append(center + a * axis + b * Z)
            normal.append(
                (
                    axis * u + Z * max(0.26, v) + along * ((2 * t - 1) * 0.84 if end else 0.086 * sin(32 * t))
                ).normalized()
            )
        if prev:
            for k in range(1, len(rim)):
                norms = [prevn[k - 1], normal[k - 1], normal[k], prevn[k]]
                face(
                    [prev[k - 1], row[k - 1], row[k], prev[k]],
                    normal[k - 1] + normal[k],
                    "Snow",
                    normals=norms,
                )
        if end:
            face(row, along * (2 * t - 1), "Snow")
        prev, prevn = row, normal


def rivet(pos, axis, radius, n=6):
    p = V(pos)
    ring = [
        p + radius * (X * cos(j * tau / n) + axis.cross(X).normalized() * sin(j * tau / n)) for j in range(n)
    ]
    for j, v in enumerate(ring):
        u = ring[j - 1]
        face([u, v, p + axis * radius * 0.54], axis, "Spring", [(0, 0.12), (1, 0.12), (0.5, 0.211)])


def rack():
    bevel = (0, 0.008, 0.011)[tier]
    for s in (-1, 1):
        x = 0.922 * s
        tube((x, lo.y, 0.056), (x, hi.y, 0.056), 0.122, 0.112, X, bevel=bevel)
        tube((x, 0.15, 0.109), (x, 0.15, 2.144), 0.114, 0.127, X, "pq", bevel)
        drift((x, lo.y + 0.009, 0.112), (x, -0.049, 0.112), X, 0.059, 0.044, 2 + tier * 2, 167 + s)
        if tier == 2:
            drift((x, 0.215, 0.112), (x, 0.438, 0.112), X, 0.061, 0.032, 2 + tier, 741 + s)
    tube((lo.x, 0.146, 2.197), (hi.x, 0.146, 2.197), 0.197, 0.126, Y, bevel=bevel)
    drift((-0.968, 0.146, 2.26), (0.968, 0.146, 2.26), Y, 0.101, hi.z - 2.26, (8, 11, 18)[tier], 61)
    tube((-0.929, -0.319, 0.152), (0.929, -0.319, 0.152), 0.169, 0.088, Y, bevel=bevel)
    for i in range(5):
        z = 0.523 + i * 0.292
        tube((-0.875, 0.097, z), (0.875, 0.097, z), 0.044, 0.042, Y, "pq")
    for i in range(6):
        x = (i - 2.5) * 0.285
        tube((x, 0.137, 0.501), (x, 0.137, 2.151), 0.032, 0.041, X, "q")
        tube((x, -0.172, 2.041), (x, 0.138, 2.041), 0.066, 0.063, X, "q")
        drift((x, -0.169, 2.072), (x, -0.064, 2.072), X, 0.037, 0.027 + 0.004 * sin(i * 7), 2, 6 + i)
        if tier == 2:
            for j in range(5):
                rivet((x, 0.1575, 0.523 + j * 0.292), Y, 0.015, 5)
    # Decks are individually trapped between the two raised flanges of each shoe.
    for i, x in enumerate(centers):
        tube((x - 0.146, -0.387, 0.221), (x + 0.146, -0.387, 0.221), 0.038, 0.063, Y)
        tube((x - 0.146, -0.253, 0.217), (x + 0.146, -0.253, 0.217), 0.035, 0.057, Y)
        if tier:
            for s in (-1, 1):
                tube((x + 0.147 * s, -0.401, 0.218), (x + 0.147 * s, -0.241, 0.218), 0.023, 0.054, X)
        drift((x - 0.127, -0.377, 0.25), (x + 0.133, -0.377, 0.25), Y, 0.031, 0.037, 2 + tier, 177 + i)


def deck_y(z):
    return -0.313 + (z - 0.209) * 0.257


def deck(x, index, mat):
    # Width varies independently from camber. Each nose curls out beyond
    # the tangent at its contact with the rack. End faces close the laminate.
    profile = [
        (0.196, 0.062, -0.33),
        (0.244, 0.125, -0.306),
        (0.334, 0.166, deck_y(0.334)),
        (0.474, 0.174, deck_y(0.474)),
        (0.984, 0.148, deck_y(0.984)),
        (1.429, 0.161, deck_y(1.429)),
        (1.591, 0.176, 0.043),
        (1.692, 0.173, 0.063),
        (1.784, 0.157, 0.049),
        (1.852, 0.123, 0.006),
        (1.904, 0.073, -0.054),
        (1.917, 0.018, -0.084),
    ]
    if tier:
        profile.extend(
            [
                (0.214, 0.099, -0.323),
                (0.286, 0.151, -0.291),
                (1.742, 0.168, 0.06),
                (1.88, 0.103, -0.02),
                (1.913, 0.044, -0.07),
            ]
        )
    if tier == 2:
        profile.extend(
            [
                (0.408, 0.173, deck_y(0.408)),
                (1.234, 0.151, deck_y(1.234)),
                (1.641, 0.176, 0.056),
                (1.817, 0.143, 0.032),
                (1.893, 0.088, -0.036),
            ]
        )
    profile.sort()
    sections = []
    for z, r, y in profile:
        f = max(0, (z - 1.691) / 0.226) ** 2
        sections.append((V((x, y + (index - 1) * 0.019 * f, z + (1 - index) * 0.021 * f - 0.032 * f)), r))
    rings = []
    for i, (p, r) in enumerate(sections):
        tangent = (sections[min(i + 1, len(sections) - 1)][0] - sections[max(0, i - 1)][0]).normalized()
        n = X.cross(tangent)
        ring = [
            p + X * (r * s) + n * ((0.014 - 0.007 * max(0, (p.z - 1.731) / 0.18)) * h)
            for h, s in ((1, -1), (1, 1), (-1, 1), (-1, -1))
        ]
        rings.append((ring, n, (p.z - 0.196) / (sections[-1][0].z - 0.196)))
    for (a, n, t), (b, m, v) in pairwise(rings):
        for k in range(4):
            j = (k + 1) % 4
            pts = [a[k], a[j], b[j], b[k]]
            if k % 2:
                face(pts, X * (2 - k), "Core", rect(0, 1, t, v))
            else:
                s = 1 - k
                face(
                    pts,
                    (n + m) * s,
                    mat,
                    rect(0.25 * k + 0.002, 0.25 * k + 0.498, 0.001 + t * 0.998, 0.001 + v * 0.998),
                    [n * s, n * s, m * s, m * s],
                )
    for end in (0, -1):
        pts, n, t = rings[end]
        face(pts, n.cross(X) * (t * 2 - 1), "Core", [(0, 0), (0, 1), (1, 1), (1, 0)])


def boards():
    for i, (x, mat) in enumerate(zip(centers, enamel)):
        deck(x, i, mat)


def bindings():
    for x in centers:
        for h in (0.621, 1.349):
            binding(x, h)


def binding(x, h):
    out = V((0, -1, 0.257)).normalized()
    up = out.cross(X)
    foot = V((x, deck_y(h), h)) + out * 0.013

    # Footbed and ratchet follow a slight diagonal across the deck.
    def p(u, v, d):
        return foot + X * u + up * (v - 0.259 * u) + out * d

    outline = [(-0.137, -0.062), (0.135, -0.062), (0.135, 0.078), (-0.137, 0.078)]
    if tier:
        outline = [
            (-0.101, -0.078),
            (0.098, -0.078),
            (0.141, -0.041),
            (0.138, 0.059),
            (0.099, 0.087),
            (-0.098, 0.087),
            (-0.14, 0.059),
            (-0.141, -0.036),
        ]
    upper = [p(u, v, 0.055) for u, v in outline]
    base = [p(u, v, -0.007) for u, v in outline]
    face(upper, out, "Rubber", [(0.5 + u * 3.53, 0.5 + v * 5.73) for u, v in outline])
    for j, a in enumerate(upper):
        face([a, upper[j - 1], base[j - 1], base[j]], a + upper[j - 1] - foot * 2, "Rubber")

    # Curved highback flares and kicks forward above the ankle strap.
    spine = [
        (0.028, -0.008, 0.109, 0.033),
        (0.166, 0.033, 0.082, 0.052),
        (0.217, 0.054, 0.069, 0.081),
        (0.248, 0.059, 0.046, 0.122),
    ]
    if tier:
        spine = [
            spine[0],
            spine[1],
            (0.216, 0.052, 0.073, 0.084),
            (0.245, 0.059, 0.058, 0.11),
            (0.256, 0.059, 0.035, 0.12),
        ]
    if tier == 2:
        spine.insert(2, (0.194, 0.046, 0.078, 0.069))
    old = None
    for k, (v, u, r, d) in enumerate(spine):
        row = [p(u + r * side, v, d + layer * 0.014) for side, layer in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        if old:
            for i, normal in enumerate((out, X, -out, -X)):
                j = (i + 1) % 4
                uv = rect(0, 1, (spine[k - 1][0] - 0.028) / 0.23, (v - 0.028) / 0.23)
                face([old[i], old[j], row[j], row[i]], normal, "Cuff" if i == 0 else "Rubber", uv)
        old = row
    face(old, up, "Rubber")

    # Closed, raised leather arch, with a separate worn metal clasp at its toe.
    prev = prior = None
    n = (4, 6, 8)[tier]
    for i in range(n + 1):
        a = i * tau / (2 * n)
        u = -0.123 * cos(a)
        d = 0.038 + 0.154 * sin(a)
        v = 0.002 + 0.037 * sin(a)
        axis = (out * sin(a) - X * cos(a)).normalized()
        loop = [
            p(u, v + dy, d) + axis * depth
            for dy, depth in ((-0.046, 0.012), (0.046, 0.012), (0.046, -0.012), (-0.046, -0.012))
        ]
        if prev:
            for k, norm in enumerate((axis + prior, up, -axis - prior, -up)):
                j = (k + 1) % 4
                if k == 0:
                    face(
                        [prev[k], loop[k], loop[j], prev[j]],
                        norm,
                        "Strap",
                        rect((i - 1) / n, i / n),
                        [prior, axis, axis, prior],
                    )
                else:
                    face([prev[k], loop[k], loop[j], prev[j]], norm, "Rubber")
        prev, prior = loop, axis

    def clasp(u0, u1, v, r, d, slope, mat):
        panel = [p(u, v + dy, d - slope * (u - u0)) for u, dy in ((u0, -r), (u1, -r), (u1, r), (u0, r))]
        face(panel, out, mat, rect(0, 1))
        for k, norm in enumerate((-X, -up, X, up)):
            a, b = panel[k - 1], panel[k]
            face([a, b, b - out * 0.026, a - out * 0.026], norm, "Rubber")

    clasp(0.028, 0.078, 0.034, 0.034, 0.211, 0.546, "Spring")
    if tier == 2:
        for s in (-1, 1):
            rivet(p(s * 0.096, -0.042, 0.056), out, 0.013)


def build(spec, level):
    global lo, hi, tier
    lo, hi = V(spec["lo"]), V(spec["hi"])
    tier = level
    for store in (vertices, polygons, uv_map, split, colors):
        store.clear()
    cap = spec["cap"] * (2 + tier) // 2
    for part in [rack, boards, bindings]:
        part()
        print(part.__name__, sum(len(p) - 2 for p in polygons))
    mesh = bpy.data.meshes.new("Alpine gear")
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
    uv = mesh.uv_layers.new(name="Equipment")
    uv.data.foreach_set("uv", np.array(uv_map, dtype=np.float32).ravel())
    mesh.normals_split_custom_set(split)
    obj = bpy.data.objects.new("Snowboard rack", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return {"triangles": count, "materials": materials}
