"""Build the three packed 014 fence tiers via MifBlender. Run paint014.py first."""

from math import cos, sin, radians, tau
from mathutils import Vector as V
from pathlib import Path
from random import Random
import bpy, json, sys

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_mesh_quality, op_clean_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
TMP = Path("/home/siduck/ssd/tmp/fence_mif_014")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["014"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def material(name):
    m = bpy.data.materials.new("Snowbreak | " + name)
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = {"Zinc": 0.49, "Rime": 0.624, "Fir": 0.701}.get(name, 0.82)
    bs.inputs["Metallic"].default_value = 0.385 if name == "Zinc" else 0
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


def poly(points, m, axis=Z, uv=None, smooth=False):
    if uv is None:
        n = (points[1] - points[0]).cross(points[2] - points[0]).normalized()
        if abs(n.dot(axis)) > 0.999:
            axis = X if abs(n.x) < 0.95 else Y
        a = axis.cross(n).normalized()
        b = n.cross(a)
        su, sv = 0.37, 0.63
        uv = [(0.21 + p.dot(a) / su, 0.37 + p.dot(b) / sv) for p in points]
    faces.append([idx(p) for p in points])
    uvs.append(uv)
    mats.append(names.setdefault(m, len(names)))
    shading.append(smooth)


ANGLE = radians(13)
B = V((0, cos(ANGLE), -sin(ANGLE)))
UP = V((0, sin(ANGLE), cos(ANGLE)))
H = 0.13
SPAN = 1.00121


def run(z, offset=0):
    # Height is always world z; offset measures the signed distance along the normal to the fence.
    return V((0, z * UP.y / UP.z - 0.013 + offset / UP.z, z))


def timber(c0, c1, u, v, width, depth, cut, kind, strip, rough=False):
    w = width * 0.5
    d = depth * 0.5
    axis = (c1 - c0).normalized()
    rand = Random(691 + strip * 149)
    if cut == 0:
        profile = [(-w, -d), (w, -d), (w, d), (-w, d)]
    elif rough and not tier:
        profile = [(-w + cut, -d), (w - cut, -d), (w, -d + cut), (w, d), (-w, d), (-w, -d + cut)]
    else:
        profile = [
            (-w + cut, -d),
            (w - cut, -d),
            (w, -d + cut),
            (w, d - cut),
            (w - cut, d),
            (-w + cut, d),
            (-w, d - cut),
            (-w, -d + cut),
        ]

    def ring(c, tip):
        return [
            c + u * x + v * y + axis * (rand.uniform(-0.004, 0.004) if rough and tip else 0)
            for x, y in profile
        ]

    a = ring(c0, False)
    b = ring(c1, True)

    def uv(i, t, j):
        x, y = profile[i]
        front = abs(profile[i][0] - profile[j][0]) > abs(profile[i][1] - profile[j][1])
        f = x / width if front else y / depth
        if kind == "Cedar":
            return ((strip + 0.5 + 0.969 * f) / 15, 0.006 + 0.988 * t)
        channel = f
        return (t * 0.999 + 0.0005, (strip + 0.5 + 0.99 * channel) / 2)

    for i in range(len(profile)):
        j = (i + 1) % len(profile)
        poly([a[i], a[j], b[j], b[i]], kind, uv=[uv(i, 0, j), uv(j, 0, i), uv(j, 1, i), uv(i, 1, j)])
    enduv = [(0.5 + 0.96 * x / width, 0.5 + 0.96 * y / depth) for x, y in profile]
    poly(a[::-1], "Sawcut", uv=enduv[::-1])
    poly(b, "Sawcut", uv=enduv)


def head(p, d, r, n, depth, washer=False):
    # Circular washer, bevel and domed center of an iron coach bolt.
    u = X if abs(d.x) < 0.8 else B
    v = d.cross(u)

    def circle(z, rad):
        return [p + d * z + (u * cos(tau * k / n) + v * sin(tau * k / n)) * rad for k in range(n)]

    def radial(f):
        return [(0.5 + f * cos(tau * k / n), 0.5 + f * sin(tau * k / n)) for k in range(n)]

    if not washer:
        row = circle(-0.0007, r)
        coords = radial(0.484)
        for k in range(n):
            poly(
                [row[k - 1], row[k], p + d * depth],
                "Zinc",
                uv=[coords[k - 1], coords[k], (0.5, 0.5)],
                smooth=True,
            )
        return
    rings = [circle(-0.001, r), circle(0.004, r * 0.995)]
    if tier == 2:
        rings.append(circle(0.005, r * 0.636))
    for link, (a, b) in enumerate(zip(rings, rings[1:])):
        coords0 = radial(0.491 if not link else 0.47)
        coords1 = radial(0.47 if not link else 0.313)
        for k in range(n):
            poly(
                [a[k - 1], a[k], b[k], b[k - 1]],
                "Zinc",
                uv=[coords0[k - 1], coords0[k], coords1[k], coords1[k - 1]],
            )
    coords = radial(0.313 if tier == 2 else 0.495)
    for k in range(n):
        poly(
            [rings[-1][k - 1], rings[-1][k], p + d * depth],
            "Zinc",
            uv=[coords[k - 1], coords[k], (0.5, 0.5)],
            smooth=True,
        )


def snowstrip(rows):
    # Cross sections progress from the windward edge to the leeward lip.
    for a, b in zip(rows, rows[1:]):
        for k in range(len(a) - 1):
            i0 = k / (len(a) - 1)
            i1 = (k + 1) / (len(a) - 1)
            u0 = 0.41 + a[k].x / 0.637
            u1 = 0.41 + b[k].x / 0.637
            poly(
                [a[k], b[k], b[k + 1], a[k + 1]],
                "Rime",
                uv=[
                    (u0, 0.012 + 0.948 * i0),
                    (u1, 0.012 + 0.948 * i0),
                    (u1, 0.012 + 0.948 * i1),
                    (u0, 0.012 + 0.948 * i1),
                ],
                smooth=True,
            )
    for row in [rows[0], rows[-1][::-1]]:
        poly(row, "Rime", uv=[(0.5 + v.y, 0.44 + v.z * 0.279) for v in row])


def rime(z, seed):
    g = Random(seed)
    n = [9, 12, 17][tier]
    rows = []
    for i in range(n + 1):
        t = i / n
        end = i == 0 or i == n
        x0 = 1.974 * (t - 0.5) + (0 if end else g.uniform(-0.031, 0.031))
        c = run(z, -0.057) + X * x0 + UP * (H / 2)
        h = g.uniform(0.036, 0.056) * (0.39 if end else 1)
        if i % 6 == 4:
            h *= 0.765
        shape = [(-0.035, g.uniform(-0.009, -0.002)), (-0.021, 0.83 * h), (0.009, h), (0.039, -0.003)]
        if tier == 2:
            shape.insert(-1, (0.03, 0.71 * h))
        rows.append([c + B * y + UP * k for y, k in shape])
    snowstrip(rows)


def drift():
    # One drifting tongue wraps the slat bottoms. The crest is about 20 cm left of center.
    g = Random(61299)
    n = [10, 14, 17][tier]
    rows = []
    for i in range(n + 1):
        x = 1.908 * i / n - 0.954
        if i not in (0, n):
            x += g.uniform(-0.027, 0.027)
        rise = 1 - abs(x + 0.191) / (0.762 if x < -0.191 else 1.145)
        h = 0.017 + max(0, rise) ** 1.49 * 0.291 + g.uniform(-0.019, 0.019)
        h += 0.041 * max(0, 1 - ((abs(x) - 0.67) / 0.254) ** 2)
        h = max(h, 0.019)
        y = -0.105 - 0.485 * max(0, rise) + g.uniform(-0.014, 0.017)
        if i == round(0.4 * n):
            y = -0.59288
        y = max(-0.59288, y)
        rear = 0.069 + 0.063 * max(0, rise)
        section = [
            (y, -0.011),
            (0.675 * y, h * g.uniform(0.223, 0.386)),
            (0.32 * y, h * g.uniform(0.563, 0.719)),
            (-0.026 + 0.172 * h, h),
            (rear * 0.74, g.uniform(0.547, 0.752) * h),
            (rear, -0.009),
        ]
        if tier:
            section.insert(1, (0.864 * y, h * 0.112))
        if tier == 2:
            section.insert(3, (0.489 * y, h * 0.447))
        rows.append([V((x, b, k)) for b, k in section])
    snowstrip(rows)


def fence():
    tops = [1.503, 1.494, 1.506, 1.498, 1.516, 1.507, 1.52, 1.457, 1.469, 1.493, 1.479]
    for i, h in enumerate(tops):
        x = X * ((i - 5) * 0.152)
        timber(x + run(0.113), x + run(h), X, B, 0.092, 0.052, 0.0045, "Cedar", i, True)
    for i, s in enumerate([-1, 1]):
        x = X * (s * 0.93)
        timber(
            x + run(0.002, 0.034),
            x + run(1.609 - 0.018 * i, 0.034),
            X,
            B,
            0.126,
            0.12,
            0.009,
            "Cedar",
            11 + i,
        )
        foot = V((x.x, 0.655, -0.002))
        pivot = V((x.x, 0.369, 1.229))
        vec = (pivot - foot).normalized()
        across = vec.cross(X)
        timber(foot, pivot, X, across, 0.086, 0.088, 0.006 if tier else 0, "Cedar", 13 + i)
        # An exposed transverse hinge pin and an end washer secure each rear brace.
        head(pivot - vec * 0.064 + X * s * 0.043, X * s, 0.022, [5, 6, 8][tier], 0.012, tier > 0)
        head(pivot - vec * 0.065 + across * 0.044, across, 0.026, [6, 8, 10][tier], 0.016)
    for i, z in enumerate([0.62, 1.14]):
        c = run(z, -0.057)
        timber(c - X * SPAN, c + X * SPAN, B, UP, 0.065, H, 0.006 if tier else 0, "Fir", i)
        for s in [-1, 1]:
            head(c + X * s * 0.93 - B * 0.0325, -B, 0.025, [6, 8, 8][tier], 0.0165, True)
        for k in range(-5, 6):
            head(c + X * k * 0.152 - B * 0.0325, -B, 0.011, [4, 6, 8][tier], 0.009)
        rime(z, 420 + i * 1527)
    drift()


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["014", "014-medium", "014-high"].index(key)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    fence()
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
            name="Alpine | Snowbreak fence",
            vertices=points,
            faces=faces,
            uvs={"Grain and fasteners": uvs},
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
