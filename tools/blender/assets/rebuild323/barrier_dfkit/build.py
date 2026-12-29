import sys

sys.dont_write_bytecode = True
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
spec = json.loads((ROOT / "spec.json").read_text())["045"]
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]


T = Path(os.environ["TMPDIR"]) / "barrier_dfkit_045"


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.50
    b.inputs["Specular IOR Level"].default_value = 0.115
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


from mathutils.geometry import delaunay_2d_cdt


def vertex(p):
    coords.append(tuple(p))
    return len(coords) - 1


def broad(idx, end=False):
    x, y, z = coords[idx]
    return (0.805 + y * 0.59 if end else 0.304 + (x - cx) * 0.59, 0.02 + z * 0.90)


def wall(ids, blend=0.025, end=False):
    patch(ids, [broad(i, end) for i in ids], paint, blend)


def press(corners, windows, side=False):
    # Planar constrained cuts leave the face continuous around every draw pocket.
    # A second, smaller rim is pressed inwards at each window.
    j = 1 if side else 0
    base = [V(coords[i]) for i in corners]
    n = (base[1] - base[0]).cross(base[-1] - base[0]).normalized()
    uv = lambda i: V((coords[i][j], coords[i][2]))
    ids = list(corners)
    exterior = 1 if base[1][j] > base[0][j] else -1
    holes = []
    for x, z, w, h, step, depth in windows:
        outer = []
        inner = []
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            for dest, d in ((outer, 0), (inner, 1)):
                point = base[0].copy()
                point[j] = x + exterior * a * (w - d * step)
                point.z = z + b * (h - d * step)
                point[1 - j] -= (n.dot(point - base[0]) + depth * d) / n[1 - j]
                dest.append(vertex(point))
        ids.extend(outer)
        holes.append([uv(i) for i in outer])
        for i in range(4):
            k = (i + 1) % 4
            wall([outer[i], outer[k], inner[k], inner[i]], 0.18, side)
        wall(inner, 0.035, side)
    layout = [uv(i) for i in ids]
    edges = [(i, i - i % 4 + (i + 1) % 4) for i in range(len(ids))]
    _, _, tris, origin, *_ = delaunay_2d_cdt(layout, edges, [], 0, 1e-7)
    for tri in tris:
        indices = [origin[i][0] for i in tri]
        p = sum((layout[i] for i in indices), V((0, 0))) / 3
        if any(min(v.x for v in h) < p.x < max(v.x for v in h) and h[0].y < p.y < h[2].y for h in holes):
            continue
        if exterior < 0:
            indices.reverse()
        wall([ids[i] for i in indices], 0.015, side)


def tank(i):
    # Remap the four circular courses of DFKit stock to the eight mould corners.
    stock = k.lathe("HDPE", [(1, z) for z in (0, 0.236, 0.386, 1.015)], segments=8)
    rings = []
    for layer, (width, rise) in enumerate(zip((0.304, 0.301, 0.19, 0.127), (0, 0.236, 0.386, 1.015))):
        ring = []
        for j in range(8):
            z = stock.data.vertices[8 * layer + j].co.z
            sx = 1 if 1 <= j <= 4 else -1
            sy = -1 if j in (0, 1, 2, 7) else 1
            blade = j in (0, 1, 4, 5)
            # Opposite jaws meet in a narrow stepped joint, with a complementary tongue.
            jaw = (0.4998, 0.4998, 0.4998, 0.4998)[layer]
            if (sx < 0 and i == 0) or (sx > 0 and i == 3):
                jaw = 0.475
            else:
                jaw += sx * (-0.014, -0.014, 0.016, 0.016)[layer]
            ring.append(vertex((cx + sx * (jaw - 0.027 * blade), sy * (width - 0.026 * (not blade)), z)))
        rings.append(ring)
    remove(stock)
    for l, (bottom, top) in enumerate(zip(rings, rings[1:])):
        for j in range(8):
            a = (j + 1) % 8
            face = [bottom[j], bottom[a], top[a], top[j]]
            if j in (0, 4) and l == 2:
                windows = [(cx, 0.749, 0.397, 0.117, 0.022, 0.022)]
                if tier:
                    windows += [(cx + d, 0.504, 0.165, 0.054, 0.017, 0.032) for d in (-0.216, 0.216)]
                press(face, windows)
            elif tier == 2 and j in (0, 4) and l == 0:
                press(face, [(cx + d, 0.14, 0.132, 0.081, 0.014, 0.072) for d in (-0.234, 0.234)])
            elif i == 3 and j == 2 and l == 2 and tier:
                press(face, [(0, 0.77, 0.097, 0.092, 0.016, 0.054)], True)
            else:
                wall(face, 0.65 if j % 2 else 0.075, j in (2, 6))
    # Flat crown surrounded by a rolled sloping return
    r = rings[-1]
    cap = [vertex((cx + sx * 0.449, sy * 0.099, 1.05)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    def deck(ids):
        patch(
            ids,
            [(0.805 + coords[j][1] * 0.57, 0.887 + (coords[j][0] - cx) * 0.164) for j in ids],
            paint,
            0.06,
        )

    for j in range(4):
        a = (j + 1) % 4
        deck([r[2 * j], r[2 * j + 1], cap[a], cap[j]])
        deck([r[2 * j + 1], r[2 * a], cap[a]])
    deck(cap)
    patch(
        rings[0][::-1],
        [(0.304 + (coords[q][0] - cx) * 0.59, 0.069 + coords[q][1] * 0.12) for q in rings[0][::-1]],
        paint,
    )


def fitting(ob, code):
    start = len(coords)
    coords.extend([v.co[:] for v in ob.data.vertices])
    for f in ob.data.polygons:
        if f.normal.z < -0.995 and code != "amber":
            continue
        ids = [v + start for v in f.vertices]
        j = max(range(3), key=lambda j: abs(f.normal[j]))
        a, b = ((1, 2), (0, 2), (0, 1))[j]

        def chart(i):
            p = coords[i]
            if code == "rib":
                return (
                    0.805 + 0.47 * (p[a] - (cx if a == 0 else 0)),
                    0.892 + 0.38 * (p[b] - (1.075 if b == 2 else 0)),
                )
            return (
                0.47 + (p[a] - (cx if a == 0 else 0)) * 3,
                (0.77 if code == "amber" else 0.324)
                + (p[b] - ((1.19 if code == "amber" else 1.088) if b == 2 else 0)) * 1.9,
            )

        patch(
            ids,
            [chart(i) for i in ids],
            paint if code == "rib" else "Fittings",
            0.56 if j != 2 else 0.085,
        )
    remove(ob)


def construct():
    global cx, paint
    for i in range(4):
        cx = i - 1.5
        paint = "Traffic" if i % 2 == 0 else "Chalk"
        tank(i)
        for sx in (-1, 1):
            fitting(
                k.box("Lug", (0.183, 0.16, 0.128), (cx + sx * 0.23, 0, 1.034), taper=(0.79, 0.79)), "rib"
            )
        fitting(
            k.prism(
                "Plug",
                6 if tier == 2 else 4,
                0.072,
                0.11 if i % 2 == 0 else 0.055,
                (cx, 0, 1.04),
                radius_top=0.038 if i % 2 == 0 else 0.062,
                rotate=45,
            ),
            "black",
        )
        if not i % 2:
            fitting(
                k.box("Warning lens", (0.146, 0.122, 0.097), (cx, 0, 1.138), taper=(0.84, 0.78)), "amber"
            )
        if i > 0:
            # Lock bars cross the joint at the base shoulder. Ends tuck under the shell.
            for sy in (-1, 1):
                p = [
                    vertex((cx - 0.5 + u, sy * w, z))
                    for u, w, z in (
                        (-0.058, 0.257, 0.291),
                        (0.058, 0.257, 0.291),
                        (0.058, 0.235, 0.334),
                        (-0.058, 0.235, 0.334),
                    )
                ]
                if sy == 1:
                    p.reverse()
                patch(p, [(0.05, 0.03), (0.95, 0.03), (0.95, 0.20), (0.05, 0.20)], "Fittings")


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ["045", "045-medium", "045-high"].index(tag)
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
    mesh = bpy.data.meshes.new("Barrier")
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
    obj = bpy.data.objects.new("Barrier " + tag, mesh)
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
    bpy.context.scene["recipe"] = "construction/barrier"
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
