"""Build the alpine hearth in local metres. Run from the Ironflare root via run.sh."""

import os, sys, json
from random import Random
from pathlib import Path
from math import sin, cos, pi
import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hearth_flame import flame

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
scratch = Path(os.environ["TMPDIR"]) / "firepit_asset"
spec = json.loads((root / "spec.json").read_text())["016"]
Z = V((0, 0, 1))
finishes = {
    "Granite": 0.82,
    "Meltwater": 0.43,
    "Fir": 0.85,
    "Heartwood": 0.79,
    "Ash": 0.95,
    "Scoria": 0.88,
    "Snow": 0.82,
    "Flame": 0.95,
}


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = finishes[name]
    b.inputs["Specular IOR Level"].default_value = 0.32
    t = tree.nodes.new("ShaderNodeTexImage")
    t.location = (-431, 296)
    src = "Granite" if name == "Meltwater" else name
    t.image = bpy.data.images.load(
        str(scratch / (src + (".png" if name == "Flame" else ".jpg"))), check_existing=True
    )
    if not t.image.packed_file:
        t.image.pack()
    tree.links.new(t.outputs[0], b.inputs["Base Color"])
    if name == "Flame":
        tree.links.new(t.outputs[0], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 2.22
        tree.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
        m.surface_render_method = "BLENDED"
    mesh.materials.append(m)
    return len(mesh.materials) - 1


def surface(pts, m, uv, normal=None, smooth=False, group=None):
    pts = list(map(V, pts))
    uv = list(uv)
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
    assert n.length > 1e-9
    if normal is not None and n.dot(normal) < 0:
        pts.reverse()
        uv.reverse()
    f = []
    for p in pts:
        key = (tuple(p), group)
        if key not in index:
            index[key] = len(vertices)
            vertices.append(tuple(p))
        f.append(index[key])
    faces.append(f)
    uvs.extend(uv)
    info.append((slots[m], smooth))


def polar(a):
    return V((cos(a), sin(a), 0))


def ring_pairs(n):
    return [(i, (i + 1) % n) for i in range(n)]


def drift(p, axis, length, width, h, n, seed):
    """Jagged skirt intersecting the granite shoulder or accumulating at its foot."""
    rand = Random(seed)
    side = axis.cross(Z)
    ring = []
    for i in range(n):
        t = 2 * pi * i / n
        q = rand.uniform(0.78, 1.18)
        ring.append(
            p
            + axis * length * cos(t) * q
            + side * width * sin(t) * q
            + axis * (0.4 * width * sin(2 * t))
        )
    peak = p + h * Z + 0.13 * width * side + 0.135 * length * axis

    def face(pts):
        surface(pts, "Snow", [(v.x * 3, v.y * 3) for v in pts], Z, True, seed)

    if tier or seed > 600:
        shoulder = [
            v.lerp(peak, rand.uniform(0.24, 0.42)) + Z * h * rand.uniform(0.23, 0.56) for v in ring
        ]
        for i, j in ring_pairs(n):
            face([ring[i], ring[j], shoulder[j], shoulder[i]])
        ring = shoulder
    for i, j in ring_pairs(n):
        face([ring[i], ring[j], peak])


def outer():
    # Shared station boundaries keep stones in contact despite the offset centres and varied lengths.
    arc = [-15, 12, 43, 72, 105, 132, 164, 194, 220, 254, 282, 316, 345]
    heights = (0.165, 0.213, 0.229, 0.143, 0.202, 0.173, 0.208, 0.15, 0.205, 0.162, 0.19, 0.15)
    depths = (0.119, 0.128, 0.111, 0.133, 0.115, 0.12, 0.115, 0.126, 0.124, 0.114, 0.127, 0.112)
    for k in range(12):
        rnd = Random(3810 + k)
        a = (arc[k] + arc[k + 1]) * pi / 360
        w = (arc[k + 1] - arc[k]) * pi / 360
        d = depths[k]
        rad = 0.846 + rnd.uniform(-0.016, 0.014)
        h = heights[k]
        axis = polar(a + pi * 0.5)
        forward = polar(a)
        xshift = rnd.uniform(-0.09, 0.12)
        yshift = rnd.uniform(-0.17, 0.14)
        slope = rnd.uniform(-0.125, 0.125)
        if k == 2:
            slope = 0.20
        # The local octagon is trimmed differently at each corner. Higher levels add a split bevel.
        profile = [
            (-0.72, 1),
            (0.64, 1),
            (0.994, 0.59),
            (0.969, -0.57),
            (0.7, -1),
            (-0.64, -0.97),
            (-0.974, -0.62),
            (-0.976, 0.47),
        ]
        base = []
        for i, (x, y) in enumerate(profile):
            x += rnd.uniform(-0.13, 0.13) if abs(x) < 0.9 else rnd.uniform(-0.01, 0.01)
            y += rnd.uniform(-0.14, 0.14) if abs(y) < 0.9 else rnd.uniform(-0.09, 0.07)
            base.append((x, y, i))
        if tier == 2:
            base.insert(5, (0.05, -1.1, 9))
            base.insert(1, (-0.13, 1.08, 8))
        n = len(base)
        summit = polar(a + w * (xshift + (0.41 if k == 2 else -0.09))) * (rad + yshift * d) + Z * h * (
            1.14 if k == 2 else 1.01
        )

        def stone_point(x, y, z):
            return polar(a + x * w) * (rad + y * d) + Z * h * z

        def vertex(x, y, level, i):
            rng = Random(4600 + 150 * k + 10 * i + level)
            jitter = rng.uniform
            # Floor, lower fractures, weathered belly, crown.
            scale, yscale, z, v = [
                (0.93, 0.88, 0, 0.467),
                (0.999, 1, 0.27, 0.409),
                (0.943, 0.976, 0.65, 0.29),
                (0.765, 0.702, 0.914, 0.184),
            ][level]
            if k == 2 and level == 3:
                scale, yscale = 0.554, 0.54
            if level:
                z += jitter(-0.112, 0.115) + slope * x + 0.024 * y
                x = x * scale + jitter(-0.062, 0.04) + xshift * z
                y = y * yscale + jitter(-0.122, 0.091) + yshift * z
            else:
                x *= scale
                y *= yscale
            x = max(-0.991, min(0.992, x))
            pt = stone_point(x, y, z)
            u = 0.5 + 0.41 * x * (1 - 0.085 * abs(y))
            t = 0.5 - v * max(-1, min(1, y / yscale)) + 0.019 * x
            return pt, ((k % 4 + u) / 4, (k // 4 + t) / 3)

        rings = [
            [vertex(x, y, l, i) for x, y, i in base] for l in ([0, 2, 3] if not tier else [0, 1, 2, 3])
        ]

        def face(data, direction):
            pts, uv = zip(*data)
            center = sum(pts, V()) / len(pts)
            # On the narrow ends of a block use radial projection to preserve crystal scale.
            side = center.dot(axis)
            if abs(side) > 0.709 * w * rad and direction != Z:
                uv = []
                for pt in pts:
                    radial = (pt.xy.length - rad) / d
                    u = max(0.031, min(0.969, 0.5 + 0.385 * radial))
                    t = 0.033 + 0.302 * pt.z / h + 0.097 * (1 - radial)
                    uv.append(((k % 4 + u) / 4, (k // 4 + t) / 3))
            wet = center.dot(forward) < rad - 0.035
            surface(pts, "Meltwater" if wet else "Granite", uv, direction)

        for first, last in zip(rings, rings[1:]):
            for i, j in ring_pairs(n):
                mid = (first[i][0] + first[j][0]) * 0.5
                outward = mid - polar(a) * rad
                outward.z = 0
                face([first[i], first[j], last[j], last[i]], outward)
        cap = (summit, ((k % 4 + 0.5 + 0.38 * xshift) / 4, (k // 4 + 0.504) / 3))
        for i, j in ring_pairs(n):
            face([rings[-1][i], rings[-1][j], cap], Z)
        # The ground covers the underside. Keep the full top and both inner and outer walls.
        if k in (0, 3, 5, 8, 10):
            u = {0: 0.72, 3: 0.31, 5: 0.6, 8: 0.215, 10: 0.67}[k]
            left, right = rings[-1][0][0], rings[-1][2 if tier == 2 else 1][0]
            p = left.lerp(right, u).lerp(summit, 0.14)
            slope_axis = (right - left).normalized()
            drift(
                p - Z * 0.011,
                slope_axis,
                [0.078, 0.11, 0.054, 0.125, 0.065][(0, 3, 5, 8, 10).index(k)],
                0.054,
                0.037,
                [9, 9, 13][tier],
                100 + k,
            )
    for k in (1, 4, 6, 8, 9, 11):
        angle = arc[k] * pi / 180
        drift(
            0.928 * polar(angle),
            polar(angle + pi * 0.5),
            0.071 + 0.028 * (k % 3),
            0.067,
            0.044 + 0.013 * (k % 4),
            [5, 7, 10][tier],
            612 + k,
        )
    # Only the perimeter gets a common fit. The fire retains its source-space pivot and exact height.
    lo = list(map(min, zip(*vertices)))
    hi = list(map(max, zip(*vertices)))
    for j, pt in enumerate(vertices):
        vertices[j] = tuple(
            spec["lo"][i] + (pt[i] - lo[i]) * (spec["hi"][i] - spec["lo"][i]) / (hi[i] - lo[i])
            for i in range(2)
        ) + (pt[2],)
    index.clear()


def ash():
    n = [19, 24, 31][tier]
    rng = Random(125)
    bottom = []
    rim = []
    for i in range(n):
        r = polar(2 * pi * i / n)
        rim.append(r * rng.uniform(0.739, 0.752) + Z * rng.uniform(0.044, 0.059))
        bottom.append(r * 0.758)

    def face(pts, normal):
        surface(pts, "Ash", [(0.5 + 0.635 * p.x, 0.5 + 0.635 * p.y) for p in pts], normal, True)

    for i, j in ring_pairs(n):
        face([bottom[i], bottom[j], rim[j], rim[i]], rim[i])
    if tier:
        inner = [p * 0.44 + Z * rng.uniform(0.037, 0.076) for p in rim]
        for i, j in ring_pairs(n):
            face([rim[i], rim[j], inner[j], inner[i]], Z)
        rim = inner
    for i, j in ring_pairs(n):
        face([rim[i], rim[j], V((0.03, 0.012, 0.082))], Z)


def cinders():
    for k in range(11):
        rng = Random(321 + k)
        a = k * 0.571 + 0.2 + rng.uniform(-0.095, 0.096)
        d = (0.495 if k % 2 else 0.38) + rng.uniform(-0.033, 0.038)
        p = polar(a) * d + 0.031 * Z
        h = rng.uniform(0.079, 0.157)
        n = [5, 6, 8][tier]
        x, y = rng.uniform(0.078, 0.135), rng.uniform(0.069, 0.115)
        bottom = []
        rim = []

        def face(pts, normal):
            surface(
                pts,
                "Scoria",
                [(0.5 + 1.65 * v.x + 0.5 * v.z, 0.5 + 1.54 * v.y + 1.21 * v.z) for v in pts],
                normal,
            )

        for i in range(n):
            u = 2 * pi * i / n + rng.uniform(-0.11, 0.11)
            v = V((x * cos(u), y * sin(u), 0)) * rng.uniform(0.77, 1.19)
            bottom.append(p + v)
            rim.append(p + v * rng.uniform(0.63, 1.02) + Z * rng.uniform(0.48, 0.88) * h)
        top = p + Z * h + polar(a) * 0.022
        for i, j in ring_pairs(n):
            face([bottom[i], bottom[j], rim[j], rim[i]], bottom[i] - p)
            face([rim[i], rim[j], top], Z)
    # Fractured, partly buried charcoal and glowing slivers.
    rng = Random(823)
    for k in range([13, 22, 29][tier]):
        a = rng.random() * 2 * pi
        d = rng.uniform(0.122, 0.59)
        p = polar(a) * d + Z * (0.077 - 0.041 * d)
        t = rng.uniform(0, pi)
        ax = polar(t) * rng.uniform(0.016, 0.053)
        b = polar(t + pi * 0.5) * rng.uniform(0.011, 0.027)
        pts = [p + ax, p + b, p - ax, p - b]
        peak = p + Z * rng.uniform(0.012, 0.041)
        for i, j in ring_pairs(4):
            q = [pts[i], pts[j], peak]
            surface(q, "Scoria", [(v.x * 2, v.y * 2) for v in q], Z)


def billets():
    # Each split is laid slightly across the centre so that the cut ends and overlapping tips read apart.
    for k, a in enumerate((0.3, 1.9, 3.6, 5.0)):
        side = polar(a + pi / 2)
        start = polar(a) * (0.481 + 0.011 * (k % 2)) + side * 0.037 + Z * 0.121
        end = polar(a) * (-0.016 if k % 2 else 0.012) + side * 0.043 + Z * (0.387 if k % 2 else 0.325)
        direction = (end - start).normalized()
        up = side.cross(direction).normalized()
        base = [(-0.74, 0.51), (0.68, 0.51), (1, -0.1), (0.56, -0.88), (-0.32, -1), (-0.95, -0.39)]
        if tier:
            base.insert(1, (-0.31, 0.536))
            base.insert(5, (0.134, -0.998))
        if tier == 2:
            base.insert(2, (0.3, 0.51))
            base.append((-1.03, -0.13))
        n = len(base)
        rows = (
            [0, 0.63, 1]
            if not tier
            else ([0, 0.41, 0.73, 1] if tier == 1 else [0, 0.27, 0.52, 0.78, 1])
        )
        rings = []
        for r, u in enumerate(rows):
            pts = []
            for i, (x, y) in enumerate(base):
                rng = Random(732 * k + 100 * r + i)
                h = 0.063 * rng.uniform(0.92, 1.04) * (1 - 0.107 * u)
                v = start.lerp(end, u) + (side * x + up * y) * h
                if r == len(rows) - 1:
                    v += direction * rng.uniform(-0.036, 0.021)
                elif r == 0:
                    v += direction * rng.uniform(-0.007, 0.005)
                pts.append(v)
            rings.append(pts)
        # Full-width split face at the middle of the strip. Bark and char meet along its edges.
        offset = [3, 4, 5][tier]
        for r, (row, nxt) in enumerate(zip(rings, rings[1:])):
            for i, j in ring_pairs(n):
                q = [row[i], row[j], nxt[j], nxt[i]]
                t = (i + offset) % n
                uv = [
                    (0.024 + 0.95 * rows[ri], (k + 0.025 + 0.95 * vi / n) / 4)
                    for ri, vi in ((r, t), (r, t + 1), (r + 1, t + 1), (r + 1, t))
                ]
                surface(q, "Fir", uv, row[i] - start.lerp(end, rows[r]))
        surface(
            rings[0],
            "Heartwood",
            [((k % 2 + 0.5 + 0.424 * x) / 2, (k // 2 + 0.5 + 0.424 * y) / 2) for x, y in base],
            -direction,
        )
        surface(rings[-1], "Scoria", [(0.5 + 0.38 * x, 0.5 + 0.38 * y) for x, y in base], direction)


def firepit():
    outer()
    ash()
    cinders()
    billets()
    for i, tri in enumerate(flame()):
        uv = [
            ((64 * (i % 10) + x + 0.5) / 640, 1 - (64 * (i // 10) + y + 0.5) / 576)
            for x, y in ((6, 6), (57, 6), (6, 57))
        ]
        surface([p for p, c in tri], "Flame", uv, smooth=True, group=9900)


def main(name):
    global mesh, vertices, uvs, info, faces, index, slots, tier
    tier = ["016", "016-medium", "016-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new("Alpine hearth")
    vertices = []
    uvs = []
    info = []
    faces = []
    index = {}
    slots = {m: material(m) for m in finishes}
    firepit()
    mesh.from_pydata(vertices, [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Alpine hearth")
    uv.data.foreach_set("uv", [v for pair in uvs for v in pair])
    for p, (m, smooth) in zip(mesh.polygons, info):
        p.material_index = m
        p.use_smooth = smooth
    mesh.update()
    mesh.calc_loop_triangles()
    cap = int(spec["cap"] * (1 + 0.5 * tier))
    print(name, len(mesh.loop_triangles), "cap", cap, flush=True)
    assert len(mesh.loop_triangles) <= cap
    obj = bpy.data.objects.new("Alpine hearth", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / (name + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(folder / (name + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
    )


for name in sys.argv[sys.argv.index("--") + 1 :]:
    main(name)
