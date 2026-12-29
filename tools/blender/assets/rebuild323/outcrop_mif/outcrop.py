"""Interlocking granite exposures, staged through MifBlender. See run.sh."""

import json
import os
import sys
from math import sin
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
from MifBlender.ops_create import op_create_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
OUT.mkdir(exist_ok=True, parents=True)
D = Path(os.environ["TMPDIR"]) / "outcrop_mif"
SPEC = json.loads((OUT.parent / "spec.json").read_text())["024"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def material(name):
    m = bpy.data.materials.new("Outcrop | " + name)
    m.use_nodes = True
    t = m.node_tree
    img = t.nodes.new("ShaderNodeTexImage")
    img.location = (-420, 230)
    img.image = bpy.data.images.load(str(D / (name + ".jpg")))
    img.image.pack()
    bs = t.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.83
    bs.inputs["Metallic"].default_value = 0.0
    bs.inputs["Specular IOR Level"].default_value = 0.15
    t.links.new(img.outputs[0], bs.inputs["Base Color"])
    return m.name


def tri(a, b, c, mat="Granite"):
    p, q, r = [vertices[i] for i in (a, b, c)]
    n = (q - p).cross(r - p)
    # Snow uses the least foreshortened projection. For granite, the
    # per-triangle atlas from paint.py replaces the temporary projection.
    i = max(range(3), key=lambda k: abs(n[k]))
    u, v = [(Y, Z), (X, Z), (X, Y)][i]
    scale = 1.88 if mat == "Granite" else 1.3
    faces.append([a, b, c])
    slots.append(mats.setdefault(mat, len(mats)))
    corners.append([(t.dot(u) / scale + 0.39, t.dot(v) / scale + 0.17) for t in (p, q, r)])


def connect(rings, peak, mat="Granite", split=None):
    start = len(vertices)
    n = len(rings[0])
    for ring in rings:
        assert len(ring) == n
        vertices.extend(map(V, ring))
    for j in range(len(rings) - 1):
        for i in range(n):
            a = start + j * n + i
            b = start + j * n + (i + 1) % n
            c, d = b + n, a + n
            if (vertices[c] - vertices[a]).length < (vertices[b] - vertices[d]).length:
                tri(a, b, c, mat)
                tri(a, c, d, mat)
            else:
                tri(a, b, d, mat)
                tri(b, c, d, mat)
    tip = len(vertices)
    vertices.append(V(peak))
    row = tip - n
    # On an indented crown, give the detached rib its own fan. A single
    # center would bridge the joint or invert some of its narrow facets.
    for i in range(n):
        target = tip
        if split and split[0] <= i < split[1]:
            if i == split[1] - 1:
                continue
            target = row + split[1]
        tri(row + i, row + (i + 1) % n, target, mat)
    if split:
        tri(row + split[0], row + split[1], tip, mat)


def bedrock():
    # Stations 3..5 record the broken west lip, throat and east lip.
    # They follow the steep joint through the entire mass and out at its crown.
    connect(
        [
            [
                (-0.92, -0.21, 0),
                (-0.54, -0.43, 0),
                (-0.18, -0.59, 0),
                (0.20, -0.62, 0),
                (0.46, -0.32, 0),
                (0.42, -0.62, 0),
                (0.86, -0.55, 0),
                (1.11, -0.38, 0),
                (1.28, 0.08, 0),
                (1.15, 0.51, 0),
                (0.79, 0.85, 0),
                (0.21, 0.97, 0),
                (-0.35, 0.90, 0),
                (-0.75, 0.63, 0),
                (-0.99, 0.24, 0),
            ],
            [
                (-0.84, -0.29, 0.53),
                (-0.58, -0.45, 0.8),
                (-0.23, -0.62, 0.63),
                (0.185, -0.68, 0.57),
                (0.54, -0.04, 0.66),
                (0.36, -0.59, 0.61),
                (0.73, -0.56, 0.77),
                (1.16, -0.32, 0.65),
                (1.22, 0.17, 0.73),
                (1.08, 0.65, 0.5),
                (0.72, 0.87, 0.82),
                (0.22, 0.89, 0.66),
                (-0.38, 0.88, 0.47),
                (-0.78, 0.59, 0.8),
                (-0.9, 0.21, 0.52),
            ],
            [
                (-0.72, -0.12, 1.23),
                (-0.51, -0.40, 1.17),
                (0.02, -0.55, 1.04),
                (0.503, -0.532, 1.18),
                (0.73, 0.03, 1.26),
                (0.65, -0.455, 1.25),
                (0.90, -0.36, 1.12),
                (1.08, -0.23, 1.30),
                (1.13, 0.25, 1.12),
                (0.88, 0.60, 1.38),
                (0.55, 0.85, 1.21),
                (0.06, 0.86, 1.09),
                (-0.40, 0.72, 1.39),
                (-0.79, 0.47, 1.1),
                (-0.84, 0.14, 1.06),
            ],
            [
                (-0.43, 0.015, 1.54),
                (-0.28, -0.18, 1.71),
                (0.15, -0.34, 1.75),
                (0.411, -0.37, 1.66),
                (0.68, 0.16, 1.57),
                (0.585, -0.23, 1.61),
                (0.79, -0.225, 1.59),
                (0.98, 0.09, 1.48),
                (0.92, 0.36, 1.59),
                (0.76, 0.60, 1.68),
                (0.46, 0.745, 1.66),
                (0.12, 0.68, 1.78),
                (-0.17, 0.62, 1.67),
                (-0.42, 0.46, 1.52),
                (-0.56, 0.23, 1.41),
            ],
            [
                (-0.13, 0.17, 1.85),
                (0.06, 0.035, 1.90),
                (0.345, -0.09, 1.97),
                (0.515, -0.09, 1.92),
                (0.60, 0.242, 1.704),
                (0.695, 0.014, 1.904),
                (0.765, 0.084, 1.844),
                (0.825, 0.235, 1.81),
                (0.75, 0.404, 1.84),
                (0.635, 0.527, 1.94),
                (0.44, 0.593, 1.981),
                (0.24, 0.596, 1.989),
                (0.13, 0.530, 2.01),
                (-0.04, 0.408, 1.909),
                (-0.125, 0.301, 1.86),
            ],
        ],
        (0.30, 0.23, 2.02672),
        split=(4, 10),
    )


def buttress():
    connect(
        [
            [
                (-1.356, -0.47, 0),
                (-1.18, -0.714, 0),
                (-0.82, -0.72, 0),
                (-0.54, -0.62, 0),
                (-0.405, -0.34, 0),
                (-0.58, 0.21, 0),
                (-1.13, 0.30, 0),
                (-1.32, 0.095, 0),
            ],
            [
                (-1.46652, -0.43, 0.625),
                (-1.29, -0.764, 0.49),
                (-0.93, -0.724, 0.688),
                (-0.566, -0.785, 0.392),
                (-0.442, -0.525, 0.63),
                (-0.475, 0.21, 0.47),
                (-1.055, 0.335, 0.635),
                (-1.34, 0.088, 0.435),
            ],
            [
                (-1.384, -0.455, 1.068),
                (-1.242, -0.709, 1.14),
                (-1.05, -0.741, 1.152),
                (-0.736, -0.725, 0.924),
                (-0.526, -0.57, 1.148),
                (-0.574, 0.092, 1.053),
                (-1.118, 0.212, 1.06),
                (-1.35, 0.04, 0.93),
            ],
            [
                (-1.25, -0.334, 1.29),
                (-1.12, -0.46, 1.36),
                (-0.906, -0.48, 1.31),
                (-0.742, -0.61, 1.29),
                (-0.578, -0.472, 1.244),
                (-0.68, 0.004, 1.326),
                (-1.102, 0.12, 1.351),
                (-1.285, -0.123, 1.21),
            ],
        ],
        (-0.992, -0.284, 1.403),
    )


def shelf():
    connect(
        [
            [
                (0.001, -0.65, 0),
                (0.225, -0.871, 0),
                (0.68, -0.994, 0),
                (1.179, -0.89, 0),
                (1.334, -0.70, 0),
                (1.3, -0.25, 0),
                (0.826, 0.04, 0),
                (0.176, -0.24, 0),
            ],
            [
                (0.047, -0.72, 0.192),
                (0.25, -0.905, 0.24),
                (0.735, -1.016, 0.183),
                (1.224, -0.94, 0.275),
                (1.41032, -0.698, 0.321),
                (1.28, -0.233, 0.214),
                (0.871, 0.05, 0.31),
                (0.13, -0.236, 0.23),
            ],
            [
                (0.16, -0.688, 0.33),
                (0.32, -0.911, 0.407),
                (0.753, -0.994, 0.429),
                (1.236, -0.907, 0.511),
                (1.39, -0.711, 0.474),
                (1.274, -0.355, 0.529),
                (0.831, -0.189, 0.597),
                (0.311, -0.34, 0.51),
            ],
        ],
        (0.813, -0.586, 0.532),
    )
    connect(
        [
            [
                (-0.88, 0.521, 0),
                (-0.52, 0.45, 0),
                (-0.078, 0.521, 0),
                (0.016, 0.92, 0),
                (-0.296, 1.10269, 0),
                (-0.653, 1.037, 0),
                (-0.864, 0.803, 0),
            ],
            [
                (-0.79, 0.57, 0.275),
                (-0.46, 0.483, 0.426),
                (-0.184, 0.645, 0.37),
                (-0.19, 0.868, 0.274),
                (-0.38, 1.02, 0.357),
                (-0.634, 0.957, 0.306),
                (-0.75, 0.843, 0.24),
            ],
        ],
        (-0.514, 0.76, 0.456),
    )


def windfall():
    # Four swept profiles across the break in slope. The first ends in
    # stone or at grade. The second folds over it, forming the compact lip.
    profile = [
        [
            (-0.686, -0.612, 0),
            (-0.508, -0.834, 0),
            (-0.26, -0.975, 0),
            (0.311, -1.04223, 0),
            (0.11, -0.796, 0.142),
            (0.32, -0.844, 0.328),
            (0.574, -0.911, 0.348),
            (0.805, -0.922, 0.347),
            (1.086, -0.873, 0.441),
            (1.348, -0.666, 0.395),
        ],
        [
            (-0.675, -0.721, 0.032),
            (-0.47, -0.76, 0.065),
            (-0.27, -0.861, 0.057),
            (-0.017, -0.975, 0.071),
            (0.106, -0.86, 0.203),
            (0.309, -0.941, 0.435),
            (0.545, -0.943, 0.423),
            (0.759, -1.032, 0.435),
            (1.081, -0.951, 0.544),
            (1.377, -0.711, 0.485),
        ],
        [
            (-0.565, -0.611, 0.052),
            (-0.455, -0.713, 0.135),
            (-0.239, -0.753, 0.151),
            (-0.025, -0.788, 0.219),
            (0.116, -0.738, 0.357),
            (0.332, -0.747, 0.507),
            (0.515, -0.817, 0.536),
            (0.786, -0.733, 0.692),
            (1.082, -0.742, 0.606),
            (1.295, -0.606, 0.552),
        ],
        [
            (-0.483, -0.392, 0.09),
            (-0.416, -0.353, 0.083),
            (-0.223, -0.322, 0.197),
            (-0.066, -0.413, 0.251),
            (0.121, -0.43, 0.402),
            (0.268, -0.422, 0.594),
            (0.43, -0.35, 0.814),
            (0.79, -0.417, 0.818),
            (1.046, -0.241, 0.671),
            (1.203, -0.266, 0.43),
        ],
    ]
    start = len(vertices)
    for row in profile:
        vertices.extend(map(V, row))
    for j in range(3):
        for i in range(9):
            k = start + j * 10 + i
            if (j + i) % 2:
                tri(k, k + 1, k + 10, "Snow")
                tri(k + 1, k + 11, k + 10, "Snow")
            else:
                tri(k, k + 1, k + 11, "Snow")
                tri(k, k + 11, k + 10, "Snow")
    # Windward end vanishes into the granite.
    end = len(vertices)
    vertices.append(V((1.121, -0.492, 0.442)))
    for i in range(3):
        k = start + i * 10 + 9
        tri(k, end, k + 10, "Snow")
    # The leeward edge of the buttress catches a little of the runoff.
    connect(
        [
            [
                (-1.219, -0.682, 0),
                (-0.871, -0.785, 0),
                (-0.638, -0.868, 0),
                (-0.324, -0.848, 0),
                (-0.28, -0.678, 0),
                (-0.535, -0.571, 0),
                (-1.066, -0.572, 0),
            ]
        ],
        (-0.642, -0.738, 0.076),
        "Snow",
    )


def refine(target):
    # Select pairs across common edges. The new fracture stations are
    # inherited by the next tier, retaining the original UV interpolation.
    while len(faces) < target:
        edges = {}
        for f, ids in enumerate(faces):
            for i in range(3):
                key = tuple(sorted((ids[i], ids[i - 1])))
                edges.setdefault(key, []).append((f, i))

        def priority(edge, edges=edges):
            a, b = edge
            snow = slots[edges[edge][0][0]] == mats["Snow"]
            weight = 1.13 if snow else 1
            if vertices[a].z == vertices[b].z == 0:
                weight *= 0.66
            return (vertices[a] - vertices[b]).length * weight

        # Do not keep bisecting the diagonals of triangles with a long
        # boundary side. The open perimeter needs fracture stations too.
        edge = max((e for e in edges if len(edges[e]) <= target - len(faces)), key=priority)
        a, b = edge
        p, q = vertices[a], vertices[b]
        c = p.lerp(q, 0.5)
        k = len(vertices)
        strength = 0.025 if slots[edges[edge][0][0]] == mats["Snow"] else 0.061
        wobble = V((sin(k * 58.23), sin(k * 44.11 + 2), sin(k * 32.17)))
        point = c + wobble * (p - q).length * strength
        for j in range(3):
            point[j] = min(SPEC["hi"][j], max(SPEC["lo"][j], point[j]))
        if p.z == q.z == 0:
            point.z = 0
        vertices.append(point)
        for f, i in edges[edge]:
            idx = faces[f]
            uv = corners[f]
            h = tuple((x + y) * 0.5 for x, y in zip(uv[i - 1], uv[i]))
            faces[f] = [idx[i - 1], k, idx[i - 2]]
            corners[f] = [uv[i - 1], h, uv[i - 2]]
            faces.append([k, idx[i], idx[i - 2]])
            corners.append([h, uv[i], uv[i - 2]])
            slots.append(slots[f])


def shading(mesh):
    # Let small changes in slope soften while preserving the torn edges
    # of the joint, the underside of the overhang, and the weathered top.
    loops = []
    for poly in mesh.polygons:
        n = poly.normal
        for i in poly.vertices:
            v = mesh.vertices[i].normal
            blend = 0.94 if poly.material_index == mats["Snow"] else 0.69
            blend *= max(0, min(1, (n.dot(v) - 0.14) * 2.3))
            loops.append(tuple(n.lerp(v, blend).normalized()))
    mesh.normals_split_custom_set(loops)


def build(name):
    global tier, vertices, faces, slots, mats, corners
    tier = ["024", "024-medium", "024-high", "bake"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    vertices = []
    faces = []
    slots = []
    mats = {}
    corners = []
    for fn in (bedrock, buttress, shelf, windfall):
        fn()
        print(fn.__name__, sum(len(f) - 2 for f in faces))
    if name == "bake":
        D.mkdir(exist_ok=True)
        granite = [ids for i, ids in enumerate(faces) if slots[i] == mats["Granite"]]
        (D / "layout.json").write_text(json.dumps(([tuple(v) for v in vertices], granite)))
        return
    uv = json.loads((D / "uv.json").read_text())
    corners[: len(uv)] = uv
    if tier:
        refine((0, 473, 631)[tier])
    count = sum(len(f) - 2 for f in faces)
    assert count <= SPEC["cap"] * (2 + tier) // 2, count
    lo = V(list(map(min, zip(*vertices))))
    hi = V(list(map(max, zip(*vertices))))
    print(name, lo, hi, count)
    assert (lo - V(SPEC["lo"])).length < 0.0001 and (hi - V(SPEC["hi"])).length < 0.0001
    pts = [list(v) for v in vertices]
    result = op_create_mesh(
        {
            "name": "Glacial erratic",
            "vertices": pts,
            "faces": faces,
            "uvs": {"Bedrock": corners},
            "materials": [material(key) for key in mats],
            "materialIndices": slots,
            "smooth": [True] * len(faces),
        }
    )
    assert not result.get("zeroAreaFaces"), result
    ob = bpy.data.objects[result["name"]]
    mesh = ob.data
    shading(mesh)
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
