"""Build the construction blocks in local metres. Run from the Ironflare root via run.sh."""

import os, sys, json
from random import Random
from pathlib import Path
from math import sin, cos, pi
import bpy
from mathutils import Vector as V

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
scratch = Path(os.environ["TMPDIR"]) / "blocks_asset"
spec = json.loads((root / "spec.json").read_text())["046"]
Z = V((0, 0, 1))
X, Y = V((1, 0, 0)), V((0, 1, 0))
finishes = {"Concrete": 0.94, "Crown": 0.93, "Well": 0.99}


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = finishes[name]
    b.inputs["Specular IOR Level"].default_value = 0.23
    t = tree.nodes.new("ShaderNodeTexImage")
    t.location = (-431, 296)
    t.image = bpy.data.images.load(str(scratch / (name + ".jpg")), check_existing=True)
    t.image.pack()
    tree.links.new(t.outputs[0], b.inputs["Base Color"])
    mesh.materials.append(m)
    return len(mesh.materials) - 1


def surface(pts, m, uv, normal=None, smooth=False, group=None):
    pts = list(map(V, pts))
    uv = list(uv)
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
    assert n.length > 1e-9
    if normal is not None and n.dot(normal) < 0:
        pts.reverse()
        uv.reverse()
    f = []
    for p in pts:
        key = (tuple(p), group)
        if key not in index:
            index[key] = len(vertices)
            vertices.append(tuple(p))
        f.append(index[key])
    faces.append(f)
    uvs.extend(uv)
    info.append((slots[m], smooth))


def quad(u, v, r, s):
    return [(u, v), (r, v), (r, s), (u, s)]


def ring_strip(outer, inner, emit):
    """Connect closed loops. A clipped inner rectangle gets a triangle at each corner."""
    n = len(outer)
    k = len(inner) // n
    assert k in (1, 2)
    for j, a in enumerate(outer):
        b = outer[(j + 1) % n]
        c = inner[(k * j + 1) % len(inner)]
        emit([a, b, c, inner[k * j]])
        if k == 2:
            emit([b, inner[(k * j + 2) % len(inner)], c])


def block(i, ox, base, height):
    origin = X * ox + Z * base
    rng = Random(674 + i)

    def cast(pts, u=None, normal=None):
        if u is None:
            u = lambda p: (0.5 + p.x / 1.608, (i + (0.4 + p.y / 0.82 * 0.8 + 0.024) / 0.848) / 5)
            m = "Crown"
        else:
            m = "Concrete"
        surface([origin + p for p in pts], m, [u(p) for p in pts], normal)

    def face_uv(j):
        if j in (0, 4):
            return lambda p: ((j // 4 + 0.5 + p.x / 1.608) / 3, (i + (p.z + 0.024) / 0.848) / 5)
        return lambda p: ((4.5 + (j == 2) + p.y / 0.868) / 6, (i + (p.z + 0.024) / 0.848) / 5)

    def outline(z, inset, erosion=0):
        x = 0.78 - inset
        y = 0.41 - inset
        r = [rng.uniform(0.019, 0.033) if not inset else rng.uniform(0.005, 0.014) for _ in range(8)]
        if erosion:
            corner = rng.randrange(4)
            for j in (corner * 2 - 1, corner * 2):
                r[j] += erosion * rng.uniform(0.6, 1.1)
        return [
            V((a, b, z))
            for a, b in (
                (-x + r[0], -y),
                (x - r[1], -y),
                (x, -y + r[2]),
                (x, y - r[3]),
                (x - r[4], y),
                (-x + r[5], y),
                (-x, y - r[6]),
                (-x, -y + r[7]),
            )
        ]

    # Slightly broken arrises on each casting. The sides taper in near the
    # contact patch and the top plane remains flat under its neighbour.
    bottom = outline(0, 0.017)
    toe = outline(0.021, 0, 0.053)
    cap = outline(height - 0.033, 0, 0.019)
    deck = outline(height, 0.034)
    low, high = (
        (outline(0.084, 0, 0.012), outline(height - 0.099, 0, 0.006)) if tier == 2 else (toe, cap)
    )
    cast(deck, normal=Z)
    if not base:
        cast(bottom, normal=-Z)
    else:
        # Cast-in negative keys under both upper-course units. Match the
        # six-sided hidden keys, leaving radial and vertical clearance.
        a = (bottom[0] + bottom[1]) * 0.5
        b = (bottom[4] + bottom[5]) * 0.5
        for cx, outline6 in ((-0.4, [bottom[0], a, b, *bottom[5:]]), (0.4, [a, *bottom[1:5], b])):

            def socket(z, r):
                return [V((cx + cos(j * pi / 3) * r, sin(j * pi / 3) * r, z)) for j in range(-2, 4)]

            foot, ceiling = socket(0, 0.202), socket(0.10, 0.181)
            ring_strip(outline6, foot, lambda pts: cast(pts, normal=-Z))
            ring_strip(foot, ceiling, lambda pts: cast(pts, normal=V((cx, 0, 0)) - pts[0]))
            cast(ceiling, normal=-Z)

    def long_face(j, frame):
        s = -1 if j == 0 else 1
        normal = Y * s
        uv = face_uv(j)

        def emit(pts):
            cast(pts, uv, normal)

        def rect(z, w, h, d, cut=False):
            out = []
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                if cut:
                    c = rng.uniform(0.007, 0.023)
                    r = [
                        V((-s * a * (w - c), s * (0.41 - d), z + b * h)),
                        V((-s * a * w, s * (0.41 - d), z + b * (h - c))),
                    ]
                    if a * b < 0:
                        r.reverse()
                    out.extend(r)
                else:
                    out.append(V((-s * a * w, s * (0.41 - d), z + b * h)))
            # Reorder clipped rectangle to begin with the straight lower lip.
            if cut:
                out = [out[k] for k in [0, 3, 2, 5, 4, 7, 6, 1]]
            return out

        if tier:
            # Split the panel at the tops of the lifting pockets. The second
            # frame is the narrow horizontal recessed formwork joint.
            a, b, c, d = frame
            e, f = a.copy(), b.copy()
            e.z = f.z = 0.417
            e.x = a.x + (d.x - a.x) * (0.417 - a.z) / (d.z - a.z)
            f.x = b.x + (c.x - b.x) * (0.417 - b.z) / (c.z - b.z)
            frame = [a, b, f, e]
            groove = rect(0.545, 0.635, 0.024, 0)
            slot = rect(0.545, 0.628, 0.017, 0.008)
            ring_strip([e, f, c, d], groove, emit)
            ring_strip(groove, slot, emit)
            emit(slot)
        # Chamfer, long dark interior walls and the blind end of the lifting recess.
        outside = rect(0.246, 0.104, 0.081, 0, tier)
        lip = rect(0.246, 0.077, 0.053, 0.031, tier)
        deep = rect(0.246, 0.07, 0.047, 0.205, tier)
        ring_strip(frame, outside, emit)
        ring_strip(outside, lip, emit)
        for k, p in enumerate(lip):
            j2 = (k + 1) % len(lip)
            pts = [p, lip[j2], deep[j2], deep[k]]
            inward = V((0, p.y, 0.246)) - (p + lip[j2]) * 0.5
            surface([origin + x for x in pts], "Well", quad(0.05, 0.008, 0.93, 0.75), inward)
        surface(
            [origin + x for x in deep],
            "Well",
            [(0.5 + p.x * 4, 0.86 + (p.z - 0.246) * 2) for p in deep],
            normal,
        )

    rings = [bottom, toe, cap, deck] if tier < 2 else [bottom, toe, low, high, cap, deck]
    for lo, hi in zip(rings, rings[1:]):
        for j, p in enumerate(lo):
            q = (j + 1) % 8
            pts = [p, lo[q], hi[q], hi[j]]
            if j in (0, 4) and lo is low:
                long_face(j, pts)
            else:
                # Each chamfer uses the same local chart as its wider adjacent face.
                cast(pts, face_uv([0, 0, 2, 4, 4, 4, 6, 0][j]))
    for side in (-1, 1):
        cx = 0.4 * side
        hidden = not base and abs(ox + cx) < 1.8
        n = 6 if hidden else (12, 9, 16)[tier]
        angle = 0 if hidden else rng.uniform(0, 0.73)

        def boss(z, r, wear):
            pts = []
            for j in range(n):
                a = angle + 2 * pi * j / n
                rad = r if hidden else r + rng.uniform(-wear, wear)
                pts.append(V((cx + cos(a) * rad, sin(a) * rad, z)))
            return pts

        # Radius is projected on to an annulus to give the near-vertical
        # skirt its own band of exposed gravel under the smoother flat crown.
        def key(pts):
            def uv(p):
                c = V((cx, 0, p.z))
                v = p - c
                rr = 0.229 - (p.z - height) * 1.17
                w = c + v.normalized() * rr
                return (0.5 + w.x / 1.608, (i + (0.424 + w.y * 0.8 / 0.82) / 0.848) / 5)

            surface([origin + p for p in pts], "Crown", [uv(p) for p in pts])

        a = boss(height, 0.178, 0.004)
        b = boss(height + 0.08, 0.15, 0.007)
        if tier and not hidden:
            mid = boss(height + 0.063, 0.16, 0.007)
            ring_strip(a, mid, key)
            ring_strip(mid, b, key)
        else:
            ring_strip(a, b, key)
        key(b)


def blocks():
    for i, x in enumerate((-1.6, 0, 1.6, -0.8, 0.8)):
        block(i, x, 0.80 if i >= 3 else 0, 0.790 if i >= 3 else 0.799)


def main(name):
    global mesh, vertices, uvs, info, faces, index, slots, tier
    tier = ["046", "046-medium", "046-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new("Construction blocks")
    vertices = []
    uvs = []
    info = []
    faces = []
    index = {}
    slots = {m: material(m) for m in finishes}
    blocks()
    mesh.from_pydata(vertices, [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Construction blocks")
    uv.data.foreach_set("uv", [v for pair in uvs for v in pair])
    for p, (m, smooth) in zip(mesh.polygons, info):
        p.material_index = m
        p.use_smooth = smooth
    mesh.update()
    mesh.calc_loop_triangles()
    cap = 930 if tier == 0 else int(spec["cap"] * (1 + 0.5 * tier))
    print(name, len(mesh.loop_triangles), "cap", cap, flush=True)
    assert len(mesh.loop_triangles) <= cap
    obj = bpy.data.objects.new("Construction blocks", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / (name + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(folder / (name + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
    )


for name in sys.argv[sys.argv.index("--") + 1 :]:
    main(name)
