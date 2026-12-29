"""Twin temporary welded fence. Spur-mounted outer rails, central coupling plates."""

from charts import CHART, SIZE
from math import sin, cos, pi
from mathutils import Vector as V

vertices, faces, uvs, materials, smooth = [], [], [], [], []
ids = {}
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
UV = [(0, 0), (1, 0), (1, 1), (0, 1)]
ballast = {"foot", "edge", "crown"}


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
    materials.append(1 if tag in ballast else 2 if tag == "strip" else 0)


def count():
    return sum(len(p) - 2 for p in faces)


def block(c, size, tag, omit=""):
    c = V(c)
    for i, axis in enumerate((X, Y, Z)):
        d = size[i] * 0.5 * axis
        u = [Y, X, X][i] * 0.5 * size[[1, 0, 0][i]]
        v = [Z, Z, Y][i] * 0.5 * size[[2, 2, 1][i]]
        for s, k in zip((-1, 1), "lrnfdu"[2 * i : 2 * i + 2]):
            if k in omit:
                continue
            a = c + s * d
            face([a - u - v, a + u - v, a + u + v, a - u + v], tag, s * axis)


def tube(c, axis, start, end, width, tag, bevel=0, closed=False):
    a = V(c) + axis * start
    b = V(c) + axis * end
    u = X if axis == Z else Z
    v = axis.cross(u)
    r = width * 0.5
    if bevel > 0:
        h = r - bevel
        section = [(-h, -r), (h, -r), (r, -h), (r, h), (h, r), (-h, r), (-r, h), (-r, -h)]
    else:
        section = [(-r, -r), (r, -r), (r, r), (-r, r)]
    points = [p * u + q * v for p, q in section]
    for i, w in enumerate(points):
        d = points[i - 1]
        face([a + d, a + w, b + w, b + d], tag if (d - w).length > r else "cap", d + w)
    if closed:
        for c, d in ((a, -axis), (b, axis)):
            face([c + p for p in points], "cap", d)


def round_bar(center, axis, start, end, r, n, tag, caps=False):
    a = V(center) + axis * start
    b = V(center) + axis * end
    u = X if axis != X else Z
    v = axis.cross(u)
    d = [r * (cos(2 * pi * i / n) * u + sin(2 * pi * i / n) * v) for i in range(n)]
    for i, w in enumerate(d):
        p = d[i - 1]
        face([a + p, a + w, b + w, b + p], tag, w + p, soft=tag == "wire" and n > 3)
    if caps:
        face([a + p for p in d], tag, -axis)
        face([b + p for p in d], tag, axis)


def frames():
    for s in (-1, 1):
        for x in (0.05, 1.95):
            tube(
                (s * x, 0, 0),
                Z,
                0.12,
                2.019,
                0.06,
                "column" if x == 0.05 else "column2",
                0.004 if tier else 0,
                True,
            )
        for h in (0.2395, 1.9895):
            lo, hi = sorted((0.0795 * s, 1.9205 * s))
            tube((0, 0, h), X, lo, hi, 0.055, "rail" if h > 1 else "rail2", 0.0038 if tier == 2 else 0)
        for i in range(1, 10):
            round_bar(
                (s * (0.08 + 0.184 * i), 0.00244, 0),
                Z,
                0.266,
                1.963,
                (0.00356, 0.00334, 0.00298)[tier],
                3 + tier,
                "wire",
            )
        for h in (0.62, 1.12, 1.62):
            round_bar((0, -0.00244, h), X, lo, hi, (0.00348, 0.00332, 0.00309)[tier], 3 + tier, "wire")


def couplers():
    for h in (0.645, 1.545):
        for s in (-1, 1):
            block((0, s * 0.037, h), (0.18, 0.016, 0.09), "plate")
            round_bar((s * 0.05, 0, h), Y, -0.061, 0.061, 0.019, 6, "bolt", True)
            if tier == 2:
                round_bar((s * 0.05, 0, h), Y, -0.0504, 0.0504, 0.024, 6, "collar", True)


def foot(x):
    section = [(-0.54, 0), (0.54, 0), (0.54, 0.08), (0.424, 0.15), (-0.424, 0.15), (-0.54, 0.08)]
    if tier == 2:
        section = [
            (-0.54, 0),
            (0.54, 0),
            (0.54, 0.074),
            (0.531, 0.086),
            (0.424, 0.15),
            (-0.424, 0.15),
            (-0.531, 0.086),
            (-0.54, 0.074),
        ]
    for s in (-1, 1):
        p = [V((x + s * 0.13, y, z)) for y, z in section]
        face(p, "foot", X * s, [((y + 0.54) / 1.08, z / 0.15) for y, z in section])
        for y in (-0.30, 0.30):
            c = V((x + s * 0.1302, y, 0.065))
            face(
                [
                    c + Y * a + Z * b
                    for a, b in [(-0.064, -0.013), (0.064, -0.013), (0.064, 0.013), (-0.064, 0.013)]
                ],
                "strip",
                s * X,
            )
    for i, (y, z) in enumerate(section):
        a, b = section[i - 1]
        norm = V((0, z - b, a - y))
        face(
            [(x - 0.13, a, b), (x - 0.13, y, z), (x + 0.13, y, z), (x + 0.13, a, b)],
            "crown" if abs(y - a) > 0.42 else "edge",
            norm,
        )
    # Load path from ballast top to the lower tube. Flush top of the saddle
    # catches the flat underside of the lower rail at 212 mm.
    block((x, 0, 0.181), (0.232, 0.119, 0.062), "socket", "d")
    if tier:
        for s in (-1, 1):
            block((x, s * 0.036, 0.221), (0.195, 0.018, 0.025), "plate", "d")
    if tier == 2:
        for s in (-1, 1):
            round_bar((x + s * 0.068, 0, 0.22), Y, -0.054, 0.054, 0.011, 6, "bolt", True)


def bases():
    for x in (-1.72, 1.72):
        foot(x)


def make():
    for fn in (frames, couplers, bases):
        at = count()
        fn()
        print(fn.__name__, count() - at)
    n = count()
    if n > limit:
        raise ValueError((tier, n, limit))
    prefix = "055 | Temporary"
    mesh = bpy.data.meshes.new(prefix + " fence")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(prefix + " fence", mesh)
    bpy.context.scene.collection.objects.link(obj)
    atlas = bpy.data.images.load("/home/siduck/ssd/tmp/construction_fence_studio/055.jpg")
    atlas.pack()
    for label, rough, metallic, level in [
        (" galvanized", 0.67, 0.27, 0.216),
        (" reclaimed rubber", 0.926, 0, 0.063),
        (" amber reflector", 0.58, 0.067, 0.164),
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
    uv = mesh.uv_layers.new(name="Temporary")
    uv.data.foreach_set("uv", [x for pair in uvs for x in pair])
    assert not mesh.validate(verbose=True)
    for key, f in [("lo", min), ("hi", max)]:
        values = list(map(f, zip(*vertices)))
        print(key, values, spec[key])
        assert max(abs(a - b) for a, b in zip(values, spec[key])) < 0.002
    return n


result = make()
