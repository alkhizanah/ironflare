"""Build the three packed 018 fort tiers via MifBlender. Run paint018.py first."""

from math import cos, sin, radians, tau
from mathutils import Vector as V
from pathlib import Path
from random import Random
import bpy, json, sys

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_mesh_quality, op_clean_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
TMP = Path("/home/siduck/ssd/tmp/fort_mif_018")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["018"]


def material(name):
    m = bpy.data.materials.new("Packed snow | " + name)
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.83
    bs.inputs["Specular IOR Level"].default_value = 0.23
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.location = (-425, 227)
    tex.image = bpy.data.images.load(str(TMP / (name + ".jpg")))
    tex.image.pack()
    tree.links.new(tex.outputs[0], bs.inputs["Base Color"])
    return m.name


def idx(p):
    key = tuple(round(x, 6) for x in p)
    if key not in refs:
        refs[key] = len(verts)
        verts.append(key)
    return refs[key]


def poly(points, m, uv, smooth=False):
    faces.append([idx(p) for p in points])
    uvs.append(uv)
    mats.append(names.setdefault(m, len(names)))
    shading.append(smooth)


# Each course is a single packed bed. Shared seams eliminate slivers of daylight even at low detail.
# The actual inclination of each seam is retained across all LODs.
SEAMS = (
    (-136, -92, -45, 1.7, 47, 93, 136),
    (-114, -69, -24, 23, 70, 114.8),
    (-94, -47, 1.3, 47.7, 94.1),
)


def section(row, a, i, end, mid):
    rng = Random(8085 + row * 1000 + i * 19 + int(mid))
    shake = rng.uniform
    bx = [-0.06643, 0.285, 0.634][row] + (shake(-0.014, 0.015) if row else 0)
    z = [0.351, 0.709, 1.036][row] + shake(-0.019, 0.016) + (0.014 if mid else 0)
    # Width and offset of the hand-cut wedge, with a less regular slant across the lip.
    outer = [1.409, 1.375, 1.346][row] + shake(-0.014, 0.019)
    inner = [0.904, 0.91, 0.925][row] + shake(-0.018, 0.014)
    if mid:
        outer += 0.024
        inner -= 0.018
    off = shake(-1.42, 1.69) - end * 2

    def mark(rad, height, slant=0):
        t = radians(a + slant * off)
        return V((rad * sin(t), 0.843 * rad * cos(t), height))

    ring = [mark(inner + 0.004, bx), mark(outer - 0.015, bx + 0.003)]
    if row == 0:
        ring[-1] = mark(outer + 0.077, bx + 0.003)
        ring.append(mark(outer + 0.003, shake(0.068, 0.112), 0.18))
    if row and tier == 2:
        ring[-1] = mark(outer - 0.036, bx + 0.009)
        ring.append(mark(outer + 0.012, bx + shake(0.076, 0.103), 0.28))
    ring.extend(
        [
            mark(outer - 0.017, z - shake(0.048, 0.086), 0.75),
            mark(outer - shake(0.062, 0.087), z, 1.18),
            mark(inner + shake(0.039, 0.086), z + shake(-0.021, 0.02), 0.95),
            mark(inner, z - shake(0.04, 0.075), 0.61),
        ]
    )
    return ring


def panel(slot, u, v):
    return ((slot % 2 + 0.008 + 0.984 * u) / 2, (slot // 2 + 0.005 + 0.99 * v) / 4)


def course(row, angles):
    n = len(angles) - 1
    edges = [section(row, a, i, -1 if not i else int(i == n), False) for i, a in enumerate(angles)]
    sides = len(edges[0])
    for i in range(n):
        start, end = edges[i : i + 2]
        samples = [(0, start), (1, end)]
        if tier == 2 or tier == 1 and (row == 2 or i in (0, n - 1)):
            f = 0.54 if i % 2 else 0.46
            mid = section(row, angles[i] * (1 - f) + angles[i + 1] * f, i, 0, True)
            # A slight convex crown, leaving the buried contacts on their supporting faces.
            for j, point in enumerate(mid):
                chord = start[j].lerp(end[j], f)
                point.xy = chord.xy.lerp(point.xy, 0.56 if j else 0.33)
            samples.insert(1, (f, mid))
        for (u, left), (v, right) in zip(samples, samples[1:]):
            # Positive angular travel points right when viewed from inside the wall.
            for j in range(sides):
                k = (j + 1) % sides
                q = [left[j], left[k], right[k], right[j]]
                if j in (sides - 1, sides - 5) or (j == 1 and sides == 7):
                    slot = 4 + (i + row) % 3 if j == sides - 1 else (i + row) % 4
                    lo, hi = (0, 1)
                    if j == sides - 1:
                        lo, hi = 1, 0
                    elif sides == 7:
                        t = 0.36 if not row else 0.214
                        lo, hi = (0, t) if j == 1 else (t, 1)
                    uv = [panel(slot, s, h) for s, h in ((u, lo), (u, hi), (v, hi), (v, lo))]
                    poly(q, "Tamped", uv=uv, smooth=True)
                else:
                    # Wrap the powder grain over the full crown, including the shoulder cuts.
                    section_v = [0.01, 0.196, 0.822, 0.99]
                    low, high = (0.01, 0.99) if not j else section_v[j - sides + 4 : j - sides + 6]
                    free = row == 2 or (i in (0, n - 1) and j)
                    h = 0.75 if free else 0.5
                    uv = [
                        (0.01 + 0.98 * s, h + 0.25 * t)
                        for s, t in ((u, low), (u, high), (v, high), (v, low))
                    ]
                    poly(q, "Powder", uv=uv, smooth=j != 0)
    for i in [0, n]:
        ring = edges[i] if i else edges[i][::-1]
        t = radians(angles[i])
        radial = V((sin(t), cos(t), 0))

        def unit(values):
            return [(a - min(values)) / (max(values) - min(values)) for a in values]

        us = unit([p.dot(radial) for p in ring])
        vs = unit([p.z for p in ring])
        poly(
            ring,
            "Tamped",
            uv=[panel(7 if row else 4, 0.063 + 0.874 * u, v) for u, v in zip(us, vs)],
            smooth=True,
        )


def drift(center, radii, height, n, seed, floor=False):
    rng = Random(seed)

    # Map by ring rather than height or plan projection. This keeps the granular
    # texture scale independent of how steeply the bank meets the ground.
    bank_uv = {}

    def arc(frac, z):
        ring = []
        for i in range(n):
            t = tau * i / n + 0.09 + rng.uniform(-0.11, 0.11)
            s = frac * rng.uniform(0.9, 1.07)
            ring.append(
                V(
                    (
                        center[0] + s * radii[0] * cos(t),
                        center[1] + s * radii[1] * sin(t),
                        z if z < 0 else z + rng.uniform(-0.035, 0.025),
                    )
                )
            )
            t_uv = tau * i / n + 0.09
            r = 0.474 * frac
            bank_uv[id(ring[-1])] = (0.5 + r * cos(t_uv), 0.25 + 0.5 * r * sin(t_uv))
        return ring

    def facet(q, soft=True):
        uv = [bank_uv.get(id(p), (0.5, 0.25)) for p in q]
        poly(q, "Powder", uv=uv, smooth=soft)

    base = arc(1, -0.012 if floor else -0.033)
    # Anchor the bank toes so a change of sampling density cannot move the wall.
    if not floor:
        tip = max(base, key=lambda p: abs(p.y))
        tip.y = -1.39354 if center[1] < 0 else 1.49604
    facet(base[::-1], False)
    peak = V((center[0] - 0.046, center[1] + 0.019, height))
    layers = [base]
    if not floor:
        if tier > 0:
            layers.append(arc(0.852, 0.268 * height))
        layers.append(arc(0.556, 0.743 * height))
    for i in range(n):
        j = (i + 1) % n
        for lo, hi in zip(layers, layers[1:]):
            facet([lo[i], lo[j], hi[j], hi[i]])
        facet([layers[-1][i], layers[-1][j], peak])


def fort():
    for row, angles in enumerate(SEAMS):
        course(row, angles)
    # Packed bed below the central floor and the two raised piles at the entrance and back.
    n = [6, 7, 8][tier]
    drift((-0.57, -1.016), (0.562, 0.433), 0.368, n, 841)
    drift((-0.19, 1.132), (0.604, 0.395), 0.328, n - int(tier == 2), 803)
    drift((0.0, 0.019), (1.246, 1.136), 0.071, [8, 9, 10][tier], 349, True)


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["018", "018-medium", "018-high"].index(key)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    fort()
    cap = int(SPEC["cap"] * (1 + tier * 0.5))
    count = sum(len(f) - 2 for f in faces)
    print("TRIS", key, count, "CAP", cap, flush=True)
    assert count <= cap
    lo = V(map(min, zip(*verts)))
    hi = V(map(max, zip(*verts)))
    points = [
        [
            float(SPEC["lo"][k] + (p[k] - lo[k]) * (SPEC["hi"][k] - SPEC["lo"][k]) / (hi[k] - lo[k]))
            for k in range(3)
        ]
        for p in verts
    ]
    response = op_create_mesh(
        dict(
            name="Alpine | Packed snow fort",
            vertices=points,
            faces=faces,
            uvs={"Packed snow": uvs},
            materials=[material(n) for n in names],
            materialIndices=mats,
            smooth=False,
        )
    )
    assert not response.get("zeroAreaFaces"), response
    ob = bpy.data.objects[response["name"]]
    me = ob.data
    for f, smooth in zip(me.polygons, shading):
        f.use_smooth = smooth
    me.update()
    op_clean_mesh(dict(object=ob.name, triangulate="ngons"))
    me.update()
    me.calc_loop_triangles()
    assert len(me.loop_triangles) == count and min(f.area for f in me.loop_triangles) > 0
    assert len(bpy.context.scene.objects) == 1 and all(
        img.packed_file for img in bpy.data.images if img.source == "FILE"
    )
    result = op_mesh_quality(dict(object=ob.name, gameReady=True))
    (TMP / (key + "-quality.json")).write_text(json.dumps(result, indent=1, default=str))
    for check in (
        "degenerateFaces",
        "looseVerts",
        "looseEdges",
        "boundaryEdges",
        "nonManifoldEdges",
        "doubledFaces",
        "windingFlippedEdges",
        "insideOutParts",
        "zeroLengthEdges",
    ):
        assert not result["checks"][check]["count"], check
    assert not result["checks"]["tangents"]["nearZeroVertexInstances"]
    assert not result["checks"]["uv"]["nearZeroUvAreaFaces"]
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
