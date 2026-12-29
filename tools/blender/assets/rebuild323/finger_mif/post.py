"""Four blank larch fingerboards on a chamfered post, staged through MifBlender. See run.sh."""

import sys, os, json
from pathlib import Path
from math import sin, cos, tau
import bpy
from mathutils import Vector as V

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
from MifBlender.ops_create import op_create_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
OUT.mkdir(exist_ok=True, parents=True)
D = Path(os.environ["TMPDIR"]) / "finger_mif"
SPEC = json.loads((OUT.parent / "spec.json").read_text())["015"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
SIGNS = (-1, 1)


def material(name):
    m = bpy.data.materials.new("Fingerpost | " + name)
    m.use_nodes = True
    t = m.node_tree
    img = t.nodes.new("ShaderNodeTexImage")
    img.location = (-420, 230)
    img.image = bpy.data.images.load(str(D / (name + ".jpg")))
    img.image.pack()
    bs = t.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.58 if name in ("Iron", "Enamel") else 0.83
    bs.inputs["Metallic"].default_value = 0.26 if name in ("Iron", "Enamel") else 0.0
    bs.inputs["Specular IOR Level"].default_value = 0.15
    t.links.new(img.outputs[0], bs.inputs["Base Color"])
    return m.name


def face(points, mat, along=Z, uv=None, normal=None, smooth=False):
    p = list(map(V, points))
    n = (p[1] - p[0]).cross(p[2] - p[0]).normalized()
    if uv is None:
        across = along.cross(n).normalized()
        if across.length < 0.1:
            across = (X if abs(n.x) < 0.8 else Y).cross(n).normalized()
        length = {"Larch": 0.7, "Snow": 0.48, "Enamel": 0.25, "Iron": 0.45}[mat]
        uv = [(0.49 + v.dot(across) / length, 0.75 + v.dot(n.cross(across)) / length) for v in p]
    if normal is not None and n.dot(normal) < 0:
        p.reverse()
        uv = list(reversed(uv))
    row = []
    for v in p:
        k = tuple(v)
        if k not in cache:
            cache[k] = len(vertices)
            vertices.append(v)
        row.append(cache[k])
    faces.append(row)
    slots.append(mats.setdefault(mat, len(mats)))
    corners.append(uv)
    flags.append(smooth)


def mast():
    # Only the ends of the post itself are hidden by snow and the cap.
    def beam(w, a, b, cut, mat, ends=True):
        ring = [(-w, -w), (w, -w), (w, w), (-w, w)]
        if cut:
            v = w - cut
            ring = [(-w, -v), (-v, -w), (v, -w), (w, -v), (w, v), (v, w), (-v, w), (-w, v)]
        base = [V((x, y, a)) for x, y in ring]
        top = [V((x, y, b)) for x, y in ring]
        for i in range(len(ring)):
            pts = [base[i - 1], base[i], top[i], top[i - 1]]
            if not ends:
                # Each broad face of the shaft follows a different vertical strip.
                f = (i // 2) * 0.25
                u0, u1 = (f + 0.01, f + 0.228) if i % 2 == 0 else (f + 0.228, f + 0.25)
                uv = [(u0, 0.112), (u1, 0.112), (u1, 0.995), (u0, 0.995)]
            elif mat == "Enamel":
                r = (base[i - 1] - base[i]).length / 0.194
                u0, u1 = (0.5 - r * 0.48, 0.5 + r * 0.48)
                uv = [(u0, 0.009), (u1, 0.009), (u1, 0.991), (u0, 0.991)]
            else:
                edge = 0.096 * (base[i - 1] - base[i]).length / 0.224
                uv = [(0.26, 0.005), (0.26, 0.005 + edge), (0.394, 0.005 + edge), (0.394, 0.005)]
            face(pts, mat, along=base[i] - base[i - 1], uv=uv)
        if ends:
            face(top, mat, normal=Z)
            face(base, mat, normal=-Z)

    beam(0.08, 0.116, 2.34, 0.012, "Larch", False)
    beam(0.098, 0.95, 1.07, 0.009 if tier else 0, "Enamel")
    beam(0.112, 2.325, 2.39, 0.009 if tier else 0, "Larch")


def drifts():
    def bank(n, profiles, peak, seed):
        layers = []
        for j, (rx, ry, z, jag) in enumerate(profiles):
            ring = []
            for k in range(n):
                a = tau * k / n
                noise = (
                    sin(3 * a + 0.8 * j) + 0.6 * cos(5 * a - seed) + 0.56 * sin(8 * a + 0.37 * j)
                )
                f = 1 + jag * 0.084 * noise
                h = z + jag * 0.021 * (sin(6 * a + seed + j) + 0.7 * cos(4 * a + 0.21 * j))
                pt = V((f * rx * cos(a), max(-0.494, min(0.501, f * ry * sin(a))), h))
                if layers:
                    # Avoid overturned facets at the fringes of the snow bank.
                    prev = layers[-1][k]
                    limit = 0.945 * prev.xy.length
                    if pt.xy.length > limit:
                        pt.xy = pt.xy.normalized() * limit
                if peak < 1 and j >= len(profiles)-2:
                    # Windswept shoulder, driven a little higher on the lee side.
                    pt.z += 0.027 * cos(a + 0.5) + 0.015 * sin(5*a - 1.3*j)
                ring.append(pt)
            if j == 0 and z == 0:
                for i, p in enumerate(ring):
                    p.y = (SPEC["hi"][1] if p.y > 0 else -SPEC["lo"][1]) * sin(tau * i / n)
                    p.z = 0
            layers.append(ring)
        for outer, inner in zip(layers, layers[1:]):
            for k in range(n):
                rim = [outer[k - 1], outer[k], inner[k], inner[k - 1]]
                # Keep the snow texture continuous as the slope changes.
                face(rim, "Snow", uv=[(0.5+p.x, 0.5+p.y) for p in rim], smooth=True)
        for k in range(n):
            crest = [layers[-1][k - 1], layers[-1][k], V((0, 0, peak))]
            face(crest, "Snow", uv=[(0.5+p.x, 0.5+p.y) for p in crest], smooth=True)

    shoulder = [(0.61, 0.5, 0, 1.10), (0.42, 0.376, 0.099, 1.6), (0.231, 0.24, 0.244, 1.39)]
    if tier == 2:
        shoulder.insert(1, (0.524, 0.445, 0.031, 1.05))
    bank([12, 12, 20][tier], shoulder, 0.306, 5)
    bank(
        [8, 12, 12][tier],
        [(0.113, 0.111, 2.385, 0.14), (0.079, 0.073, 2.431, 0.31)],
        SPEC["hi"][2],
        2,
    )


def bracket(u, v, z, s):
    # A bent iron strap against each face, with its inner tongue let into the
    # post and its outer end bolted through the blade. No hinge floats free.
    off = Z * z
    tangent = X * (1 if u.x > 0 else -1)
    n = Y * (1 if s * v.y > 0 else -1)
    # Pivot the inside bend where the arm leaves the post. On the
    # acute side this can happen before the timber's front corner.
    b = u.dot(n)
    a = u.dot(tangent)
    out_x = min(0.083, (a * 0.091 - 0.037) / b) if b > 0 else 0.083
    in_x = min(0.074, (a * 0.079 - 0.024) / b) if b > 0 else 0.074
    outside = [
        -0.019 * tangent + 0.091 * n,
        out_x * tangent + 0.091 * n,
        0.139 * u + 0.037 * v * s,
        0.218 * u + 0.037 * v * s,
    ]
    inside = [
        -0.019 * tangent + 0.079 * n,
        in_x * tangent + 0.079 * n,
        0.139 * u + 0.024 * v * s,
        0.218 * u + 0.024 * v * s,
    ]
    h = 0.031 * Z
    edges = [(a + off - h, a + off + h, b + off - h, b + off + h) for a, b in zip(outside, inside)]
    stops = (0.003, 0.35, 0.637, 0.997)
    for j, (a, b) in enumerate(zip(edges, edges[1:])):
        l, r = stops[j : j + 2]
        uv = [(l, 0.006), (r, 0.006), (r, 0.994), (l, 0.994)]
        target = outside[j] - inside[j] + outside[j + 1] - inside[j + 1]
        face([a[0], b[0], b[1], a[1]], "Iron", uv=uv, normal=target)
        if j == 1 and tier:
            face([a[2], b[2], b[3], a[3]], "Iron", normal=-target)
        for k in [0, 1]:
            face([a[k], b[k], b[k + 2], a[k + 2]], "Iron", normal=Z * (k * 2 - 1))
    for row, normal in [(edges[0], -tangent), (edges[-1], u)]:
        face([row[0], row[1], row[3], row[2]], "Iron", normal=normal)
    if tier == 2:
        c = off + u * 0.182 + v * s * 0.044
        n = 5
        ring = [
            c + 0.0135 * (u * cos((j + 0.5) * tau / n) + Z * sin((j + 0.5) * tau / n))
            for j in range(n)
        ]
        uv = [
            (0.833 + 0.047 * cos((j + 0.5) * tau / n), 0.5 + 0.152 * sin((j + 0.5) * tau / n))
            for j in range(n)
        ]
        face(ring, "Iron", uv=uv, normal=v * s)
        for j in range(n):
            a, b = ring[j - 1], ring[j]
            face([a, b, b - 0.008 * v * s, a - 0.008 * v * s], "Iron", normal=(a + b) * 0.5 - c)


def arms():
    for idx, (z, angle, h, end) in enumerate(
        [
            (2.16, 162, 0.20, 0.76),
            (1.903, -18, 0.20, 0.76),
            (1.57, -140, 0.2, 0.74),
            (1.316, 42, 0.18, 0.72),
        ]
    ):
        a = angle * tau / 360
        u = V((cos(a), sin(a), 0))
        v = Z.cross(u)
        if idx < 2:
            end = (SPEC["hi"][0] - (0.021 if tier else 0.025) * abs(v.x)) / abs(u.x)
        start = 0.068
        clip = 0.084
        profile = [(start, 0), (end, 0), (end, h - clip), (end - clip, h), (start, h)]

        def point(r, d, t):
            return u * r + v * d + Z * (z - h * 0.5 + t)

        outer = []
        bevel = 0.004 if tier else 0
        for s in SIGNS:
            edge = [point(r, s * (0.025 - bevel), t) for r, t in profile]
            outer.append(edge)
            inner = [
                (start + bevel, bevel),
                (end - bevel, bevel),
                (end - bevel, h - clip - 0.414 * bevel),
                (end - clip - 0.414 * bevel, h - bevel),
                (start + bevel, h - bevel),
            ]
            panel = [point(r, 0.025 * s, t) for r, t in inner]
            # Wire the four-by-two atlas to an independent blank face on each side.
            uv = [
                (
                    (int(s > 0) + 0.005 + 0.99 * (r - start) / (end - start)) * 0.5,
                    (3 - idx + 0.01 + 0.98 * t / h) * 0.25,
                )
                for r, t in inner
            ]
            face(panel, "Whitewash", uv=uv, normal=s * v)
            if bevel:
                for k in range(5):
                    face([edge[k - 1], edge[k], panel[k], panel[k - 1]], "Larch", u, normal=s * v)
            bracket(u, v, z, s)
        for k in range(5):
            dr, dt = profile[k][0] - profile[k - 1][0], profile[k][1] - profile[k - 1][1]
            p, q = outer
            face([p[k - 1], q[k - 1], q[k], p[k]], "Larch", u, normal=dt * u - dr * Z)
        # Low rolling wind lip. The final clump droops down the clipped end.
        n = [3, 5, 6][tier]
        cross = []
        for k in range(n + 1):
            f = k / n
            r = 0.092 + f * (end - clip - 0.079)
            depth = 0.031 + 0.004 * sin(k * 1.8 + idx)
            crown = 0.026 + 0.007 * cos(3 * k + 0.48 * idx)
            if k == n:
                crown = 0.009
            if k == 0:
                crown = 0.014
            outline = [(-depth, -0.005), (0.002, crown), (depth, -0.005)]
            if tier:
                outline = [
                    (-depth, -0.005),
                    (-depth * 0.56, crown * 0.88),
                    (depth * 0.5, crown),
                    (depth, -0.005),
                ]
            cross.append([point(r, d, h + t - (0.01 if k == n else 0)) for d, t in outline])
        for p, q in zip(cross, cross[1:]):
            for j in range(1, len(p)):
                face([p[j - 1], q[j - 1], q[j], p[j]], "Snow", smooth=True)
        for row, s in zip([cross[0], cross[-1]], SIGNS):
            face(row, "Snow", normal=s * u, smooth=True)


def build(name):
    global tier, vertices, cache, faces, slots, mats, corners, flags
    tier = ["015", "015-medium", "015-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    vertices = []
    cache = {}
    faces = []
    slots = []
    mats = {}
    corners = []
    flags = []
    for fn in (mast, arms, drifts):
        fn()
        print(fn.__name__, sum(len(f) - 2 for f in faces))
    count = sum(len(f) - 2 for f in faces)
    assert count <= SPEC["cap"] * (2 + tier) // 2, count
    lo = V(list(map(min, zip(*vertices))))
    hi = V(list(map(max, zip(*vertices))))
    print(name, lo, hi, count)
    assert (lo - V(SPEC["lo"])).length < 0.0001 and (hi - V(SPEC["hi"])).length < 0.0001
    pts = [list(v) for v in vertices]
    result = op_create_mesh(
        dict(
            name="Larch fingerpost",
            vertices=pts,
            faces=faces,
            uvs={"Woodlot": corners},
            materials=[material(key) for key in mats],
            materialIndices=slots,
            smooth=flags,
        )
    )
    assert not result.get("zeroAreaFaces"), result
    ob = bpy.data.objects[result["name"]]
    mesh = ob.data
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) == count
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (name + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (name + ".glb")),
        export_format="GLB",
        export_image_format="AUTO",
        export_yup=True,
        export_animations=False,
    )


for arg in sys.argv[sys.argv.index("--") + 1 :]:
    build(arg)
