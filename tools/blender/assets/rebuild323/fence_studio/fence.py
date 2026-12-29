"""Alpine avalanche fence, Z up and the two cross rails facing -Y.

All joinery is laid out in the inclined plane. Keep the original post feet
in place, with a pair of short pivoting legs against their backs.
"""

from math import cos, exp, radians, sin, tau

import bpy
import numpy as np
from mathutils import Vector as V
from paint import bottoms, heights, paint

X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
angle = radians(13)
up = Y * sin(angle) + Z * cos(angle)
front = X.cross(up)
posts = (-0.931, 0.931)
slats = tuple(i * 0.152 for i in range(-5, 6))
rails = (0.62, 1.14)
materials = ("Pales", "Rails", "Cut", "Iron", "Snow")
vertices, polygons, uv_map, split, colors = {}, [], [], [], []


def panel(x, h, depth=0):
    return X * x + up * (h / up.z) + front * depth - Y * 0.02


def face(points, normal, mat="Snow", uv=None, normals=None):
    pts = list(map(V, points))
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
    if uv is None:
        # Project the same snow grain scale on the drift and the rail crowns.
        a = max((b - a for a, b in zip(pts, pts[1:] + pts[:1])), key=lambda v: v.length)
        b = n.cross(a).normalized()
        a = b.cross(n)
        uv = [(p.dot(a) * 2.84, p.dot(b) * 2.84) for p in pts]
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


def plank(p, q, normal, width, depth, lane, bevel=0, ground=False, rail=False):
    # Sweep a sawn board along its grain. The two brace soles are cut level.
    p, q = V(p), V(q)
    along = (q - p).normalized()
    side = along.cross(normal).normalized()
    w, d = width * 0.5, depth * 0.5
    outline = [(-w, -d), (w, -d), (w, d), (-w, d)]
    if bevel:
        b = bevel
        outline = [
            (-w + b, -d),
            (w - b, -d),
            (w, -d + b),
            (w, d - b),
            (w - b, d),
            (-w + b, d),
            (-w, d - b),
            (-w, -d + b),
        ]
        if tier == 1 and lane in range(2, 13) and not rail:
            outline = [(-w, -d), (w, -d), *outline[3:7]]
    start = []
    end = []
    for a, b in outline:
        offset = side * a + normal * b
        bottom = p + offset
        if ground:
            bottom -= along * ((bottom.z - lo.z) / along.z)
        start.append(bottom)
        end.append(q + offset)
    for j, (a, b) in enumerate(outline):
        x, y = outline[j - 1]
        pts = [start[j - 1], start[j], end[j], end[j - 1]]
        # All four edges get grain running the full length, including bevels.
        if b == y:
            s0, s1 = (x + w) / width, (a + w) / width
        elif a == x:
            s0, s1 = (y + d) / depth, (b + d) / depth
        else:
            s0, s1 = (0.049, 0.094) if a < 0 else (0.908, 0.954)
        if rail:
            v0 = (lane + 0.976 - 0.952 * s0) * 0.5
            v1 = (lane + 0.976 - 0.952 * s1) * 0.5
            uv = [(0, v0), (0, v1), (1, v1), (1, v0)]
            mat = "Rails"
        else:
            u0 = (lane + 0.036 + 0.928 * s0) / 16
            u1 = (lane + 0.036 + 0.928 * s1) / 16
            uv = [(u0, 0.006), (u1, 0.006), (u1, 0.994), (u0, 0.994)]
            mat = "Pales"
        face(pts, side * (x + a) + normal * (y + b), mat, uv)
    uv = [((a + w) / width, (b + d) / depth) for a, b in outline]
    if not ground:
        face(start, -along, "Cut", uv)
    face(end, along, "Cut", uv)


def cap(x, h, index):
    # Only the two stout posts retain a little powder, leaving the eleven
    # narrow picket tips exposed. One post sets the height of the asset.
    n = (6, 7, 8)[tier]
    center = panel(x, h)
    # The prevailing wind leaves a thin uneven ledge along the cut end.
    # Follow the original rectangular section, with a scoured patch at one corner.
    bias = -1 if index else 1
    peak = V((x - 0.017 * bias, center.y - 0.013, hi.z - 0.012 * index))
    rim, crown = [], []
    for j in range(n):
        a = tau * (j + 0.41 + index * 0.31) / n
        dx, dy = cos(a), sin(a)
        scale = (dx**6 + dy**6) ** (-1/6)
        w = (0.065 + 0.003 * sin(4.1 * a + index)) * scale * dx
        d = (0.060 + 0.003 * cos(6.7 * a - index)) * scale * dy
        rim.append(center + X * w + front * d - up * 0.002)
        t = 0.728 + 0.094 * sin(2.32 * j + 1.87 * index)
        p = center + X * (w * t - bias * 0.003) + front * (d * t + 0.004)
        p.z = min(peak.z - 0.002, p.z + 0.019 + 0.007 * cos(4.5*j + index))
        crown.append(p)
    normals = [(p - center + Z * 0.019).normalized() for p in rim]
    tops = [(Z + v * 0.52).normalized() for v in normals]
    for j in range(n):
        a, b = rim[j - 1], rim[j]
        face(
            [a, b, crown[j], crown[j - 1]],
            normals[j] + normals[j - 1],
            normals=[normals[j - 1], normals[j], tops[j], tops[j - 1]],
        )
        face([crown[j - 1], crown[j], peak], Z, normals=[tops[j - 1], tops[j], Z])


def rail_center(z):
    return panel(0, z - front.z * 0.092, 0.092)


def brace(x):
    # Each brace is planted on the outer corner of its original footprint.
    # Splay from an inset hinge, maintaining the original rear limit at the sole.
    sign = 1 if x > 0 else -1
    pitch = 0.299
    out = 0.948 * sign
    start = V((out, hi.y - 0.041 * (1 + pitch**2)**0.5, lo.z))
    end = V((0.839 * sign, start.y - (1.217 - lo.z) * pitch, 1.217))
    leg = (end - start).normalized()
    normal = X.cross(leg).normalized()
    side = leg.cross(normal).normalized()
    return start, end, leg, normal, side


def frame():
    for i, x in enumerate(posts):
        top = 1.579 - 0.013 * i
        plank(panel(x, 0), panel(x, top), front, 0.137, 0.124, i, 0.009, ground=True)
        cap(x, top, i)
        start, end, leg, normal, side = brace(x)
        plank(start, end, normal, 0.101, 0.082, 13 + i, 0.006 if tier else 0, ground=True)
    for i, (x, h) in enumerate(zip(slats, heights)):
        bottom = bottoms[i]
        plank(
            panel(x, bottom, 0.0415), panel(x, h, 0.0415), front, 0.092, 0.043, 2 + i, 0.0046 if tier else 0
        )
    for i, z in enumerate(rails):
        c = rail_center(z)
        plank(c + X * lo.x, c + X * hi.x, front, 0.129, 0.064, i, 0.0075, rail=True)


def bolt(p, axis, u, r, segments, washer=False):
    v = axis.cross(u).normalized()
    ring = [u * cos(i * tau / segments) + v * sin(i * tau / segments) for i in range(segments)]
    base = [p + a * r for a in ring]
    uv = [(0.5 + 0.494 * a.dot(u), 0.5 + 0.494 * a.dot(v)) for a in ring]
    if washer:
        inner = [p + a * r * 0.577 + axis * r * 0.156 for a in ring]
        coords = [(0.5 + 0.281 * a.dot(u), 0.5 + 0.281 * a.dot(v)) for a in ring]
        for i in range(segments):
            face(
                [base[i - 1], base[i], inner[i], inner[i - 1]],
                axis,
                "Iron",
                [uv[i - 1], uv[i], coords[i], coords[i - 1]],
            )
        base, uv = inner, coords
    tip = p + axis * r * 0.53
    for i in range(segments):
        norms = [(axis + ring[j] * 0.751).normalized() for j in (i - 1, i)]
        face([base[i - 1], base[i], tip], axis, "Iron", [uv[i - 1], uv[i], (0.5, 0.5)], [*norms, axis])


def fasteners():
    for z in rails:
        c = rail_center(z) + front * 0.0318
        for x in slats:
            bolt(c + X * x, front, X, 0.014, (4, 5, 6)[tier])
        for x in posts:
            bolt(c + X * x, front, X, 0.029, (8, 8, 10)[tier], tier > 0)
    for x in posts:
        start, end, leg, normal, side = brace(x)
        pivot = start + leg * ((1.145 - start.z) / leg.z)
        lateral = side if x > 0 else -side
        # Place the rear bolt through the overlap with the post, not at the
        # centre of the leg, and keep the exposed pin flush with the splayed cheek.
        bolt(pivot - normal * 0.0408 + lateral * 0.024, -normal, side, 0.024,
             (8, 8, 10)[tier], tier > 0)
        bolt(pivot + lateral * 0.0504, lateral, normal, 0.026, (6, 8, 10)[tier], tier == 2)


def snow_rails():
    n = (15, 20, 20)[tier]
    for k, z in enumerate(rails):
        c = rail_center(z) + up * 0.0645
        rng = np.random.default_rng(14 + 17 * k)
        prev = norms = None
        for j in range(n + 1):
            t = j / n
            x = (2 * t - 1) * 0.985
            height = 0.026 + 0.019 * rng.random() + 0.006 * cos(9.1 * t + 1.81 * k)
            if j in (0, n):
                height *= 0.42
            back = -0.032 + rng.uniform(-0.001, 0.008)
            lip = 0.034 + rng.uniform(-0.002, 0.004)
            section = [
                (back, -0.003),
                (-0.009, height),
                (0.023, height * 0.843),
                (lip, -0.001 - 0.013 * rng.random() ** 2),
            ]
            if tier == 2:
                section.insert(3, (lip, height * 0.408))
            row = [c + X * x + front * d + up * h for d, h in section]
            normal = [
                (
                    up * max(0.25, h / height)
                    + front * (d / 0.036)
                    + X * (0.675 * (2 * t - 1) if j in (0, n) else 0.02)
                ).normalized()
                for d, h in section
            ]
            if prev:
                for i in range(1, len(section)):
                    face(
                        [prev[i - 1], row[i - 1], row[i], prev[i]],
                        normal[i] + normal[i - 1],
                        normals=[norms[i - 1], normal[i - 1], normal[i], norms[i]],
                    )
            if j in (0, n):
                face(row, X * x)
            prev, norms = row, normal


def drift():
    # Front accumulation and the thin lee-side fans are one continuous mesh.
    n = (13, 17, 21)[tier]
    rng = np.random.default_rng(1414)
    rows = []
    for j in range(n + 1):
        t = j / n
        # Ease into each thin margin and distribute the leading tongue over
        # several sections, keeping a low apron before the steeper bank.
        x = -0.918 + 1.842 * (t - 0.54 * sin(t * tau) / tau)
        depth = exp(-(((x + 0.154) / 0.47) ** 2))
        lip = min(1.0, (1 - abs(2*t - 1)) * 3.25)
        height = lip * (0.050 + 0.227 * depth + 0.021 * rng.random() + 0.011 * sin(x * 18.5))
        y = -0.117 - 0.041 * lip - 0.408 * depth - 0.020 * rng.random()
        if j in (0, n):
            height = -0.004
        contact = -0.02 + 0.231 * height
        section = [
            (y, lo.z),
            (0.55 * y + 0.45 * (contact - 0.057), height * 0.283),
            (contact - 0.057, height),
            (contact + 0.033, height * 0.583),
            (0.113 + 0.053 * rng.random(), lo.z),
        ]
        if tier:
            section.insert(2, (0.27 * y + 0.73 * (contact - 0.057), height * 0.675))
        if tier == 2:
            section.insert(1, (0.77 * y + 0.23 * (contact - 0.057), height * 0.086))
        rows.append([V((x, d, h)) for d, h in section])
    # Keep the datum at the foremost point without creating a pointed toe.
    stretch = lo.y / min(row[0].y for row in rows)
    for row in rows:
        for p in row:
            if p.y < 0:
                p.y *= stretch
    normals = []
    for j, row in enumerate(rows):
        norm = []
        for i, p in enumerate(row):
            across = rows[min(n, j + 1)][i] - rows[max(0, j - 1)][i]
            along = row[min(i + 1, len(row) - 1)] - row[max(0, i - 1)]
            norm.append(across.cross(along).normalized())
        normals.append(norm)
    for j in range(n):
        for i in range(len(rows[j]) - 1):
            order = ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1))
            pts = [rows[a][b] for a, b in order]
            face(
                pts,
                Z,
                uv=[(p.x * 1.341, p.y * 1.341) for p in pts],
                normals=[normals[a][b] for a, b in order],
            )


def build(spec, level):
    global lo, hi, tier
    lo, hi = V(spec["lo"]), V(spec["hi"])
    tier = level
    for store in (vertices, polygons, uv_map, split, colors):
        store.clear()
    cap = spec["cap"] * (2 + tier) // 2
    for part in [frame, fasteners, snow_rails, drift]:
        part()
        print(part.__name__, sum(len(p) - 2 for p in polygons))
    mesh = bpy.data.meshes.new("Alpine fence")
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
    uv = mesh.uv_layers.new(name="Fence boards")
    uv.data.foreach_set("uv", np.array(uv_map, dtype=np.float32).ravel())
    mesh.normals_split_custom_set(split)
    obj = bpy.data.objects.new("Slatted snow fence", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return {"triangles": count, "materials": materials}
