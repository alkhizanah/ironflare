"""Build the construction gravel in local metres. Run from the Ironflare root via run.sh."""

import os, sys, json
from random import Random
from pathlib import Path
from math import sin, cos, pi
import bpy
from mathutils import Vector as V
from mathutils.geometry import tessellate_polygon

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
scratch = Path(os.environ["TMPDIR"]) / "gravel_asset"
spec = json.loads((root / "spec.json").read_text())["060"]
Z = V((0, 0, 1))
X, Y = V((1, 0, 0)), V((0, 1, 0))
finishes = {"Spalls": 0.91, "Fines": 0.98}


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = finishes[name]
    b.inputs["Specular IOR Level"].default_value = 0.23
    t = tree.nodes.new("ShaderNodeTexImage")
    t.location = (-431, 296)
    t.image = bpy.data.images.load(
        str(scratch / (name + (".png" if name == "Fines" else ".jpg"))), check_existing=True
    )
    t.image.pack()
    tree.links.new(t.outputs[0], b.inputs["Base Color"])
    if name == "Fines":
        threshold = tree.nodes.new("ShaderNodeMath")
        threshold.operation = "GREATER_THAN"
        threshold.inputs[1].default_value = 0.4
        tree.links.new(t.outputs["Alpha"], threshold.inputs[0])
        tree.links.new(threshold.outputs[0], b.inputs["Alpha"])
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


def quad(u, v, r, s):
    return [(u, v), (r, v), (r, s), (u, s)]


# x, y, half-length, half-width, height, heading, mineral. Preserve the central
# void. The four irregular breaks in the windrow read from opposing elevations.
pieces = [
    (-1.22, -0.56, 0.211, 0.148, 0.0587, -0.27, 3),
    (-1.06, -0.27, 0.167, 0.129, 0.056, -0.5, 2),
    (-1.34, -0.21, 0.063, 0.052, 0.033, 0.21, 7),
    (-0.844, -0.488, 0.146, 0.066, 0.045, 0.34, 6),
    (-0.984, -0.067, 0.129, 0.075, 0.038, 0.56, 1),
    (-0.768, -0.09, 0.072, 0.053, 0.028, 0.35, 0),
    (-1.486, -0.58, 0.076, 0.044, 0.023, 0.2, 5),
    (-1.16, 0.18, 0.102, 0.061, 0.021, 0.45, 3),
    (-0.585, -1.074, 0.161, 0.111, 0.042, 0.26, 0),
    (0.16, -1.251, 0.148, 0.09, 0.052, -0.55, 4),
    (-0.009, -0.985, 0.111, 0.066, 0.029, 0.12, 5),
    (-0.067, -0.758, 0.104, 0.044, 0.017, 0.45, 1),
    (1.00, -1.06, 0.066, 0.026, 0.018, 0.84, 7),
    (1.133, -0.672, 0.105, 0.076, 0.029, -0.37, 0),
    (1.325, -0.558, 0.122, 0.079, 0.04, -0.28, 5),
    (0.784, -0.498, 0.124, 0.077, 0.044, -0.51, 7),
    (0.941, -0.169, 0.101, 0.061, 0.026, 0.38, 1),
    (1.338, -0.058, 0.083, 0.039, 0.021, -0.26, 4),
    (1.346, 0.069, 0.118, 0.063, 0.03, -0.45, 5),
    (1.461, 0.212, 0.171, 0.101, 0.051, 0.31, 1),
    (1.457, 0.404, 0.141, 0.077, 0.047, 0.18, 2),
    (1.201, 0.559, 0.093, 0.041, 0.02, -0.15, 6),
    (1.319, 0.788, 0.143, 0.087, 0.045, 0.53, 4),
    (1.135, 1.077, 0.127, 0.093, 0.037, -0.34, 7),
    (0.956, 1.222, 0.092, 0.062, 0.035, 0.31, 0),
    (0.32, 1.444, 0.057, 0.046, 0.021, -0.23, 7),
    (0.11, 1.277, 0.104, 0.067, 0.041, -0.38, 3),
    (-0.143, 1.493, 0.091, 0.071, 0.044, 0.397, 1),
    (-0.269, 1.382, 0.072, 0.051, 0.024, -0.24, 6),
    (-0.352, 1.26, 0.094, 0.061, 0.018, 0.131, 0),
    (-0.386, 1.431, 0.051, 0.031, 0.018, -0.25, 4),
]
patches = (0, 1, 4, 9, 10, 18, 19, 22, 23, 28)


def uv(k, x, y):
    return ((k % 4 + 0.012 + x * 0.976) / 4, (k // 4 + 0.012 + y * 0.976) / 2)


def chip(i, p, small=False):
    x, y, w, h, z, a, k = p
    rng = Random(1123 + i)
    n = 3 if small else 5 if w > 0.13 else 4
    phase = rng.uniform(0.4, 1.1)
    axis = X * cos(a) + Y * sin(a)
    side = Z.cross(axis)
    c = V((x, y, 0))
    base = []
    rim = []
    drift = axis * (w * rng.uniform(-0.22, 0.22)) + side * (h * rng.uniform(-0.22, 0.22))
    for j in range(n):
        angle = phase + (j + rng.uniform(-0.133, 0.133)) * 2 * pi / n
        offset = (axis * w * cos(angle) + side * h * sin(angle)) * rng.uniform(0.89, 1.20)
        base.append(c + offset)
        lift = 1 if j == 1 else rng.uniform(0.38, 0.89)
        rim.append(c + offset * rng.uniform(0.44, 0.852) + drift + Z * (z * lift))
    if small and i % 3:
        peak = c + drift + Z * z
        for j, b in enumerate(base):
            surface(
                [b, base[(j + 1) % n], peak],
                "Spalls",
                [uv(k, s, t) for s, t in ((0.08, 0.04), (0.94, 0.04), (0.37, 0.362))],
                Z,
            )
        return
    if not small:
        # Spend more edges on the outline than the upper facet. The contact
        # polygon meanders around a triangular or quadrilateral broken core.
        sectors = n - 1
        rim = []
        base = []
        for j in range(sectors):
            angle = phase + pi * 2 * (j + rng.uniform(-0.076, 0.076)) / sectors
            mid = angle + pi / sectors * rng.uniform(0.53, 1.43)

            def offset(t):
                return axis * w * cos(t) + side * h * sin(t)

            rim.append(
                c
                + offset(angle) * rng.uniform(0.53, 0.85)
                + drift * 0.55
                + Z * z * (1 if j == 1 else rng.uniform(0.47, 0.97))
            )
            base.append(c + offset(angle) * rng.uniform(0.84, 1.11))
            if j < 3:
                base.append(c + offset(mid) * rng.uniform(0.70, 1.24))
        if sectors == 4:
            base.append(c + offset(phase - pi * 0.22) * 0.815)
            base.pop(5)
        indices = [0, 2, 4] if sectors == 3 else [0, 2, 4, 5]
        for j in range(tier):
            q = (j * 2 + i) % len(base)
            lo = base[q].lerp(base[(q + 1) % len(base)], 0.51)
            base.insert(q + 1, lo.lerp(c, rng.uniform(-0.063, 0.26)))
            indices = [t + (t > q) for t in indices]
            top = (i + j * 2) % len(rim)
            pt = rim[top].lerp(rim[(top + 1) % len(rim)], 0.43)
            rim.insert(top + 1, pt.lerp(c, rng.uniform(-0.16, 0.22)))
            key = min(indices[top] + 1, indices[top + 1] if top + 1 < len(indices) else len(base))
            indices.insert(top + 1, key)
    else:
        indices = list(range(n))
    n = len(rim)
    for j, start in enumerate(indices):
        end = indices[j + 1] if j + 1 < n else len(base)
        nxt = rim[(j + 1) % n]
        for t in range(start, end):
            b = base[t]
            q = base[(t + 1) % len(base)]
            surface(
                [b, q, rim[j]],
                "Spalls",
                [uv(k, x, y) for x, y in ((0.03, 0.032), (0.96, 0.03), (0.44, 0.356))],
                (q - b).cross(Z),
            )
        q = base[end % len(base)]
        surface(
            [q, nxt, rim[j]],
            "Spalls",
            [uv(k, x, y) for x, y in ((0.63, 0.023), (0.946, 0.35), (0.03, 0.356))],
            (nxt - rim[j]).cross(Z),
        )

    # Triangular flakes and a staggered fan break up glints on the top facet.
    def tex(point):
        return uv(k, 0.5 + 0.365 * (point - c).dot(axis) / w, 0.68 + 0.228 * (point - c).dot(side) / h)

    if tier == 2 and w > 0.09:
        apex = sum(rim, V((0, 0, 0))) / n
        apex.z = z * rng.uniform(0.83, 0.987)
        for j, p in enumerate(rim):
            pts = [p, rim[(j + 1) % n], apex]
            surface(pts, "Spalls", [tex(q) for q in pts], Z)
    else:
        # Split uneven crowns in plan view so each facet has its own normal.
        planar = [V((p.x, p.y, 0)) for p in rim]
        for indices3 in tessellate_polygon([planar]):
            tri = [rim[j] for j in indices3]
            surface(tri, "Spalls", [tex(q) for q in tri], Z)


def gravel():
    for j, p in enumerate(pieces):
        chip(j, p)
    # Additional small wedges lie near the larger fractures, not across the open centre.
    anchors = []
    rng = Random(2384)
    for j in range([14, 35, 55][tier]):
        for tries in range(70):
            a = rng.uniform(-pi, pi)
            i = rng.choice(patches)
            x, y, w, h, z, angle, k = pieces[i]
            dx, dy = cos(a), sin(a)
            r = rng.uniform(1.11, 1.85)
            w2 = rng.uniform(0.014, 0.046)
            px = x + w * dx * r
            py = y + h * dy * r
            if not (-1.44 < px < 1.535 and -1.29 < py < 1.45):
                continue
            if any((px - cx) ** 2 + (py - cy) ** 2 < (rad + w2) ** 2 for cx, cy, rad in anchors):
                continue
            if any(
                ((px - p[0]) / (p[2] + w2 * 0.45)) ** 2 + ((py - p[1]) / (p[3] + w2 * 0.45)) ** 2 < 1
                for p in pieces
            ):
                continue
            anchors.append((px, py, w2))
            chip(
                99 + j,
                (px, py, w2, w2 * 0.61, w2 * rng.uniform(0.23, 0.55), a, rng.choice((k, 4, 2, 3))),
                True,
            )
            break
    low = [min(v[j] for v in vertices) for j in range(3)]
    high = [max(v[j] for v in vertices) for j in range(3)]
    for j, key in enumerate(patches):
        x, y, w, h, _, a, k = pieces[key]
        # Clip transparent support geometry to the actual stones' envelope.
        xmin = max(low[0] + 0.001, x - 1.86 * w)
        xmax = min(high[0] - 0.001, x + 1.96 * w)
        ymin = max(low[1] + 0.001, y - 2.49 * h)
        ymax = min(high[1] - 0.001, y + 2.39 * h)
        pts = [(s, t, 0.0001 + j * 0.000022) for s, t in quad(xmin, ymin, xmax, ymax)]
        u, v = (j % 2) * 0.5, ((j // 2) % 2) * 0.5
        coords = quad(u + 0.003, v + 0.003, u + 0.497, v + 0.497)
        surface(pts, "Fines", coords, Z)
    # Fit the stone extents, never the cutout cards, to the source prop.
    for i, v in enumerate(vertices):
        vertices[i] = tuple(
            spec["lo"][j] + (v[j] - low[j]) * (spec["hi"][j] - spec["lo"][j]) / (high[j] - low[j])
            for j in range(3)
        )


def main(name):
    global mesh, vertices, uvs, info, faces, index, slots, tier
    tier = ["060", "060-medium", "060-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new("Construction gravel")
    vertices = []
    uvs = []
    info = []
    faces = []
    index = {}
    slots = {m: material(m) for m in finishes}
    gravel()
    mesh.from_pydata(vertices, [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Construction gravel")
    uv.data.foreach_set("uv", [v for pair in uvs for v in pair])
    for p, (m, smooth) in zip(mesh.polygons, info):
        p.material_index = m
        p.use_smooth = smooth
    mesh.update()
    mesh.calc_loop_triangles()
    cap = 416 if tier == 0 else int(spec["cap"] * (1 + 0.5 * tier))
    print(name, len(mesh.loop_triangles), "cap", cap, flush=True)
    assert len(mesh.loop_triangles) <= cap
    obj = bpy.data.objects.new("Construction gravel", mesh)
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
