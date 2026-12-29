"""Coconut palm with a scarred bole, spent leaf bases and staggered, folded pinnae."""

import json
import os
import random
import sys
from collections import Counter
from math import cos, pi, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

ROOT = Path.home() / "ssd/ironflare/rebuild323"
OUT = ROOT / "asset"
TMP = Path(os.environ["TMPDIR"]) / "if-palm043-asset"
SPEC = json.loads((ROOT / "spec.json").read_text())["043"]
Z = V((0, 0, 1))


def face(label, idx, uv):
    faces.append(idx)
    uvs.extend((x / 2048, 1 - y / 2048) for x, y in uv)
    counts[label] += len(idx) - 2


# Each leaf has its own projected end, two control points (fraction of
# radial run, relative height), lateral bend, width, fold, twist and age.
fronds = [
    (2.51, -2.20, 3.91, 0.40, 0.56, 0.98, -0.22, 0.23, 0.79, 0.91, 0.01, 0),
    (-3.07, -0.72, 5.46, 0.39, 0.89, 0.95, 0.24, -0.20, 0.69, 0.97, -0.1, 1),
    (-1.59, 2.08, 4.99, 0.54, 0.12, 0.9, -0.42, -0.18, 0.48, 1.04, 0.14, 0),
    (0.71, 2.53, 4.88, 0.41, 0.22, 0.94, -0.51, 0.35, 0.68, 0.97, -0.23, 1),
    (0.45, -2.63, 6.06, 0.31, 0.62, 0.97, 0.68, -0.46, 0.73, 0.86, 0.14, 2),
    (2.68, 1.33, 6.32, 0.31, 1.04, 0.91, 1.12, -0.17, 0.84, 0.94, -0.12, 2),
    (-2.73, 1.44, 7.03, 0.24, 1.64, 0.89, 1.91, 0.16, 0.81, 0.92, 0.07, 3),
    (2.87, -0.21, 7.08, 0.24, 1.38, 0.8, 1.78, -0.28, 0.69, 0.80, -0.17, 2),
    (-2.16, -2.02, 6.79, 0.12, 1.11, 0.84, 1.55, 0.1, 0.73, 0.88, 0.06, 2),
    (-0.48, 2.69, 7.71, 0.2, 1.63, 0.81, 2.53, -0.19, 0.67, 0.73, -0.16, 3),
    (1.47, -2.2, 7.84, 0.17, 1.78, 0.72, 2.49, 0.27, 0.68, 0.68, 0.22, 3),
    (-1.91, 0.95, 8.68, 0.10, 1.79, 0.57, 2.87, -0.23, 0.75, 0.65, 0.21, 4),
    (2.06, 0.81, 8.74, 0.18, 1.52, 0.7, 2.54, -0.11, 0.54, 0.58, 0.19, 3),
    (-1.28, -1.23, 8.44, 0.15, 1.65, 0.68, 2.53, -0.15, 0.64, 0.73, -0.23, 4),
    (0.82, -0.93, 9.23, 0.24, 1.38, 0.68, 2.39, 0.09, 0.68, 0.38, 0.27, 4),
    (-0.44, 1.14, 9.17, 0.09, 1.17, 0.65, 2.57, -0.17, 0.64, 0.33, 0.13, 5),
    (0.12, 0.15, 9.43, 0.03, 1.41, 0.9, 2.61, 0.03, 0.43, 0.13, -0.1, 5),
]


def origin(z):
    f = z / 6.45
    return V((0.92 * (f - 0.07 * sin(tau * f)), -0.115 * sin(pi * f), z))


def stem():
    rings = [
        (0, 0.383),
        (0.265, 0.257),
        (0.84, 0.217),
        (1.73, 0.204),
        (3.32, 0.176),
        (4.76, 0.153),
        (5.62, 0.142),
        (6.12, 0.191),
        (6.48, 0.089),
    ]
    if tier:
        rings += [(0.091, 0.319), (2.47, 0.169)]
    if tier == 2:
        rings += [(4.05, 0.153), (5.9, 0.155)]
    n = (6, 8, 10)[tier]
    last = None
    for j, (h, r) in enumerate(sorted(rings)):
        base = origin(h)
        first = len(verts)
        for k in range(n):
            a = tau * k / n + 0.13
            radius = r * (1 + 0.033 * sin(3 * a + 2 * h) + 0.085 * cos(5 * a + 1.1) * max(0, 1 - h / 0.71))
            verts.append(base + V((cos(a), sin(a), 0)) * radius)
        y = 2038 - 313 * h
        if j:
            for k in range(n):
                a, b = first + k, first + (k + 1) % n
                x = 7 + 498 * k / n
                face(
                    "Bole", [a - n, b - n, b, a], [(x, last), (x + 498 / n, last), (x + 498 / n, y), (x, y)]
                )
        last = y
    face(
        "Crown",
        list(range(first, first + n)),
        [(227 + 32 * cos(tau * k / n), 44 + 32 * sin(tau * k / n)) for k in range(n)],
    )


def frond(i, x, y, z, u, h, v, k, bend, width, fold, twist, slot):
    h0 = 6.23 + 0.013 * i
    foot = origin(h0)
    run = V((x, y, 0))
    across = Z.cross(run).normalized()
    a = run * u + Z * h
    b = run * v + Z * k
    c = run + Z * (z - h0)

    def curve(t):
        s = 1 - t
        return (
            foot
            + a * (3 * s * s * t)
            + b * (3 * s * t * t)
            + c * (t * t * t)
            + across * (bend * sin(pi * t))
        )

    steps = (4, 6, 8)[tier] if i < 13 else (3, 5, 6)[tier]
    if i in (0, 1, 5, 6, 7, 8):
        steps += 1
    x0 = 768 + slot % 3 * 512
    last = lastspan = None
    for j in range(steps + 1):
        t = j / steps
        center = curve(t)
        q = 0.125 + 0.71 * t
        d = (curve(q + 0.001) - curve(q - 0.001)).normalized()
        normal = d.cross(across).normalized()
        side = normal.cross(d)
        w = width * (0.89 + 0.35 * sin(pi * t) ** 0.64 + 0.04 * t)
        # A triangular UV taper keeps the far end of each folded blade
        # occupied, with just enough breadth at the point for split tips.
        span = 99 if j == steps else (55 if j == 0 else 248)
        w *= span / 248
        for s in (-1, 0, 1):
            f = fold + 0.14 * sin(4 * t + 0.75 * i) + s * (twist + 0.09 * sin(6 * t + i))
            verts.append(center + (side * (s * cos(f)) - normal * (abs(s) * sin(f))) * w)
        ty = 1016 + 1024 * (slot // 3) - 1008 * t
        if j:
            for half in range(2):
                p = len(verts) - 3 + half
                x = x0 + (half - 1) * lastspan
                x1 = x0 + (half - 1) * span
                face(
                    "Fronds",
                    [p - 3, p, p + 1, p - 2],
                    [(x, last), (x1, ty), (x1 + span, ty), (x + lastspan, last)],
                )
        last = ty
        lastspan = span


def sheaths():
    # Split old leaf stubs clasp the lower crown, then hang clear of the bole.
    rng = random.Random(43)
    for j in range((14, 16, 22)[tier]):
        h = 5.92 + 0.38 * rng.random()
        a = j * 2.39996
        d = V((cos(a), sin(a), 0))
        side = Z.cross(d)
        foot = origin(h) + d * 0.094
        elbow = foot + d * rng.uniform(0.19, 0.28) + Z * rng.uniform(-0.05, 0.15)
        tip = (
            elbow
            + d * rng.uniform(0.065, 0.25)
            + side * rng.uniform(-0.13, 0.12)
            - Z * rng.uniform(0.27, 0.58)
        )
        p = len(verts)
        verts.extend(
            [foot - side * 0.099, foot + side * 0.099, elbow - side * 0.078, elbow + side * 0.066, tip]
        )
        x = rng.uniform(8, 410)
        face("Spent bases", [p, p + 2, p + 3, p + 1], [(x, 6), (x, 65), (x + 63, 65), (x + 63, 6)])
        face("Spent bases", [p + 2, p + 4, p + 3], [(x, 65), (x + 24, 135), (x + 63, 65)])


def material():
    m = bpy.data.materials.new("Cocos | scarred bark, old sheaths and fronds")
    m.use_nodes = True
    m.use_backface_culling = False
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.82
    bs.inputs["Specular IOR Level"].default_value = 0.12
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-610, 310)
    tex.image = bpy.data.images.load(str(TMP / "Cocos.png"))
    tex.image.pack()
    nt.links.new(tex.outputs["Color"], bs.inputs["Base Color"])
    cut = nt.nodes.new("ShaderNodeMath")
    cut.operation = "GREATER_THAN"
    cut.location = (-280, -140)
    cut.inputs[1].default_value = 0.39
    nt.links.new(tex.outputs["Alpha"], cut.inputs[0])
    nt.links.new(cut.outputs[0], bs.inputs["Alpha"])
    return m


def save(key):
    stem()
    for i, args in enumerate(fronds):
        frond(i, *args)
    sheaths()
    assert min(v.z for v in verts) > -0.003
    count = sum(counts.values())
    print(key, "TRIS", count, dict(counts), flush=True)
    assert count <= SPEC["cap"] * (1 + tier * 0.5)
    a = V(map(min, zip(*verts)))
    b = V(map(max, zip(*verts)))
    lo, hi = map(V, (SPEC["lo"], SPEC["hi"]))
    print("RAW BOUNDS", a, b, flush=True)

    def fit(p):
        # Preserve stem pivot whilst fitting outlying tips to the game box.
        xy = [p[k] * ((hi[k] / b[k]) if p[k] > 0 else (lo[k] / a[k])) for k in (0, 1)]
        return (*xy, (p.z - a.z) / (b.z - a.z) * hi.z)

    me = bpy.data.meshes.new("Coconut palm")
    fitted = [V(fit(p)) for p in verts]
    me.from_pydata(fitted, [], faces)
    assert not me.validate(verbose=True)
    me.materials.append(material())
    uv = me.uv_layers.new(name="Bole and pinnae")
    uv.data.foreach_set("uv", [t for q in uvs for t in q])
    for poly in me.polygons:
        poly.use_smooth = True
    me.update()
    me.calc_loop_triangles()
    assert len(me.loop_triangles) == count
    ob = bpy.data.objects.new("Battle palm", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (key + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (key + ".glb")),
        export_format="GLB",
        export_image_format="AUTO",
        use_selection=True,
        export_yup=True,
        export_animations=False,
    )


for key in sys.argv[sys.argv.index("--") + 1 :]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    verts = []
    faces = []
    uvs = []
    counts = Counter()
    tier = ["043", "043-medium", "043-high"].index(key)
    save(key)
