"""Staged Construction sandbags in metres. Forward is negative Y."""

import itertools
import os
import random
import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

kit.TEX = Path(os.environ["TMPDIR"]) / "if-sandbags073-asset"
X, Y, Z = kit.X, kit.Y, kit.Z
face = kit.face


def finish():
    b = kit.mesh.materials[0].node_tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = 0.95
    b.inputs["Specular IOR Level"].default_value = 0.09
    # Align the measured envelope after the local corner offsets. Keep the pivot at grade.
    lo, hi = map(V, (kit.SPEC["073"]["lo"], kit.SPEC["073"]["hi"]))
    left, right = V(map(min, zip(*kit.verts))), V(map(max, zip(*kit.verts)))
    assert (left - lo).length < 0.033 and (right - hi).length < 0.033, (left, right)
    kit.verts = [
        tuple(lo[k] + (p[k] - left[k]) * (hi[k] - lo[k]) / (right[k] - left[k]) for k in range(3))
        for p in kit.verts
    ]


def height(row, x, y):
    # Each adjacent pair shares its wavy bearing plane. The seam beneath
    # the next bag cups the overburden where two neighbouring ends meet.
    if not row:
        return 0
    h = [0, 0.194, 0.411, 0.645, 0.894, 1.17][row]
    return (
        h
        + 0.012 * sin(6.2 * x + 0.63 * row + 1.6 * y)
        + 0.006 * cos(3 * x + 4.4 * row)
        + 0.009 * cos(9.42 * x + pi * (row % 2))
        + 0.015 * y * sin(4 * x + row)
    )


def cell(i, side, x, y):
    k = i + 32 * side
    return ((k % 8 + 0.013 + 0.974 * x) / 8, 1 - (k // 8 + 0.023 + 0.954 * (1 - y)) / 16)


def sack(i, row, left, right):
    rnd = random.Random(833 + i * 11)
    fat = rnd.uniform(0.965, 1.005)
    d = [0.301, 0.286, 0.272, 0.260, 0.249][row] * fat
    offset = rnd.uniform(-0.015, 0.015)
    tilt = rnd.uniform(-0.031, 0.031)
    squeeze = rnd.uniform(-0.092, 0.092)
    sec = [(-0.68, 0), (0.68, 0), (1, 0.46), (0.69, 1), (-0.69, 1), (-1, 0.46)]
    if tier == 2:
        sec = [
            (-0.68, 0),
            (0.68, 0),
            (0.962, 0.265),
            (0.99, 0.64),
            (0.69, 1),
            (-0.69, 1),
            (-1, 0.622),
            (-0.966, 0.237),
        ]
    w = right - left
    stations = [0, 0.17, 0.82, 1] if tier == 0 else [0, 0.15, 0.47, 0.86, 1]
    rings = []
    for j, t in enumerate(stations):
        # Cloth pinched at the two ends, with different pull on each
        # corner. Keep the short half-bags as distinct pieces.
        sign = -1 if t < 0.5 else 1
        end = t == 0 or t == 1
        exterior = (t == 0 and left < -1.99) or (t == 1 and right > 1.99)
        xx = left + w * t
        ringside = []
        for k, (u, v) in enumerate(sec):
            edge = abs(u) > 0.8
            weight = sin(t * pi)
            r = random.Random(239341 * i + round(t * 150) + k * 91 + 4771)
            puff = 1.0 - (0.089 if end else 0) + 0.013 * weight + r.uniform(-0.041, 0.039)
            if end and edge:
                puff += r.uniform(-0.004, 0.073)
            y = u * d * puff + offset + (t - 0.5) * tilt
            x = xx
            if end:
                x += sign * (0.012 if not exterior else -0.014)
                x += sign * ((0.009 if exterior else 0.005) if edge else -0.006)
                x += (0.007 if not exterior else 0.012) * u * sin(i * 33.1 + 3 * t)
                if edge:
                    x += sign * r.uniform(-0.01, 0.01)
            else:
                x += w * r.uniform(-0.034, 0.033)
            h0 = height(row, x, y)
            h1 = height(row + 1, x, y)
            if row:
                h0 -= 0.015 + weight * 0.005
                if end:
                    h0 += 0.009
            if row == 4:
                h1 += 0.022 * weight - 0.021 * end + r.uniform(-0.011, 0.011)
            else:
                h1 += 0.013 + weight * 0.003 - 0.012 * end
            if edge:
                v += 0.108 * sin(2.1 * i + 2.9 * t + u) + squeeze * u + 0.067 * r.uniform(-1, 1)
            z = h0 + (h1 - h0) * v
            if end and edge and row == 0:
                z = max(z, 0.046)
            ringside.append(V((x, y, z)))
        rings.append(ringside)
    for j, (a, b) in enumerate(itertools.pairwise(rings)):
        for k in range(len(sec)):
            f = (k + 1) % len(sec)
            u, v = sec[k]
            s, t = sec[f]
            if v == t == 0 and tier == 0:
                # The flat underside bears against the previous sack or
                # ground, away from the two rolled bottom shoulders.
                continue
            if v == t:
                side = 2
                va, vb = 0.5 + 0.53 * u, 0.5 + 0.53 * s
            else:
                side = int(u > 0)
                va, vb = v, t
            p, q = stations[j : j + 2]
            coords = [cell(i, side, m, n) for m, n in [(p, va), (p, vb), (q, vb), (q, va)]]
            face([a[k], a[f], b[f], b[k]], "burlap", None, coords, smooth=True)
    for sign, ring in [(-1, rings[0]), (1, rings[-1])]:
        uv = [cell(i, 3, 0.5 + sign * u * 0.5, v) for u, v in sec]
        for j in range(len(ring) // 2 - 1):
            for tri in ((-j, j + 1, j + 2), (-j, j + 2, -j - 1)):
                face([ring[k] for k in tri], "burlap", sign * X, [uv[k] for k in tri], smooth=True)


def sandbags():
    k = 0
    for row in range(5):
        corners = (
            [-1.996] + [j / 3 for j in range(-5 if row % 2 else -4, 6 if row % 2 else 5, 2)] + [1.996]
        )
        for j in range(1, len(corners) - 1):
            corners[j] += 0.025 * sin(11.2 * j + row * 1.75)
        for a, b in itertools.pairwise(corners):
            sack(k, row, a, b)
            k += 1
    assert k == 32


def save(key):
    global tier
    tier = ["073", "073-medium", "073-high"].index(key)
    spec = kit.SPEC["073"]
    cap = [1216, 1824, 2432][tier]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("sandbags")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    sandbags()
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
    ob = bpy.data.objects.new("sandbags", mesh)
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
