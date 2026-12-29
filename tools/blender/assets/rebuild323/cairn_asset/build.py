"""Winter trail cairn. Seven hand-drawn outlines (centimetres) and eight
bearing planes (metres). All stone and snow are retained as a single mesh.
"""

import os
import random
import sys
from math import cos, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

X, Y, Z = kit.X, kit.Y, kit.Z
face = kit.face
kit.TEX = Path(os.environ["TMPDIR"]) / "if-cairn009-asset"
# A narrow offset seat at each joint follows the same inclined plane as its load.
SEATS = [
    (-0.01165, 0, 0),
    (0.208, 0.046, 0.071),
    (0.363, -0.104, -0.037),
    (0.499, 0.020, -0.022),
    (0.631, -0.021, 0.063),
    (0.844, -0.101, 0.112),
    (1.006, 0.034, 0.097),
    (1.127, 0.122, -0.026),
]
# Clockwise changes of attitude, alternating broad edge and broken point.
STONES = [
    (
        "feldspar",
        [(-50, -15), (-39, -37), (-6, -48), (30, -39), (49, -18), (41, 29), (15, 46), (-25, 42), (-48, 25)],
    ),
    ("biotite", [(-44, -9), (-35, -33), (-10, -42), (23, -32), (37, -6), (31, 29), (-9, 37), (-36, 24)]),
    ("feldspar", [(-33, -12), (-16, -29), (17, -34), (39, -18), (39, 9), (17, 38), (-18, 34), (-35, 17)]),
    ("vein", [(-40, -19), (-21, -36), (20, -28), (32, -8), (26, 23), (-4, 31), (-28, 18)]),
    ("biotite", [(-27, -19), (-11, -30), (16, -24), (30, -6), (27, 22), (0, 30), (-19, 23), (-24, 10)]),
    ("biotite", [(-26, -6), (-18, -19), (8, -23), (20, -17), (23, 13), (6, 20), (-18, 17)]),
    ("feldspar", [(-21, -9), (-13, -18), (7, -21), (23, -9), (25, 5), (10, 19), (-13, 15)]),
]


def seat(i, x, y):
    z, a, b = SEATS[i]
    return z + a * x + b * y


def stone(index):
    material, outline = STONES[index]
    edge = [V((x * 0.01, y * 0.01, 0)) for x, y in outline]
    centre = sum(edge, V((0, 0, 0))) / len(edge)
    rng = random.Random(441 + 37 * index)
    face_start = len(kit.faces)
    sections = []
    for j, p in enumerate(edge):
        v = p - centre
        # Each corner has its own fracture height, batter and spalled ledge.
        foot = rng.uniform(0.58, 0.855)
        crown = rng.uniform(0.58, 0.85)
        toe = rng.uniform(0.927, 1.022)
        shoulder = rng.uniform(0.874, 1.043)
        bottom, top = rng.uniform(0.11, 0.39), rng.uniform(0.57, 0.85)
        if index == 0 and j in (2, 3):
            foot = 0.9 if j == 2 else 0.62
            bottom = 0.14 if j == 2 else 0.62
            top = max(0.75, top)
        if index == 2 and j in (0, 1):
            toe = 0.83
            shoulder = 0.94
            bottom = 0.28
            top = 0.72
        if index == 4 and j in (1, 2):
            toe = 0.982
            shoulder = 0.924
            crown = 0.74
        if index == 0:
            foot = max(foot, 0.80)
            bottom = min(bottom, 0.22)
        if index == 3 and j in (2, 3):
            toe = 0.948
            shoulder = 0.901
            top = 0.713
        if index == 6 and j in (0, 1):
            crown = 0.70
            top = 0.57
        row = []
        for k, (width, f) in enumerate([(foot, 0), (toe, bottom), (shoulder, top), (crown, 1)]):
            a = centre + v * width
            lo = seat(index, *a.xy)
            hi = seat(index + 1, *a.xy)
            if k == 0:
                a.z = lo - (0.0024 if index else 0)
            elif k == 3:
                a.z = hi
            else:
                a.z = lo + f * (hi - lo)
            row.append(a)
        sections.append(row)
    # Insert triangular splinters along long edges, with the same load-bearing core.
    ranks = sorted(
        range(len(edge)), key=lambda j: (edge[(j + 1) % len(edge)] - edge[j]).length, reverse=True
    )
    refined = []
    for j, row in enumerate(sections):
        refined.append(row)
        if (
            ranks.index(j)
            >= [0, 3 - (index % 2 == 1 or index == 6), 5 - (index % 2 == 1 or index == 6)][tier]
        ):
            continue
        r = random.Random(1307 + 79 * index + j)
        f = r.uniform(0.24, 0.76)
        new = []
        for k, (a, b) in enumerate(zip(row, sections[(j + 1) % len(sections)])):
            p = a.lerp(b, f + r.uniform(-0.081, 0.081))
            d = p - centre
            d.z = 0
            p += d.normalized() * r.uniform(-0.014, 0.017)
            if k == 0:
                p.z = seat(index, *p.xy) - (0.0024 if index else 0)
            elif k == 3:
                p.z = seat(index + 1, *p.xy)
            else:
                p.z += r.uniform(-0.012, 0.012)
            new.append(p)
        refined.append(new)
    sections = refined

    # Fixed-scale box projection maintains small grain on sloping facets.
    def uv_project(tri):
        n = (tri[1] - tri[0]).cross(tri[2] - tri[0]).normalized()
        u, v = (X, Y) if abs(n.z) > 0.72 else (Y, Z) if abs(n.x) > abs(n.y) else (X, Z)
        return [(p.dot(u) / 0.847 + index * 0.308, p.dot(v) / 0.4235 + index * 0.167) for p in tri]

    for j, row in enumerate(sections):
        nxt = sections[(j + 1) % len(sections)]
        for k in range(3):
            points = [row[k], nxt[k], nxt[k + 1], row[k + 1]]
            # Let a diagonal stone edge meet at a single fracture ridge.
            if (points[0] - points[2]).length > (points[1] - points[3]).length:
                points = points[1:] + points[:1]
            for ids in [(0, 1, 2), (0, 2, 3)]:
                tri = [points[i] for i in ids]
                face(tri, material, uv=uv_project(tri))
    for k, normal in [(0, -Z), (3, Z)]:
        ring = [section[k] for section in sections]
        face(ring, material, normal, uv_project(ring))
    return BVHTree.FromPolygons(kit.verts, kit.faces[face_start:])


def shim(x, y, z, w, d, h, angle, seed, m):
    u = X * cos(angle) + Y * sin(angle)
    v = Z.cross(u)
    r = random.Random(seed)
    lower = []
    upper = []
    for j in range(5 + tier):
        a = tau * (j + r.uniform(-0.14, 0.14)) / (5 + tier)
        point = u * w * cos(a) + v * d * sin(a)
        lower.append(V((x, y, z)) + point)
        upper.append(
            V((x, y, z))
            + point * r.uniform(0.61, 0.91)
            + Z * h * (0.72 - 0.26 * cos(a) + r.uniform(-0.08, 0.08))
        )
    for k in range(len(lower)):
        face([lower[k - 1], lower[k], upper[k], upper[k - 1]], m, scale=0.78)
    face(upper, m, Z, scale=0.68)
    face(lower, m, -Z, scale=0.68)


def patch(index, x, y, w, d, h, angle, seed, count, full=True):
    """Wind-scoured snow on the particular upper face underneath each patch."""
    rng = random.Random(seed)
    u = X * cos(angle) + Y * sin(angle)
    v = Z.cross(u)
    origin = V((x, y, 0))

    def grounded(q, raise_by):
        if index < 0:
            return q + Z * raise_by
        for _ in range(9):
            hit = surfaces[index].ray_cast(q + Z * 1.7, -Z)[0]
            if hit is not None:
                return hit + Z * raise_by
            q = q.lerp(origin, 0.145)
        raise RuntimeError("Snow beyond rock", index, q)

    n = count[tier]
    rim = []
    skirt = []
    peak = grounded(origin, h)
    for j in range(n):
        a = tau * (j + rng.uniform(-0.18, 0.18)) / n
        rad = rng.uniform(0.74, 1.1)
        if seed == 15:
            rad = 0.935 + 0.045 * sin(3 * a) + 0.058 * cos(a * 5) + rng.uniform(-0.065, 0.065)
            if -0.88 < sin(a) < -0.14 and cos(a) > 0.25:
                rad *= 0.48
            if cos(a) < -0.51:
                rad *= 1.065
        offset = (u * w * cos(a) + v * d * sin(a)) * rad
        q = origin + offset
        if index >= 0:
            for _ in range(9):
                pt = grounded(q, 0)
                if seat(index + 1, pt.x, pt.y) - pt.z < (0.061 if index == 6 else 0.048):
                    q = pt
                    q.z = 0
                    break
                q = q.lerp(origin, 0.058)
        rim.append(grounded(q, -0.005 if index < 0 else -0.003))
        skirt.append(grounded(origin.lerp(q, rng.uniform(0.73, 0.88)), h * rng.uniform(0.46, 0.81)))
    for j in range(n):
        a = (j - 1) / n * 2
        b = j / n * 2
        if full and index == 6:
            skirt_quad = [rim[j - 1], rim[j], skirt[j], skirt[j - 1]]
            face(
                skirt_quad,
                "powder",
                uv=[((p.x + p.z * 0.54) / 0.216, (p.y + p.z * 0.7) / 0.216) for p in skirt_quad],
                smooth=True,
            )
        elif full:
            face(
                [rim[j - 1], rim[j], skirt[j], skirt[j - 1]],
                "rime",
                uv=[(a, 0.042), (b, 0.042), (b, 0.519), (a, 0.519)],
                smooth=True,
            )
        ring = skirt if full else rim
        tri = [ring[j - 1], ring[j], peak]
        if full:
            face(tri, "powder", Z, uv=[(p.x / 0.217, p.y / 0.217) for p in tri], smooth=True)
        else:
            face(tri, "rime", Z, uv=[(a, 0.036), (b, 0.036), ((a + b) * 0.5, 0.90)], smooth=True)


def cairn():
    global surfaces
    surfaces = [stone(i) for i in range(7)]
    shim(0.308, -0.191, 0.188, 0.083, 0.080, 0.092, 0.05, 98, "biotite")
    shim(-0.295, 0.20, 0.182, 0.106, 0.097, 0.079, 2.82, 9, "feldspar")
    # Main cap and detached spit, then separate scalloped shoulder deposits.
    patch(6, -0.056, -0.045, 0.196, 0.186, 0.061, 0.03, 15, (16, 23, 32))
    patch(6, 0.14, 0.025, 0.056, 0.061, 0.018, -0.08, 43, (6, 8, 10), False)
    patch(0, 0.111, -0.335, 0.163, 0.063, 0.038, 0.23, 84, (7, 9, 12), tier > 0)
    patch(1, -0.287, -0.137, 0.058, 0.122, 0.031, 0.34, 204, (7, 9, 13), tier > 1)
    patch(2, 0.287, -0.074, 0.079, 0.112, 0.044, 0.38, 23, (6, 8, 12), tier > 0)
    patch(3, -0.259, -0.159, 0.071, 0.122, 0.036, 0.19, 124, (7, 10, 13), tier > 1)
    patch(4, 0.123, -0.118, 0.081, 0.050, 0.027, 0.174, 128, (7, 10, 13), tier > 0)
    patch(3, 0.118, 0.222, 0.115, 0.058, 0.042, -0.27, 86, (6, 9, 11), tier > 1)
    patch(-1, -0.389, -0.230, 0.128, 0.153, 0.084, -0.29, 726, (7, 10, 13))
    patch(-1, 0.319, 0.297, 0.159, 0.084, 0.072, -0.59, 41, (7, 10, 13), tier > 0)
    if tier:
        patch(-1, -0.09, 0.41, 0.116, 0.071, 0.061, -0.19, 18, (0, 8, 10), False)


def save(key):
    global tier
    tier = ["009", "009-medium", "009-high"].index(key)
    spec = kit.SPEC["009"]
    cap = spec["cap"] * (tier + 2) // 2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("Alpine trail cairn")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    cairn()
    lo, hi = map(V, (spec["lo"], spec["hi"]))
    a, b = V(map(min, zip(*kit.verts))), V(map(max, zip(*kit.verts)))
    print(key, "tris", sum(len(f) - 2 for f in kit.faces), "cap", cap, "bounds", a, b, flush=True)

    def fit(point):
        x, y, z = point
        return (
            x * hi.x / b.x if x >= 0 else x * lo.x / a.x,
            y * hi.y / b.y if y >= 0 else y * lo.y / a.y,
            z * hi.z / b.z if z >= 0 else z * lo.z / a.z,
        )

    mesh = kit.mesh
    mesh.from_pydata([fit(v) for v in kit.verts], [], kit.faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Alpine")
    uv.data.foreach_set("uv", [v for p in kit.uvs for v in p])
    for p, (m, s) in zip(mesh.polygons, kit.attrs):
        p.material_index = m
        p.use_smooth = s
    mesh.update()
    mesh.normals_split_custom_set(
        [
            (
                (poly.normal * 0.56 + mesh.vertices[i].normal * 0.44).normalized()
                if not poly.use_smooth
                else mesh.vertices[i].normal
            )
            for poly in mesh.polygons
            for i in poly.vertices
        ]
    )
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) <= cap
    ob = bpy.data.objects.new("Seven stone cairn", mesh)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(kit.DEST / (key + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(kit.DEST / (key + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_image_format="AUTO",
    )


if __name__ == "__main__":
    for name in sys.argv[sys.argv.index("--") + 1 :]:
        save(name)
