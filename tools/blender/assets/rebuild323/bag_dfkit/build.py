import sys

sys.dont_write_bytecode = True
from math import pi, sin, cos
from pathlib import Path
import json
import bpy
from mathutils import Vector as V

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / "kit")]
import dfkit as k
import os

ROOT = Path.home() / "ssd/ironflare/rebuild323"
OUT = ROOT / "dfkit"
spec = json.loads((ROOT / "spec.json").read_text())["044"]
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]


T = Path(os.environ["TMPDIR"]) / "bag_dfkit_044"


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.82
    b.inputs["Specular IOR Level"].default_value = 0.18
    t = nt.nodes.new("ShaderNodeTexImage")
    t.location = (-540, 220)
    t.image = bpy.data.images.load(str(T / (name + ".jpg")))
    t.image.pack()
    nt.links.new(t.outputs[0], b.inputs["Base Color"])
    return m


def patch(ids, tex, mat, blend=0.0):
    polys.append(list(ids))
    colors.append(mat)
    uvs.extend(tex)
    smooths.append(blend)


def remove(ob):
    mesh = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(mesh)


def construct():
    # A DFKit lathe gives us one continuous shell from the foot, over
    # the mouth, down the inner liner and through the inset aggregate.
    side = (3, 5, 5)[tier]
    n = side * 4
    rows = [(0, 0.425, 0), (0.107, 0.477, 0.016), (0.324, 0.49, 0.016)]
    if tier == 2:
        rows.append((0.644, 0.453, 0.039))
    rows.extend([(0.787, 0.427, 0.076), (0.685, 0.393, 0.012)])
    rim = len(rows) - 2
    stock = k.lathe("Loaded shell", [(r, z) for z, r, d in rows] + [(0, 0.753)], segments=n)
    ring = []
    for layer, (z, r, lift) in enumerate(rows):
        band = []
        for v in stock.data.vertices[layer * n : (layer + 1) * n]:
            j = v.index % n
            a = j // side * pi / 2
            i = j % side
            U = X * cos(a) + Y * sin(a)
            V1 = Y * cos(a) - X * sin(a)
            if i == 0:
                p = -V1
            elif side == 5 and i == 1:
                p = 0.434 * U - 0.984 * V1
            elif side == 5 and i == 4:
                p = 0.984 * U - 0.434 * V1
            elif i == side // 2:
                p = 0.742 * U - 0.907 * V1
            elif i == side // 2 + 1:
                p = 0.907 * U - 0.742 * V1
            else:
                p = 0.848 * U - 0.848 * V1
            h = lift * (0.04 if i == 0 else 0.255 if side == 5 and i in (1, 4) else 1)
            wrinkle = 0.011 * sin(j * 14.5 + layer * 1.3)
            if layer == 0:
                wrinkle = 0
            q = p * (r + wrinkle) + Z * (z + h + wrinkle * 0.71)
            band.append(q)
            coords.append(tuple(q))
        ring.append(band)
    coords.append((0.049, -0.067, 0.78))

    def fabric(i, j):
        col = j % side
        u = j // side + ([0, 0.374, 0.626] if side == 3 else [0, 0.21, 0.374, 0.626, 0.79])[col]
        return u, rows[i][0] / rows[rim][0]

    for f in stock.data.polygons:
        ids = list(f.vertices)
        layer = min(ids) // n
        if len(ids) == n:
            patch(ids, [(0.5 + coords[j][0], 0.5 + coords[j][1]) for j in ids], "canvas")
        elif len(ids) == 3:
            patch(ids, [(0.5 + coords[j][0], 0.5 + coords[j][1]) for j in ids], "grit", 0.12)
        else:
            js = [j % n for j in ids]
            js = [n if not j and n - 1 in js else j for j in js]
            tex = [fabric(j // n, a) for j, a in zip(ids, js)]
            if layer == rim:
                tex = [(u, 1 if j // n == rim else 0) for (u, v), j in zip(tex, ids)]
            patch(ids, tex, "liner" if layer == rim else "canvas", 0.29 if layer == rim else 0.89)
    remove(stock)
    # Both seam tails bend directly out of the two adjoining panel corners.
    for j in range(4):
        a = j * side + side // 2
        b = a + 1
        p, q = ring[rim][a], ring[rim][b]
        out = V((p.x + q.x, p.y + q.y, 0)).normalized()
        across = Z.cross(out)

        def tail(k0, z):
            for i in range(rim):
                m = ring[i][k0]
                nxt = ring[i + 1][k0]
                if m.z <= z < nxt.z:
                    return m.lerp(nxt, (z - m.z) / (nxt.z - m.z))

        seg = (7, 9, 15)[tier]
        path = []
        for i in range(seg + 1):
            t = i / seg
            angle = pi * t
            width = 0.032
            if i == 0 or i == seg:
                point = tail(a if i == 0 else b, 0.696) + out * 0.001
            else:
                theta = pi * (i - 1) / (seg - 2)
                lift = (0.283 - 0.01 * (j % 3)) * max(0.0, sin(theta)) ** 0.57
                point = (
                    p.lerp(q, (1 - cos(theta)) / 2)
                    + out * (0.009 - 0.036 * sin(theta) + 0.02 * cos(j * 2.8) * sin(theta))
                    + Z * lift
                )
                point += across * (0.024 * sin(theta) * sin(j + 1) - 0.028 * cos(theta) * sin(theta))
            axis = (out + across * (0.79 * cos(angle)) + 0.225 * sin(angle) * Z).normalized()
            idx = len(coords)
            coords.extend([tuple(point + axis * width), tuple(point - axis * width)])
            path.append((idx, idx + 1))
        for i, (e, f) in enumerate(zip(path, path[1:])):
            patch(
                [*e, *reversed(f)],
                [(0.008, i / seg), (0.992, i / seg), (0.992, (i + 1) / seg), (0.008, (i + 1) / seg)],
                "webbing",
                0.94,
            )


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ["044", "044-medium", "044-high"].index(tag)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = "/home/siduck/ssd/tmp"
    construct()
    limit = int(spec["cap"] * (1 + tier * 0.5))
    count = sum(len(p) - 2 for p in polys)
    print("BUDGET", tag, count, limit, flush=True)
    if "--measure" in sys.argv:
        return
    assert count <= limit
    mesh = bpy.data.meshes.new("Bag")
    # Normalize the actual envelope only. No proxy vertices or hidden dimensions.
    lo = list(map(min, zip(*coords)))
    hi = list(map(max, zip(*coords)))
    print("ENVELOPE", lo, hi, flush=True)
    fixed = [
        tuple(
            spec["lo"][i] + (p[i] - lo[i]) * (spec["hi"][i] - spec["lo"][i]) / (hi[i] - lo[i])
            for i in range(3)
        )
        for p in coords
    ]
    mesh.from_pydata(fixed, [], polys)
    mesh.update()
    obj = bpy.data.objects.new("Bag " + tag, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    matnames = sorted(set(colors))

    for name in matnames:
        mesh.materials.append(material(name))
    for i, f in enumerate(mesh.polygons):
        f.material_index = matnames.index(colors[i])
        f.use_smooth = True
    mesh.uv_layers.new(name="Surface").data.foreach_set("uv", [x for pair in uvs for x in pair])
    mesh.update()
    normals = [
        f.normal.lerp(mesh.vertices[mesh.loops[j].vertex_index].normal, smooths[i]).normalized()
        for i, f in enumerate(mesh.polygons)
        for j in f.loop_indices
    ]
    mesh.normals_split_custom_set(normals)
    assert all(m.node_tree.nodes.get("Image Texture").image.packed_file for m in mesh.materials)
    assert not mesh.validate(verbose=True)
    assert len(mesh.loop_triangles) == count
    bpy.context.scene["recipe"] = "construction/bag"
    bpy.context.scene["triangles"] = count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (tag + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (tag + ".glb")),
        export_format="GLB",
        export_yup=True,
        export_image_format="JPEG",
        export_jpeg_quality=91,
        export_animations=False,
    )


if __name__ == "__main__":
    for tag in sys.argv[sys.argv.index("--") + 1 :]:
        if tag != "--measure":
            build(tag)
