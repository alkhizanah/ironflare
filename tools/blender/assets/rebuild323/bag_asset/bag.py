"""Build the construction bag in local metres. Run from the Ironflare root via run.sh."""

import os, sys, json
from random import Random
from pathlib import Path
from math import sin, cos, pi
import bpy
from mathutils import Vector as V

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
scratch = Path(os.environ["TMPDIR"]) / "bag_asset"
spec = json.loads((root / "spec.json").read_text())["044"]
Z = V((0, 0, 1))
X, Y = V((1, 0, 0)), V((0, 1, 0))
finishes = {"Canvas": 0.92, "Web": 0.9, "Sand": 0.96}


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = finishes[name]
    b.inputs["Specular IOR Level"].default_value = 0.23
    b.inputs["Metallic"].default_value = (
        0.45 if name in ("Zinc", "Iron", "Cable", "Greensteel", "Blue") else 0
    )
    t = tree.nodes.new("ShaderNodeTexImage")
    t.location = (-431, 296)
    t.image = bpy.data.images.load(str(scratch / (name + ".jpg")), check_existing=True)
    t.image.pack()
    tree.links.new(t.outputs[0], b.inputs["Base Color"])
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


def bag():
    # Each flank runs around one quarter of the bag. A gusset rolls into the next flank.
    dirs = (X, Y, -X, -Y)
    cols = tier + 3
    span = 4 if tier == 2 else 2
    rows = [
        (0, 0.362, 0.406, 0.436, 0),
        (0.128, 0.384, 0.448, 0.476, 0.093),
        (0.462, 0.373, 0.463, 0.49, 0.372),
        (0.81, 0.341, 0.431, 0.459, 0.682),
        (1, 0.323, 0.414, 0.431, 0.844),
    ]
    if tier == 2:
        rows.insert(1, (0.054, 0.377, 0.434, 0.461, 0.036))
    levels = []
    for k, (v, half, reach, bulge, h) in enumerate(rows):
        line = []
        for i, axis in enumerate(dirs):
            out = dirs[(i - 1) % 4]
            rng = Random(4400 + 31 * i + k)
            for j in [-1, -0.5, 0, 0.5, 1] if tier == 2 else [-1, 0, 1]:
                z = h
                a = half * j
                d = reach + (bulge - reach) * (1 - j * j)
                if z:
                    z += rng.uniform(-0.009, 0.01)
                    if abs(j) < 1:
                        z -= 0.072 * v**3.1 * (1 - j * j)
                        a += rng.uniform(-0.026, 0.032)
                    else:
                        a += rng.uniform(-0.009, 0.009)
                    if d < 0.49:
                        d = min(0.49, d + rng.uniform(-0.007, 0.009))
                line.append(axis * a + out * d + Z * z)
            for j in range(1, cols - span):
                t = j / (cols - span)
                a = half * (1 - t) + reach * t
                d = reach * (1 - t) + half * t
                lift = (0.02 if k else 0.011) * sin(t * pi)
                z = h + (0.017 * sin(3 * i + k) * sin(t * pi) if k else 0)
                line.append(axis * (a + lift) + out * (d + lift) + Z * z)
        levels.append(line)
    n = 4 * cols

    def uv(i, u, v):
        return ((i % 2 + u) / 2, (i // 2 + 0.01 + v * 0.98) / 2)

    for i in range(n):
        j = (i + 1) % n
        side = i // cols
        loc = i % cols
        if loc < span:
            u = 0.008 + 0.788 * loc / span
            w = u + 0.788 / span
        else:
            u = 0.817 + 0.176 * (loc - span) / (cols - span)
            w = 0.817 + 0.176 * (loc - span + 1) / (cols - span)
        for k, (a, b) in enumerate(zip(levels, levels[1:])):
            bottom, top = rows[k][0], rows[k + 1][0]
            surface(
                (a[i], a[j], b[j], b[i]),
                "Canvas",
                [uv(side, x, y) for x, y in quad(u, bottom, w, top)],
                smooth=True,
            )
    edge = levels[-1]
    sand = [V((p.x * 0.934, p.y * 0.934, 0.699 + 0.014 * sin(i * 4.61))) for i, p in enumerate(edge)]
    peak = V((0.021, -0.02, 0.799))
    for i, a in enumerate(edge):
        j = (i + 1) % n
        b = edge[j]
        side = i // cols
        surface(
            [a, b, sand[j], sand[i]],
            "Canvas",
            [uv(side, x, y) for x, y in quad(0.215, 0.997, 0.541, 0.843)],
            smooth=True,
            group="hem",
        )
        pts = (sand[i], sand[j], peak)
        surface(pts, "Sand", [(0.5 + q.x, 0.5 + q.y) for q in pts], Z, True, group="sand")
    # Four two-sided woven strips bend over the diagonal at each gathered corner.
    # The tails follow the edge of the stitched patch on the two adjacent faces.
    for i in range(4):
        a = dirs[i]
        b = dirs[(i - 1) % 4]
        q = edge[i * cols + span].lerp(edge[i * cols + span - 1], 0.035 * span)
        r = edge[((i + 1) % 4) * cols].lerp(edge[((i + 1) % 4) * cols + 1], 0.035 * span)
        c = (q + r) / 2
        c.z = 0
        transverse = (b - a).normalized()
        spin = sin(i * 3.76 + 0.635)
        cap = [1.144963, 1.137, 1.128, 1.143][i]
        base = c + (a + b) * (0.013 * spin) + transverse * (0.017 * cos(i * 1.8))
        m = [4, 8, 10][tier]
        stations = [(q + b * 0.002 - Z * 0.007, a, 0)]
        for j in range(m + 1):
            t = j / m
            p = base + transverse * (0.084 * cos(t * pi)) + Z * (cap - 0.099 * (1 - sin(t * pi)))
            # A mild roll around the crown keeps the webbing legible edge-on.
            tangent = (a.lerp(b, 0.233 + 0.534 * t) - Z * (0.452 * sin(t * pi))).normalized()
            p.z -= abs(tangent.z) * 0.028
            stations.append((p, tangent, 0.268 + 0.462 * t))
        stations.append((r + a * 0.002 - Z * 0.007, b, 1))
        for k, ((p, axis, start), (t, tan, end)) in enumerate(zip(stations, stations[1:])):
            face = [p - axis * 0.028, p + axis * 0.028, t + tan * 0.028, t - tan * 0.028]
            surface(face, "Web", quad(0.01, start, 0.99, end), smooth=True, group="web" + str(i))


def main(name):
    global mesh, vertices, uvs, info, faces, index, slots, tier
    tier = ["044", "044-medium", "044-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new("Construction bag")
    vertices = []
    uvs = []
    info = []
    faces = []
    index = {}
    slots = {m: material(m) for m in finishes}
    bag()
    mesh.from_pydata(vertices, [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Construction bag")
    uv.data.foreach_set("uv", [v for pair in uvs for v in pair])
    for p, (m, smooth) in zip(mesh.polygons, info):
        p.material_index = m
        p.use_smooth = smooth
    mesh.update()
    mesh.calc_loop_triangles()
    cap = 180 if tier == 0 else int(spec["cap"] * (1 + 0.5 * tier))
    print(name, len(mesh.loop_triangles), "cap", cap, flush=True)
    assert len(mesh.loop_triangles) <= cap
    obj = bpy.data.objects.new("Construction bag", mesh)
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
