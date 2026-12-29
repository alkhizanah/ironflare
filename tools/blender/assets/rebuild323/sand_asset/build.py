"""Staged Construction sand in metres. Forward is negative Y."""

import os
import random
import sys
from math import asin, cos, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

kit.TEX = Path(os.environ["TMPDIR"]) / "if-sand072-asset"
X, Y, Z = kit.X, kit.Y, kit.Z
face = kit.face


def finish():
    for m in kit.mesh.materials:
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Roughness"].default_value = 0.94
        b.inputs["Specular IOR Level"].default_value = 0.09


def dust_mask():
    m = bpy.data.materials.new("fines")
    m.use_nodes = True
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(kit.TEX / "fines.png"))
    tex.image.pack()
    tex.location = (-590, 280)
    clip = tree.nodes.new("ShaderNodeMath")
    clip.operation = "GREATER_THAN"
    clip.location = (-300, -150)
    clip.inputs[1].default_value = 0.43
    tree.links.new(tex.outputs["Alpha"], clip.inputs[0])
    tree.links.new(clip.outputs[0], b.inputs["Alpha"])
    tree.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    kit.mats["fines"] = len(kit.mats)
    kit.mesh.materials.append(m)


def course(k, n):
    # Surveyed fore, back and side shoals, then progressively shorter
    # runs beneath the lip, shoulder and broken crest. X is the transverse
    # axis of the blade. Its cheeks narrow at the top of the cut.
    x, y, rx, ry, z, xcut, width = [
        (-0.01351, -0.016355, 1.68649, 1.609725, -0.00567, 0.593, 0.477),
        (0.022, 0.006, 1.448, 1.407, -0.0027, 0.605, 0.454),
        (0.112, 0.056, 1.238, 1.192, 0.32, 0.614, 0.401),
        (0.194, 0.105, 0.995, 0.979, 0.598, 0.591, 0.356),
        (0.260, 0.151, 0.752, 0.737, 0.939, 0.561, 0.326),
        (0.285, 0.158, 0.682, 0.628, 1.103, 0.538, 0.322),
        (0.362, 0.177, 0.416, 0.374, 1.412, 0.461, 0.240),
        (0.397, 0.195, 0.235, 0.154, 1.57, 0.406, 0.174),
    ][k]
    a = [asin((xcut + x0 * width - x) / rx) for x0 in [-1, -0.73, -0.48, 0.025, 0.46, 0.74, 1]]
    q = (a[0] + tau - a[-1]) / (n - 6)
    a.extend([a[-1] + (j + 1) * q for j in range(n - 7)])
    rand = random.Random(259 + 102 * k)
    points = []
    for j, phi in enumerate(a):
        noise = rand.uniform(-1, 1)
        wobble = rand.uniform(-1, 1)
        if j > 6:
            phi += q * noise * 0.26
        r = 1 + 0.037 * wobble + 0.032 * cos(3 * phi + 1.4) + 0.024 * sin(6 * phi + 0.7 * k)
        dx = x + rx * r * sin(phi)
        dy = y - ry * r * cos(phi)
        dz = z + (0, 0.0017, 0.041, 0.048, 0.033, 0.026, 0.048, 0.034)[k] * (
            0.61 * noise + 0.39 * sin(3 * phi)
        )
        if j <= 6:
            dx = x + rx * sin(phi) + noise * 0.011
            # Tensioned lip at the top, compaction partway down, one
            # displaced, rough apron directly beneath the shovel cut.
            strength = (0, 0.05, 0.37, 1, 0.90, 0.03, 0, 0)[k]
            mask = (0, 0.03, 0.81, 1, 0.84, 0.02, 0)[j]
            dy = (
                y
                - ry * cos(phi)
                + wobble * 0.021
                + mask * (strength * 0.263 - (0.087 if k == 2 else 0.043 if k == 5 else 0))
            )
            if k == 2:
                dz += 0.024 * noise + mask * 0.092
            if k == 4:
                dz += mask * 0.052
            if k == 5:
                dz += mask * 0.045
        points.append(V((dx, dy, dz)))
    if k == 0:
        # Keep the old extrema, even though the skirt feathers away
        # before the boundary. Buried anchor depth is measured separately.
        for axis, lo, hi in [(0, -1.7, 1.67298), (1, -1.62608, 1.59337)]:
            L = min(p[axis] for p in points)
            H = max(p[axis] for p in points)
            for p in points:
                p[axis] = lo + (hi - lo) * (p[axis] - L) / (H - L)
    return points


def surface(p, mat):
    n = (p[1] - p[0]).cross(p[2] - p[0]).normalized()
    # Local orthonormal axes keep even the angled shovel face at the
    # same texel density. There is no polar texture pinch at the summit.
    plane = X if abs(n.x) < 0.77 else Y
    u = (plane - n * plane.dot(n)).normalized()
    v = n.cross(u)
    if v.z < 0:
        v = -v
    uv = [(q.dot(u) / 1.73, q.dot(v) / 1.73) for q in p]
    face(p, mat, None, uv, smooth=True)


def sand():
    dust_mask()
    n = (18, 23, 28)[tier]
    rings = [course(k, n) for k in range(8)]
    apex = V((0.4247, 0.2048, 1.6222))
    anchor = V((0, 0, -0.14))
    for j in range(n):
        t = (j + 1) % n
        # The underside spans only the opaque core, well below grade.
        face([anchor, rings[1][t], rings[1][j]], "loose", -Z, [(0, 0), (1, 0), (0, 1)])
        surface([rings[-1][j], rings[-1][t], apex], "loose")
        for k in range(7):
            a, b = rings[k][j], rings[k][t]
            c, d = rings[k + 1][t], rings[k + 1][j]
            if k == 0:
                u = j * 4 / n
                v = (j + 1) * 4 / n
                face(
                    [a, b, c, d], "fines", Z, [(u, 0.002), (v, 0.002), (v, 0.998), (u, 0.998)], smooth=True
                )
            else:
                wet = 1 <= j <= 4 and k in (2, 3, 4)
                sides = [[a, b, c], [c, d, a]] if (j + k) % 2 else [[a, b, d], [b, c, d]]
                for tri in sides:
                    surface(tri, "slice" if wet else "loose")
    bvh = BVHTree.FromPolygons(kit.verts, kit.faces)
    chips = [
        (-0.78, -0.85, 0.052),
        (-0.155, -1.12, 0.062),
        (0.312, -1.29, 0.063),
        (0.447, -1.16, 0.056),
        (0.589, -1.118, 0.079),
        (0.742, -1.045, 0.051),
        (0.883, -0.998, 0.047),
        (0.897, 0.388, 0.051),
        (-0.78, 0.71, 0.063),
        (-0.913, 0.33, 0.048),
    ]
    rng = random.Random(2585)
    while len(chips) < (10, 19, 25)[tier]:
        a = rng.uniform(0, tau)
        r = rng.uniform(0.43, 1.23)
        x, y = 0.081 + r * sin(a), 0.03 - r * cos(a)
        if x > 0.27 and y < 0 and x < 0.81:
            continue
        if min((x - px) ** 2 + (y - py) ** 2 for px, py, _ in chips) > 0.1**2:
            chips.append((x, y, rng.uniform(0.022, 0.049)))
    for i, (x, y, r) in enumerate(chips):
        p, d, _, _ = bvh.ray_cast(V((x, y, 2.2)), -Z)
        assert p and d.z > 0, (i, p, d)
        axis = d.cross(X).normalized()
        side = d.cross(axis)
        size = 3 + tier
        crown = p + d * r * rng.uniform(0.55, 1.12) + axis * 0.16 * r
        foot = p - d * r * 0.55
        circle = []
        for k in range(size):
            a = k * tau / size + i * 1.511
            circle.append(
                p + r * (axis * cos(a) * 0.91 + side * sin(a) * 1.14 + d * rng.uniform(-0.14, 0.19))
            )
        for k in range(size):
            mat = "chip" if i % 3 != 1 else "loose"
            for tip, norm in ((crown, d), (foot, -d)):
                face([tip, circle[k - 1], circle[k]], mat, norm, scale=0.31, smooth=True)


def save(key):
    global tier
    tier = ["072", "072-medium", "072-high"].index(key)
    spec = kit.SPEC["072"]
    cap = [352, 528, 704][tier]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("sand")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    sand()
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
    ob = bpy.data.objects.new("sand", mesh)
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
