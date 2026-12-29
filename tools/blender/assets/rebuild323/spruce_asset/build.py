import os
import random
import sys
from math import cos, radians, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

X, Y, Z = kit.X, kit.Y, kit.Z
face = kit.face
kit.TEX = Path(os.environ["TMPDIR"]) / "spruce_asset_036"
FULL = [(0.003, 0.003), (0.997, 0.003), (0.997, 0.997), (0.003, 0.997)]


def foliage():
    m = bpy.data.materials.new("Sprays")
    m.use_nodes = True
    m.use_backface_culling = False
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = 0.87
    b.inputs["Specular IOR Level"].default_value = 0.085
    t = nt.nodes.new("ShaderNodeTexImage")
    t.location = (-680, 300)
    t.image = bpy.data.images.load(str(kit.TEX / "sprays.png"))
    t.image.pack()
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    test = nt.nodes.new("ShaderNodeMath")
    test.operation = "GREATER_THAN"
    test.location = (-330, -125)
    test.inputs[1].default_value = 0.39
    nt.links.new(t.outputs["Alpha"], test.inputs[0])
    nt.links.new(test.outputs[0], b.inputs["Alpha"])
    kit.mesh.materials.append(m)
    kit.mats[m.name] = len(kit.mats)


# Coordinates of the bole, including the small offset from the game origin.
B = [
    (-0.295, 0.18, 0, 0.123),
    (-0.296, 0.179, 0.28, 0.102),
    (-0.3, 0.17, 0.96, 0.091),
    (-0.287, 0.176, 1.64, 0.079),
    (-0.303, 0.17, 2.44, 0.073),
    (-0.314, 0.145, 3.11, 0.064),
    (-0.312, 0.154, 3.93, 0.049),
    (-0.245, 0.179, 4.55, 0.037),
    (-0.201, 0.189, 4.95, 0.029),
    (-0.09, 0.20, 5.32, 0.021),
    (-0.06, 0.2, 5.52, 0.016),
    (0.014, 0.145, 5.88, 0.011),
    (0.025, 0.139, 6.02, 0.003),
]


def stem(z):
    for p, q in zip(B, B[1:]):
        if z <= q[2]:
            return V(p[:3]).lerp(V(q[:3]), (z - p[2]) / (q[2] - p[2]))
    raise ValueError(z)


def wood(path, radii, k, base=False):
    rings = []
    d = None
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(0, i - 1)]).normalized()
        if d is None:
            d = X if base else Z
        a = t.cross(d).normalized()
        d = a.cross(t)
        rings.append([p + radii[i] * (d * cos(tau * j / k) + a * sin(tau * j / k)) for j in range(k)])
    length = 0.0
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        end = length + (path[i + 1] - path[i]).length * 0.64
        for j, p in enumerate(a):
            h = (j + 1) % k
            u = (1 if base else 0.4) / k
            face(
                [p, a[h], b[h], b[j]],
                "bark",
                uv=[(j * u, length), ((j + 1) * u, length), ((j + 1) * u, end), (j * u, end)],
                smooth=True,
            )
        length = end
    if base:
        for ring, n in ((rings[0], -Z), (rings[-1], Z)):
            face(ring, "bark", n, scale=0.7)


def spray(path, across, w, fold, cell, roll=0):
    # Each half hangs from its center rib. The root of the mask touches the bark.
    sides = []
    for j, p in enumerate(path):
        t = j / (len(path) - 1)
        half = w * 0.5 * (1 - 0.41 * t**3)
        sides.append([p + half * (h * across + Z * (h * roll - abs(h) * fold)) for h in (-1, 0, 1)])

    # Keep drooping skirts above ground while preserving their curvature.
    floor = min(v.z for row in sides for v in row)
    if floor < 0.062:
        height = path[0].z
        for row in sides:
            for v in row:
                v.z = height + (v.z - height) * (height - 0.062) / (height - floor)

    def uv(h, j):
        return (
            (cell % 4 + (256 + (h - 1) * 250 * (1 - 0.52 * (j / (len(path) - 1)) ** 3)) / 512) / 4,
            1 - (cell // 4 + (506 - 501 * j / (len(path) - 1)) / 512) / 2,
        )

    for j, (a, b) in enumerate(zip(sides, sides[1:])):
        for h in range(2):
            coords = [a[h], a[h + 1], b[h + 1], b[h]]
            tex = [uv(h, j), uv(h + 1, j), uv(h + 1, j + 1), uv(h, j + 1)]
            # Both base triangles must include a point on the opaque rib.
            if j == 0:
                pieces = ((0, 1, 3), (1, 2, 3)) if h else ((0, 1, 2), (0, 2, 3))
                for tri in pieces:
                    face([coords[i] for i in tri], "Sprays", uv=[tex[i] for i in tri], smooth=True)
            else:
                face(coords, "Sprays", uv=tex, smooth=True)


def arm(index, z, angle, reach, drop):
    rng = random.Random(3031 + index * 13)
    u = rng.uniform
    root = stem(z)
    f = X * cos(angle) + Y * sin(angle)
    s = Z.cross(f)
    size = min(1.0, reach / 1.3)
    lateral = u(-0.15, 0.17) * reach
    bend = u(-0.055, 0.085) * reach

    # Firmer inner wood, sagging outer forks, and a slight upturn at the tip.
    def point(t):
        return (
            root
            + f * reach * t
            + s * (lateral * t * t + bend * sin(t * tau * 0.7))
            + Z * (0.042 * reach * sin(t * 3.5) - drop * t**1.43 + 0.066 * size * t**7)
        )

    start = u(0.11, 0.32) if reach >= 0.49 else 0.0
    heavy = reach > 0.78
    young = reach < 0.49
    num = ((3, 3, 4) if heavy else (2, 2, 2))[tier]
    if not young:
        end = 0.88
        ticks = [0] + [start + (end - start) * i / (num - 1) for i in range(num)]
        wood(
            [point(t) for t in ticks],
            [0.024 * size**0.59 * (1 - t) + 0.004 for t in ticks],
            (3, 4, 4)[tier],
        )
    n = ((3, 4, 5) if heavy else (2, 2, 3))[tier]
    main = [point(start + (1 - start) * i / n) for i in range(n + 1)]
    cell = (
        (rng.choice((0, 1, 1, 4)) if heavy else rng.choice((1, 4, 5)))
        if not young
        else rng.choice((6, 7, 3))
    )
    w = min(0.94, reach * u(0.51, 0.82)) if not young else reach * 0.78
    spray(main, s, w, u(0.41, 0.88) if not young else 0.62, cell, u(-0.17, 0.17))
    if young:
        spray([main[0], main[-1]], Z * 0.87 + s * 0.31, w * 0.41, 0.13, 6)
        return

    def rib(t):
        q = (t - start) / (1 - start) * n
        i = min(n - 1, int(q))
        return main[i].lerp(main[i + 1], q - i)

    # Each lateral has an individual downward pull and skew. A minority curve upwards.
    count = 7 if heavy else 4
    for i in range(count):
        t = start + (1 - start) * (0.04 + 0.82 * (i + u(-0.17, 0.19)) / count)
        rootlet = rib(t)
        sign = (-1) ** (i + index)
        a = u(0.58, 1.19) * sign
        run = f * cos(a) + s * sin(a)
        reach2 = min(reach * 0.50, 0.667) * u(0.73, 1.23) * (1 - 0.52 * t)
        hang = reach2 * u(0.66, 1.18) * (0.86 if z > 3.4 else 1.0)
        span = reach2 * u(0.71, 1.29)
        hang = min(hang, rootlet.z - 0.078 - 0.23 * span)
        ns = (1, 2, 2)[tier]
        b = [rootlet + run * (reach2 * j / ns) - Z * (hang * (j / ns) ** 1.33) for j in range(ns + 1)]
        spray(b, Z.cross(run), span, u(0.33, 0.60), rng.choice([2, 3, 3, 4, 5, 5]), u(-0.45, 0.45))
        if tier == 2 and heavy and i % 2 == 1:
            p = b[1]
            spray(
                [p, p + run * reach2 * 0.25 - s * sign * 0.13 * size - Z * min(p.z - 0.105, hang * 0.81)],
                (s + run * 0.53).normalized(),
                span * 0.49,
                0.46,
                (i + index) % 2 + 2,
            )
    if heavy:
        # A free-hanging terminal fork interrupts the straight edge of each
        # snow-bearing fan. New tips on the leader remain upright.
        fork = random.Random(index + 743)
        for j in range(2 if tier == 2 else 1):
            t = start + (1 - start) * fork.uniform(0.74, 0.91)
            p = rib(t)
            direction = f * 0.83 + s * fork.uniform(-0.7, 0.7)
            end = (
                p
                + direction * (size * fork.uniform(0.09, 0.22))
                - Z * min(p.z - 0.1, size * fork.uniform(0.19, 0.43))
            )
            spray(
                [p, end],
                Z.cross(direction).normalized(),
                size * fork.uniform(0.13, 0.22),
                0.42,
                fork.choice((2, 3, 5)),
                fork.uniform(-0.36, 0.36),
            )
        for i in range(3):
            p = rib(start + (1 - start) * (0.14 + 0.24 * i))
            run = (s * (-1) ** i + f * u(0.3, 0.8)).normalized()
            spray(
                [p, p + f * 0.13 * size - Z * min(p.z - 0.13, u(0.38, 0.65) * size)],
                run,
                u(0.24, 0.41) * size,
                0.22,
                rng.choice((2, 3, 5)),
                u(-0.34, 0.36),
            )


def spruce():
    foliage()
    wood([V(p[:3]) for p in B], [p[3] for p in B], (9, 11, 14)[tier], True)
    rng = random.Random(36003)
    # Whorl height, limbs, length, droop and rotation measured in the original frame.
    levels = [
        (1.14, 7, 1.83, 0.67, 9),
        (1.68, 7, 1.77, 0.68, 31),
        (2.26, 6, 1.73, 0.77, -4),
        (2.94, 6, 1.64, 0.61, 8),
        (3.57, 5, 1.34, 0.52, -14),
        (4.05, 5, 1.03, 0.39, 6),
        (4.53, 5, 0.84, 0.33, 37),
        (4.91, 4, 0.67, 0.26, -17),
        (5.24, 4, 0.51, 0.17, 4),
        (5.48, 3, 0.35, -0.08, 12),
        (5.72, 3, 0.22, -0.09, 39),
        (5.88, 3, 0.15, -0.096, 20),
    ]
    index = 0
    for i, (h, n, l, drop, phase) in enumerate(levels):
        for j in range(n):
            a = radians(phase + rng.uniform(-9, 9)) + j * tau / n
            r = l * rng.uniform(0.77, 1.09)
            if sin(a) < -0.75 and i < 4:
                r *= 1.1
            height = h + rng.uniform(-0.194, 0.194) * min(1, l)
            depth = drop * rng.uniform(0.72, 1.22)
            arm(index, height, a, r, depth)
            index += 1
    tip = V(B[-1][:3])
    for axis in (X, Y):
        spray([stem(5.79), tip + Z * 0.018], axis, 0.088, 0.12, 6)


def save(key):
    global tier
    tier = ["036", "036-medium", "036-high"].index(key)
    spec = kit.SPEC["036"]
    cap = spec["cap"] * (tier + 2) // 2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("Spruce")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    spruce()
    lo, hi = map(V, (spec["lo"], spec["hi"]))
    a, b = V(map(min, zip(*kit.verts))), V(map(max, zip(*kit.verts)))
    print(key, "tris", sum(len(f) - 2 for f in kit.faces), "cap", cap, "bounds", a, b, flush=True)

    def fit(point):
        x, y, z = point
        u, v = B[0][:2]
        return (
            u + (x - u) * ((hi.x - u) / (b.x - u) if x >= u else (lo.x - u) / (a.x - u)),
            v + (y - v) * ((hi.y - v) / (b.y - v) if y >= v else (lo.y - v) / (a.y - v)),
            (0 if abs(z) < 0.001 else z * hi.z / b.z),
        )

    mesh = kit.mesh
    mesh.from_pydata([fit(v) for v in kit.verts], [], kit.faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Alpine")
    uv.data.foreach_set("uv", [v for p in kit.uvs for v in p])
    for p, (m, s) in zip(mesh.polygons, kit.attrs):
        p.material_index = m
        p.use_smooth = s
    mesh.update()
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) <= cap
    ob = bpy.data.objects.new("Spruce", mesh)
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
