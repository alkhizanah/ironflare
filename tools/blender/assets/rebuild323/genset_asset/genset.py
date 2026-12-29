"""Build the construction genset in local metres. Run from the Ironflare root via run.sh."""

import os, sys, json
from pathlib import Path
from math import sin, cos, pi
import bpy
from mathutils import Vector as V

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
scratch = Path(os.environ["TMPDIR"]) / "genset_asset"
spec = json.loads((root / "spec.json").read_text())["059"]
Z = V((0, 0, 1))
X, Y = V((1, 0, 0)), V((0, 1, 0))
finishes = {"Enamel": 0.56, "Hardware": 0.53, "Screen": 0.88, "Instrument": 0.47}


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = finishes[name]
    b.inputs["Specular IOR Level"].default_value = 0.038 if name == "Enamel" else 0.22
    b.inputs["Metallic"].default_value = 0.35 if name == "Hardware" else 0.04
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


def texture(part, u, v):
    if part in ("Screen", "Instrument"):
        return (max(0, min(1, u)), max(0, min(1, v)))
    cols = 3
    rows = 2 if part < 6 else 3
    ix = part if part < 6 else part - 6
    return ((ix % cols + 0.006 + u * 0.988) / 3, (ix // cols + 0.006 + v * 0.988) / rows)


def paint(pts, part, normal=None, uv=None):
    m = part if isinstance(part, str) else ("Enamel" if part < 6 else "Hardware")
    if uv is None:
        uv = quad(0, 0, 1, 1)
    surface(pts, m, [texture(part, x, y) for x, y in uv], normal)


def outline(w, h, r):
    a, b = w / 2, h / 2
    if not r:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    return [
        (-a + r, -b),
        (a - r, -b),
        (a, -b + r),
        (a, b - r),
        (a - r, b),
        (-a + r, b),
        (-a, b - r),
        (-a, -b + r),
    ]


def plate(c, u, v, w, h, d, mat, r=0, back=False, returns=None, lip=0, region=None):
    n = u.cross(v)

    def rim(scale, b):
        return [
            c + u * x + v * y - n * b
            for x, y in outline(w - 2 * scale, h - 2 * scale, r * 0.61 if scale else r)
        ]

    def face(p, normal):
        coords = [(0.5 + (q - c).dot(u) / w, 0.5 + (q - c).dot(v) / h) for q in p]
        if region:
            x, y, a, b = region
            coords = [(x + s * (a - x), y + t * (b - y)) for s, t in coords]
        paint(p, mat, normal, coords)

    front = rim(lip, 0)
    face(front, n)
    if not d:
        return
    side = mat if returns is None else returns
    base = rim(0, d)
    if back:
        face(base, -n)
    loops = [base, front] if not lip else [base, rim(0, lip), front]
    for a, b in zip(loops, loops[1:]):
        for j, p in enumerate(a):
            q = (j + 1) % len(a)
            uv = None
            if side in (3, 5, 6) and (a[q] - p).length > 0.55:
                length = (a[q] - p).length
                v = 0.44 if side == 6 else 0.3 if side == 5 else 0.48
                uv = quad(0.012, 0, 0.988, v / max(0.96, length * 0.48))
                if side == 6 and c.z > 0.135:
                    uv = quad(0.989, 0.48, 0.013, 0.958)
                if side == 5 and c.z > 1:
                    uv = quad(0.01, 0.097, 0.99, 0.782)
            paint([p, a[q], b[q], b[j]], side, uv=uv)


def drum(x, y, profile, n, cover=True):
    last = None
    for z, r, mat in profile:
        loop = [
            V((x + r * cos(2 * pi * (i + 0.5) / n), y + r * sin(2 * pi * (i + 0.5) / n), z))
            for i in range(n)
        ]
        if last:
            for j, p in enumerate(last):
                k = (j + 1) % n
                paint([p, last[k], loop[k], loop[j]], mat, uv=quad(j / n, 0, (j + 1) / n, 1))
        last = loop
    if cover:
        paint(last, mat, Z, [(0.5 + 0.47 * (p.x - x) / r, 0.5 + 0.47 * (p.y - y) / r) for p in last])


def radiator(c, u, wide):
    n = u.cross(Z)
    w, h, k = (0.668, 0.766, 5) if wide else (0.641, 0.642, 4)
    plate(c + n * 0.009, u, Z, w, h, 0.013, 14, 0.011 if tier else 0)
    plate(c + n * 0.010, u, Z, w - 0.062, h - 0.069, 0, "Screen")
    if tier:
        # A folded return encloses the perforated insert on all four sides.
        for a, b in zip(quad(-1, -1, 1, 1), quad(-1, -1, 1, 1)[1:] + [(-1, -1)]):

            def edge(m, t):
                return c + n * t + u * (m[0] * (w * 0.5 - 0.027)) + Z * (m[1] * (h * 0.5 - 0.029))

            paint([edge(a, 0.010), edge(b, 0.010), edge(b, 0.025), edge(a, 0.025)][::-1], 7)
            paint(
                [
                    edge(a, 0.025),
                    edge(b, 0.025),
                    c + n * 0.009 + u * (b[0] * w * 0.5) + Z * (b[1] * h * 0.5),
                    c + n * 0.009 + u * (a[0] * w * 0.5) + Z * (a[1] * h * 0.5),
                ],
                14,
                n,
            )
    for j in range(k):
        z = (j - (k - 1) / 2) * (0.145 if wide else 0.148)
        a = c + Z * (z + 0.04) + n * 0.011
        b = c + Z * (z - 0.026) + n * (0.057 if wide else 0.042)
        d = b - Z * 0.011
        x = u * (w * 0.5 - 0.037)
        part = 4 if wide else 9
        paint([b - x, b + x, a + x, a - x], part, n)
        paint([d - x, d + x, b + x, b - x], 5 if wide else 8, n)
        if tier:
            for side in (-1, 1):
                paint(
                    [a + x * side, d + x * side, a + x * side - Z * 0.077],
                    7,
                    u * side,
                    [(0, 1), (1, 0), (0, 0)],
                )
        if tier == 2:
            paint([d - x, d + x, a + x - Z * 0.077, a - x - Z * 0.077], 7, -Z)


def console(c, u):
    n = u.cross(Z)
    plate(c + n * 0.014, u, Z, 0.458, 0.303, 0.017, "Instrument", 0.009 if tier else 0, returns=7)
    # Front face and raised caps sample the same instrument chart.
    for x in (0.21, 0.5, 0.79):
        o = c + n * 0.024 + u * ((x - 0.5) * 0.458) + Z * (0.197 * 0.303)
        plate(
            o,
            u,
            Z,
            0.064,
            0.057,
            0.011,
            "Instrument",
            0.004 if tier == 2 else 0,
            returns=11,
            region=(x - 0.07, 0.604, x + 0.07, 0.792),
        )
    if tier:
        o = c + n * 0.019 - Z * (0.202 * 0.303)
        plate(
            o, u, Z, 0.333, 0.082, 0.006, "Instrument", returns=7, region=(0.137, 0.163, 0.863, 0.433)
        )


def genset():
    for s in (-1, 1):
        plate(
            V((0, s * 0.398, 0.13)),
            X,
            Y,
            2.5,
            0.184,
            0.13,
            6,
            0.015,
            True,
            lip=0.009 if tier == 2 else 0,
        )
    plate(Z * 0.24, X, Y, 2.44, 1, 0.11, 6, 0.023, True, lip=0.013 if tier == 2 else 0)
    plate(Z * 0.42, X, Y, 2.38, 0.986, 0.18, 3, 0.017, lip=0.011 if tier else 0)
    plate(Z * 1.445, X, Y, 2.32, 0.89, 1.03, 1, 0.039)
    plate(Z * 1.53, X, Y, 2.39, 0.99, 0.094, 2, 0.022, True, 5, 0.012)
    for s in (-1, 1):
        n = s * Y
        u = -s * X
        radiator(X * (-0.693) + n * 0.445 + Z * 0.926, u, True)
        radiator(X * s * 1.16 + Z * 0.92, Y * s, False)
        if tier == 2:
            for sign in (-1, 1):
                plate(n * 0.452 + X * sign * 1.09 + Z * 0.929, u, Z, 0.057, 1.016, 0.008, 1)
        for k, cx in enumerate((0.045, 0.716)):
            c = X * cx + n * 0.445 + Z * 0.918
            width = 0.661 if k == 0 else 0.626
            # The black door gasket is outside the enamel by a full 11 mm.
            plate(
                c + n * 0.004,
                u,
                Z,
                width + 0.018,
                0.914,
                0.005,
                11,
                0.015,
            )
            plate(
                c + n * 0.019,
                u,
                Z,
                width,
                0.896,
                0.017,
                0,
                0.013,
                returns=1,
                lip=0.006 if tier == 2 else 0,
            )
            if k == 0:
                for z in (0.586, 1.25):
                    a = X * (cx - width / 2 + 0.008) + n * 0.481 + Z * z
                    plate(a, u, Z, 0.106, 0.09, 0.037, 10, 0.007 if tier == 2 else 0, returns=7)
                    if tier:
                        plate(a + n * 0.009 - u * 0.012, u, Z, 0.019, 0.089, 0.012, 8)
            # A latch spindle and small crossbar leave room for the controls.
            p = X * (cx + width * 0.5 - 0.061) + n * 0.483 + Z * 0.942
            plate(p, u, Z, 0.074, 0.137, 0.02, 13, returns=7)
            plate(
                p - X * (0.023 if k == 0 else 0.006) + Z * 0.025 + n * (0.030 if s == -1 else 0.024),
                u,
                Z,
                0.137 if k == 0 else 0.088,
                0.053,
                0.031,
                12,
                0.009 if tier else 0,
                returns=8,
            )
            if k == 1 and s == -1:
                console(c + n * 0.019 + Z * 0.242 - X * 0.021, u)
    for x in (-0.30, 0.30):
        plate(X * x + Z * 1.66, X, Y, 0.08, 0.1, 0.137, 7, 0.008 if tier == 2 else 0)
        if tier:
            plate(X * x + Z * 1.539, X, Y, 0.093, 0.117, 0.012, 6)
    plate(
        Z * 1.71, X, Y, 0.68, 0.116, 0.06, 7, 0.008 if tier else 0, True, lip=0.006 if tier == 2 else 0
    )
    tube = [
        (1.525, 0.107, 7),
        (1.742, 0.107, 7),
        (1.755, 0.139, 6),
        (1.838, 0.139, 7),
        (1.864, 0.116, 7),
    ]
    if tier:
        tube[1:1] = [(1.531, 0.122, 6), (1.54, 0.122, 6), (1.54, 0.107, 7)]
    drum(-0.75, 0, tube, (8, 10, 14)[tier])
    drum(
        0.75,
        0.18,
        [(1.526, 0.083, 7), (1.544, 0.083, 6), (1.548, 0.091, 8), (1.584, 0.091, 8), (1.59, 0.079, 8)],
        (8, 10, 14)[tier],
    )


def main(name):
    global mesh, vertices, uvs, info, faces, index, slots, tier
    tier = ["059", "059-medium", "059-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new("Construction genset")
    vertices = []
    uvs = []
    info = []
    faces = []
    index = {}
    slots = {m: material(m) for m in finishes}
    genset()
    mesh.from_pydata(vertices, [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Construction genset")
    uv.data.foreach_set("uv", [v for pair in uvs for v in pair])
    for p, (m, smooth) in zip(mesh.polygons, info):
        p.material_index = m
        p.use_smooth = smooth
    mesh.update()
    mesh.calc_loop_triangles()
    cap = 812 if tier == 0 else int(spec["cap"] * (1 + 0.5 * tier))
    print(name, len(mesh.loop_triangles), "cap", cap, flush=True)
    assert len(mesh.loop_triangles) <= cap
    obj = bpy.data.objects.new("Construction genset", mesh)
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
