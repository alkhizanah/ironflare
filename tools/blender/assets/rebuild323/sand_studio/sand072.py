"""Terrain skirt buried at the original Z, loose face cropped by a single spade cut."""

from math import sin, cos, pi, radians, exp, hypot
from mathutils import Vector as V
from pathlib import Path
import random

xyz = []
coords = []
polys = []
ids = []
smooth = []
bank = []


def vertex(p):
    xyz.append(V(p))
    return len(xyz) - 1


def face(i, uv, slot=0, soft=True):
    assert len(uv) == len(i)
    polys.append(i)
    coords.extend(uv)
    ids.append(slot)
    smooth.append(soft)
    if slot == 0 and soft:
        bank.append(i)


def mound():
    sectors = [-180, -144, -117, -90, -70, -48, -26, -10, 0, 12, 22, 29, 37, 48, 65, 90, 118, 145]
    if tier:
        sectors += [-161, -81, -35, 76, 103, 164]
    if tier == 2:
        sectors += [-130, -59, -18, 17, 56, 133]
    sectors.sort()
    # r, elevation. Close rings at the lip give the scoop a crumbling rolled edge.
    levels = [
        (0.121, 1.554),
        (0.268, 1.349),
        (0.344, 1.166),
        (0.478, 0.842),
        (0.645, 0.471),
        (0.754, 0.203),
        (0.847, 0.025),
    ]
    if tier:
        levels.append((0.561, 0.637))
    if tier == 2:
        levels.append((0.409, 1.012))
    levels.sort()
    lo, hi = map(V, (spec["lo"], spec["hi"]))
    peak = vertex((0.42467, 0.2048, hi.z))
    rings = []
    maps = []
    for k, (r, z) in enumerate(levels):
        row = []
        uv = []
        for deg in sectors:
            rng = random.Random("bank-%s-%s" % (deg, r))
            a = radians(deg + rng.uniform(-1.15, 1.15))
            q = r + rng.uniform(-0.009, 0.009)
            u, v = sin(a) * q, -cos(a) * q
            jitter = 0.76 * sin(3 * a + r * 2) + 0.44 * sin(7 * a - r * 12) + 0.42 * sin(10 * a + 5 * r)
            x = 0.424 * (1 - q) + 1.653 * u
            y = 0.205 * (1 - q) + 1.565 * v
            if k == 0:
                x += 0.032 * sin(a)
                y -= 0.015 * (-cos(a))
            lift = rng.uniform(-0.026, 0.026) + jitter * 0.022
            if r > 0.83:
                lift = rng.uniform(-0.016, 0.012)
            if r > 0.61:
                slump = (r - 0.602) * (0.084 * jitter + 0.072 * sin(5 * a - 0.31) + 0.059 * cos(8 * a))
                x += slump * sin(a)
                y -= slump * cos(a)
            if not k:
                lift = min(0.041, lift * 0.79)
            h = z + lift
            if k == 0:
                h -= 0.031 * exp(-(((deg + 70) / 47) ** 2))
            t = hypot((x - 0.603 - 0.08 * (z - 0.78)) / 0.257, (z - 0.773) / 0.453)
            if v < -0.08:
                lip = exp(-(((t - 1.055) / 0.167) ** 2))
                bowl = max(0, 1 - t * t) ** 0.71
                loose = exp(-(((z - 0.316) / 0.18) ** 2) - ((x - 0.572) / 0.295) ** 2)
                y += 0.195 * bowl - 0.043 * lip - 0.099 * loose
                h += 0.021 * lip - 0.034 * bowl + 0.057 * loose
            row.append(vertex((x, y, h)))
            uv.append((0.5 + u / 2.06, 0.5 + v / 2.06))
        rings.append(row)
        maps.append(uv)
    n = len(sectors)
    for i in range(n):
        j = (i + 1) % n
        face([peak, rings[0][i], rings[0][j]], [(0.5, 0.5), maps[0][i], maps[0][j]])
    for k in range(1, len(rings)):
        for i in range(n):
            j = (i + 1) % n
            ind = [rings[k - 1][i], rings[k][i], rings[k][j], rings[k - 1][j]]
            uv = [maps[k - 1][i], maps[k][i], maps[k][j], maps[k - 1][j]]

            def score(a, b, c, d):
                n1 = (b - a).cross(c - a).normalized()
                n2 = (c - a).cross(d - a).normalized()
                return n1.dot(n2)

            corners = [xyz[v] for v in ind]
            if score(*corners) < score(*(corners[1:] + corners[:1])):
                ind = ind[1:] + ind[:1]
                uv = uv[1:] + uv[:1]
            for f in ((0, 1, 2), (0, 2, 3)):
                face([ind[q] for q in f], [uv[q] for q in f])
    # Outer dust and the buried edge are separate so that the graded cutout
    # never exposes the perimeter below ground.
    apron = []
    base = []
    for i, deg in enumerate(sectors):
        a = radians(deg)
        x = (lo.x + hi.x) / 2 + (hi.x - lo.x) / 2 * sin(a)
        y = (lo.y + hi.y) / 2 - (hi.y - lo.y) / 2 * cos(a)
        apron.append(vertex((x, y, 0.0018)))
        p = xyz[rings[-1][i]]
        base.append(vertex((p.x * 0.96, p.y * 0.96, lo.z)))
    for i in range(n):
        j = (i + 1) % n
        u = 0.02 + 0.24 * (i % 4)
        w = u + 0.235
        if i % 3:
            u, w = w, u
        face(
            [rings[-1][i], apron[i], apron[j], rings[-1][j]],
            [(u, 0.01), (u, 0.99), (w, 0.99), (w, 0.01)],
            1,
            False,
        )
        face(
            [rings[-1][i], base[i], base[j], rings[-1][j]],
            [(0.44, 0.06), (0.44, 0.10), (0.49, 0.10), (0.49, 0.06)],
            0,
            False,
        )


def stones():
    # Place each fragment on the exact triangle of this tier, in projected XY.
    choices = [
        (0.402, -0.97, 0.065),
        (0.32, -1.216, 0.047),
        (-0.38, -1.01, 0.059),
        (0.581, -1.015, 0.049),
        (-0.72, -0.865, 0.053),
        (1.05, 0.289, 0.06),
        (0.601, 0.853, 0.061),
        (-0.81, 0.81, 0.044),
        (0.739, -0.785, 0.031),
        (0.432, -0.849, 0.036),
        (-0.883, -0.776, 0.057),
        (-1.12, 0.352, 0.043),
        (-0.221, 0.841, 0.057),
        (0.045, -0.523, 0.027),
        (0.818, 0.04, 0.045),
        (-0.077, -1.171, 0.054),
        (0.638, -0.913, 0.032),
        (0.297, -0.887, 0.03),
        (0.863, 0.525, 0.041),
        (-0.268, 0.693, 0.035),
    ]
    for k, (x, y, r) in enumerate(choices[: (7, 12, 12)[tier]]):
        for tri in bank:
            a, b, c = [xyz[i] for i in tri]
            n = (b - a).cross(c - a)
            if n.z < 0.0001:
                continue
            z = a.z - ((x - a.x) * n.x + (y - a.y) * n.y) / n.z
            p = V((x, y, z))
            if any((v - u).cross(p - u).dot(n) < -1e-7 for u, v in [(a, b), (b, c), (c, a)]):
                continue
            n.normalize()
            t = n.cross(V((0, 1, 0))).normalized()
            v = n.cross(t)

            def off(i, h, rr):
                a = i * pi * 0.5 + k * 1.27
                return vertex(p + r * (n * h + rr * (t * cos(a) * 1.12 + v * sin(a) * 0.86)))

            q = [off(i, -0.34, 1.09) for i in range(4)] + [off(0.16, 0.72, 0.45), off(2.24, 0.77, 0.62)]
            for f in [(0, 1, 4), (1, 2, 5), (1, 5, 4), (2, 3, 5), (3, 0, 4), (3, 4, 5)]:
                u = 0.014 + 0.08036 * (k % 3)
                face([q[i] for i in f], [(u, 0.94), (u + 0.054, 0.94), (u + 0.029, 0.988)], 0, False)
            break


mound()
stones()
count = sum(len(f) - 2 for f in polys)
assert count <= limit, (count, limit)
for key, fn in [("lo", min), ("hi", max)]:
    m = list(map(fn, zip(*xyz)))
    assert max(abs(a - b) for a, b in zip(m, spec[key])) < 0.002, (m, spec[key])
mesh = bpy.data.meshes.new("072 | Sandy construction fill")
mesh.from_pydata(xyz, [], polys)
mesh.update()
obj = bpy.data.objects.new(mesh.name, mesh)
bpy.context.scene.collection.objects.link(obj)
for label, tex in [("packed sand", "072.jpg"), ("loose fines", "072-apron.png")]:
    mat = bpy.data.materials.new("072 | " + label)
    mat.use_nodes = True
    image = bpy.data.images.load(str(Path.home() / "ssd/tmp/sand_studio" / tex))
    image.pack()
    tree = mat.node_tree
    shader = tree.nodes.get("Principled BSDF")
    color = tree.nodes.new("ShaderNodeTexImage")
    color.image = image
    color.location = (-625, 180)
    tree.links.new(color.outputs[0], shader.inputs["Base Color"])
    shader.inputs["Roughness"].default_value = 0.951
    shader.inputs["Specular IOR Level"].default_value = 0.064
    if tex.endswith(".png"):
        mat.use_backface_culling = False
        alpha = tree.nodes.new("ShaderNodeMath")
        alpha.operation = "GREATER_THAN"
        alpha.inputs[1].default_value = 0.44
        alpha.location = (-250, -200)
        tree.links.new(color.outputs[1], alpha.inputs[0])
        tree.links.new(alpha.outputs[0], shader.inputs["Alpha"])
    mesh.materials.append(mat)
mesh.polygons.foreach_set("material_index", ids)
mesh.polygons.foreach_set("use_smooth", smooth)
# Retain sharp lips where a disturbed facet turns abruptly into the hollow.
mesh.update()
for k in range(4):
    creases = [
        f.index
        for f in mesh.polygons
        if f.use_smooth and any(mesh.corner_normals[i].vector.dot(f.normal) < 0.12 for i in f.loop_indices)
    ]
    if not creases:
        break
    for i in creases:
        mesh.polygons[i].use_smooth = False
    mesh.update()
uv = mesh.uv_layers.new(name="Sand")
uv.data.foreach_set("uv", [q for p in coords for q in p])
assert not mesh.validate(verbose=True)
result = count
