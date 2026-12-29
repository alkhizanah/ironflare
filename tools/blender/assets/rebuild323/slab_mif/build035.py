"""Alpine slab, tilted snow crust and wedged outlying fragments."""

import itertools
import json
import sys
from math import cos, sin, tau
from pathlib import Path
from random import Random

import bpy
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_clean_mesh, op_mesh_quality

from strata035 import CUT

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
TMP = Path("/home/siduck/ssd/tmp/slab_mif_035")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["035"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def material(name):
    m = bpy.data.materials.new("Granite | " + name)
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.84 if name == "Snow" else 0.756
    bs.inputs["Specular IOR Level"].default_value = 0.18
    image = tree.nodes.new("ShaderNodeTexImage")
    image.location = (-385, 250)
    image.image = bpy.data.images.load(str(TMP / (name + ".jpg")))
    image.image.pack()
    tree.links.new(image.outputs[0], bs.inputs["Base Color"])
    if name == "Snow":
        tree.links.new(image.outputs[0], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = 0.235
    return m.name


def idx(p):
    key = tuple(p)
    if key not in refs:
        refs[key] = len(verts)
        verts.append(key)
    return refs[key]


def poly(points, mat, uv=None):
    if uv is None:
        n = (points[1] - points[0]).cross(points[2] - points[0]).normalized()
        i = max(range(3), key=lambda i: abs(n[i]))
        a, b = [k for k in range(3) if k != i]
        if mat == "Snow":
            uv = [(0.51 + p[a] * 0.37, 0.5 + p[b] * 0.62) for p in points]
        else:
            u = [p[a] for p in points]
            v = [p[b] for p in points]

            def fit(t):
                mid = (min(t) + max(t)) * 0.5
                scale = min(1.09, 0.96 / max(0.0001, max(t) - min(t)))
                return [0.5 + (q - mid) * scale for q in t]

            uv = list(zip(fit(u), fit(v)))
    faces.append([idx(p) for p in points])
    mats.append(names.setdefault(mat, len(names)))
    shading.append(mat == "Snow")
    uvs.append(uv)


def strip(low, high, mat, wall=None, k=0):
    n = len(low)
    for i in range(n):
        j = (i + 1) % n
        q = (low[i], low[j], high[j], high[i])
        if wall is None:
            uv = None
        else:
            l, r = wall[i], wall[i + 1]

            def unwrap(u, level):
                pos = u * len(CUT)
                i = int(pos) % len(CUT)
                t = pos - int(pos)

                def at(axis):
                    return CUT[i][axis] * (1 - t) + CUT[(i + 1) % len(CUT)][axis] * t

                notch = at(3)
                rim = at(4)
                depth = [
                    -0.044,
                    notch - 0.116,
                    notch,
                    notch + 0.078,
                    rim + 0.036,
                    rim + 0.160,
                ]
                return u, (depth[level] + 0.075) / 0.916

            uv = [
                unwrap(u, level) for u, level in zip((l, r, r, l), (k, k, k + 1, k + 1))
            ]
        for tri in ((0, 1, 2), (2, 3, 0)):
            poly([q[k] for k in tri], mat, [uv[k] for k in tri] if uv else None)


def cap(ring, centre, mat):
    for i, p in enumerate(ring):
        poly((ring[i - 1], p, centre), mat)


def slab():
    # Seven cuts through the stone form a battered toe, diagonal fissure,
    # thrust lip and sloping crown. Every snow edge grows from the rock.
    n = len(CUT)
    extra = [1, 3, 5, 6, 8, 11, 13]
    cuts = []
    for i in range(n):
        cuts.append(float(i))
        if tier == 2 or (tier == 1 and i in extra):
            cuts.append(i + 0.5)
    wall = [q / n for q in cuts] + [1.0]
    rings = [[] for _ in range(8)]
    for q in cuts:
        i = int(q)
        d = q - i
        seed = Random(325 + int(q * 6250))
        f = seed.uniform
        x, y, toe, seam, rim, inset = [
            a + (b - a) * d for a, b in zip(CUT[i], CUT[(i + 1) % n])
        ]
        if d:
            x += f(-0.026, 0.026)
            y += f(-0.026, 0.026)
            seam += f(-0.025, 0.022)
            rim += f(-0.024, 0.013)
            inset += f(-0.057, 0.093)
        seam = max(seam, toe + 0.054)
        rim = max(seam + 0.086, rim)

        def at(r, h, shift=0, x=x, y=y):
            return V((x * r + shift, y * r, h))

        rings[0].append(at(f(0.822, 0.969), -0.0373, -0.016))
        rings[1].append(at(1 if i == 0 else f(0.963, 1.029), toe))
        rings[2].append(at(f(0.847, 0.969), seam, 0.024))
        rings[3].append(
            at(f(0.921, 1.009) if i else 0.772, seam + f(0.032, 0.070), 0.034)
        )
        rings[4].append(at(f(0.866, 0.969) if i else 0.803, rim - 0.034, 0.012))
        rings[5].append(at(0.901 - inset, rim + f(-0.026, 0.017), 0.024))
        rings[6].append(at(0.92 - inset, rim + f(0.008, 0.038), 0.023))
        rings[7].append(at(0.786 - 0.72 * inset, rim + f(0.055, 0.089), 0.014))
    poly(rings[0][::-1], "Granite")
    for k, (a, b) in enumerate(itertools.pairwise(rings)):
        if k < 5:
            strip(a, b, "Granite", wall, k)
        else:
            strip(a, b, "Snow")
    cap(rings[-1], V((0.12, 0.016, 0.552)), "Snow")


def fragment(x, y, a, b, h, angle, seed, snow=False, chip=False):
    rnd = Random(seed)
    n = (4, 5, 7)[tier] if chip else ((4, 6, 8)[tier] if snow else (5, 6, 8)[tier])
    f = rnd.uniform
    ring = [[] for _ in range(3 + int(snow))]
    for i in range(n):
        q = angle + tau * i / n + f(-0.174, 0.174)
        u, v = a * cos(q) * f(0.91, 1.12), b * sin(q) * f(0.89, 1.13)

        def at(k, z, dx=0, dy=0, u=u, v=v):
            return V((x + k * u + a * dx, y + k * v + b * dy, z))

        ring[0].append(at(f(0.68, 0.87), -0.0373))
        ring[1].append(at(f(0.94, 1.04), h * f(0.24, 0.64), -0.054))
        ring[2].append(at(f(0.49, 0.79), h * f(0.669, 0.988), 0.091, 0.037))
        if snow:
            ring[3].append(at(f(0.37, 0.55), h + f(0.017, 0.046), 0.099, 0.055))
    m = "Flint" if chip else "Lichen"
    poly(ring[0][::-1], m)
    strip(ring[0], ring[1], m)
    strip(ring[1], ring[2], m)
    if snow:
        strip(ring[2], ring[3], "Snow")
    cap(
        ring[-1],
        V((x + 0.1 * a, y, h + (0.064 if snow else 0.026))),
        "Snow" if snow else m,
    )


def fragments():
    fragment(-0.829, -0.432, 0.256, 0.223, 0.14, 0.2, 548, True)
    fragment(-0.52, -0.541, 0.184, 0.108, 0.069, -0.25, 597, False, True)
    fragment(0.534, -0.514, 0.287, 0.187, 0.234, 0.09, 601)
    fragment(0.805, 0.436, 0.278, 0.219, 0.246, 0.29, 606, True)


def verify_contact(me):
    """Reject folded faces, detached chips and elevated soles."""
    p = [tuple(v.co) for v in me.vertices]
    t = [tuple(f.vertices) for f in me.loop_triangles]
    bvh = BVHTree.FromPolygons(p, t, all_triangles=True)
    roots = list(range(len(p)))

    def root(i):
        while roots[i] != i:
            i = roots[i]
        return i

    for a, b, c in t:
        roots[root(a)] = root(c)
        roots[root(b)] = root(c)
    parts = {root(v) for v in range(len(p))}
    main = root(0)
    assert len(parts) == 5
    seated = {
        root(v) for v, point in enumerate(p) if abs(point[2] - SPEC["lo"][2]) < 0.00001
    }
    assert seated == parts
    joined = {main}
    for i, j in bvh.overlap(bvh):
        if i >= j or set(t[i]) & set(t[j]):
            continue
        a, b = root(t[i][0]), root(t[j][0])
        assert a != b, ("Self-intersection", i, j)
        if main in (a, b):
            joined.update((a, b))
    assert joined == parts


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["035", "035-medium", "035-high"].index(key)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    for part in [slab, fragments]:
        part()
        print(part.__name__, sum(len(f) - 2 for f in faces), flush=True)
    cap = int(SPEC["cap"] * (1 + tier * 0.5))
    count = sum(len(f) - 2 for f in faces)
    print("TRIS", key, count, "CAP", cap, flush=True)
    assert count <= cap
    points = [list(p) for p in verts]
    for k in range(3):
        lo = min(p[k] for p in points)
        hi = max(p[k] for p in points)
        for p in points:
            p[k] = SPEC["lo"][k] + (p[k] - lo) * (SPEC["hi"][k] - SPEC["lo"][k]) / (
                hi - lo
            )
        assert abs(min(p[k] for p in points) - SPEC["lo"][k]) < 0.0001
        assert abs(max(p[k] for p in points) - SPEC["hi"][k]) < 0.0001
    response = op_create_mesh(
        {
            "name": "Alpine | Granite outcrop 035",
            "vertices": points,
            "faces": faces,
            "uvs": {"Cleavage and snow": uvs},
            "materials": [material(n) for n in names],
            "materialIndices": mats,
            "smooth": False,
        }
    )
    assert not response.get("zeroAreaFaces"), response
    ob = bpy.data.objects[response["name"]]
    me = ob.data
    for f, smooth in zip(me.polygons, shading):
        f.use_smooth = smooth
    me.update()
    op_clean_mesh({"object": ob.name, "triangulate": "ngons"})
    me.update()
    me.calc_loop_triangles()
    assert (
        len(me.loop_triangles) == count and min(f.area for f in me.loop_triangles) > 0
    )
    assert len(bpy.context.scene.objects) == 1 and all(
        img.packed_file for img in bpy.data.images if img.source == "FILE"
    )
    verify_contact(me)
    result = op_mesh_quality({"object": ob.name, "gameReady": {"triangleBudget": cap}})
    print(
        "MIF CHECK",
        result["gameReady"]["verdict"],
        [q["check"] for q in result["gameReady"]["reasons"]],
        flush=True,
    )
    if not result["gameReady"]["pass"]:
        print(result["checks"]["windingFlippedEdges"], flush=True)
        print(result["gameReady"]["reasons"], flush=True)
    assert result["gameReady"]["pass"], result["gameReady"]["reasons"]
    (TMP / (key + "-quality.json")).write_text(
        json.dumps(result, indent=1, default=str)
    )
    print("READBACK", ob.name, count, result.get("concerns"), flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (key + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (key + ".glb")),
        export_format="GLB",
        export_image_format="AUTO",
        export_yup=True,
        export_animations=False,
    )


for key in sys.argv[sys.argv.index("--") + 1 :]:
    build(key)
