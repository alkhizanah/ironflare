"""Build the construction barrier in local metres. Run from the Ironflare root via run.sh."""

import os, sys, json
from pathlib import Path
from math import sin, cos, pi
import bpy
from mathutils import Vector as V

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
scratch = Path(os.environ["TMPDIR"]) / "barrier_asset"
spec = json.loads((root / "spec.json").read_text())["045"]
Z = V((0, 0, 1))
X, Y = V((1, 0, 0)), V((0, 1, 0))
finishes = {"Vermilion": 0.51, "Chalk": 0.53, "Ends": 0.55, "Fittings": 0.43}


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = finishes[name]
    b.inputs["Specular IOR Level"].default_value = 0.14
    b.inputs["Metallic"].default_value = (
        0.45 if name in ("Zinc", "Iron", "Cable", "Greensteel", "Blue") else 0
    )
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


def mould(part, pts, normal, zone=0, smooth=False):
    uv = quad(0.018, 0.25 * zone + 0.017, 0.982, 0.25 * zone + 0.233)
    if len(pts) != 4:
        uv = [
            (
                0.5 + 0.438 * cos(i * pi * 2 / len(pts)),
                0.25 * zone + 0.126 + 0.109 * sin(i * pi * 2 / len(pts)),
            )
            for i in range(len(pts))
        ]
    surface(pts, part, uv, normal, smooth)


def stopper(cx, red):
    n = [5, 5, 5][tier]

    def circle(r, z):
        return [V((cx + r * cos(i * 2 * pi / n), r * sin(i * 2 * pi / n), z)) for i in range(n)]

    def wall(a, b, zone, closed=True):
        for i, p in enumerate(a):
            j = (i + 1) % n
            mould("Fittings", [p, a[j], b[j], b[i]], (p + a[j] - X * (2 * cx)).xy.to_3d(), zone, True)
        if closed:
            mould("Fittings", b, Z, zone)

    wall(circle(0.055, 1.034), circle(0.055, 1.085), 0)
    if red:
        wall(circle(0.027, 1.081), circle(0.025, 1.154), 0, False)
        wall(circle(0.081, 1.151), circle(0.071, 1.235), 1)


def barrier():
    for index in range(4):
        cx = index - 1.5
        red = index % 2 == 0
        body = "Vermilion" if red else "Chalk"
        # Width varies only at the shoulder. The same chart covers the inset returns.
        profile = [(0, 0.304), (0.222, 0.304), (0.386, 0.19), (0.985, 0.118), (1.04, 0.089)]

        def chart(pt, side):
            a = index // 2
            b = int(side > 0)
            return (
                (a + 0.003 + 0.994 * ((pt.x - cx) / 0.95 + 0.5)) / 2,
                (b + 0.003 + 0.994 * pt.z / 1.04) / 2,
            )

        def face(pts, out, smooth=False):
            surface(pts, body, [chart(pt, out.y) for pt in pts], out, smooth)

        def point(x, y, z):
            return V((cx + x * (0.95 if z == 1.04 else 1.0), y, z))

        for s in (-1, 1):

            def quadface(u, v, w, h, d0, d1):
                return [
                    point(u, s * d0, v),
                    point(w, s * d0, v),
                    point(w, s * d1, h),
                    point(u, s * d1, h),
                ]

            def skin(coords, normal=Y * s):
                face(coords, normal)

            def rim(a, b, normal=Y * s):
                for i, p in enumerate(a):
                    j = (i + 1) % 4
                    face([p, a[j], b[j], b[i]], normal)

            def inset(bound, x0, z0, x1, z1, d0, d1, depth):
                outer = quadface(x0, z0, x1, z1, d0, d1)
                inner = quadface(x0 + 0.011, z0 + 0.011, x1 - 0.011, z1 - 0.011, d0 - depth, d1 - depth)
                rim(bound, outer)
                rim(outer, inner)
                skin(inner)

            if not tier:
                skin(quadface(-0.475, 0, 0.475, 0.222, 0.304, 0.304))
            else:
                # Two real toe recesses on each side. Muddy bevels turn into the openings.
                for a in (-1, 1):
                    lo, hi = (-0.475, 0) if a < 0 else (0, 0.475)
                    inset(
                        quadface(lo, 0, hi, 0.222, 0.304, 0.304),
                        a * 0.222 - 0.128,
                        0.055,
                        a * 0.222 + 0.128,
                        0.209,
                        0.304,
                        0.304,
                        0.074,
                    )
            skin(quadface(-0.475, 0.222, 0.475, 0.386, 0.304, 0.19))
            slope = lambda z: 0.19 - 0.072 * (z - 0.386) / 0.599
            if tier == 2:
                for a in (-1, 1):
                    lo, hi = (-0.475, 0) if a < 0 else (0, 0.475)
                    inset(
                        quadface(lo, 0.386, hi, 0.604, 0.19, slope(0.604)),
                        a * 0.198 - 0.159,
                        0.46,
                        a * 0.198 + 0.159,
                        0.569,
                        slope(0.46),
                        slope(0.569),
                        0.033,
                    )
            lower = 0.604 if tier == 2 else 0.386
            bound = quadface(-0.475, lower, 0.475, 0.985, slope(lower), 0.118)
            inset(bound, -0.393, 0.632, 0.393, 0.862, slope(0.632), slope(0.862), 0.0155)
            skin(quadface(-0.475, 0.985, 0.475, 1.04, 0.118, 0.089))
        face(
            [
                point(-0.475, -0.089, 1.04),
                point(0.475, -0.089, 1.04),
                point(0.475, 0.089, 1.04),
                point(-0.475, 0.089, 1.04),
            ],
            Z,
        )
        # Interlocking end nibs and the shadow underneath each broad seam.
        for end in (-1, 1):
            x = cx + 0.475 * end
            if (index, end) in ((0, -1), (3, 1)):

                def cap(p):
                    surface(
                        p,
                        "Ends",
                        [
                            (0.5 * (int(not red) + 0.5 + a.y / 0.62), 0.004 + 0.992 * a.z / 1.04)
                            for a in p
                        ],
                        X * end,
                    )

                for (z0, d0), (z1, d1) in zip(profile, profile[1:]):
                    outer = [
                        point(0.475 * end, -d0, z0),
                        point(0.475 * end, d0, z0),
                        point(0.475 * end, d1, z1),
                        point(0.475 * end, -d1, z1),
                    ]
                    if end == -1 or z0 != 0.386:
                        cap(outer)
                    else:
                        # The high receiver occupies the upper blade. Lower socket is
                        # divided over the bend and modelled by the same recessed chart.
                        inner = [
                            V((x, -0.089, 0.706)),
                            V((x, 0.089, 0.706)),
                            V((x, 0.089, 0.861)),
                            V((x, -0.089, 0.861)),
                        ]
                        recess = [
                            V((x - 0.079, p.y * 0.86, 0.783 + (p.z - 0.783) * 0.864)) for p in inner
                        ]
                        for a, b in ((outer, inner), (inner, recess)):
                            for i in range(4):
                                j = (i + 1) % 4
                                cap([a[i], a[j], b[j], b[i]])
                        cap(recess)
        if index < 3:
            # Alternating knuckles bridge the joint. Each takes the colour of its own shell.
            x = cx + 0.50
            for j, ((lo, w), (hi, u)) in enumerate(zip(profile, profile[1:])):
                m = body if j % 2 == 0 else ("Chalk" if red else "Vermilion")
                for s in (-1, 1):
                    a = V((x, s * w, lo))
                    b = V((x, s * u, hi))
                    delta = 0.025 if hi < 1.04 else 0.04875
                    facepts = [a - X * 0.025, a + X * 0.025, b + X * delta, b - X * delta]
                    offset = 0.5 if m == "Chalk" else 0
                    surface(
                        facepts,
                        "Ends",
                        quad(offset + 0.006, 0.424 + 0.54 * lo, offset + 0.062, 0.424 + 0.54 * hi),
                        Y * s,
                    )
            mould(
                "Fittings",
                [
                    V((x + a, b, 1.04))
                    for a, b in (
                        (-0.04875, -0.089),
                        (0.04875, -0.089),
                        (0.04875, 0.089),
                        (-0.04875, 0.089),
                    )
                ],
                Z,
                2,
            )
            for s in (-1, 1):
                root = V((x, s * 0.260, 0.289))
                slope = Z * 0.017 - Y * s * 0.012
                # A narrow zinc end pin is visible through each coupling eye.
                panel = [
                    root - X * 0.044 - slope,
                    root + X * 0.044 - slope,
                    root + X * 0.044 + slope,
                    root - X * 0.044 + slope,
                ]
                mould("Fittings", panel, Y * s, 2)
        for s in (-1, 1):
            a = cx + s * 0.23
            profile = [(1.039, 0.092, 0.08), (1.131, 0.091, 0.079), (1.16, 0.066, 0.056)]
            old = None
            for z, r, h in profile:
                ring = [V((a + sx * r, sy * h, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                if old:
                    for i, p in enumerate(old):
                        j = (i + 1) % 4
                        surface(
                            [p, old[j], ring[j], ring[i]],
                            body,
                            quad(0.181, 0.197, 0.243, 0.211),
                            smooth=True,
                        )
                old = ring
            surface(ring, body, quad(0.184, 0.196, 0.241, 0.211), Z)
        stopper(cx, red)


def moulded_edges():
    # Concentrate the shading rolloff on the blade's shoulder and top edge.
    neighbours = [[] for _ in mesh.vertices]
    for polygon in mesh.polygons:
        for point in polygon.vertices:
            neighbours[point].append(polygon.normal.copy())
    custom = []
    for p in mesh.polygons:
        for j in p.vertices:
            n = p.normal
            v = mesh.vertices[j].co
            if p.material_index == 3:
                strength = 0.55 if p.use_smooth else 0.075
            elif v.z > 1.033:
                strength = 0.43
            elif v.z > 0.21:
                strength = 0.25
            else:
                strength = 0.18
            smooth = sum((t for t in neighbours[j] if t.dot(n) > -0.14), V()).normalized()
            custom.append(tuple(n.lerp(smooth, strength).normalized()))
        p.use_smooth = True
    mesh.normals_split_custom_set(custom)
    mesh.update()


def main(name):
    global mesh, vertices, uvs, info, faces, index, slots, tier
    tier = ["045", "045-medium", "045-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new("Construction barrier")
    vertices = []
    uvs = []
    info = []
    faces = []
    index = {}
    slots = {m: material(m) for m in finishes}
    barrier()
    mesh.from_pydata(vertices, [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Construction barrier")
    uv.data.foreach_set("uv", [v for pair in uvs for v in pair])
    for p, (m, smooth) in zip(mesh.polygons, info):
        p.material_index = m
        p.use_smooth = smooth
    mesh.update()
    moulded_edges()
    mesh.calc_loop_triangles()
    cap = 556 if tier == 0 else int(spec["cap"] * (1 + 0.5 * tier))
    print(name, len(mesh.loop_triangles), "cap", cap, flush=True)
    assert len(mesh.loop_triangles) <= cap
    obj = bpy.data.objects.new("Construction barrier", mesh)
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
