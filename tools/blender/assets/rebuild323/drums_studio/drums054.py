"""Paired timber pallets and four closed-head drums, metres."""

from charts import CHART, SIZE, PINE
from math import sin, cos, pi
from mathutils import Vector as V

vertices, faces, uvs, materials, smooth = [], [], [], [], []
ids = {}
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
UV = [(0, 0), (1, 0), (1, 1), (0, 1)]
metal = {"plug", "washer"}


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
    materials.append(1 if tag in metal else 2 if tag in PINE or tag in ("runner", "end") else 0)


def count():
    return sum(len(p) - 2 for p in faces)


def timber(center, size, direction, top, skip=""):
    # U follows grain on all long faces. End checks cross the board at 90 degrees.
    c = V(center)
    a, b, h = [0.5 * v for v in size]
    dx = direction * a
    dy = Z.cross(direction) * b
    dz = h * Z
    for sign in (-1, 1):
        p = c + sign * dx
        face([p - dy - dz, p + dy - dz, p + dy + dz, p - dy + dz], "end", sign * dx)
        p = c + sign * dy
        face([p - dx - dz, p + dx - dz, p + dx + dz, p - dx + dz], "runner", sign * dy)
        if ("u" if sign > 0 else "d") in skip:
            continue
        p = c + sign * dz
        face([p - dx - dy, p + dx - dy, p + dx + dy, p - dx + dy], top if sign > 0 else "runner", sign * dz)


def pallets():
    for row, (a, b, ys) in enumerate([(-1, -0.04, (-0.93, -0.52, -0.11)), (0, 1, (0.07, 0.50, 0.93))]):
        for y in ys:
            timber((0, y, 0.0175), (2.2, 0.12, 0.035), X, "runner", "d" if not tier else "")
            for x in (-1.005, 0, 1.005):
                timber((x, y, 0.0725), (0.148, 0.12, 0.075), X, "runner", "ud")
        for i in range(7):
            x = (i - 3) * 2.2 / 7
            timber(
                (x, (a + b) / 2, 0.13),
                (b - a, 2.2 / 7 - 0.04, 0.04),
                Y,
                PINE[(i * 5 + row * 2) % 6],
                "d" if not tier else "",
            )


def hardware(c, angle):
    for scale, n, distance, top in [(1, 6, 0.19, 1.020), (0.57, 4 if not tier else 5, -0.204, 1.013)]:
        p = c + V((cos(angle), sin(angle), 0)) * distance
        vectors = [V((cos(angle + 2 * pi * j / n), sin(angle + 2 * pi * j / n), 0)) for j in range(n)]
        steps = (
            [(0.995, 0.043), (top, 0.042)]
            if not tier
            else [(0.996, 0.05), (1.005, 0.049), (1.008, 0.04), (top, 0.04)]
        )
        if scale < 1 and tier:
            steps = [(0.996, 0.045), (top, 0.040)]
        prev = None
        for z, radius in steps:
            ring = [p + Z * z + radius * scale * d for d in vectors]
            if prev is not None:
                for i, d in enumerate(vectors):
                    face(
                        [prev[i - 1], prev[i], ring[i], ring[i - 1]],
                        "plug" if z == top else "washer",
                        d + vectors[i - 1],
                    )
            prev = ring
        face(ring, "plug", Z, [(0.5 + 0.49 * d.x, 0.5 + 0.49 * d.y) for d in vectors])


def barrels():
    for index, (x, y, tag, clock) in enumerate(
        [
            (-0.52, -0.50, "oxide", 2.806),
            (0.52, -0.50, "gold", 0.374),
            (-0.52, 0.50, "slate", 3.728),
            (0.52, 0.50, "neutral", 3.029),
        ]
    ):
        c = V((x, y, 0))
        n = (11, 14, 18)[tier]
        points = [V((cos(2 * pi * i / n + clock), sin(2 * pi * i / n + clock), 0)) for i in range(n)]
        rings = [(0.15, 0.301)]
        if tier == 2:
            rings.append((0.157, 0.302))
        rings.append((0.165, 0.293))
        for z in (0.432, 0.725):
            if tier:
                rings.append((z - 0.016, 0.293))
            rings.extend([(z, 0.304), (z + 0.015, 0.293)])
        rings.extend([(0.997, 0.293), (1.014, 0.301)])
        if tier == 2:
            rings.append((1.014, 0.288))
        rings.append((1.0, 0.282))
        prev = None
        for j, (z, r) in enumerate(rings):
            ring = [c + Z * z + r * d for d in points]
            if prev is not None:
                for i, d in enumerate(points):
                    k = (i + 1) % n
                    a = (rings[j - 1][0] - 0.15) / 0.87
                    b = (z - 0.15) / 0.87
                    if abs(a - b) < 1e-5:
                        b = 1
                    uv = [(i / n, a), ((i + 1) / n, a), ((i + 1) / n, b), (i / n, b)]
                    inside = j == len(rings) - 1
                    normal = Z if inside or abs(z - rings[j - 1][0]) < 1e-5 else d + points[k]
                    face([prev[i], prev[k], ring[k], ring[i]], tag, normal, uv, not inside and normal != Z)
            prev = ring
        face(ring, tag + " lid", Z, [(0.5 + 0.49 * d.x, 0.5 + 0.49 * d.y) for d in points])
        hardware(c, clock)


def make():
    for fn in (pallets, barrels):
        at = count()
        fn()
        print(fn.__name__, count() - at)
    n = count()
    if n > limit:
        raise ValueError((tier, n, limit))
    prefix = "054 | Closed head"
    mesh = bpy.data.meshes.new(prefix + " drums")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(prefix + " drums", mesh)
    bpy.context.scene.collection.objects.link(obj)
    atlas = bpy.data.images.load("/home/siduck/ssd/tmp/drums_studio/054.jpg")
    atlas.pack()
    for label, rough, metallic, level in [
        (" enamel", 0.58, 0.075, 0.061),
        (" plated steel", 0.59, 0.44, 0.284),
        (" pallet", 0.89, 0, 0.135),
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
    uv = mesh.uv_layers.new(name="Closed head")
    uv.data.foreach_set("uv", [x for pair in uvs for x in pair])
    assert not mesh.validate(verbose=True)
    for key, f in [("lo", min), ("hi", max)]:
        values = list(map(f, zip(*vertices)))
        print(key, values, spec[key])
        assert max(abs(a - b) for a, b in zip(values, spec[key])) < 0.002
    return n


result = make()
