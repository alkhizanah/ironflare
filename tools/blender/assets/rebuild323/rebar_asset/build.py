"""Staged Construction rebar in metres. Forward is negative Y."""

import os
import random
import sys
from math import cos, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

kit.TEX = Path(os.environ["TMPDIR"]) / "if-rebar071-asset"
X, Y, Z = kit.X, kit.Y, kit.Z
face, tube = kit.face, kit.tube
FULL = [(0.002, 0.002), (0.998, 0.002), (0.998, 0.998), (0.002, 0.998)]


def finish():
    for m in kit.mesh.materials:
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Specular IOR Level"].default_value = 0.18
        if m.name in ("roll", "oxide", "hoop", "sheared", "zinc"):
            b.inputs["Roughness"].default_value = 0.69
            b.inputs["Metallic"].default_value = 0.18


def wire_mask():
    m = bpy.data.materials.new("lash")
    m.use_nodes = True
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(kit.TEX / "lash.png"))
    tex.image.pack()
    tex.location = (-590, 280)
    clip = tree.nodes.new("ShaderNodeMath")
    clip.operation = "GREATER_THAN"
    clip.location = (-300, -150)
    clip.inputs[1].default_value = 0.34
    tree.links.new(tex.outputs["Alpha"], clip.inputs[0])
    tree.links.new(clip.outputs[0], b.inputs["Alpha"])
    tree.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    kit.mats["lash"] = len(kit.mats)
    kit.mesh.materials.append(m)


def rod(a, b, r, n, vertical, hidden=()):
    d = (b - a).normalized()
    u, v = (X, Y) if vertical else (Y, Z)
    phase = kit.rng.random()
    angle = kit.rng.random() * tau
    circ = [(cos(i * tau / n), sin(i * tau / n)) for i in range(n)]
    if not vertical and n == 8:
        circ = [(cos(k * tau / 12), sin(k * tau / 12)) for k in [0, 2, 3, 4, 6, 8, 9, 10]]
    ring = [(u * x + v * y) * r for x, y in circ]
    scale = 0.73 if vertical else 0.78
    start = phase
    end = start + (b - a).length / scale
    for j in range(n):
        if not tier and j in hidden:
            continue
        k = (j + 1) % n
        s0 = j / n
        s1 = (j + 1) / n
        face(
            [a + ring[j], a + ring[k], b + ring[k], b + ring[j]],
            "oxide" if vertical else "roll",
            ring[j] + ring[k],
            [(s0, start), (s1, start), (s1, end), (s0, end)],
            smooth=True,
        )
    cap_uv = [
        (0.5 + 0.496 * (x * cos(angle) - y * sin(angle)), 0.5 + 0.496 * (x * sin(angle) + y * cos(angle)))
        for x, y in circ
    ]
    face([b + p for p in ring], "sheared", d, cap_uv)
    if not vertical:
        face([a + p for p in ring], "sheared", -d, cap_uv)


def stirrup(c, k, hand):
    # Successive outer rings fit around the 40 mm corner uprights.
    extent = 0.309
    points = []
    for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (1, 1), (-1, 1)]):
        corner = X * sx + Y * sy
        rad = corner.normalized()
        corner_base = c + corner * extent
        side = Z.cross(rad)
        if tier:
            first, second = (Y * sy, X * sx) if i % 2 == 0 else (X * sx, Y * sy)
            points.extend(
                [
                    (corner_base - first * 0.023, second + first * 0.414),
                    (corner_base - second * 0.023, first + second * 0.414),
                ]
            )
        else:
            points.append((corner_base, corner))
        # The plane crosses the bend. Its visible pixels cover a double
        # wire loop and the twisted ends, not the steel or the opening.
        bend = c + rad * (0.427 if tier else 0.437)
        sign = 1 if sx * sy > 0 else -1
        outward = rad * 0.997 + side * 0.074 * sign
        a = bend - outward * 0.029 + Z * 0.025
        w = outward * (0.079 + 0.003 * ((i + k) % 3))
        h = Z * (0.076 + 0.003 * ((i + 2 * k) % 4))
        face([a - h, a + w - h, a + w, a], "lash", side, FULL)
        if i == (0 if hand < 0 else 2):
            # A 135 degree corner return begins on the front/rear leg,
            # skirts the upright and turns in over the hollow centre.
            root = c + X * sx * 0.253 + Y * sy * 0.308
            tip = root - X * sx * 0.092 - Y * sy * 0.092 + Z * (0.014 if k % 2 else -0.012)
            tube(root, tip, 0.011, "hoop", 3, caps=(False, True))
    rings = []
    for base, d in points:
        rings.append([base - d * 0.009 - Z * 0.010, base + d * 0.011, base - d * 0.009 + Z * 0.010])
    for j, b in enumerate(rings):
        a = rings[j - 1]
        for s in range(3 if tier == 2 else 2):
            t = (s + 1) % 3
            p = [a[s], b[s], b[t], a[t]]
            u = (a[0] - b[0]).length * 3.2
            face(p, "hoop", None, [(0, 0), (0, u), (0.29, u), (0.29, 0)], smooth=bool(tier))


def stock():
    n = (6, 6, 8)[tier]
    ends = [
        0.010,
        0.012,
        -0.0292,
        -0.008,
        0.012,
        -0.006,
        0.01479,
        -0.003,
        -0.017,
        0.012,
        0.002,
        0.009,
        -0.026,
        0.004,
        0.007,
        -0.008,
        0.013,
        -0.011,
    ]
    for row, count in enumerate((7, 6, 5)):
        for j in range(count):
            y = -0.42 + (j - (count - 1) * 0.5) * 0.10
            z = (0.16330127 if n == 6 else 0.17) + row * 0.08659
            x = ends.pop()
            # Omit only surfaces hidden between tightly contacting rods.
            hidden = []
            if 0 < j < count - 1:
                hidden = [0, 1, 2] if row == 0 else ([0, 1, 2, 3, 5] if row == 1 else [3, 4, 5])
            else:
                hidden = [[0, 1], [0, 5], [4, 5]][row] if j == 0 else [[1, 2], [2, 3], [3, 4]][row]
            rod(V((x - 0.96, y, z)), V((x + 0.96, y, z)), 0.05, n, False, hidden)
    # Thin continuous bands bearing on the corners of each layer.
    path = [
        (-0.749, 0.117),
        (-0.786, 0.157),
        (-0.780, 0.18),
        (-0.675, 0.358),
        (-0.643, 0.387),
        (-0.197, 0.387),
        (-0.165, 0.358),
        (-0.060, 0.18),
        (-0.054, 0.157),
        (-0.091, 0.117),
    ]
    if tier == 2:
        path = [(a, b + 0.0075 if b > 0.3 else b) for a, b in path]
    else:
        path = [(a, b - 0.006 if b > 0.38 else b) for a, b in path]
    if tier == 0:
        path = [path[i] for i in (0, 1, 3, 4, 5, 6, 8, 9)]
    for x in (-0.40, 0.40):
        for j, (y, z) in enumerate(path):
            a, b = path[j - 1]
            face(
                [(x - 0.03, a, b), (x + 0.03, a, b), (x + 0.03, y, z), (x - 0.03, y, z)],
                "zinc",
                V((0, (a + y) * 0.5 + 0.42, (b + z) * 0.5 - 0.24)),
                [(0, 0), (1, 0), (1, 1), (0, 1)],
                smooth=True,
            )


def timber():
    for i, x in enumerate((-0.75, 0.75)):
        section = [(-0.1, 0), (0.1, 0), (0.1, 0.107), (0.087, 0.12), (-0.088, 0.12), (-0.1, 0.108)]
        for j, (u, v) in enumerate(section):
            a, b = section[j - 1]
            p = [(x + a, -1, b), (x + a, 1, b), (x + u, 1, v), (x + u, -1, v)]
            w = ((a - u) ** 2 + (b - v) ** 2) ** 0.5 / 0.27
            s = 0.17 * j + i * 0.5
            face(p, "larch", V((a + u, 0, b + v - 0.12)), [(s, 0), (s, 1.9), (s + w, 1.9), (s + w, 0)])
        for sign in (-1, 1):
            face(
                [(x + a, sign, b) for a, b in section],
                "end" + str(i * 2 + int(sign > 0)),
                Y * sign,
                [(0.5 + 0.496 * a / 0.10, 0.002 + 0.996 * b / 0.12) for a, b in section],
            )


def rebar():
    wire_mask()
    timber()
    stock()
    for xx, yy, top, n in [(-0.5, 0.5, 2.0, 6), (0.5, 0.46, 1.72, 5)]:
        for x in (-1, 0, 1):
            for y in (-1, 0, 1):
                if not x and not y:
                    continue
                c = V((xx + 0.28 * x, yy + 0.28 * y, 0))
                foot = 0.12 if abs(c.x) > 0.7 else 0
                rod(
                    c + Z * foot,
                    c + Z * (top if x * y else top - 0.04),
                    0.020 if x * y else 0.018,
                    (4, 6, 8)[tier],
                    True,
                )
        for k in range(n):
            stirrup(V((xx, yy, 0.28 + k * 0.30)), k, -1 if (k + n) % 2 else 1)


def save(key):
    global tier
    tier = ["071", "071-medium", "071-high"].index(key)
    spec = kit.SPEC["071"]
    cap = [828, 1242, 1656][tier]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("rebar")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    rebar()
    finish()
    lo, hi = map(V, (spec["lo"], spec["hi"]))
    a, b = V(map(min, zip(*kit.verts))), V(map(max, zip(*kit.verts)))
    print(key, "tris", sum(len(f) - 2 for f in kit.faces), "cap", cap, "bounds", a, b, flush=True)

    assert (a - lo).length < 0.001 and (b - hi).length < 0.001
    mesh = kit.mesh
    mesh.from_pydata(kit.verts, [], kit.faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Construction")
    uv.data.foreach_set("uv", [v for p in kit.uvs for v in p])
    for p, (m, s) in zip(mesh.polygons, kit.attrs):
        p.material_index = m
        p.use_smooth = s
    mesh.update()

    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) <= cap
    ob = bpy.data.objects.new("rebar", mesh)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(kit.DEST / (key + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(kit.DEST / (key + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
    )


if __name__ == "__main__":
    for name in sys.argv[sys.argv.index("--") + 1 :]:
        save(name)
