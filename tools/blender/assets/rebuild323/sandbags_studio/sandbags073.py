"""A single rank of sandbags in running bond.

Thirty-two separate closed shells. The ground row is wider than the upper courses.
Metres, +Z up. A short bag closes each end of the second and fourth courses.
"""

from math import sin, cos, pi
from mathutils import Vector as V
import random
from charts import CHART, SIZE

vertices = []
faces = []
uvs = []


def face(index, key, uv):
    assert len(index) == len(uv)
    x, y, w, h = CHART[key]
    faces.append(index)
    uvs.extend([((x + 4 + (w - 8) * u) / SIZE, (y + 4 + (h - 8) * v) / SIZE) for u, v in uv])


def point(p):
    vertices.append(V(p))
    return len(vertices) - 1


# Alternate the direction of the filled envelope around the sewn shoulders.
# Eight stations around the perimeter, starting at the left front.
octagon = [
    (-0.786, -1),
    (0.788, -1),
    (1, -0.729),
    (1, 0.732),
    (0.794, 1),
    (-0.79, 1),
    (-1, 0.728),
    (-1, -0.722),
]
square = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
dye = [
    [0, 1, 3, 2, 0, 1],
    [6, 5, 4, 7, 4, 5, 6],
    [8, 7, 10, 9, 8, 10],
    [9, 10, 11, 8, 10, 9, 11],
    [14, 13, 12, 15, 13, 14],
]
bounds = [
    (0, 0.224, 0.301),
    (0.175, 0.442, 0.282),
    (0.384, 0.682, 0.268),
    (0.616, 0.949, 0.252),
    (0.885, 1.19, 0.245),
]


def bag(row, i, left, right):
    rng = random.Random(734 + row * 97 + i)

    def sway(q):
        return rng.uniform(-q, q)

    width = right - left
    cx = (left + right) * 0.5
    cy = sway(0.014)
    length = width * 0.5
    base, crown, depth = bounds[row]
    depth *= 1 + sway(0.024)
    base += sway(0.007) if row else 0
    crown += sway(0.012)
    roll = sway(0.013)
    slope = sway(0.016)
    trend = sway(0.032)
    pinch = sway(0.018)
    shade = dye[row][i]
    direction = 1 if (i + 2 * row) % 3 else -1
    key = "side" + str(shade)
    lid = "top" + str(shade)

    def panel(f):
        if f != 2 or i in (0, len(dye[row]) - 1):
            return key
        other = (shade // 4) * 4 + (shade + f + i % 2) % 4
        # The folded side and end closure do not repeat on the reverse.
        return "side" + str(other)

    def local(a, b, z, dx=0, dy=0):
        # Allow tucked seam allowances to penetrate the neighboring corner.
        xx = cx + length * (a + trend * b) + dx
        yy = cy + b * depth + dy + pinch * a
        height = base + (crown - base) * z + (0 if row == 0 and z < 0.005 else a * slope + b * roll)
        return (xx, yy, max(0, height))

    def under():
        return [point(local(a * 0.98, b * 0.797, 0)) for a, b in square]

    def make_ring(z, xscale, yscale, crease):
        layer = []
        for j, (a, b) in enumerate(octagon):
            # The pinched edges are pulled slightly past their neighbors at the stitched end.
            end = 1 if a * direction > 0 else -1
            seam = crease * (1 if end == 1 else 0.23)
            u = (a + sway(0.029) + a * seam * 0.039) * xscale
            v = (b + sway(0.032) - b * seam * 0.038) * yscale
            dz = sway(0.064 if crease else 0.033) + 0.054 * a * b * crease
            if j % 2 == 0:
                dz += 0.025 * seam
            if z < 0.20:
                if abs(a) < 0.9:
                    u *= 1.115
                if abs(b) < 0.9:
                    v *= 1.128
            layer.append(point(local(u, v, z + dz)))
        return layer

    bottom = under()
    face(bottom[::-1], lid, [(0, 1), (1, 1), (1, 0), (0, 0)])
    shape = [(0.46, 1.105, 1.04, 1), (0.93, 0.973, 0.832, 0)]
    if tier:
        shape.insert(1, (0.765, 1.03, 0.966, 0.19))
    if tier == 2:
        shape.insert(0, (0.182, 1.014, 0.967, 0.24))
    # Generate the common silhouette before adding the optional shoulder rings.
    main = {line[0]: make_ring(*line) for line in shape if line[0] in (0.46, 0.93)}
    peak = (sway(0.18), sway(0.15))
    rings = [main[line[0]] if line[0] in main else make_ring(*line) for line in shape]
    ring = rings[0]
    flip = direction < 0

    def uv(u, v):
        if flip:
            u = 1 - u
        if row > 0 and (i + row) % 3 == 1:
            v = 1 - v
        return (u, v)

    # Bottom ring is quadrilateral, with a triangular gusset beneath each corner.
    for f in range(4):
        a, b = 2 * f, 2 * f + 1
        c = (f + 1) % 4
        d = (2 * f + 2) % 8
        t = shape[0][0]
        face(
            [bottom[f], bottom[c], ring[b], ring[a]],
            panel(f),
            [uv(0.025, 0.0), uv(0.975, 0), uv(0.917, t), uv(0.083, t)],
        )
        face([bottom[c], ring[d], ring[b]], panel(f), [uv(0.96, 0), uv(1, t), uv(0.917, t)])
    for k in range(1, len(rings)):
        low, high = rings[k - 1], rings[k]
        h0, h1 = shape[k - 1][0], shape[k][0]
        for j in range(8):
            n = (j + 1) % 8
            l, r = (0.083, 0.917) if j % 2 == 0 else (0.917, 1)
            face(
                [low[j], low[n], high[n], high[j]],
                panel(j // 2),
                [uv(l, h0), uv(r, h0), uv(r, h1), uv(l, h1)],
            )
    rim = rings[-1]
    center = point(local(*peak, 1.035))

    def top_uv(j):
        a, b = octagon[j]
        a, b = a * 0.458, b * 0.458
        if (row + i) % 3 == 2:
            a, b = b, -a
        if (row + 2 * i) % 3 == 1:
            b = -b
        return (0.5 + a, 0.5 + b)

    uvs_ring = [top_uv(j) for j in range(8)]
    # Only the upper course exposes these shallow dimples and puckered shoulders.
    for k in range(tier if row == 4 else 0):
        distance = (0.61, 0.30)[k]
        fold = []
        tex = []
        for j, p in enumerate(rings[-1]):
            q = vertices[center].lerp(vertices[p], distance)
            crease = 0.014 * sin(i * 1.71 + j * pi / 4) - 0.008 * cos(2 * j + i * 0.9)
            q.z += 0.005 + crease * (1 if not k else 0.69)
            fold.append(point(q))
            tex.append(tuple(0.5 + (v - 0.5) * distance for v in top_uv(j)))
        for j in range(8):
            n = (j + 1) % 8
            face([rim[j], rim[n], fold[n], fold[j]], lid, [uvs_ring[j], uvs_ring[n], tex[n], tex[j]])
        rim = fold
        uvs_ring = tex
    for j in range(8):
        n = (j + 1) % 8
        face([rim[j], rim[n], center], lid, [uvs_ring[j], uvs_ring[n], (0.50, 0.50)])


for row in range(5):
    joints = (
        [-1.99, -1.33, -0.66, 0, 0.66, 1.33, 1.99]
        if not row % 2
        else [-1.99, -1.66, -0.99, -0.334, 0.334, 0.99, 1.66, 1.99]
    )
    for i, (left, right) in enumerate(zip(joints, joints[1:])):
        bag(row, i, left, right)
# Use a single affine correction for all 32 bags to keep their contact surfaces aligned.
for i in range(3):
    lo = min(p[i] for p in vertices)
    hi = max(p[i] for p in vertices)
    scale = (spec["hi"][i] - spec["lo"][i]) / (hi - lo)
    for p in vertices:
        p[i] = (p[i] - lo) * scale + spec["lo"][i]
mesh = bpy.data.meshes.new("073 | Staggered field breastwork")
mesh.from_pydata(vertices, [], faces)
mesh.update()
obj = bpy.data.objects.new(mesh.name, mesh)
bpy.context.scene.collection.objects.link(obj)
mat = bpy.data.materials.new("073 | Worn canvas")
mat.use_nodes = True
tree = mat.node_tree
bs = tree.nodes.get("Principled BSDF")
tex = tree.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load("/home/siduck/ssd/tmp/sandbags_studio/073.jpg")
tex.image.pack()
tex.location = (-420, 260)
tree.links.new(tex.outputs[0], bs.inputs["Base Color"])
bs.inputs["Roughness"].default_value = 0.946
bs.inputs["Specular IOR Level"].default_value = 0.076
mesh.materials.append(mat)
mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
uv = mesh.uv_layers.new(name="Sackcloth")
uv.data.foreach_set("uv", [t for pair in uvs for t in pair])
assert not mesh.validate(verbose=True)
result = sum(len(f) - 2 for f in faces)
assert result <= limit, (result, limit)
