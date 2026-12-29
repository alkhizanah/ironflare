"""Mountain rescue sled, reference 002-akja. Native mesh and glTF, one scene per tier.
The hull and rails share a surveyed centreline. The sling sits in the tub on the cushion.
Run akja.sh in the Ironflare checkout to paint, build, audit and render.
"""

import os, sys, json
from pathlib import Path
from math import sin, cos, pi
import bpy
from mathutils import Vector as V

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
scratch = Path(os.environ["TMPDIR"]) / "alpine_asset_akja"
spec = json.loads((root / "spec.json").read_text())["002"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
OY = 0.09
hull, steel, cloth, belt = "Rescue enamel", "Forged steel", "Sewn canvas", "Woven retention"


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = {hull: 0.53, steel: 0.46, cloth: 0.92, belt: 0.81}[name]
    b.inputs["Metallic"].default_value = 0.52 if name == steel else 0
    if name == hull:
        b.inputs["Specular IOR Level"].default_value = 0.25
    t = tree.nodes.new("ShaderNodeTexImage")
    t.location = (-431, 296)
    t.image = bpy.data.images.load(str(scratch / (name + ".jpg")), check_existing=True)
    t.image.pack()
    tree.links.new(t.outputs[0], b.inputs["Base Color"])
    mesh.materials.append(m)
    return len(mesh.materials) - 1


def quad(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def chart(x1, y1, x2, y2):
    return quad(x1 / 1024, 1 - y2 / 512, x2 / 1024, 1 - y1 / 512)


upright = chart(3, 2, 189, 212)
buckle = chart(788, 7, 1014, 189)
anchor = chart(522, 22, 769, 183)
pivot = chart(236, 39, 345, 143)
plain = chart(16, 240, 438, 328)
nickel = chart(566, 234, 995, 323)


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


def rounded(w, d, r, z):
    pts = []
    for j in range(4):
        cx = w - r if j in (0, 3) else r - w
        cy = d - r if j < 2 else r - d
        for k in range(steps + 1):
            angle = (j + k / steps) * pi * 0.5
            pts.append(V((cx + r * cos(angle), OY + cy + r * sin(angle), z)))
    return pts


def pairs(a, b):
    for j in range(len(a)):
        k = (j + 1) % len(a)
        yield j, [a[j], a[k], b[k], b[j]]


def tub():
    # The lip returns inward at its top. UV stations separate the rolled edge, scuff band and interior shading.
    profile = [
        (0.256, 0.692, 0.16, 0.130, 0.016),
        (0.344, 0.795, 0.196, 0.185, 0.207),
        (0.406, 0.896, 0.219, 0.351, 0.478),
        (0.428, 0.917, 0.235, 0.357, 0.505),
        (0.426, 0.915, 0.234, 0.381, 0.561),
        (0.393, 0.883, 0.207, 0.387, 0.724),
        (0.365, 0.796, 0.157, 0.258, 0.971),
    ]
    if tier == 2:
        profile.insert(4, (0.428, 0.917, 0.235, 0.378, 0.544))
    if tier:
        profile.insert(-1, (0.382, 0.872, 0.19, 0.368, 0.77))
    rings = [rounded(*a[:4]) for a in profile]
    r = rings[3]
    length = [0]
    for j in range(len(r)):
        length.append(length[-1] + (r[(j + 1) % len(r)] - r[j]).length)
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        for j, p in pairs(a, b):
            uv = quad(
                length[j] / length[-1], profile[i][4], length[j + 1] / length[-1], profile[i + 1][4]
            )
            surface(p, hull, uv, smooth=True, group="shell" if i < 2 else "rim" if i >= 3 else "flare")
    surface(rings[0], hull, [(0.45 + p.y * 0.37, 0.18 + p.x * 0.4) for p in rings[0]], -Z)
    # A filled canvas pad with rounded, piped shoulders. The border seats against the curved inner wall.
    rings = [rings[-1]]
    if tier:
        rings.append(rounded(0.36, 0.791, 0.159, 0.31))
    rings.append(rounded(0.321, 0.743, 0.133, 0.339))

    def fabric(p):
        return (0.5 + p.x / 0.733, 0.5 + (p.y - OY) / 1.597)

    for a, b in zip(rings, rings[1:]):
        for j, p in pairs(a, b):
            surface(p, cloth, list(map(fabric, p)), smooth=True, group="padding")
    r = rings[-1]
    top = V((0, OY, 0.356))
    for i, p in enumerate(r):
        pts = [r[i - 1], p, top]
        surface(pts, cloth, list(map(fabric, pts)), Z, True, "padding")


def rail(x):
    # Tangent-matched elliptical kicks, one folded strip per side. Keep a broad sidewall for the wear line.
    k = [3, 4, 5][tier]
    path = []
    for s in [-1, 1]:
        for i in range(k, -1, -1) if s == -1 else range(k + 1):
            t = i / k * 1.47
            path.append(V((x, 0.055 + s * (0.637 + 0.257 * sin(t)), 0.027 + 0.169 * (1 - cos(t)))))
    cross = []
    dist = [0]
    for i, p in enumerate(path):
        dy = (path[min(i + 1, len(path) - 1)] - path[max(0, i - 1)]).normalized()
        up = X.cross(dy).normalized()
        if tier == 0:
            section = [(-0.017, 0.029), (0.017, 0.029), (0, -0.027)]
        else:
            section = [(-0.014, 0.029), (0.014, 0.029), (0.014, -0.027), (-0.014, -0.027)]
        cross.append([p + X * w + up * h for w, h in section])
        if i:
            dist.append(dist[-1] + (path[i] - path[i - 1]).length)
    for i, (r, s) in enumerate(zip(cross, cross[1:])):
        for j, p in pairs(r, s):
            a = dist[i] / dist[-1]
            b = dist[i + 1] / dist[-1]
            if j == 0:
                uv = [(a, 0.19), (a, 0.224), (b, 0.224), (b, 0.19)]
            else:
                v, u = (0.235, 0.005) if j == 1 else (0.005, 0.235)
                uv = [(a, v), (a, u), (b, u), (b, v)]
            normal = (r[j] + r[(j + 1) % len(r)]) * 0.5 - path[i]
            surface(p, steel, uv, normal, True, "runner" + str(j))
    for r, s in [(cross[0], -1), (cross[-1], 1)]:
        surface(r, steel, plain[: len(r)], Z + s * 0.37 * Y)
    for y in [-0.356, 0.466]:
        for d in [-1, 1]:
            pts = [
                (x + 0.021 * d, y - 0.053, 0.029),
                (x + 0.021 * d, y + 0.053, 0.029),
                (x + 0.021 * d, y + 0.053, 0.185),
                (x + 0.021 * d, y - 0.053, 0.185),
            ]
            surface(pts, steel, upright, d * X)
            pts = [
                (x - 0.021, y + 0.053 * d, 0.029),
                (x + 0.021, y + 0.053 * d, 0.029),
                (x + 0.021, y + 0.053 * d, 0.185),
                (x - 0.021, y + 0.053 * d, 0.185),
            ]
            surface(pts, steel, plain, d * Y)


def box(a, b, w, d, uv=plain, top=None, cap=False):
    a, b = V(a), V(b)
    u = (b - a).normalized()
    v = Z.cross(u).normalized() * w / 2
    t = u.cross(v).normalized() * d / 2
    r = [-v - t, v - t, v + t, -v + t]
    for j, p in pairs([a + k for k in r], [b + k for k in r]):
        if not (top and j == 0):
            surface(p, steel, top if top and j == 2 else uv)
    if cap:
        for x, n in [(a, -u), (b, u)]:
            surface([x + k for k in r], steel, uv, n)


def handle():
    for s in [-1, 1]:
        a = V((s * 0.155, -0.749, 0.285))
        b = V((s * 0.135, -0.985, 0.244))
        box(a, b, 0.025, 0.034)
        if tier == 2:
            box((s * 0.15, -0.811, 0.272), (s * 0.157, -0.744, 0.288), 0.061, 0.067, pivot)
    n = [5, 7, 8][tier]
    ring = [
        V((0, -0.985 + 0.024 * cos(i * 2 * pi / n), 0.244 + 0.024 * sin(i * 2 * pi / n)))
        for i in range(n)
    ]
    a = [p - X * 0.151 for p in ring]
    b = [p + X * 0.151 for p in ring]
    for j, p in pairs(a, b):
        surface(
            p, hull, quad(0.11 + j * 0.009, 0.19, 0.119 + j * 0.009, 0.41), smooth=True, group="grip"
        )
    for s, r in [(-1, a), (1, b)]:
        surface(
            r,
            steel,
            [
                (0.283 + 0.05 * cos(i * 2 * pi / n), 0.824 + 0.10 * sin(i * 2 * pi / n))
                for i in range(n)
            ],
            s * X,
        )


def tie(y):
    # Webbing dips into the cushion and rises to the outer rim. The cinch is a separate folded part.
    stations = [
        (-0.393, 0.322),
        (-0.428, 0.387),
        (-0.387, 0.392),
        (-0.27, 0.348),
        (0, 0.359),
        (0.27, 0.348),
        (0.387, 0.392),
        (0.428, 0.387),
        (0.393, 0.322),
    ]
    if tier:
        stations[4:5] = [(-0.165, 0.352), (0, 0.359), (0.165, 0.352)]
    for i, ((x, z), (xx, zz)) in enumerate(zip(stations, stations[1:])):
        q = [(x, y - 0.041, z), (xx, y - 0.041, zz), (xx, y + 0.041, zz), (x, y + 0.041, z)]
        surface(q, belt, quad(0.5 + x / 0.86, 0, 0.5 + xx / 0.86, 1), smooth=True, group="web")
        if tier == 2 and i in (2, len(stations) - 4):
            for s in [-1, 1]:
                v = y + s * 0.041
                surface(
                    [(x, v, z), (xx, v, zz), (xx, v, zz - 0.007), (x, v, z - 0.007)],
                    belt,
                    quad(0.5 + x / 0.86, 0.02, 0.5 + xx / 0.86, 0.1),
                    s * Y,
                )
    for s in (-1, 1):
        # Seat the foot about 1 mm proud of the tapered enamel. The head tucks below the rolled return.
        foot = s * (0.344 + 0.062 * (0.282 - 0.185) / (0.351 - 0.185) + 0.0009)
        head = s * 0.409
        pts = [
            (foot, y - 0.052, 0.282),
            (foot, y + 0.052, 0.282),
            (head, y + 0.052, 0.353),
            (head, y - 0.052, 0.353),
        ]
        surface(pts, steel, anchor, X * s)

    box((0.137, y, 0.363), (0.236, y, 0.36), 0.102, 0.026, nickel, buckle, True)
    if tier == 2:
        box((0.187, y - 0.051, 0.376), (0.187, y + 0.051, 0.376), 0.022, 0.01, nickel)


def main(name):
    global mesh, vertices, uvs, info, faces, index, slots, tier, steps
    tier = ["002", "002-medium", "002-high"].index(name)
    steps = [2, 3, 4][tier]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new("Akja")
    vertices = []
    uvs = []
    info = []
    faces = []
    index = {}
    slots = {m: material(m) for m in (hull, steel, cloth, belt)}
    tub()
    for s in [-1, 1]:
        rail(s * 0.263)
        tie(OY + s * 0.29)
    handle()
    a = list(map(min, zip(*vertices)))
    b = list(map(max, zip(*vertices)))

    def fit(p):
        return [
            spec["lo"][i] + (p[i] - a[i]) * (spec["hi"][i] - spec["lo"][i]) / (b[i] - a[i])
            for i in range(3)
        ]

    mesh.from_pydata([fit(p) for p in vertices], [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Akja")
    uv.data.foreach_set("uv", [v for pair in uvs for v in pair])
    for p, (m, smooth) in zip(mesh.polygons, info):
        p.material_index = m
        p.use_smooth = smooth
    mesh.update()
    mesh.calc_loop_triangles()
    cap = int(spec["cap"] * (1 + 0.5 * tier))
    print(name, len(mesh.loop_triangles), "cap", cap, flush=True)
    assert len(mesh.loop_triangles) <= cap
    obj = bpy.data.objects.new("Akja", mesh)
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
