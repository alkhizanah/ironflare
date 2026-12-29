"""Two column cages and three staggered courses of rebar on timber dunnage."""

from charts import CHART, SIZE
from math import sin, cos, pi
from mathutils import Vector as V

vertices, faces, uvs, materials, smooth = [], [], [], [], []
ids = {}
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
UV = [(0, 0), (1, 0), (1, 1), (0, 1)]
metal = {"strap", "wire"}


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
    materials.append(1 if tag in metal else 2 if tag in ("board", "end") else 0)


def count():
    return sum(len(p) - 2 for p in faces)


def bar(a, b, r, n, tag, cap="both", phase=0):
    a, b = V(a), V(b)
    t = (b - a).normalized()
    u = X if abs(t.z) > 0.91 else t.cross(Z).normalized()
    if abs(t.dot(u)) > 0.00001:
        u = (u - t * t.dot(u)).normalized()
    v = t.cross(u)
    d = [r * (cos(phase + i * 2 * pi / n) * u + sin(phase + i * 2 * pi / n) * v) for i in range(n)]
    for i, w in enumerate(d):
        j = (i + 1) % n
        face(
            [a + w, b + w, b + d[j], a + d[j]],
            tag,
            d[j] + w,
            [(0, i / n), (1, i / n), (1, (i + 1) / n), (0, (i + 1) / n)],
            n >= 4,
        )
    if cap == "both":
        face([a + w for w in d], "plug", -t)
    if cap:
        face([b + w for w in d], "plug", t)


def dunnage():
    for x in (-0.75, 0.75):
        section = [(-0.10, 0), (0.10, 0), (0.10, 0.12), (-0.10, 0.12)]
        if tier:
            section = [
                (-0.094, 0),
                (0.093, 0),
                (0.10, 0.008),
                (0.10, 0.109),
                (0.092, 0.12),
                (-0.091, 0.12),
                (-0.10, 0.110),
                (-0.10, 0.007),
            ]
        for s in (-1, 1):
            face(
                [(x + a, s, b) for a, b in section],
                "end",
                Y * s,
                [(0.5 + 5 * a, b / 0.12) for a, b in section],
            )
        for i, (u, h) in enumerate(section):
            a, b = section[i - 1]
            face(
                [(x + a, -1, b), (x + a, 1, b), (x + u, 1, h), (x + u, -1, h)], "board", V((h - b, 0, a - u))
            )


def bundle():
    # Seven, six and five lengths in the order of the stock measured from the source mesh.
    ends = [
        [-0.968, -0.950, -0.931, -0.932, -0.958, -0.907, -0.909],
        [-0.886, -0.962, -0.902, -0.966, -0.88521, -0.964],
        [-0.9892, -0.964, -0.925, -0.927, -0.918],
    ]
    n = (5, 6, 8)[tier]
    r = 0.046
    for row, layers in enumerate(ends):
        for k, left in enumerate(layers):
            y = -0.42 + ((len(layers) - 1) * 0.5 - k) * 0.094
            z = 0.166 + 0.075 * row
            bar((left, y, z), (left + 1.86, y, z), r, n, "stock", "both", pi * 0.5)
    for x in (-0.4, 0.4):
        section = [
            (-0.753, 0.116),
            (-0.087, 0.116),
            (-0.087, 0.182),
            (-0.192, 0.367),
            (-0.648, 0.367),
            (-0.753, 0.182),
        ]
        if tier:
            section = [
                (-0.726, 0.116),
                (-0.114, 0.116),
                (-0.087, 0.146),
                (-0.087, 0.183),
                (-0.19, 0.354),
                (-0.21, 0.366),
                (-0.63, 0.366),
                (-0.65, 0.354),
                (-0.753, 0.183),
                (-0.753, 0.146),
            ]
        for i, (y, z) in enumerate(section):
            a, b = section[i - 1]
            face(
                [(x - 0.031, a, b), (x - 0.031, y, z), (x + 0.031, y, z), (x + 0.031, a, b)],
                "strap",
                V((0, z - b, a - y)),
            )


def stirrup(c, index):
    # Sweep triangular round-stock approximation around the exterior of each corner rod.
    # Use a bevel on the bend and turn the end 135 degrees back into the open cage.
    turns = []
    r = 0.299
    for j, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        diagonal = V((sx, sy, 0))
        if not tier or (tier == 1 and j == 2):
            turns.append((r * diagonal, diagonal))
        else:
            u, v = V((sx, 0, 0)), V((0, sy, 0))
            if sx != sy:
                u, v = v, u
            turns.extend(
                [(r * diagonal - v * 0.019, u + 0.414 * v), (r * diagonal - u * 0.019, v + 0.414 * u)]
            )
    sections = [
        [c + p + 0.012 * d, c + p - 0.006 * d + Z * 0.0104, c + p - 0.006 * d - Z * 0.0104] for p, d in turns
    ]
    for j, ring in enumerate(sections):
        prev = sections[j - 1]
        tag = "turn" if (turns[j][0] - turns[j - 1][0]).length < 0.05 else "stirrup"
        for k in range(3):
            normal = ring[k] + ring[k - 1] - 2 * (c + turns[j][0])
            face([prev[k - 1], ring[k - 1], ring[k], prev[k]], tag, normal)
    side = 1 if index % 2 else -1
    bar(c + V((side * 0.299, -0.263, 0)), c + V((side * 0.224, -0.185, 0.009)), 0.0107, 3, "turn", False)
    if tier:
        for s in (-1, 1):
            m = c + V((s * 0.29, -0.287, 0))
            q = m + V((s * 0.014, -0.014, -0.009)) if tier == 2 else m + 0.003 * Z
            tail = q + V((s * 0.021, -0.006, -0.037))
            if tier == 1:
                face([q - 0.0035 * X, q + 0.0035 * X, tail + 0.0035 * X, tail - 0.0035 * X], "wire", -Y)
            else:
                bar(m + 0.022 * Z, q, 0.0066, 3, "wire", False)
                face([q - 0.0039 * X, q + 0.0039 * X, tail + 0.002 * X, tail - 0.002 * X], "wire", -Y)
                m = c + V((s * 0.287, 0.29, 0))
                face([m - 0.012 * Z, m + 0.013 * Z, m + V((s * 0.029, 0.018, -0.034))], "wire", Y)


def cages():
    for x, y, h, num in [(-0.50, 0.50, 2, 6), (0.5, 0.46, 1.72, 5)]:
        for i, (a, b) in enumerate([(-1, -1), (1, -1), (1, 1), (-1, 1), (0, 1), (0, -1), (-1, 0), (1, 0)]):
            u, v = x + a * 0.28, y + b * 0.28
            start = 0.12 if abs(u) > 0.65 else 0
            bar(
                (u, v, start),
                (u, v, h - 0.04 * (i > 3)),
                0.0202 if i < 4 else 0.0177,
                4 + tier,
                "rod" if i % 3 else "mill",
                "top",
                pi * 0.22,
            )
        for i in range(num):
            stirrup(V((x, y, 0.28 + 0.3 * i)), i)


def make():
    for fn in (dunnage, bundle, cages):
        at = count()
        fn()
        print(fn.__name__, count() - at)
    n = count()
    if n > limit:
        raise ValueError((tier, n, limit))
    prefix = "071 | Reinforcing"
    mesh = bpy.data.meshes.new(prefix + " steel")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(prefix + " steel", mesh)
    bpy.context.scene.collection.objects.link(obj)
    atlas = bpy.data.images.load("/home/siduck/ssd/tmp/rebar_studio/071.jpg")
    atlas.pack()
    for label, rough, metallic, level in [
        (" iron oxide", 0.76, 0.14, 0.175),
        (" bindings", 0.685, 0.28, 0.19),
        (" dunnage", 0.89, 0, 0.10),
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
    uv = mesh.uv_layers.new(name="Reinforcing")
    uv.data.foreach_set("uv", [x for pair in uvs for x in pair])
    assert not mesh.validate(verbose=True)
    for key, f in [("lo", min), ("hi", max)]:
        values = list(map(f, zip(*vertices)))
        print(key, values, spec[key])
        assert max(abs(a - b) for a, b in zip(values, spec[key])) < 0.002
    return n


result = make()
