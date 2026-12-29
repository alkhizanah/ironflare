import sys

sys.dont_write_bytecode = True
from random import Random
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
spec = json.loads((ROOT / "spec.json").read_text())["046"]
X, Y, Z = [V(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]


T = Path(os.environ["TMPDIR"]) / "blocks_dfkit_046"


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.92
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

height = 0.79


def vertex(pt):
    coords.append(tuple(pt))
    return len(coords) - 1


def chart(tile, u, v):
    return ((tile % 2 + 0.5 + u / 1.664) * 0.5, (tile // 2 + (v + 0.05) / 0.896) * 448 / 992)


def face(t, ids, d=0.04):
    patch(ids, t, "Portland", d)


def panel(ids, side, smooth=0.03):
    tile = (idx + (side == 4)) % 3 if side in (0, 4) else 3
    flip = -1 if (idx + side // 4) % 2 else 1
    face(
        [
            chart(
                tile,
                (coords[q][0] - cx if tile < 3 else coords[q][1] * 1.89) * flip,
                coords[q][2] - bottom,
            )
            for q in ids
        ],
        ids,
        smooth,
    )


def window(cx0, cz, w, h, r, steps, broken=False):
    # The draw tapers from a broken outer lip to a smaller core.
    if not r:
        points = [(-w, -h), (w, -h), (w, h), (-w, h)]
    else:
        points = [
            (-w + r, -h),
            (w - r, -h),
            (w, -h + r),
            (w, h - r),
            (w - r, h),
            (-w + r, h),
            (-w, h - r),
            (-w, -h + r),
        ]
    loops = []
    for level, (inset, depth) in enumerate(steps):
        ring = []
        for x, z in points:
            wear = (0.006 if broken else 0.002) if not level else 0.001
            px = cx0 + direction * x * (1 - inset / w) + rng.uniform(-wear, wear)
            pz = cz + z * (1 - inset / h) + rng.uniform(-wear, wear)
            ring.append(vertex((px, direction * (depth - 0.41), pz)))
        if loops:
            last = loops[-1]
            for j in range(len(last)):
                panel([last[j - 1], last[j], ring[j], ring[j - 1]], side, 0.14)
        loops.append(ring)
    panel(loops[-1], side)
    return loops[0]


def broad(corners, j):
    global side, direction
    side = j
    direction = 1 if side == 0 else -1
    n = 0 if tier == 0 else 0.016
    stages = [(0, 0), (0.014, 0.017), (0.028, 0.144)]
    if tier == 2:
        stages.insert(2, (0.019, 0.054))
    holes = [window(cx, bottom + 0.243, 0.099, 0.075, n, stages, True)]
    if tier:
        steps = [(0, 0), (0.007, 0.010)]
        if tier == 2:
            steps.insert(1, (0.003, 0.005))
        holes.append(window(cx, bottom + 0.568, 0.624, 0.026, 0, steps))
    ids = []
    edges = []
    uv = lambda i: V((coords[i][0], coords[i][2]))
    for loop in [corners] + holes:
        start = len(ids)
        ids.extend(loop)
        edges.extend([(start + i, start + (i + 1) % len(loop)) for i in range(len(loop))])
    pts = [uv(i) for i in ids]
    _, _, tris, origin, *_ = delaunay_2d_cdt(pts, edges, [], 0, 1e-7)
    for tri in tris:
        q = [ids[origin[i][0]] for i in tri]
        if any(set(q) <= set(loop) for loop in holes):
            continue
        if direction < 0:
            q.reverse()
        panel(q, j, 0.012)


def casting():
    # Four octagonal rings of DFKit stock shape the uneven spalled edges.
    mold = k.lathe("Precast", [(1, z) for z in (0, 0.022, 0.754, height)], segments=8)
    rings = []
    for level, margin in enumerate((0.018, 0.0, 0.0, 0.033)):
        ring = []
        for j in range(8):
            sx = 1 if 1 <= j <= 4 else -1
            sy = -1 if j in (0, 1, 2, 7) else 1
            long = j in (0, 1, 4, 5)
            roll = rng.uniform(0.021, 0.047) if margin == 0 else rng.uniform(0.009, 0.023)
            z = mold.data.vertices[8 * level + j].co.z
            if not margin:
                z += rng.uniform(-0.009, 0.009)
            shift = margin * rng.uniform(0.76, 1.27)
            # Retain the game centres and 1.56 m face stock. A narrow shoulder on
            # each mating end leaves 5 mm daylight at the vertical dry joint.
            return_lip = 0.0175 if (idx == 1 or sx * cx < 0) and not long else 0
            px = 0.78 + return_lip - shift - roll * long
            py = 0.41 - shift - roll * (not long)
            ring.append(vertex((cx + sx * px, sy * py, bottom + z)))
        rings.append(ring)
    remove(mold)
    for l, (low, high) in enumerate(zip(rings, rings[1:])):
        for j in range(8):
            k2 = (j + 1) % 8
            line = [low[j], low[k2], high[k2], high[j]]
            if l == 1 and j in (0, 4):
                broad(line, j)
            else:
                panel(line, j, 0.18 if l != 1 or j % 2 else 0.014)
    for cap in [rings[0][::-1], rings[-1]]:
        face([chart(3, (coords[i][0] - cx) * 0.97, 0.394 + coords[i][1]) for i in cap], cap)


def boss(center, phase):
    # Only cast exposed keys. Buried studs and sockets cancel at the bearing joint.
    count = [12, 15, 16][tier]
    profile = [(0.178, -0.004), (0.155, 0.072), (0.134, 0.09)]
    if tier == 2:
        profile.insert(1, (0.177, 0.015))
    stock = k.lathe("Stacking boss", profile, segments=count)
    start = len(coords)
    for ring, (rad, h) in enumerate(profile):
        for j in range(count):
            p = stock.data.vertices[ring * count + j].co
            chip = rng.uniform(0.0, 0.004) + 0.016 * (
                ring == len(profile) - 2 and j == (phase * 3 + count // 2) % count
            )
            lost = rng.uniform(0.0, 0.004) if h > 0.06 and j % 3 else 0
            coords.append(
                (center + p.x * (1 - chip / rad), p.y * (1 - chip / rad), bottom + height + h - lost)
            )
    for poly in stock.data.polygons:
        if poly.normal.z < -0.99:
            continue
        ids = [start + j for j in poly.vertices]
        if poly.normal.z > 0.99:
            face(
                [
                    chart(
                        3, (coords[i][0] - center) * 1.35 + phase * 0.10 - 0.26, 0.38 + coords[i][1] * 1.4
                    )
                    for i in ids
                ],
                ids,
                0.14,
            )
        else:
            indices = [(i - start + phase * 4) % count for i in ids]
            wrap = 0 in indices and count - 1 in indices
            face(
                [
                    (
                        (8 + (phase % 3) * 554 + 537 * ((i or count) if wrap else i) / count) / 1664,
                        (913 + (coords[q][2] - bottom - height) * 500) / 992,
                    )
                    for i, q in zip(indices, ids)
                ],
                ids,
                0.43,
            )
    remove(stock)


def construct():
    global idx, cx, bottom, rng
    phase = 0
    for idx, (cx, bottom, keys) in enumerate(
        [
            (-1.60, 0, (-1,)),
            (0, 0, ()),
            (1.60, 0, (1,)),
            (-0.80, height, (-1, 1)),
            (0.80, height, (-1, 1)),
        ]
    ):
        rng = Random(2104 + idx * 439)
        casting()
        for sign in keys:
            boss(cx + 0.36 * sign, phase)
            phase += 1


def build(tag):
    global coords, polys, uvs, colors, smooths, tier
    coords = []
    polys = []
    uvs = []
    colors = []
    smooths = []
    tier = ["046", "046-medium", "046-high"].index(tag)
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
    mesh = bpy.data.meshes.new("Blocks")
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
    obj = bpy.data.objects.new("Blocks " + tag, mesh)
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
    bpy.context.scene["recipe"] = "construction/blocks"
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
