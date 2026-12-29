import os
import random
import sys
from math import cos, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

X, Y, Z = kit.X, kit.Y, kit.Z
face = kit.face
kit.TEX = Path(os.environ["TMPDIR"]) / "rope_asset_032"
FULL = [(0.003, 0.003), (0.997, 0.003), (0.997, 0.997), (0.003, 0.997)]


# Keep the authored origins at the rollers. alpinelift.zig stretches Y independently.
GAUGE = 1.799
HALF = 6.01155
DEPTH = 0.4
SLEEVE_OUTER = 1.84366262 - GAUGE


def rope():
    # Each continuous tube has two swaged sleeves. The narrow transition rings
    # avoid coincident skins where the ferrules meet the galvanized strands.
    sides = (4, 5, 6)[tier]
    n = tier + 2
    end = [(5.015, 0), (5.029, 1), (5.361, 1), (5.375, 0), (HALF, 0)]
    end = [(5.015 * i / n, 0) for i in range(1, n)] + end
    stations = [(-y, t) for y, t in reversed(end)] + [(0.0, 0)] + end
    a = [tau * (i + (0.14 if tier == 0 else 0)) / sides for i in range(sides)]

    # Normalize projected coverage for each polygon count.
    def normalize(q):
        lo, hi = min(q), max(q)
        return [(2 * v - lo - hi) / (hi - lo) for v in q]

    dx = normalize([cos(t) for t in a])
    dz = normalize([-sin(t) for t in a])
    for sign in (-1, 1):
        rings = []
        for y, sleeve in stations:
            z = DEPTH * ((y / HALF) ** 2 - 1)
            slope = 2 * DEPTH * y / HALF**2
            rx = SLEEVE_OUTER if sleeve else 0.0304
            rz = 0.036 if sleeve else 0.02810127 + 0.00016957 * (y / HALF) ** 2
            rings.append(
                [
                    V((sign * GAUGE + rx * dx[i], y - slope * rz * dz[i], z + rz * dz[i]))
                    for i in range(sides)
                ]
            )
        for k, (ring, nxt) in enumerate(zip(rings, rings[1:])):
            (y0, t0), (y1, t1) = stations[k : k + 2]
            swage = t0 or t1
            if swage:
                # Upper area is the swage strip. A cross section sits below it.
                y0, y1 = [0.349 + 0.646 * ((abs(y) - 5.015) / 0.36) for y in (y0, y1)]
            else:
                y0, y1 = [y / 0.424 + 0.08 * sign for y in (y0, y1)]
            for i in range(sides):
                j = (i + 1) % sides
                uv = [(i / sides, y0), ((i + 1) / sides, y0), ((i + 1) / sides, y1), (i / sides, y1)]
                face(
                    [ring[i], ring[j], nxt[j], nxt[i]],
                    "black" if swage else "iron",
                    uv=uv,
                    smooth=t0 == t1,
                )
        for ring, normal in [(rings[0], -Y), (rings[-1], Y)]:
            face(ring, "black", normal, [(0.5 + 0.152 * x, 0.166 + 0.152 * z) for x, z in zip(dx, dz)])


def save(key):
    global tier
    tier = ["032", "032-medium", "032-high"].index(key)
    spec = kit.SPEC["032"]
    cap = spec["cap"] * (tier + 2) // 2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("Rope")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    rope()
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
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) <= cap
    ob = bpy.data.objects.new("Rope", mesh)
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
