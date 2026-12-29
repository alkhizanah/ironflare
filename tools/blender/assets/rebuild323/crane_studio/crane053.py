"""Luffing jib crane. Positive X points aft. Dimensions in metres."""

from charts import CHART, SIZE
from math import sin, cos, pi
from mathutils import Vector as V

vertices, faces, uvs, materials, smooth = [], [], [], [], []
ids = {}
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
UV = [(0, 0), (1, 0), (1, 1), (0, 1)]
metal = {"stud", "bearing", "wire"}


def face(p, tag, normal, uv=None, soft=False):
    p = list(map(V, p))
    if uv is None:
        uv = (
            UV
            if len(p) == 4
            else [
                (0.5 + 0.475 * cos(j * 2 * pi / len(p)), 0.5 + 0.475 * sin(j * 2 * pi / len(p)))
                for j in range(len(p))
            ]
        )
    if (p[1] - p[0]).cross(p[2] - p[0]).dot(normal) < 0:
        p.reverse()
        uv = uv[::-1]
    x, y, w, h = CHART[tag]
    uvs.extend([((x + 4 + (w - 8) * u) / SIZE, (y + 4 + (h - 8) * v) / SIZE) for u, v in uv])
    indices = []
    for pt in p:
        pt = tuple(round(a, 6) for a in pt)
        if pt not in ids:
            ids[pt] = len(vertices)
            vertices.append(pt)
        indices.append(ids[pt])
    assert len(set(indices)) == len(indices)
    faces.append(indices)
    smooth.append(soft)
    materials.append(1 if tag in metal else 2 if tag in ("pad", "weight") else 0)


def count():
    return sum(len(p) - 2 for p in faces)


def box(center, size, tag, omit="", over=None):
    c = V(center)
    for i, axis in enumerate([X, Y, Z]):
        d = axis * size[i] * 0.5
        u = [Y, Z, X][i] * size[(i + 1) % 3] * 0.5
        v = [Z, X, Y][i] * size[(i + 2) % 3] * 0.5
        for s, k in zip((-1, 1), "lrnfdu"[2 * i : 2 * i + 2]):
            if k in omit:
                continue
            a = c + s * d
            face([a - u - v, a + u - v, a + u + v, a - u + v], (over or {}).get(k, tag), axis * s)


def rod(a, b, r, tag="bar", n=4, caps=False):
    a, b = V(a), V(b)
    t = (b - a).normalized()
    u = t.cross(Z if abs(t.z) < 0.95 else Y).normalized()
    v = t.cross(u)
    angle = pi / n if n == 4 else 0
    d = [r * (u * cos(angle + 2 * pi * i / n) + v * sin(angle + 2 * pi * i / n)) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        face([a + d[i], a + d[j], b + d[j], b + d[i]], tag, d[i] + d[j], soft=n >= 5)
    if caps:
        face([a + e for e in d], tag, -t)
        face([b + e for e in d], tag, t)


def cheek(outline, y, thick, tag):
    p = [V((x, y - thick / 2, z)) for x, z in outline]
    q = [v + Y * thick for v in p]
    face(p, tag, -Y)
    face(q, tag, Y)
    mid = sum(p, V()) / len(p)
    for i in range(len(p)):
        face([p[i - 1], p[i], q[i], q[i - 1]], tag, (p[i] + p[i - 1]) * 0.5 - mid)


sides = (-1, 1)


def mast():
    for i in range(16):
        h = 1.20 + i * (41.3 / 15)
        for s in sides:
            for t in sides:
                p = V((1.28 * s, 1.28 * t, h))
                box(p, (0.51, 0.51, 0.41), "node", "d" if i == 15 else "u" if i == 0 else "du")
                if not i:
                    foot = V((s * 3, t * 3, 0.45))
                    box(foot, (1.8, 1.8, 0.90), "pad")
                    box(foot + 0.525 * Z, (1.18, 1.18, 0.15), "bearing", "d")
                    box(foot + 0.68 * Z, (1.06, 1.06, 0.16), "node", "d")
                    rod(foot + 0.76 * Z, p, 0.215, "plate", 4)
                    rod(foot + 0.7 * Z, p + 4.09 * Z, 0.273, "post", 6 + 2 * tier)
                    rod(p, p + Z * 41.2, 0.216, "post", 6 + 2 * tier)
                    for a in sides:
                        for b in sides:
                            axis = foot + V((a * 0.4, b * 0.4, 0.76))
                            rod(axis, axis + Z * 0.14, 0.091, "stud", 4 + tier, True)
                    if tier:
                        box(p + 4.08 * Z, (0.59, 0.59, 0.66), "plate")
                        rod(p + 4.08 * Z - 0.41 * Y, p + 4.08 * Z + 0.41 * Y, 0.14, "stud", 8, True)
                if i < 15:
                    end = p + Z * (41.3 / 15)
                    rod(p, end - 2 * p.x * X, 0.128, "bar", 4 + tier)
                    rod(p, end - 2 * p.y * Y, 0.128, "bar", 4 + tier)
            for axis in (X, Y):
                loc = axis * 1.28 * s + h * Z
                dy = Z.cross(axis) * 1.28
                rod(loc - dy, loc + dy, 0.128, "bar", 4 + tier)
    for x in (0.55, 1.0):
        rod((x, 0, 1.12), (x, 0, 42.42), 0.053, "stud", 4)
    for i in range(46 + 45 * tier):
        h = 1.3 + 40.5 * i / (45 + 45 * tier)
        rod((0.55, 0, h), (1, 0, h), 0.035, "stud", 3 if not tier else 4)
    for h in [1.22, 10, 22, 33, 42.2]:
        rod((1.27, 0, h), (0.55, 0, h), 0.07, "bearing")


def deck():
    # Lower side cab straddles the maintenance platform below the slewing deck.
    box((-0.575, -2.075, 40.975), (2.25, 1.45, 0.25), "plate")
    box((-0.575, -2.075, 41.475), (2.05, 1.25, 0.75), "cab", "du")
    box((-0.575, -2.075, 42.421), (1.94, 1.17, 1.15), "window", "du")
    box((-0.575, -2.08, 43.096), (2.29, 1.44, 0.24), "cab")
    for x in (-1.55, -0.62, 0.41):
        for y in (-1.49, -2.66):
            box((x, y, 42.416), (0.107, 0.12, 1.18), "plate", "du")
    for x in (-1.265, 0.345):
        rod((x, -1.278, 39.73), (x, -2.57, 40.935), 0.126, "plate")
        rod((x, -1.27, 40.94), (x, -2.65, 40.94), 0.129, "bar")
    if tier:
        box((-0.575, -2.71, 41.822), (2.07, 0.096, 0.064), "bearing")
        box((-0.575, -2.724, 42.456), (2.06, 0.073, 0.052), "cab")
        for x in (-1.38, 0.27):
            box((x, -2.74, 43.125), (0.17, 0.207, 0.092), "stud")
    if tier == 2:
        for s in sides:
            for h in (3.95, 12.21, 20.48, 28.73, 36.99):
                for t in sides:
                    p = V((1.28 * t, s * 1.522, h))
                    rod(p, p + Y * s * 0.071, 0.108, "stud", 6, True)
                    p = V((t * 1.522, s * 1.28, h))
                    rod(p, p + X * t * 0.071, 0.108, "stud", 6, True)
    for d, u, r, tag in [(42.36, 42.8, 1.60, "plate"), (42.8, 43.3, 1.344, "bearing")]:
        rod((0, 0, d), (0, 0, u), r, tag, 12 + 4 * tier, True)
    if tier:
        rod((0, 0, 43.12), (0, 0, 43.27), 1.47, "sill", 16, True)
        for i in range(12 if tier == 1 else 20):
            a = 2 * pi * i / (12 if tier == 1 else 20)
            p = V((cos(a) * 1.475, sin(a) * 1.475, 42.79))
            rod(p, p + Z * 0.089, 0.07, "stud", 4, True)
    box((4.4, 0, 43.475), (12.3, 2.60, 0.45), "bright", over={"d": "sill"})
    box((5.85, 0, 43.2), (8.1, 2.30, 0.11), "bearing", "u")
    for x in (8.33, 9.29, 10.25):
        box((x, 0, 42.30), (0.86, 2.9, 1.8), "weight")
        box((x, 0, 43.23), (0.41, 1.55, 0.11), "stud", "du")
    box((4.285, 0, 44.795), (2.15, 2.36, 2.21), "cab", "ud")
    box((4.285, 0, 45.954), (2.44, 2.55, 0.134), "cab")
    box((6.371, 0, 44.536), (2.04, 2.25, 1.684), "housing", "dl")
    for s in sides:
        y = s * 1.24
        for lo, hi in [(-0.20, 2.9), (7.70, 10.45)]:
            for x in (lo, (lo + hi) / 2, hi):
                rod((x, y, 43.67), (x, y, 44.75), 0.069, "bar")
            for h in (44.20, 44.75):
                rod((lo, y, h), (hi, y, h), 0.055, "bar")
        box((4.237, s * 1.192, 44.897), (1.61, 0.074, 1.495), "black", "f" if s == -1 else "n")
        box((4.237, s * 1.236, 44.897), (1.47, 0.04, 1.351), "window", "f" if s == -1 else "n")
        box((6.371, s * 1.137, 44.585), (1.587, 0.05, 0.985), "grille", "f" if s == -1 else "n")
        if tier:
            box((4.237, s * 1.266, 44.73), (1.55, 0.046, 0.096), "cab")
            box((4.69, s * 1.256, 44.895), (0.059, 0.08, 1.44), "bearing")
            box((4.272, s * 1.252, 45.798), (1.89, 0.224, 0.063), "cab")
            box((4.40, s * 1.30, 43.37), (12.30, 0.086, 0.081), "plate")
        top = V((3.19, s * 0.25, 50.75))
        rod((0.154, s * 1.05, 43.64), top, 0.199, "post", 6 + tier)
        rod((6.688, s * 0.915, 45.31), top, 0.181, "post", 6 + tier)
        rod((10.30, s * 1.014, 43.66), top, 0.066, "wire", 4 + tier)
    for h in (44.2, 44.75):
        rod((10.45, -1.24, h), (10.45, 1.24, h), 0.056, "bar")
    box((3.195, 0, 44.934), (0.065, 2.053, 1.51), "window", "r")
    rod((3.157, 0, 44.19), (3.157, 0, 45.67), 0.066, "cab")
    rod((3.19, -0.43, 50.75), (3.19, 0.43, 50.75), 0.316, "plate", 8 + 4 * tier, True)
    rod((3.19, -0.48, 50.75), (3.19, 0.48, 50.75), 0.159, "bearing", 6 + tier, True)


def jib():
    start = V((-1.494, 0, 43.99))
    end = V((-39.535, 0, 57.685))
    up = (end - start).normalized().cross(-Y)
    for s in sides:
        cheek(
            [
                (-2.79, 44.29),
                (-1.66, 43.615),
                (-0.94, 43.615),
                (-1.02, 44.42),
                (-1.91, 45.26),
                (-2.397, 45.08),
            ],
            s * 0.57,
            0.27,
            "plate",
        )
        cheek(
            [
                (-40.015, 57.475),
                (-39.75, 57.181),
                (-38.44, 57.13),
                (-38.51, 57.84),
                (-39.491, 58.20),
                (-39.93, 58.023),
            ],
            s * 0.31,
            0.15,
            "bright",
        )
        rod(
            (3.19, s * 0.25, 50.75 - 0.194 * s),
            (-39.535, s * 0.271, 58.046 - 0.145 * s),
            0.064,
            "wire",
            4 + tier,
        )
        if tier:
            rod((-1.495, s * 0.71, 44.034), (-1.495, s * 0.83, 44.034), 0.346, "sill", 8, True)
            for x, h in [(-1.775, 44.68), (-2.226, 44.54), (-1.267, 44.482)]:
                rod((x, s * 0.689, h), (x, s * 0.766, h), 0.084, "stud", 6, True)
    rod((-1.495, -0.91, 44.034), (-1.495, 0.91, 44.034), 0.227, "bearing", 8 + 4 * tier, True)
    rod((-39.535, -0.271, 57.685), (-39.535, 0.271, 57.685), 0.57418, "bearing", 12 + 4 * tier, True)
    rod((-39.535, -0.434, 57.685), (-39.535, 0.434, 57.685), 0.202, "stud", 8 + 2 * tier, True)

    def lower(i, s):
        width = 0.328 if i in (0, 15) else 0.79
        return start.lerp(end, i / 15) + s * width * Y

    def upper(i):
        height = {0: 0.955, 12: 1.17, 13: 0.834, 14: 0.411}.get(i, 1.49)
        return start.lerp(end, (i + 0.5) / 15) + up * height

    points = [start, upper(0), upper(1), upper(11), upper(12), upper(13), upper(14), end + 0.06 * up]
    for a, b in zip(points, points[1:]):
        rod(a, b, 0.184, "post", 6 + tier)
    for s in sides:
        for i, j in [(0, 1), (1, 14), (14, 15)]:
            rod(lower(i, s), lower(j, s), 0.18, "post", 6 + tier)
        for i in range(15):
            for j in (i, i + 1):
                rod(lower(j, s), upper(i), 0.13, "bar", 4 + tier)
            if tier == 2:
                a = lower(i, s)
                t = (end - start).normalized() * 0.105
                rod(a - t, a + t, 0.187, "plate", 6, True)
    for i in range(15):
        side = 1 if i % 2 else -1
        rod(lower(i, side), lower(i + 1, -side), 0.101, "plate", 4)
        if tier and i:
            rod(lower(i, -1), lower(i, 1), 0.086, "plate", 4)


def hook():
    x = -40.05527
    rod((x, 0, 35.42), (x, 0, 57.685), 0.066, "wire", 4 + tier)
    box((x, 0, 34.85), (0.84, 0.56, 1.3), "bright")
    box((x, 0, 34.80), (0.88, 0.60, 0.254), "plate")
    rod((x, -0.341, 34.8), (x, 0.341, 34.8), 0.164, "bearing", 8 + 2 * tier, True)
    rod((x, 0, 33.81), (x, 0, 34.25), 0.114, "wire", 6 + tier)
    if tier:
        rod((x, 0, 35.487), (x, 0, 35.695), 0.15, "bearing", 6, True)
        rod((x, 0, 34.056), (x, 0, 34.21), 0.178, "bearing", 6, True)
        for delta in [-0.262, 0.262]:
            rod((x + delta, -0.303, 35.29), (x + delta, 0.303, 35.29), 0.073, "stud", 6, True)
    p = V((x, 0, 33.836))
    steps = 6 + 3 * tier
    for i in range(steps + 1):
        a = pi * (0.62 + 1.45 * i / steps)
        q = V((x + 0.331 * cos(a), 0, 33.261 + 0.34 * sin(a)))
        rod(p, q, 0.093 if i < steps else 0.06, "wire", 6, True)
        p = q


def make():
    for fn in (mast, deck, jib, hook):
        at = count()
        fn()
        print(fn.__name__, count() - at)
    n = count()
    if n > limit:
        raise ValueError((tier, n, limit))
    prefix = "053 | Luffing"
    mesh = bpy.data.meshes.new(prefix + " crane")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(prefix + " crane", mesh)
    bpy.context.scene.collection.objects.link(obj)
    atlas = bpy.data.images.load("/home/siduck/ssd/tmp/crane_studio/053.jpg")
    atlas.pack()
    for label, rough, metallic, level in [
        (" enamel", 0.768, 0.01, 0.057),
        (" galvanised hardware", 0.696, 0.275, 0.31),
        (" concrete", 0.91, 0, 0.095),
    ]:
        mat = bpy.data.materials.new(prefix + label)
        mat.use_nodes = True
        bs = mat.node_tree.nodes.get("Principled BSDF")
        tx = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tx.location = (-340, 375)
        tx.image = atlas
        mat.node_tree.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
        bs.inputs["Roughness"].default_value = rough
        bs.inputs["Metallic"].default_value = metallic
        bs.inputs["Specular IOR Level"].default_value = level
        mesh.materials.append(mat)
    mesh.polygons.foreach_set("material_index", materials)
    mesh.polygons.foreach_set("use_smooth", smooth)
    uv = mesh.uv_layers.new(name="Lifting gear")
    uv.data.foreach_set("uv", [x for pair in uvs for x in pair])
    assert not mesh.validate(verbose=True)
    for key, f in [("lo", min), ("hi", max)]:
        values = list(map(f, zip(*vertices)))
        print(key, values, spec[key])
        assert max(abs(a - b) for a, b in zip(values, spec[key])) < 0.002
    return n


result = make()
