"""Staged Alpine pylon in metres. Forward is negative Y."""

import os
import random
import sys
from math import cos, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

kit.TEX = Path(os.environ["TMPDIR"]) / "if-pylon029-asset"
X, Y, Z = kit.X, kit.Y, kit.Z
face, beam, tube, box = kit.face, kit.beam, kit.tube, kit.box
FULL = [(0.002, 0.002), (0.998, 0.002), (0.998, 0.998), (0.002, 0.998)]


def wheel(sign, y):
    x = sign * 1.82
    c = V((x, y, 8.9))
    n = [12, 14, 20][tier]
    # The 40 mm running channel is centered at x = +/-1.82. Its bottom
    # runs 20 mm below the center of the rope in the installed Alpine map.
    unit = [Y * sin(i * tau / n) + Z * cos(i * tau / n) for i in range(n)]
    rings = [(-0.094, 0.22), (-0.038, 0.195), (0.038, 0.195), (0.094, 0.22)]
    if tier:
        rings = [
            (-0.097, 0.218),
            (-0.061, 0.223),
            (-0.032, 0.195),
            (0.032, 0.195),
            (0.061, 0.223),
            (0.097, 0.218),
        ]
    path = [[c + X * t + v * r for v in unit] for t, r in rings]
    for i, (a, b) in enumerate(zip(path, path[1:])):
        for j in range(n):
            face(
                [a[j - 1], a[j], b[j], b[j - 1]],
                "tire",
                unit[j] + unit[j - 1],
                ax=X,
                scale=0.32,
                smooth=True,
            )
    for s in (-1, 1):
        side = path[0 if s == -1 else -1]
        uv = [(0.5 + 0.497 * q.y, 0.5 + 0.497 * q.z) for q in unit]
        face(side, "sheave", X * s, uv)
    tube(
        c + X * sign * 0.087,
        c + X * sign * 0.135,
        0.047,
        "zinc",
        5 + tier,
        caps=(False, True),
        smooth=False,
    )
    # Hanger sits to the inboard side of the tire, leaving the crown clear.
    box(sign * 1.695, y, 9.077, 0.056, 0.108, 0.402, "enamel", skip="b")
    tube(c - X * sign * 0.136, c - X * sign * 0.087, 0.054, "zinc", 5 + tier, caps=(True, False))


def pedestal():
    def section(w, d, h, bevel):
        return [
            (a, b, h)
            for a, b in (
                (-w + bevel, -d),
                (w - bevel, -d),
                (w, -d + bevel),
                (w, d - bevel),
                (w - bevel, d),
                (-w + bevel, d),
                (-w, d - bevel),
                (-w, -d + bevel),
            )
        ]

    kit.loft(
        [
            section(1.06, 0.98, 0, 0.065),
            section(1.06, 0.98, 0.286, 0.076),
            section(1.012, 0.934, 0.351, 0.068),
        ],
        "pier",
        (None, "pier"),
        scale=1.72,
    )
    box(0, 0, 0.421, 1.121, 1.11, 0.196, "pier", ax=Z, skip="a")
    for s in [-1, 1]:
        kit.drift(s * 0.693, s * 0.644, 0.349, 0.672, 0.593, 0.184, 8 + 2 * tier)
    # Cylindrical UVs around the whole column avoid repeating oxidation
    # along each polygon of the tapered wall.
    sides = 16 + tier * 5
    ring = [X * cos(tau * k / sides) + Y * sin(tau * k / sides) for k in range(sides)]
    for j, q in enumerate(ring):
        pre = ring[j - 1]
        face(
            [pre * 0.373 + Z * 0.5, q * 0.373 + Z * 0.5, q * 0.232 + Z * 9.193, pre * 0.232 + Z * 9.193],
            "enamel",
            q,
            [(j / sides, 0), ((j + 1) / sides, 0), ((j + 1) / sides, 3.71), (j / sides, 3.71)],
            smooth=True,
        )
    for j, (z, r) in enumerate(((0.578, 0.531), (3.50, 0.406), (6.40, 0.357))):
        n = 12 + 4 * tier
        ring = [V((cos(k * tau / n) * r, sin(k * tau / n) * r, 0)) for k in range(n)]
        a = [p + Z * (z - 0.066) for p in ring]
        b = [p + Z * (z + 0.066) for p in ring]
        for k in range(n):
            u = k / n
            v = (k + 1) / n
            face(
                [a[k - 1], a[k], b[k], b[k - 1]],
                "splice",
                ring[k],
                [(u, 0), (v, 0), (v, 1), (u, 1)],
                smooth=True,
            )
        if j:
            face(a, "enamel", -Z)
        face(b, "enamel", Z)
        if not j or tier:
            for k in range(8 if not j else 6):
                m = k * tau / (8 if not j else 6)
                q = V((cos(m), sin(m), 0)) * (r - 0.043)
                tube(
                    q + Z * (z + 0.06),
                    q + Z * (z + 0.116),
                    0.031,
                    "zinc",
                    4 + tier,
                    caps=(False, True),
                    smooth=False,
                )
                if not j and (tier or k % 2 == 0):
                    d = q.normalized()
                    t = Z.cross(d) * 0.013
                    low = Z * 0.636 + d * 0.348
                    hi = low + Z * 0.234
                    end = low + d * 0.115
                    for sign in (-1, 1):
                        face([low + t * sign, hi + t * sign, end + t * sign], "enamel", t * sign)
                    face([hi - t, hi + t, end + t, end - t], "enamel", d + Z)


def ladder():
    def y(z):
        return -0.614 + 0.134 * (z - 0.53) / 6.72

    for s in (-1, 1):
        beam((s * 0.211, y(0.50), 0.50), (s * 0.211, y(7.29), 7.29), 0.052, 0.06, "zinc", skip="ab")
    for j in range(17):
        z = 0.867 + 0.38 * j
        beam((-0.215, y(z), z), (0.215, y(z), z), 0.044, 0.042, "zinc", skip="ab")
        if j % 4 == 0:
            beam((0, y(z), z), (0, -0.168, z), 0.063, 0.044, "enamel", skip="ab")
    box(0, y(2.196), 2.196, 0.389, 0.05, 0.347, "ochre")
    # The central hatch is open in front, with both stringers tied into its rim.
    first = len(kit.faces)
    box(0, 0.088, 7.236, 1.53, 0.836, 0.128, "grate")
    for s in (-1, 1):
        box(s * 0.491, -0.535, 7.236, 0.548, 0.424, 0.128, "grate")
        for f in range(first, len(kit.faces)):
            if len(set(kit.verts[ii][2] for ii in kit.faces[f])) > 1:
                kit.attrs[f] = (kit.mat("enamel"), False)
        first = len(kit.faces)
        for x, y0 in ((0.73, -0.708), (0.73, 0.463), (0.23, -0.708)):
            box(s * x, y0, 7.65, 0.053, 0.053, 0.757, "zinc", skip="a")
    for h in (7.663, 8.018):
        for s in (-1, 1):
            box(s * 0.73, -0.12, h, 0.049, 1.175, 0.052, "zinc", skip="ab")
            box(s * 0.478, -0.708, h, 0.504, 0.048, 0.052, "zinc", skip="ab")
        box(0, 0.463, h, 1.467, 0.05, 0.053, "zinc", skip="ab")
    if tier:
        for s in (-1, 1):
            beam((s * 0.177, 0, 6.87), (s * 0.67, 0, 7.205), 0.073, 0.081, "enamel", skip="ab")
            beam((s * 0.226, -0.48, 7.225), (s * 0.23, -0.711, 7.456), 0.044, 0.045, "zinc", skip="ab")


def pylon():
    pedestal()
    ladder()
    box(0, 0, 9.246, 3.56, 0.352, 0.366, "enamel", skip="ab")
    for s in (-1, 1):
        beam((s * 0.166, 0, 8.316), (s * 1.16, 0, 9.134), 0.128, 0.113, "enamel", skip="ab")
        box(s * 1.82, 0, 9.332, 0.277 if tier == 2 else 0.30918, 1.96018, 0.241, "enamel")
        for y in (-0.72, -0.25, 0.25, 0.72):
            wheel(s, y)
        if tier == 2:
            for y in (-0.72, -0.25, 0.25, 0.72):
                tube(
                    (s * 1.945, y, 9.319),
                    (s * 1.97459, y, 9.319),
                    0.042,
                    "zinc",
                    5 + tier,
                    caps=(False, True),
                )
    # Broken wind-scoured snow lies on the top lips only.
    kit.drift(-0.303, 0.014, 9.425, 2.71, 0.298, 0.103, 10 + 3 * tier)
    kit.drift(1.35, -0.035, 9.426, 0.514, 0.205, 0.064, 6 + tier)
    for s in (-1, 1):
        kit.drift(s * 1.82, 0.036 * s, 9.448, 0.255, 1.67, 0.10166, 8 + 2 * tier)


def save(key):
    global tier
    tier = ["029", "029-medium", "029-high"].index(key)
    spec = kit.SPEC["029"]
    cap = [1924, 2946, 3928][tier]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("pylon")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    pylon()
    lo, hi = map(V, (spec["lo"], spec["hi"]))
    a, b = V(map(min, zip(*kit.verts))), V(map(max, zip(*kit.verts)))
    print(key, "tris", sum(len(f) - 2 for f in kit.faces), "cap", cap, "bounds", a, b, flush=True)

    def fit(point):
        x, y, z = point
        return (
            x * hi.x / b.x if x >= 0 else x * lo.x / a.x,
            y * hi.y / b.y if y >= 0 else y * lo.y / a.y,
            z * hi.z / b.z,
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
    ob = bpy.data.objects.new("pylon", mesh)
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
