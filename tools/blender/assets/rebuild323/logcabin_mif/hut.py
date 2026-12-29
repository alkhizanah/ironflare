"""Corner-jointed pine cabin, staged through MifBlender. See run.sh."""

import sys, os, json
from pathlib import Path
from math import sin, cos, tau
import bpy
from mathutils import Vector as V

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
from MifBlender.ops_create import op_create_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
OUT.mkdir(exist_ok=True, parents=True)
D = Path(os.environ["TMPDIR"]) / "logcabin_mif"
SPEC = json.loads((OUT.parent / "spec.json").read_text())["020"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
SIGNS = (-1, 1)


def material(name):
    m = bpy.data.materials.new("Log cabin | " + name)
    m.use_nodes = True
    t = m.node_tree
    img = t.nodes.new("ShaderNodeTexImage")
    img.location = (-420, 230)
    img.image = bpy.data.images.load(str(D / (name + ".jpg")))
    img.image.pack()
    bs = t.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.58 if name in ("Iron", "Glass") else 0.83
    bs.inputs["Metallic"].default_value = 0.26 if name in ("Iron", "Glass") else 0.0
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
        length = {"Snow": 4.5, "Iron": 1.15, "Stone": 3.9, "Joinery": 2.55, "Pine": 5.84}.get(
            mat, 2.0
        )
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


def beam(a, b, width, depth, normal, mat="Joinery", caps=True, bevel=False, hide_back=False):
    tangent = (b - a).normalized()
    i = normal.cross(tangent).normalized()
    j = tangent.cross(i)
    x, y = width / 2, depth / 2
    shape = [(-x, -y), (x, -y), (x, y), (-x, y)]
    if bevel:
        c = min(0.019, x * 0.28, y * 0.27)
        shape = [(-x, -y), (x, -y), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c)]
    low = [a + r * i + d * j for r, d in shape]
    high = [b + r * i + d * j for r, d in shape]
    for k in range(len(shape)):
        if k == 1 and hide_back:
            continue
        bias = 0.48 + 0.28 * sin(a.x * 31 + a.y * 7 + a.z * 12 + k * 8.7)
        step = min(0.18, (low[k - 1] - low[k]).length / 5.9)
        length = min(0.972, (b - a).length / 3.6)
        uv = [
            (0.013, bias - step),
            (0.013, bias + step),
            (0.013 + length, bias + step),
            (0.013 + length, bias - step),
        ]
        face([low[k - 1], low[k], high[k], high[k - 1]], mat, uv=uv)
    if caps:
        face(low, mat, normal=-tangent)
        face(high, mat, normal=tangent)


def rounds(ring, normal, index, angle):
    u = index % 6
    v = 5 - ((index // 6) % 6)
    uv = [
        (
            (u + 0.5 + 0.486 * cos(a + index * 1.904)) / 6,
            (v + 0.5 + 0.486 * sin(a + index * 1.904)) / 6,
        )
        for a in angle
    ]
    face(ring, "Rounds", uv=uv, normal=normal)


def walls():
    # Pair the sill and cross courses at half-pitch. Each outside tail has its
    # own overrun, saw plane and pith. Short tails sit back beneath the next course.
    for k, (u, v, hw, hd) in enumerate(
        [(X, -Y, 2.8, 3.42), (X, Y, 2.8, 3.42), (Y, X, 3.42, 2.8), (Y, -X, 3.42, 2.8)]
    ):
        # A dark infill behind the logs closes minute checks between courses.
        center = v * (hd - 0.093)
        face(
            [center + u * r + Z * h for r, h in [(-hw, 0.03), (hw, 0.03), (hw, 3.44), (-hw, 3.44)]],
            "Pine",
            u,
            normal=v,
        )
        for j in range(7):
            idx = 7 * k + j
            z = (0.446 if k < 2 else 0.225) + j * 0.445
            r = 0.254 + 0.009 * sin(idx * 9.62)
            hz = 0.245 + 0.008 * cos(idx * 3.81)
            # Four to eight facets on the exposed face, fewer inside the wall.
            outer = (4, 6, 8)[tier]
            inner = (3, 3, 4)[tier]
            angles = [tau * (-0.25 + 0.5 * i / outer) for i in range(outer)] + [
                tau * (0.25 + 0.5 * i / inner) for i in range(inner)
            ]
            end = []
            for sign in SIGNS:
                long = (j + k + (sign > 0)) % 2
                tail = 0.295 + 0.293 * long + 0.027 * sin(idx * 5.61 + sign)
                end.append(sign * (hw + tail))
            intervals = [end]
            opening = None
            if k == 0 and j < 5:
                opening = (-0.774, 0.774)
            if k == 1 and 2 <= j <= 4:
                opening = (-0.756, 0.756)
            if k == 2 and 2 <= j <= 5:
                opening = (-1.637, -0.043)
            if opening:
                intervals = [(end[0], opening[0]), (opening[1], end[1])]
            for a, b in intervals:

                def section(q):
                    bend = 0.014 * sin(idx * 2.37 + q)
                    pts = []
                    for angle in angles:
                        f = 1 + 0.038 * cos(3 * angle + idx) + 0.018 * sin(angle * 2 - idx)
                        d = 0.032 * sin(1.81 * idx + q) + r * (
                            1 + 0.069 * sin(2.78 * idx + q)
                        ) * f * cos(angle)
                        t = hz * (1 + 0.037 * cos(1.64 * idx + q)) * f * sin(angle)
                        run = q + (0.055 * t + 0.027 * d) * sin(idx * 3.4 + q) if q in end else q
                        pts.append(v * (hd + d) + u * run + Z * (z + t + bend))
                    return pts

                p, q = section(a), section(b)
                if a == end[0]:
                    rounds(p, -u, idx * 2, angles)
                if b == end[1]:
                    rounds(q, u, idx * 2 + 1, angles)
                anchor = 0.25 + 0.405 * ((idx * 0.679) % 1)
                for i, t in enumerate(angles):
                    prev = angles[i - 1] if i else angles[-1] - tau
                    m = (t + prev) * 0.5
                    v1, v2 = anchor + prev * 0.069, anchor + t * 0.069
                    u1, u2 = 0.5 + a / 8.18, 0.5 + b / 8.18
                    if idx % 2:
                        u1, u2 = 1 - u1, 1 - u2
                    uv = [(u1, v1), (u2, v1), (u2, v2), (u1, v2)]
                    face(
                        [p[i - 1], q[i - 1], q[i], p[i]],
                        "Pine",
                        uv=uv,
                        normal=v * cos(m) + Z * sin(m),
                        smooth=True,
                    )
        if k >= 2:
            beam(
                -u * 3.51 + v * 2.80 + Z * 3.24,
                u * 3.51 + v * 2.8 + Z * 3.24,
                0.36,
                0.37,
                v,
                "Pine",
            )


def gables():
    for s in SIGNS:
        d = 3.36 * Y * s
        face(
            [d + X * x + Z * z for x, z in [(-3.03, 3.31), (3.03, 3.31), (0, 6.37)]],
            "Boards",
            uv=[(0, 0.995), (0, 0.005), (0.998, 0.5)],
            normal=Y * s,
        )
        beam(
            -X * 2.98 + d + Y * s * 0.1 + Z * 3.431,
            X * 2.98 + d + Y * s * 0.1 + Z * 3.431,
            0.311,
            0.355,
            Y * s,
            "Pine",
            bevel=tier > 0,
        )
        # Short round purlin tails disappear into the soffit at their top.
        for i, x in enumerate([-2.88, -2.07, -0.797, 0, 0.797, 2.07, 2.88]):
            n = (4, 5, 8)[tier]
            a = [tau * (-0.625 + j * 0.75 / n) for j in range(n + 1)]
            c = Z * (6.197 - 0.975 * abs(x)) + X * x
            offsets = [(0.147 * X * cos(t) + 0.148 * Z * sin(t)) for t in a]
            p = [c + o + Y * s * 3.24 for o in offsets]
            q = [c + o + Y * s * (4.087 + 0.023 * sin(i * 9.6)) for o in offsets]
            for k in range(1, n + 1):
                face(
                    [p[k - 1], p[k], q[k], q[k - 1]],
                    "Pine",
                    Y,
                    normal=offsets[k] + offsets[k - 1],
                    smooth=True,
                )
            rounds(q, s * Y, i + 3, a)


def openings():
    for u, n, depth, pos, width, z0, z1 in [
        (X, -Y, 3.42, 0, 1.34, 0.14, 2.426),
        (X, Y, 3.42, 0, 1.30, 1.36, 2.46),
        (Y, X, 2.8, -0.84, 1.40, 1.30, 2.42),
    ]:
        o = n * depth + u * pos
        door = n.y < 0
        hw = width / 2

        def at(x, z, d=0.227):
            return o + u * x + Z * z + n * d

        def board(a, b, w, d=0.28, mat="Joinery", caps=True, bev=False):
            beam(a, b, w, d, n, mat, caps, bev and tier > 0, hide_back=True)

        limit = 0.24 if door else 0.194
        corners = [(-hw, z0), (hw, z0), (hw, z1), (-hw, z1)]
        face(
            [at(r, t, 0.143) for r, t in corners],
            "Door" if door else "Glass",
            uv=[(0.007, 0.006), (0.007, 0.994), (0.993, 0.994), (0.993, 0.006)]
            if door
            else [(0.005, 0.005), (0.995, 0.005), (0.995, 0.995), (0.005, 0.995)],
            normal=n,
        )
        for s in SIGNS:
            board(
                at(s * (hw + 0.086), z0 - 0.032),
                at(s * (hw + 0.086), z1 + 0.037),
                0.19,
                0.405,
                caps=tier > 0,
                bev=True,
            )
        board(at(-hw - 0.31, z1 + limit / 2), at(hw + 0.31, z1 + limit / 2), limit, 0.46, bev=True)
        if not door:
            board(at(-hw - 0.28, z0 - 0.105), at(hw + 0.28, z0 - 0.105), 0.24, 0.49, bev=True)
            board(at(0, z0, 0.215), at(0, z1, 0.215), 0.079, 0.126, caps=False)
            board(
                at(-hw, (z1 + z0) / 2, 0.206),
                at(hw, (z1 + z0) / 2, 0.206),
                0.078,
                0.102,
                caps=False,
            )
            if pos != 0:
                board(at(-hw - 0.11, 1.01, 0.07), at(hw + 0.11, 1.01, 0.07), 0.28, 0.205, "Pine")
            continue
        # A worn stone threshold carries the full depth of the door jambs.
        board(at(-0.93, 0.088, 0.293), at(0.93, 0.088, 0.293), 0.173, 0.474, "Stone")

        def stud(x, z, d, r):
            if not tier:
                return
            n = 5 if tier == 1 else 6
            c = at(x, z, d)
            rim = [c + r * (u * cos(tau * i / n) + Z * sin(tau * i / n)) for i in range(n)]
            uv = [
                (0.06 + 0.043 * cos(tau * i / n), 0.94 + 0.041 * sin(tau * i / n)) for i in range(n)
            ]
            face(rim, "Iron", uv=uv, normal=-Y)
            for i in range(n):
                a, b = rim[i - 1], rim[i]
                face([a, b, b + Y * 0.026, a + Y * 0.026], "Iron", normal=(a + b) * 0.5 - c)

        # A proper pair of long strap hinges and hand-forged latch on the right.
        for z in (0.619, 1.988):
            board(at(-0.652, z, 0.223), at(0.626, z, 0.223), 0.127, 0.142, bev=True)
            board(at(-0.743, z, 0.32), at(-0.29, z, 0.32), 0.069, 0.058, "Iron")
            for pin in (-0.55, -0.346):
                stud(pin, z, 0.367, 0.0177)
            if tier:
                board(
                    at(-0.69, z - 0.115, 0.365), at(-0.69, z + 0.115, 0.365), 0.069, 0.063, "Iron"
                )
        board(at(0.52, 1.152, 0.18), at(0.52, 1.517, 0.18), 0.133, 0.066, "Iron")
        board(at(0.26, 1.366, 0.246), at(0.562, 1.366, 0.246), 0.06, 0.102, "Iron")
        stud(0.52, 1.366, 0.313, 0.03)


def roof():
    for s in SIGNS:
        e = X * s

        def at(r, y, h=0):
            return r * e + Y * y + Z * (6.302 - r * 0.976 + h)

        down = (e - Z * 0.976).normalized()
        # Underboards and deep fascia with a second folded zinc shadow line.
        face(
            [at(0, -4.19), at(3.583, -4.19), at(3.583, 4.19), at(0, 4.19)], "Pine", down, normal=-Z
        )
        for f in SIGNS:
            beam(
                at(-0.012, 4.196 * f, 0.117),
                at(3.64, 4.196 * f, 0.117),
                0.215,
                0.156,
                Y * f,
                "Joinery",
                bevel=tier > 0,
            )
            if tier:
                beam(
                    at(0.002, 4.251 * f, 0.241),
                    at(3.696, 4.251 * f, 0.241),
                    0.061,
                    0.076,
                    Y * f,
                    "Iron",
                )
        beam(at(3.574, -4.212, 0.142), at(3.574, 4.212, 0.142), 0.225, 0.154, e, "Pine")
        beam(at(3.658, -4.234, 0.23), at(3.658, 4.234, 0.23), 0.095, 0.127, e, "Iron")
        for i in range((4, 7, 13)[tier]):
            y = -4.08 + 8.1 * (i / (3, 6, 12)[tier]) + 0.103 * sin(i * 7.13 + s)
            tip = at(3.69, y, 0.16 - 0.483 * (0.48 + 0.47 * cos(i * 4 + s)))
            r = 0.024 + 0.028 * sin(12 * i + 1) ** 2
            ring = [
                at(3.655 + 0.81 * r * cos(k * tau / 3), y + r * sin(k * tau / 3), 0.21)
                for k in range(3)
            ]
            for k in range(3):
                face(
                    [ring[k - 1], ring[k], tip],
                    "Rime",
                    uv=[(0.01, 0.99), (0.94, 0.99), (0.49, 0.007)],
                    normal=(ring[k - 1] + ring[k]) * 0.5 - at(3.655, y, 0.21),
                    smooth=True,
                )
    # One continuous blanket of settled snow rolling over the ridge, with
    # independent wind-ripples, flared drip edge and rounded gable ends.
    L = SPEC["hi"][1]
    W = SPEC["hi"][0]
    top = SPEC["hi"][2]
    half = [(0.280, 6.88), (3.57, 3.587), (W, 3.363), (3.658, 2.98)]
    if tier:
        half.insert(1, (1.93, 5.221))
    if tier == 2:
        half.insert(-1, (3.715, 3.14))
    section = [(-x, z) for x, z in reversed(half)] + [(0, top)] + half
    # UV distance follows the sloping surface all the way around the eave,
    # keeping the vertical part of the snow lip free of smeared texels.
    arc_length = [0.0]
    for a, b in zip(section, section[1:]):
        arc_length.append(arc_length[-1] + ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5)
    vmap = [0.014 + 0.972 * d / arc_length[-1] for d in arc_length]
    n = (3, 5, 9)[tier]
    rows = []
    for j in range(n + 1):
        row = []
        for i, (x, z) in enumerate(section):
            edge = abs(x) > 3.55
            z1 = z - 0.06 * (j in [0, n]) + 0.073 * sin(i * 6.47 + 2.27 * j)
            if abs(x) < 0.3:
                z1 = 6.864 + 0.025 * sin(1.8 * j)
            if x == 0:
                z1 = top - (0 if j == 1 else 0.025 * (1 + cos(2.5 * j)))
            y = -L + 2 * L * j / n
            if j in [0, n]:
                y *= 0.989 - 0.003 * (1 + sin(4.1 * i))
            if abs(x) < 0.3 and j in [0, n]:
                y = 4.245 * (-1 if j == 0 else 1)
            x1 = x
            if edge and abs(x) == W and j != 1:
                x1 *= 1 - 0.005 * (1 + cos(4 * j + i))
            row.append(V((x1, y, z1)))
        rows.append(row)
    for p, q in zip(rows, rows[1:]):
        for k in range(1, len(section)):
            pts = [p[k - 1], p[k], q[k], q[k - 1]]
            face(
                pts,
                "Snow",
                uv=[(0.5 + 0.484 * a.y / L, vmap[i]) for a, i in zip(pts, (k - 1, k, k, k - 1))],
                smooth=True,
            )
    for s, row in zip(SIGNS, [rows[0], rows[-1]]):
        for d in SIGNS:
            mid = len(section) // 2
            arc = [row[mid + d * k] for k in range(mid + 1)]
            face(arc + [V((0, 4.218 * s, 6.43))], "Snow", normal=Y * s, smooth=True)
    beam(Z * 6.648 - Y * L, Z * 6.648 + Y * L, 0.53, 0.213, Z, "Pine", bevel=tier > 0)


def ground():
    # Retain the buried foundation for placement on terrain. Keep the visible
    # surface of the stonework just above grade.
    def plinth(x0, x1, y0, y1, z0, z1):
        p = [V((x, y, z0)) for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]
        q = [v + Z * (z1 - z0) for v in p]
        for i in range(4):
            w = (p[i] - p[i - 1]).length / 3.0
            face(
                [p[i - 1], p[i], q[i], q[i - 1]],
                "Stone",
                uv=[(0, 0.0), (w, 0.0), (w, (z1 - z0) * 1.66), (0, (z1 - z0) * 1.66)],
            )
        face(q, "Stone", normal=Z)

    plinth(-3, 3, -3.59, 3.59, SPEC["lo"][2], 0.182)
    n = (6, 10, 16)[tier]
    ridges = []
    for j in range(n + 1):
        u = j / n
        t = 0.45 + 0.55 * sin(0.24 + u * 3.55)
        h = (0.043 + 0.57 * t + 0.165 * sin(u * 6.5)) * min(1, u * 5, (1 - u) * 5)
        y = -2.7 + 5.5 * u
        w = 0.39 * t + 0.15 * abs(cos(6 * u))
        row = [V((-2.87, y, h * 0.81)), V((-3.036, y, h)), V((-3.105 - w, y, -0.008))]
        if tier:
            row.insert(2, V((-3.057 - w * 0.53, y, h * 0.57)))
        ridges.append(row)
    for a, b in zip(ridges, ridges[1:]):
        for k in range(1, len(a)):
            face([a[k - 1], b[k - 1], b[k], a[k]], "Snow", Y, smooth=True)


def build(name):
    global tier, vertices, cache, faces, slots, mats, corners, flags
    tier = ["020", "020-medium", "020-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    vertices = []
    cache = {}
    faces = []
    slots = []
    mats = {}
    corners = []
    flags = []
    for fn in (walls, gables, openings, roof, ground):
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
            name="Saddle notch cabin",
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
