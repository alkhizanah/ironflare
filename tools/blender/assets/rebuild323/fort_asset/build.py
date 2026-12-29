"""Snow fort #018. The game arc is divided into twelve half-block pitches.
Tamped bed joints use shared vertices so no light can pass between courses.
"""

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
kit.TEX = Path(os.environ["TMPDIR"]) / "if-fort018-asset"
FULL = [(0.003, 0.003), (0.997, 0.003), (0.997, 0.997), (0.003, 0.997)]


def station(s, level):
    # Elliptical plan and broad, pressure-flattened lower blocks.
    rng = random.Random(3003 + int(s * 58) + level * 8000)
    a = radians(-50 + 280 * s / 12 + rng.uniform(-1.52, 1.52))
    radial = V((cos(a), sin(a), 0))
    tangent = Z.cross(radial)
    h = [-0.0664, 0.311, 0.666, 1.002][level]
    lift = rng.uniform(-0.022, 0.023) if level else 0
    height = h + lift
    outer, inner = [], []
    for side in [1, -1]:
        rx, ry = (1.396, 1.182) if side == 1 else (0.88, 0.688)
        inset = [-0.038, 0.0, 0.012, 0.035][level]
        r = rng.uniform(-0.029, 0.031) - inset * side
        if level and (s - level + 1) % 2 == 0:
            r -= side * 0.044
        edge = V((cos(a) * (rx + r), sin(a) * (ry + r), height))
        edge += tangent * rng.uniform(-0.017, 0.017)
        edge.z += rng.uniform(-0.011, 0.012) if level else 0
        bevel = edge - radial * side * rng.uniform(0.042, 0.081) + Z * rng.uniform(0.045, 0.079)
        if s == level - 1:
            bevel += tangent * 0.059
        if s == 13 - level:
            bevel -= tangent * 0.055
        if side == 1:
            outer = [edge, bevel]
        else:
            inner = [edge, bevel]
    return outer + inner


def wall():
    # Additional vertical cuts on the higher tiers stay within each original block.
    spans = [(), (2, 4, 7, 9), [j for j in range(12) if j != 6]][tier]
    path = sorted(list(range(13)) + [i + 0.5 for i in spans])
    ring = {(k, s): station(s, k) for s in path for k in range(4)}
    for a, b in zip(path, path[1:]):
        s = (a + b) * 0.5
        angle = radians(-50 + 280 * s / 12)
        radial = V((cos(angle), sin(angle), 0))
        courses = 1 if s < 1 or s > 11 else 2 if s < 2 or s > 10 else 3
        for k in range(courses):
            block = int((s - k) // 2)
            i = k + 2 * block
            u = 0.004 + 0.496 * (a - i)
            v = 0.004 + 0.496 * (b - i)
            for j, normal in [(0, radial), (2, -radial)]:
                pts = [ring[k, a][j], ring[k, b][j], ring[k + 1, b][j], ring[k + 1, a][j]]
                col = "snow" + str((3 * block + k) % 4) if j == 0 else "inner" + str(k)
                uv = [(u, 0.004), (v, 0.004), (v, 0.996), (u, 0.996)]
                if (k + j) % 2:
                    uv = [(1 - x, y) for x, y in uv]
                face(pts, col, normal, uv, smooth=True)
        # Only the exposed lip of each course uses extra surfaces.
        A, B = ring[courses, a], ring[courses, b]
        for j, neighbor, n in [(0, 1, radial + Z), (1, 3, Z), (3, 2, -radial + Z)]:
            face([A[j], B[j], B[neighbor], A[neighbor]], "powder", n, scale=0.583, smooth=True)
    for k in range(3):
        for i, sign in [(k, -1), (12 - k, 1)]:
            angle = radians(-50 + 280 * i / 12)
            normal = sign * V((-sin(angle), cos(angle), 0))
            lower = ring[k, i]
            upper = ring[k + 1, i]
            top = [upper[j] for j in (0, 1, 3, 2)]
            face(top, "powder", normal + Z, scale=0.354, smooth=True)
            n = 1 if k else 0
            face(
                [lower[n], lower[n + 2], upper[2], upper[0]],
                "snow" + str((k + i) % 4),
                normal,
                FULL,
                smooth=True,
            )
            if k:
                for j in (0, 2):
                    face([lower[j], lower[j + 1], upper[j]], "bank", normal, smooth=True, scale=0.384)
    if tier:
        # Add a broad irregular apron of hand-packed snow to the outside course.
        rng = random.Random(18442)
        rows = []
        for s in path:
            p = ring[0, s][0]
            v = p.copy()
            v.z = 0
            v.normalize()
            low = p + v * rng.uniform(0.044, 0.083)
            low.z = -0.024
            hi = p.lerp(ring[1, s][0], rng.uniform(0.31, 0.49)) - v * 0.022
            rows.append((low, hi))
        for a, b in zip(rows, rows[1:]):
            face([a[0], b[0], b[1], a[1]], "bank", scale=0.51, smooth=True)
        for j in [0, -1]:
            a, b = rows[j]
            face([a, b, ring[0, path[j]][0]], "bank", -Y, scale=0.46)
    # A continuous shallow floor runs inside both tips and descends into the entry.
    floor = []
    for i in path:
        p = ring[0, i][2] * 1.134
        p.z = -0.007 if i == 0 or i == 12 else 0.072 + 0.023 * sin(4 * i)
        floor.append(p)
    floor.extend([V((-0.668, -0.864, -0.008)), V((0.057, -1.012, -0.008)), V((0.66, -0.874, -0.008))])
    for i, p in enumerate(floor):
        tri = [floor[i - 1], p, V((0.046, -0.143, 0.030))]
        face(tri, "tread", Z, uv=[(q.x * 0.79, q.y * 0.79) for q in tri], smooth=True)


def drift(x, y, w, d, h, seed):
    rng = random.Random(seed)
    n = [6, 9, 12][tier]
    base = []
    mid = []
    centre = V((x, y, 0))
    for i in range(n):
        a = tau * (i + rng.uniform(-0.115, 0.115)) / n
        spread = V((cos(a) * w, sin(a) * d, 0)) * rng.uniform(0.92, 1.09)
        base.append(centre + spread - Z * 0.045)
        mid.append(centre + spread * rng.uniform(0.43, 0.75) + Z * h * rng.uniform(0.45, 0.86))
    peak = centre + Z * h + X * 0.045 - Y * 0.028
    for i, p in enumerate(base):
        face([base[i - 1], p, mid[i], mid[i - 1]], "bank", scale=0.57, smooth=True)
        face([mid[i - 1], mid[i], peak], "bank", Z, scale=0.41, smooth=True)


def fort():
    wall()
    drift(-0.493, -0.959, 0.548, 0.45, 0.399, 31)
    drift(-0.221, 1.058, 0.564, 0.449, 0.373, 75)


def save(key):
    global tier
    tier = ["018", "018-medium", "018-high"].index(key)
    spec = kit.SPEC["018"]
    cap = spec["cap"] * (tier + 2) // 2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("Packed snow fort")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    fort()
    lo, hi = map(V, (spec["lo"], spec["hi"]))
    a, b = V(map(min, zip(*kit.verts))), V(map(max, zip(*kit.verts)))
    print(key, "tris", sum(len(f) - 2 for f in kit.faces), "cap", cap, "bounds", a, b, flush=True)

    def fit(point):
        x, y, z = point
        return (
            x * hi.x / b.x if x >= 0 else x * lo.x / a.x,
            y * hi.y / b.y if y >= 0 else y * lo.y / a.y,
            z * hi.z / b.z if z >= 0 else z * lo.z / a.z,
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
    # Give the two sides of each pressed joint separate, convex shading.
    # The actual wall shares vertices so its courses cannot become unseated.
    normals = []
    for poly in mesh.polygons:
        stone = mesh.materials[poly.material_index].name.startswith(("snow", "inner"))
        for loop in poly.loop_indices:
            vertex = mesh.vertices[mesh.loops[loop].vertex_index]
            normal = vertex.normal.copy()
            if stone:
                u, v = uv.data[loop].uv
                delta = vertex.co - poly.center
                delta.z = 0
                bend = delta.normalized() * max(0, abs(u - 0.5) * 2.0 - 0.70)
                normal = normal * 0.36 + poly.normal * 0.64 + Z * ((v - 0.5) * 0.42) + bend
            normals.append(normal.normalized())
    mesh.normals_split_custom_set(normals)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) <= cap
    ob = bpy.data.objects.new("Snow fort", mesh)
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
