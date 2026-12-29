"""Staged Construction formwork in metres. Forward is negative Y."""

import os
import random
import sys
from math import cos, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

kit.TEX = Path(os.environ["TMPDIR"]) / "if-formwork056-asset"
X, Y, Z = kit.X, kit.Y, kit.Z
face, beam, tube, box = kit.face, kit.beam, kit.tube, kit.box
FULL = [(0.002, 0.002), (0.998, 0.002), (0.998, 0.998), (0.002, 0.998)]


def quad(x, y, z, w, h, mat, n, uv=FULL):
    face(
        [
            (x - w / 2, y, z - h / 2),
            (x + w / 2, y, z - h / 2),
            (x + w / 2, y, z + h / 2),
            (x - w / 2, y, z + h / 2),
        ],
        mat,
        n,
        uv,
    )


def stud(x, y, z, r, sign, depth, n):
    tube((x, y, z), (x, y + sign * depth, z), r, "zinc", n, caps=(False, True), smooth=False)


def wall():
    for j in range(4):
        m = j - 1.5
        for y, sign, mat in [(-0.067, -1, "ply"), (-0.036, 1, "reverse")]:
            quad(m, y, 1.53, 0.904, 2.96, mat, Y * sign, [((u + j) / 4, v) for u, v in FULL])
        for s in (-1, 1):
            x = m + s * 0.472
            box(x, -0.02, 1.53, 0.054, 0.16, 3.06, "ochre", Z, skip="a", scale=0.94)
        for z in (0.032, 1.535, 3.028):
            box(m, -0.02, z, 0.89, 0.158, 0.064, "ochre", X, skip="ab", scale=0.93)
        for z in (0.33, 1.079, 1.88, 2.268):
            box(m, 0.007, z, 0.89, 0.086, 0.033, "ribs", X, skip="ab3", scale=0.84)
        for z in (0.95, 2.45):
            for x in (m - 0.205, m + 0.205):
                n = (8, 8, 12)[tier]
                unit = [(cos(tau * k / n), sin(tau * k / n)) for k in range(n)]
                ring = [(x + 0.074 * u, -0.078 if tier else -0.0672, z + 0.074 * v) for u, v in unit]
                face(ring, "washer", -Y, [(0.5 + 0.49 * u, 0.5 + 0.49 * v) for u, v in unit])
                if tier:
                    for k in range(n):
                        a, b = map(V, (ring[k - 1], ring[k]))
                        face(
                            [a, b, b + Y * 0.011, a + Y * 0.011], "iron", a + b - V((2 * x, -0.156, z * 2))
                        )
                stud(x, -0.067 if not tier else -0.078, z, 0.021, -1, 0.05, (4, 5, 6)[tier])
    for z in (0.685, 2.385):
        box(0, 0.12, z, 4, 0.12, 0.132, "ochre", X, scale=0.92)
        for offset in (-0.061, 0.061) if tier else ():
            box(0, 0.183, z + offset, 4, 0.018, 0.018, "ochre", X, skip="3", scale=0.98)
        for x in (-1.5, -0.5, 0.5, 1.5):
            box(x, 0.202, z, 0.185, 0.036, 0.17, "iron", Z, skip="02")
            quad(x, 0.22, z, 0.185, 0.17, "keeper", Y)
            if tier:
                for a in (-0.043, 0.043):
                    stud(x + a, 0.22, z, 0.018, 1, 0.028, 4 if tier == 1 else 6)


def walk():
    for x in (-1.9, -0.65, 0.65, 1.9):
        box(x, 0.45, 2.775, 0.065, 0.82, 0.07, "iron", Y, skip="a", scale=0.84)
        beam((x, 0.146, 2.407), (x, 0.642, 2.76), 0.044, 0.044, "iron", skip="ab")
        box(x, 0.831, 3.265, 0.048, 0.048, 0.98, "ochre", Z, skip="ab", scale=0.71)
    for y in (0.209, 0.449, 0.689):
        box(0, y, 2.841, 3.96, 0.229, 0.062, "plank", X, scale=0.97)
    box(0, 0.794, 2.93, 3.9, 0.037, 0.119, "plank", X, scale=1.01)
    for z in (3.337, 3.752):
        box(0, 0.831, z, 3.86, 0.053, 0.046, "ochre", X, scale=0.91)


def spindle(start, end, n):
    d = (end - start).normalized()
    v = d.cross(X)
    for j in range(n):
        a, b = [0.035 * (X * cos(tau * k / n) + v * sin(tau * k / n)) for k in (j, j + 1)]
        face(
            [start + a, start + b, end + b, end + a],
            "thread",
            a + b,
            [(0, j / n), (0, (j + 1) / n), (1, (j + 1) / n), (1, j / n)],
            smooth=True,
        )


def jacks():
    for s in (-1, 1):
        x0 = 1 if s < 0 else 1.45
        start = -0.85 if s < 0 else 0.852
        top = -0.156 if s < 0 else 0.267
        height = 2.05 if s < 0 else 2.35
        for x in (-x0, x0):
            thick = 0.30 if s < 0 else 0.304
            box(x, start, 0.025, 0.3, thick, 0.05, "iron", Z, skip="ab", scale=0.37)
            face(
                [
                    (x + u * 0.30, start + v * thick, 0.05)
                    for u, v in [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
                ],
                "hinge",
                Z,
                FULL,
            )
            for k in (-1, 1):
                box(x + k * 0.051, start, 0.107, 0.022, 0.119, 0.114, "iron", Z, skip="a")
                box(
                    x + k * 0.051,
                    top - 0.035 * s,
                    height,
                    0.022,
                    0.113,
                    0.126,
                    "ochre" if s < 0 else "iron",
                    Z,
                )
            a = V((x, start, 0.114))
            b = V((x, top, height))
            n = (5, 7, 9)[tier]
            for p in (a, b):
                tube(p - X * 0.073, p + X * 0.073, 0.026, "zinc", (4, 5, 6)[tier], smooth=False)
            # Thread at the top of the sleeve. Each cylinder ends inside its neighbour.
            for t, u, r, mat in [
                (0, 0.42, 0.041, "zinc"),
                (0.418, 0.592, 0.064, "ochre"),
                (0.59, 1, 0.035, "zinc"),
            ]:
                if t > 0.56:
                    spindle(a.lerp(b, t), a.lerp(b, u), n)
                else:
                    tube(a.lerp(b, t), a.lerp(b, u), r, mat, n, caps=(mat == "ochre", mat == "ochre"))
            if tier == 2:
                for t in (0.418, 0.592):
                    tube(a.lerp(b, t - 0.005), a.lerp(b, t + 0.005), 0.068, "iron", 8)
            if s > 0:
                tube((x, start - 0.011, 0.086), (x, 0.201, 0.685), 0.031, "zinc", n, caps=(False, False))


def formwork():
    for fn in (wall, walk, jacks):
        fn()
        print(fn.__name__, sum(len(f) - 2 for f in kit.faces))


def save(key):
    global tier
    tier = ["056", "056-medium", "056-high"].index(key)
    spec = kit.SPEC["056"]
    cap = [1304, 1956, 2608][tier]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("formwork")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    formwork()
    yellow = kit.mesh.materials.get("ochre").node_tree.nodes.get("Principled BSDF")
    yellow.inputs["Specular IOR Level"].default_value = 0.135
    yellow.inputs["Roughness"].default_value = 0.61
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
    ob = bpy.data.objects.new("formwork", mesh)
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
