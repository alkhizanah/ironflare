"""One open Alpine firewood bay, staged through MifBlender. See run.sh."""

import sys, os, random, json
from pathlib import Path
from math import sin, cos, tau
import bpy
from mathutils import Vector as V

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
from MifBlender.ops_create import op_create_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
OUT.mkdir(exist_ok=True, parents=True)
D = Path(os.environ["TMPDIR"]) / "cordwood_mif"
SPEC = json.loads((OUT.parent / "spec.json").read_text())["012"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
SIGNS = (-1, 1)


def material(name):
    m = bpy.data.materials.new("Rack | " + name)
    m.use_nodes = True
    t = m.node_tree
    img = t.nodes.new("ShaderNodeTexImage")
    img.location = (-420, 230)
    img.image = bpy.data.images.load(str(D / (name + ".jpg")))
    img.image.pack()
    bs = t.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.58 if name == "Tie" else 0.83
    bs.inputs["Metallic"].default_value = 0.26 if name == "Tie" else 0.0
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
        length = {"Fir": 1.134, "Bark": 0.62, "Rime": 0.58, "Tie": 1.82}[mat]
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


def timber(a, b, w, d, material="Fir", bevel=0):
    a, b = V(a), V(b)
    t = (b - a).normalized()
    i = Y.cross(t).normalized() if abs(t.z) > 0.99 else Z.cross(t).normalized()
    j = t.cross(i)
    u, v = w / 2, d / 2
    corners = [(-u, -v), (u, -v), (u, v), (-u, v)]
    c = bevel
    if c:
        corners = [
            (-u + c, -v),
            (u - c, -v),
            (u, -v + c),
            (u, v - c),
            (u - c, v),
            (-u + c, v),
            (-u, v - c),
            (-u, -v + c),
        ]
    lo = [a + i * x + j * y for x, y in corners]
    hi = [b + i * x + j * y for x, y in corners]
    for k in range(len(lo)):
        # A complete board always stays within one UV strip, from foot to head.
        bias = (
            0.056
            if 0.8 < t.z < 0.99
            else 0.55 + 0.295 * sin(a.x * 13 + a.y * 17 + a.z * 11 + k * 7)
        )
        half = (lo[k] - lo[k - 1]).length * 0.49
        h = min(0.994, 0.021 + (b - a).length / 1.03)
        face(
            [lo[k - 1], lo[k], hi[k], hi[k - 1]],
            material,
            t,
            uv=[(bias - half, 0.012), (bias + half, 0.012), (bias + half, h), (bias - half, h)],
        )
    return hi


def stack():
    # Hand-sorted widths and crown heights. Alternate inset and proud bearing
    # stations. The rear cut is independently offset from the one at the front.
    widths = [
        [19, 22, 17, 18, 22, 20, 16, 19, 20],
        [19, 18, 16, 22, 19, 18, 20, 20],
        [20, 18, 21, 17, 22, 18, 16, 21, 20],
        [22, 19, 20, 17, 15, 18, 19, 22],
    ]
    rng = random.Random(129)
    for j, row in enumerate(widths):
        span = [1.722, 1.606, 1.727, 1.645][j]
        x0 = -span / 2 + (0 if j % 2 == 0 else [-0.006, 0.009][j // 2])
        for i, w in enumerate(row):
            idx = [0, 9, 17, 26][j] + i
            d = w * span / sum(row)
            x = x0 + d / 2
            x0 += d
            rz = 0.097 + (d - 0.191) * 0.225 + rng.uniform(-0.006, 0.008)
            z = [0.133 + rz, 0.399, 0.568, 0.731][j] + (
                [0, 0.008, 0.011, 0.013][j] * rng.uniform(-1, 1)
            )
            if j == 3 and i == 4:
                # The narrow crown round nests on a wider cut and reaches the lid.
                rz = 0.089
                z = 0.735
            if j == 2 and i == 4:
                rz = 0.094
            if j == 3:
                rz = min(rz + 0.004, 0.845 - z)
            phase = rng.uniform(0, tau)
            pitch = rng.uniform(-0.055, 0.055)
            skew = rng.uniform(-0.142, 0.142)
            flip = (i + j) % 2
            y0 = [-0.264, -0.196][flip] + rng.uniform(-0.027, 0.018)
            y1 = [0.171, 0.234][flip] + rng.uniform(-0.014, 0.021)
            if idx == 6:
                y0 = -0.299
            if idx == 22:
                y1 = 0.265
            n = [5, 7, 9][tier] - int(
                (tier == 1 and (idx % 2 == 1 or (idx % 6 == 0 and idx not in (0, 6))))
                or (tier == 2 and idx % 3 == 1 and idx not in (4, 22, 28))
            )
            radius = [1.202, 1.142, 1.105][tier]

            # An off-axis, non-circular cut. Keep the same seed and position at every tier.
            def pos(k, back):
                ang = k * tau / n + phase
                f = radius * (1 + 0.022 * sin(ang * 3 + idx) + 0.013 * cos(ang * 4 + 2 * idx))
                dx, dz = f * d * 0.5 * cos(ang), f * rz * sin(ang)
                y = (y1 if back else y0) + pitch * dx + skew * dz * (1 if back else -0.64)
                axis = 1 if back else -1
                tilt = axis * 0.013 * sin(idx * 1.72 + 1)
                slide = axis * 0.016 * cos(idx * 1.15 + 0.5)
                # Flatten the few contact patches where a proud round seats on
                # the bearers or presses up against the underside of the cover.
                z1 = z + dz + tilt
                if j == 0:
                    z1 = max(0.132, z1)
                if j == 3:
                    # Let the rear cuts rise with the pitched cover. The crown
                    # rests on the third course and the underside clips the top.
                    z1 = min(0.849 + 0.13 * y, z1 + (0.014 + 0.110 * y) * max(0, dz / rz))
                return V((x + dx + slide, y, z1))

            rings = [[pos(k, s) for k in range(n)] for s in [False, True]]
            for back, ring in enumerate(rings):
                col = idx % 6
                atlas_y = 5 - idx // 6
                factor = (0.483, 0.454, 0.442)[tier]
                uv = [
                    (
                        (col + 0.50 + factor * cos(k * tau / n + phase + back * 0.115)) / 6,
                        (atlas_y + 0.50 + factor * sin(k * tau / n + phase + back * 0.115)) / 6,
                    )
                    for k in range(n)
                ]
                face(ring, "Rounds", uv=uv, normal=Y if back else -Y)
            for k in range(n):
                a, b = rings
                offset = idx * 0.313
                v0, v1 = 0.012 + 0.017 * sin(idx * 3.82) ** 2, 0.977 + 0.017 * cos(idx * 2.31) ** 2
                l = offset + (k - 1) / n
                r = offset + k / n
                face(
                    [a[k - 1], b[k - 1], b[k], a[k]],
                    "Bark",
                    uv=[(l, v0), (l, v1), (r, v1), (r, v0)],
                    smooth=True,
                )


def frame():
    for s in SIGNS:
        x = 0.912 * s
        for f in SIGNS:
            y = f * 0.207
            z = 0.902 if f < 0 else 1.000
            c = V((x, y, z))
            post = timber((x, y, 0.02), c, 0.113, 0.11, bevel=0.012 if tier else 0)
            rims = [
                c + (p - c) * 0.66 + Z * (0.030 + 0.005 * cos(k + s + f))
                for k, p in enumerate(post)
            ]
            for k in range(len(post)):
                face([post[k - 1], post[k], rims[k], rims[k - 1]], "Rime", smooth=True)
            if tier:
                for k in range(len(post)):
                    face([rims[k - 1], rims[k], c + Z * 0.040], "Rime", smooth=True)
            else:
                face(rims, "Rime", smooth=True)
        # Side rails sit below the logs. Diagonals run low front to high rear.
        timber((x, -0.162, 0.105), (x, 0.162, 0.105), 0.096, 0.108)
        timber((x, -0.167, 0.161), (x, 0.167, 0.881), 0.093, 0.083, bevel=0.009 if tier == 2 else 0)
        # Narrow iron through-tie. The washers are baked on the low plate and
        # bosses stand proud on higher tiers.
        start, end = -0.248, 0.248
        z = 0.53
        p = [
            V((s * 0.979, y, h))
            for y, h in [(start, z - 0.039), (end, z - 0.039), (end, z + 0.039), (start, z + 0.039)]
        ]
        q = [v - s * X * 0.024 for v in p]
        face(
            p,
            "Tie",
            uv=[(0.002, 0.002), (0.998, 0.002), (0.998, 0.998), (0.002, 0.998)],
            normal=s * X,
        )
        if tier:
            face(
                q,
                "Tie",
                uv=[(0.002, 0.002), (0.998, 0.002), (0.998, 0.998), (0.002, 0.998)],
                normal=-s * X,
            )
        for k in range(4):
            face(
                [p[k - 1], q[k - 1], q[k], p[k]],
                "Tie",
                Y,
                normal=(p[k] + p[k - 1]) * 0.5 - V((s * 0.979, 0, z)),
            )
        if tier:
            for f in SIGNS:
                u = 0.5 + f * 0.409
                n = 6
                c = V((s * 0.984, f * 0.203, z))
                ring = [c + 0.017 * (Y * cos(i * tau / n) + Z * sin(i * tau / n)) for i in range(n)]
                uv = [
                    (u + 0.025 * cos(i * tau / n), 0.5 + 0.154 * sin(i * tau / n)) for i in range(n)
                ]
                face(ring, "Tie", uv=uv, normal=s * X)
                for k in range(n):
                    face(
                        [
                            ring[k - 1],
                            ring[k],
                            ring[k] - X * s * 0.006,
                            ring[k - 1] - X * s * 0.006,
                        ],
                        "Tie",
                        normal=(ring[k - 1] + ring[k]) * 0.5 - c,
                    )
    for y in (-0.163, 0.163):
        timber((-0.871, y, 0.093), (0.871, y, 0.093), 0.091, 0.082)


def roof():
    # Continuous, sloped top and rounded powder overhang. The dark cover spans both frames.
    def z(y):
        return 0.895 + 0.13 * y

    r = [
        V((x, y, z(y))) for x, y in [(-0.894, -0.25), (0.894, -0.25), (0.894, 0.25), (-0.894, 0.25)]
    ]
    face([q - Z * 0.046 for q in r], "Fir", X, normal=-Z)
    for i in range(4):
        face([r[i - 1], r[i - 1] - 0.046 * Z, r[i] - 0.046 * Z, r[i]], "Fir", X)
    n = (2, 4, 6)[tier]
    cols = []
    for i in range(n + 1):
        x = -0.893 + 1.786 * i / n
        pts = []
        for j, (y, h) in enumerate(
            [
                (-0.255, -0.005),
                (-0.249, 0.029),
                (-0.213, 0.05),
                (0.215, 0.048),
                (0.257, 0.023),
                (0.251, -0.004),
            ]
        ):
            dy = 0.005 * cos(i * 3.63 + j * 0.69)
            pts.append(V((x, y + dy, z(y) + h + 0.010 * sin(12 * x + 2 * j))))
        cols.append(pts)
    for a, b in zip(cols, cols[1:]):
        for k in range(len(a) - 1):
            face([a[k], b[k], b[k + 1], a[k + 1]], "Rime", X, smooth=True)
    for s, row in zip(SIGNS, [cols[0], cols[-1]]):
        face(row, "Rime", X, normal=s * X, smooth=True)


def build(name):
    global tier, vertices, cache, faces, slots, mats, corners, flags
    tier = ["012", "012-medium", "012-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    vertices = []
    cache = {}
    faces = []
    slots = []
    mats = {}
    corners = []
    flags = []
    for fn in (stack, frame, roof):
        fn()
        print(fn.__name__, sum(len(f) - 2 for f in faces))
    count = sum(len(f) - 2 for f in faces)
    assert count <= SPEC["cap"] * (2 + tier) // 2, count
    lo = V(list(map(min, zip(*vertices))))
    hi = V(list(map(max, zip(*vertices))))
    print(name, lo, hi, count)
    pts = [
        [
            SPEC["lo"][i] + (v[i] - lo[i]) * (SPEC["hi"][i] - SPEC["lo"][i]) / (hi[i] - lo[i])
            for i in range(3)
        ]
        for v in vertices
    ]
    result = op_create_mesh(
        dict(
            name="Cordwood rack",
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
