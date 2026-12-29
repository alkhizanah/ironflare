"""Snow-swept trail bench in metres. Rebuild from the repository root with run.sh.
The seat height, recline, support stations and overall envelope follow the Alpine kit.
The owner's four-view sheet defines the visible fastenings, snow and armless profile.
"""

import os, sys, json
from pathlib import Path
from math import sin, cos, pi
import bpy
from mathutils import Vector as V

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
scratch = Path(os.environ["TMPDIR"]) / "bench_asset"
spec = json.loads((root / "spec.json").read_text())["005"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
wood, endgrain, steel, stone, powder = "Larch", "Crosscut", "Oxidized steel", "Granite", "Powder"


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = {
        wood: 0.73,
        endgrain: 0.78,
        stone: 0.88,
        steel: 0.50,
        powder: 0.86,
    }[name]
    b.inputs["Metallic"].default_value = 0.52 if name == steel else 0
    if name == wood:
        b.inputs["Specular IOR Level"].default_value = 0.25
    t = tree.nodes.new("ShaderNodeTexImage")
    t.location = (-431, 296)
    t.image = bpy.data.images.load(str(scratch / (name + ".jpg")), check_existing=True)
    t.image.pack()
    tree.links.new(t.outputs[0], b.inputs["Base Color"])
    mesh.materials.append(m)
    return len(mesh.materials) - 1


def quad(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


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


def chamfer(a, b, k):
    return [
        (-a + k, -b),
        (a - k, -b),
        (a, -b + k),
        (a, b - k),
        (a - k, b),
        (-a + k, b),
        (-a, b - k),
        (-a, -b + k),
    ]


def strip(r, s):
    for i in range(len(r)):
        j = (i + 1) % len(r)
        yield i, [r[i], r[j], s[j], s[i]]


def timber(row, base, span, width, height, v, w):
    # Sweep a clipped section. On the higher tiers bevel the exposed crosscuts too.
    base = V(base)
    half = span / 2
    clipped = tier == 2 or (tier and row >= 3)
    stations = (
        [(-half, 0.005), (-half + 0.007, 0), (half - 0.007, 0), (half, 0.005)]
        if clipped
        else [(-half, 0), (half, 0)]
    )
    rings = []
    sections = []
    for xx, inset in stations:
        section = chamfer(width / 2 - inset, height / 2 - inset, 0.009 - inset * 0.53)
        sections.append(section)
        rings.append([base + X * xx + v * y + w * z for y, z in section])
    for n, (a, b) in enumerate(zip(rings, rings[1:])):
        for j, p in strip(a, b):
            # Map broad grain continuously along the board. Narrow edges use knot-free stock.
            chart = row if j in (0, 4) else 7 if j in (1, 3, 5, 7) else 6

            def uv(point):
                local = point - base
                along = 0.5 + local.x / span
                if j in (0, 4):
                    across = 0.5 + local.dot(v) / width
                elif j in (2, 6):
                    across = 0.5 + local.dot(w) / height * 0.94
                else:
                    across = 0.05 + (abs(local.dot(w)) - 0.5 * height + 0.009) * 18
                return (along, (chart + max(0.014, min(0.986, across))) / 8)

            surface(p, wood, list(map(uv, p)))
    for i, sign in [(0, -1), (-1, 1)]:
        u0 = 0.50 + 0.051 * sin(row + sign)
        v0 = 0.50 + 0.155 * cos(row * 1.5)
        flip = (-1) ** row
        uv = [(u0 + flip * y / width * 0.86, v0 + sign * z / width * 0.86) for y, z in sections[i]]
        surface(rings[i], endgrain, uv, sign * X)


def granite_foot(x):
    # Taper the pedestal, with a worn kick around the foot and a chamfer under the seat.
    levels = [(0, 0.111, 0.231, 0.037), (0.047, 0.135, 0.251, 0.045), (0.42, 0.124, 0.232, 0.032)]
    if tier:
        levels.insert(-1, (0.394, 0.127, 0.239, 0.04))
    rings = []
    for n, (h, a, b, r) in enumerate(levels):
        rings.append([V((x + i, -0.011 + j, h)) for i, j in chamfer(a, b, r)])
    for a, b in zip(rings, rings[1:]):
        for j, p in strip(a, b):
            u = (p[1] - p[0]).normalized()
            surface(p, stone, [(p0.dot(u) / 0.52, p0.z / 0.55) for p0 in p])
    for n, s in [(0, -1), (-1, 1)]:
        surface(rings[n], stone, [(p0.x / 0.51, p0.y / 0.51) for p0 in rings[n]], s * Z)


along = V((0, 0.19, 1)).normalized()
out = V((0, -1, 0.19)).normalized()


def back_y(z):
    return 0.19 + 0.19 * (z - 0.49)


def strap(x):
    # The lower shoe is let into the stone next to the last seat plank.
    rings = []
    for z, y in [(0.337, 0.221), (0.49, 0.229), (0.997, back_y(0.997) + 0.039)]:
        rings.append(
            [
                V((x + u, y + v, z))
                for u, v in [(-0.042, -0.012), (0.042, -0.012), (0.042, 0.012), (-0.042, 0.012)]
            ]
        )
    for a, b in zip(rings, rings[1:]):
        for j, p in strip(a, b):
            if j == 2:
                uv = [(0.25 + (q.x - x) * 0.49 / 0.084, 0.005 + 0.99 * (q.z - 0.337) / 0.66) for q in p]
            else:
                uv = quad(0.53, 0.055, 0.74, 0.945)
            surface(p, steel, uv)
    for n, s in [(0, -1), (-1, 1)]:
        surface(rings[n], steel, quad(0.54, 0.13, 0.74, 0.21), s * Z)


def stud(center, v, w, r=0.016):
    n = [6, 8, 9][tier]
    rim = [center + X * r * cos(i * 2 * pi / n) + v * r * sin(i * 2 * pi / n) for i in range(n)]
    head = center + w * 0.009
    for i, q in enumerate(rim):
        p = [rim[i - 1], q, head]
        surface(
            p,
            steel,
            [(0.885 + 4 * (a.x - center.x), 0.6 + (a - center).dot(v) * 4) for a in p],
            w,
            True,
            group="bolt",
        )


def snowface(points, normal):
    surface(
        points,
        powder,
        [(q.x / 0.37, (q.y + q.z * 0.67) / 0.37) for q in points],
        normal,
        True,
        group="crust",
    )


def patch(center, rx, ry, h, n, phase):
    # Windblown leading edge, compressed shoulder, and a thin skirt merging into the texture crumbs.
    cx, cy, cz = center
    outer = []
    inner = []
    for j in range(n):
        t = j * 2 * pi / n
        r = 0.94 + 0.091 * cos(3 * t + phase) + 0.052 * sin(7 * t - 0.61 * phase) + 0.069 * sin(5 * t)
        x, y = rx * cos(t) * r, ry * sin(t) * r
        xx = cx + x
        if cz > 0.3:
            xx = max(-0.981, min(0.978, xx))
        if cx > 0.8:
            xx = 1.1241 if not j else min(1.12, xx)
        outer.append(V((xx, max(-0.323, cy + y), cz - 0.0025)))
        inner.append(
            V(
                (
                    cx + x * 0.68 - 0.075 * rx,
                    cy + y * 0.67,
                    cz + h * (0.58 + 0.12 * sin(4 * t + phase) + 0.085 * cos(3 * t)),
                )
            )
        )
    for k, p in strip(outer, inner):
        snowface(p, Z)
    top = V((cx - rx * 0.18, cy + ry * 0.076, cz + h))
    for k in range(n):
        snowface([inner[k - 1], inner[k], top], Z)


def rail_snow():
    # The cornice rests on the upper edge of the slat. Three samples across its width keep its crown soft.
    num = [12, 17, 26][tier]
    rows = []
    for i in range(num + 1):
        x = -0.96 + 1.92 * i / num
        h = 0.022 + 0.005 * sin(x * 18) + 0.003 * sin(x * 36)
        r = 0.035 + 0.004 * cos(17 * x) + 0.0035 * sin(25 * x)
        if i in (0, num):
            h = 0.002
            r = 0.018
        rows.append(
            [
                V((x, 0.287 - r, 0.999 + 0.004 * sin(x * 25))),
                V((x, 0.288, 1.009 + h)),
                V((x, 0.287 + r, 1.000 + 0.003 * cos(x * 33))),
            ]
        )
    for p, q in zip(rows, rows[1:]):
        for i in range(2):
            snowface([p[i], q[i], q[i + 1], p[i + 1]], Z)


def bench():
    for x in (-0.76, 0.76):
        granite_foot(x)
        strap(x)
    for i, y in enumerate([-0.25, -0.07, 0.11]):
        timber(i, (0, y, 0.455), 1.98, 0.16, 0.07, Y, Z)
        if tier == 2:
            for x in (-0.76, 0.76):
                stud(V((x, y, 0.489)), Y, Z, 0.014)
    for i, z in enumerate([0.635, 0.795, 0.955]):
        center = V((0, back_y(z), z))
        timber(3 + i, center, 1.94, 0.11, 0.056, along, out)
        for x in (-0.76, 0.76):
            stud(center + x * X + 0.027 * out, along, out)
            if tier:
                stud(center + x * X - 0.05 * out, along, -out)
    patch((-0.727, -0.068, 0.49), 0.239, 0.235, 0.064, [13, 19, 26][tier], 1.57)
    patch((-0.263, 0.128, 0.49), 0.683, 0.055, 0.026, [13, 17, 23][tier], 2.6)
    patch((0.68, -0.225, 0.49), 0.159, 0.057, 0.019, [8, 11, 14][tier], 0.79)
    patch((0.885, 0.035, 0), 0.237, 0.212, 0.132, [10, 15, 18][tier], 3.5)
    rail_snow()
    if tier == 2:
        patch((-0.178, -0.154, 0.49), 0.118, 0.018, 0.01, 7, 0.4)


def main(name):
    global mesh, vertices, uvs, info, faces, index, slots, tier
    tier = ["005", "005-medium", "005-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new("Trail bench")
    vertices = []
    uvs = []
    info = []
    faces = []
    index = {}
    slots = {m: material(m) for m in (wood, endgrain, steel, stone, powder)}
    bench()
    a = list(map(min, zip(*vertices)))
    b = list(map(max, zip(*vertices)))

    def fit(p):
        return [
            spec["lo"][i] + (p[i] - a[i]) * (spec["hi"][i] - spec["lo"][i]) / (b[i] - a[i])
            for i in range(3)
        ]

    mesh.from_pydata([fit(p) for p in vertices], [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Trail bench")
    uv.data.foreach_set("uv", [v for pair in uvs for v in pair])
    for p, (m, smooth) in zip(mesh.polygons, info):
        p.material_index = m
        p.use_smooth = smooth
    mesh.update()
    mesh.calc_loop_triangles()
    cap = int(spec["cap"] * (1 + 0.5 * tier))
    print(name, len(mesh.loop_triangles), "cap", cap, flush=True)
    assert len(mesh.loop_triangles) <= cap
    obj = bpy.data.objects.new("Trail bench", mesh)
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
