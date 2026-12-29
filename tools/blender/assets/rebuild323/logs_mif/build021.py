"""MifBlender roundwood stack resting across two bark-covered skids."""

import json
import sys
from math import cos, pi, sin, sqrt, tau
from pathlib import Path
from random import Random

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_clean_mesh, op_mesh_quality

from layout021 import EXPOSED, FAR, NEAR, RADII, SHELVES

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
TMP = Path("/home/siduck/ssd/tmp/logs_mif_021")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["021"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def material(name):
    m = bpy.data.materials.new("Stacked fir | " + name)
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = 0.82
    bs.inputs["Specular IOR Level"].default_value = 0.16
    image = tree.nodes.new("ShaderNodeTexImage")
    image.location = (-385, 250)
    image.image = bpy.data.images.load(str(TMP / (name + ".jpg")))
    image.image.pack()
    tree.links.new(image.outputs[0], bs.inputs["Base Color"])
    return m.name


def idx(p):
    key = tuple(p)
    if key not in refs:
        refs[key] = len(verts)
        verts.append(key)
    return refs[key]


def poly(points, m, uv, smooth=False):
    faces.append([idx(p) for p in points])
    mats.append(names.setdefault(m, len(names)))
    uvs.append(uv)
    shading.append(smooth)


# Diameters, crooked saw cuts and lengths differ. Each stem rests on two
# others except for the bottom rank, which sits directly on the runners.
def layout():
    # Solve for centre lines by intersecting the two support circles.
    centres = []
    x = 0
    for i, r in enumerate(RADII[:6]):
        if i:
            x += RADII[i - 1] + r - 0.0095
        centres.append(X * x + Z * (0.0121 + 0.155 + r))
    midpoint = 0.5 * (x + RADII[5] - RADII[0])
    centres = [p - X * midpoint for p in centres]
    for i in (*range(5), *range(6, 10)):
        a, b = centres[i : i + 2]
        r = RADII[len(centres)]
        u, v = RADII[i] + r - 0.009, RADII[i + 1] + r - 0.009
        d = (b - a).length
        tangent = (b - a) / d
        t = (d * d + u * u - v * v) / (2 * d)
        centres.append(a + t * tangent + sqrt(u * u - t * t) * tangent.cross(Y))
        # Let the stems settle laterally before placing the next row.
        # Leave a little compression for the thickness of the rough bark.
        if i in (4, 9):
            start = 6 if i == 4 else 11
            for _ in range(12):
                for idx in range(start, len(centres) - 1):
                    left, right = centres[idx : idx + 2]
                    gap = right.x - left.x - RADII[idx] - RADII[idx + 1]
                    correction = 0.42 * (gap + 0.011)
                    left.x += correction
                    right.x -= correction
    return centres


CENTRES = layout()


def stem(i, centre, radius, begin, end, sides, skid=False):
    rng = Random(i + 4087)
    axis, a, b = (X, Y, Z) if skid else (Y, X, -Z)
    span = 0.934 if skid else rng.uniform(0.653, 0.799)
    base = rng.uniform(0.008, 0.99 - span)
    along = rng.uniform(0.785, 0.977)
    offset = rng.uniform(0.01, 0.99 - along)
    if i % 3 == 0:
        offset, along = offset + along, -along
    phase = (
        -pi / 2 + pi / sides
        if skid
        else (pi if i in (3, 4, 5, 8, 9, 10, 13, 14) else 0) + rng.uniform(-0.28, 0.28)
    )
    if not skid:
        # One region of the rolled atlas per exposed trunk. Put the seam
        # towards the middle of the pile, opposite the camera-facing side.
        if i in EXPOSED or i in (12, 13):
            tile = EXPOSED.index(i) if i in EXPOSED else i - 6
            phase = pi if tile % 2 else 0
            span = along = 0.98
            base = offset = 0.01
        else:
            tile = i % 4
        base = (base + tile % 4) / 4
        offset = (offset + tile // 4) / 2
        span /= 4
        along /= 2
    tilt = rng.uniform(-0.017, 0.017)
    taper = 0 if skid else rng.uniform(-0.024, 0.024)
    ellipse = 0 if skid else rng.uniform(-0.021, 0.021)
    steps = 2 if (tier >= 1 and i in (11, 14)) or (tier == 2 and i in (0, 5)) else 1
    rings = []
    for k in range(steps + 1):
        fraction = k / steps
        pts = []
        flat = []
        for j in range(sides):
            angle = phase + tau * j / sides
            u, v = cos(angle), sin(angle)
            r = radius * (1 + taper * (2 * fraction - 1) + ellipse * cos(2 * angle))
            if not skid:
                r *= (
                    1
                    + 0.012 * sin(3 * angle + 0.84 * i)
                    + 0.009 * cos(4 * angle + 0.24 * i)
                    + 0.008 * sin(7 * angle + 1.31 * i + 0.6 * fraction)
                )
            longitudinal = begin + (end - begin) * fraction
            if not skid:
                longitudinal += tilt * u * (1 - 1.81 * fraction) + 0.006 * v
            p = centre + axis * longitudinal + r * (a * u + b * v)
            if steps == 2 and k == 1:
                p += 0.005 * (a * sin(i) + b * cos(i))
            pts.append(p)
            cell = 2 * i + int(k == steps)
            flat.append(
                ((cell % 6 + 0.5 + 0.47 * u) / 6, (cell // 6 + 0.5 + 0.47 * v) / 6)
            )
        if k == 0:
            poly(pts[::-1], "Sapwood", flat[::-1])
        if k == steps:
            poly(pts, "Sapwood", flat)
        if rings:
            previous = rings[-1]
            for j in range(sides):
                q = (j + 1) % sides
                u0, u1 = base + span * j / sides, base + span * (j + 1) / sides
                v0, v1 = offset + (k - 1) * along / steps, offset + k * along / steps
                poly(
                    [previous[j], previous[q], pts[q], pts[j]],
                    "Skids" if skid else "Scales",
                    [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                    True,
                )
        rings.append(pts)


def stack():
    for i, p in enumerate(CENTRES):
        stem(i, p, RADII[i], NEAR[i], FAR[i], (11, 14, 17)[tier])
    n = (8, 12, 14)[tier]
    r = 0.082 / cos(pi / n)
    for i, y in enumerate((-0.503, 0.503)):
        stem(i + 15, Y * y + Z * (0.0121 + 0.082), r, -1, 1, n, True)


def surface(i, x):
    return CENTRES[i].z + sqrt(max(0, RADII[i] ** 2 - (CENTRES[i].x - x) ** 2))


def drift(points):
    poly(points, "Drift", [(p.x * 0.465 + 0.5, p.y * 0.6 + 0.5) for p in points], True)


def channels():
    # Each drift starts and ends between the saw cuts. The broadest deposits
    # rise just above the bark, with a depressed tongue at either end.
    for i in range(11, 14):
        a, b = CENTRES[i : i + 2]
        x0 = (a.x + RADII[i] + b.x - RADII[i + 1]) * 0.5
        y0 = max(NEAR[i : i + 2]) + 0.023
        y1 = min(FAR[i : i + 2]) - 0.028
        cols = (3, 4, 5)[tier]
        rows = (8, 10, 12)[tier]
        grid = []
        for row in range(rows):
            t = row / (rows - 1)
            y = y0 + t * (y1 - y0)
            taper = min(1, min(t, 1 - t) * 7) ** 0.55
            w = (0.054 + 0.054 * taper) * (
                0.95 + 0.105 * sin(13 * t + i) + 0.089 * cos(24 * t + 4 * i)
            )
            left = x0 - w * (0.937 + 0.21 * sin(12 * t + 2 * i))
            right = x0 + w * (0.893 + 0.22 * cos(19 * t + i))
            zl = surface(i, left) - 0.011
            zr = surface(i + 1, right) - 0.011
            crown = (
                max(a.z + RADII[i], b.z + RADII[i + 1])
                + 0.009
                + 0.010 * sin(17 * t + i)
                + 0.008 * cos(28 * t - 3 * i)
            )
            pts = []
            for col in range(cols):
                u = col / (cols - 1)
                x = left + (right - left) * u
                base = zl * (1 - u) + zr * u
                relief = (crown - base) * sin(pi * u) ** 0.77
                z = base + relief * taper - 0.019 * (1 - taper) * sin(pi * u)
                dy = 0.034 * sin(12 * row + 4 * col + 1.28 * i)
                if row == 0 or row == rows - 1:
                    dy *= 0.47
                pts.append(V((x, y + dy, z)))
            if grid:
                prev = grid[-1]
                for col in range(cols - 1):
                    drift([prev[col], prev[col + 1], pts[col + 1], pts[col]])
            grid.append(pts)
        # The underside at both ends is buried between adjoining logs.
        for side in (0, -1):
            edge = grid[side]
            root = V(
                (
                    x0,
                    edge[0].y + (0.043 if side == 0 else -0.043),
                    0.5 * (a.z + b.z) + 0.028,
                )
            )
            for q in range(cols - 1):
                points = [edge[q + 1], edge[q], root]
                drift(points if side == 0 else points[::-1])


def shoulders():
    # Interrupted ledges where blowing snow has survived on a shoulder.
    for i, y0, y1 in SHELVES:
        s = -1 if i in (0, 6, 11) else 1
        x0 = CENTRES[i].x
        r = RADII[i]
        n = (5, 8, 10)[tier]
        rim = []
        for j in range(n):
            theta = tau * j / n
            x = (
                x0
                + s * r * (0.22 if i > 10 else -0.116)
                + r * (0.57 + 0.13 * sin(i + 3 * theta)) * cos(theta)
            )
            y = (y0 + y1) / 2 + (y1 - y0) * 0.52 * sin(theta)
            rim.append(V((x, y, surface(i, x) - 0.018)))
        x = x0 + s * r * (0.22 if i > 10 else -0.117)
        peak = V(
            (x, y0 * 0.575 + y1 * 0.425, surface(i, x) + 0.018 + 0.004 * cos(3 * i))
        )
        for k in range(n):
            drift([rim[k - 1], rim[k], peak])


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["021", "021-medium", "021-high"].index(key)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    for part in [stack, channels, shoulders]:
        part()
        print(part.__name__, sum(len(f) - 2 for f in faces), flush=True)
    cap = int(SPEC["cap"] * (1 + tier * 0.5))
    count = sum(len(f) - 2 for f in faces)
    print("TRIS", key, count, "CAP", cap, flush=True)
    assert count <= cap
    points = [list(p) for p in verts]
    for axis in range(3):
        lo = min(p[axis] for p in points)
        hi = max(p[axis] for p in points)
        factor = (SPEC["hi"][axis] - SPEC["lo"][axis]) / (hi - lo)
        print("Fit", axis, factor)
        for p in points:
            p[axis] = SPEC["lo"][axis] + (p[axis] - lo) * factor
    response = op_create_mesh(
        {
            "name": "Alpine | Roundwood 021",
            "vertices": points,
            "faces": faces,
            "uvs": {"Saw cuts and rolled bark": uvs},
            "materials": [material(n) for n in names],
            "materialIndices": mats,
            "smooth": False,
        }
    )
    assert not response.get("zeroAreaFaces"), response
    ob = bpy.data.objects[response["name"]]
    me = ob.data
    for f, smooth in zip(me.polygons, shading):
        f.use_smooth = smooth
    me.update()
    op_clean_mesh({"object": ob.name, "triangulate": "ngons"})
    me.update()
    me.calc_loop_triangles()
    assert (
        len(me.loop_triangles) == count and min(f.area for f in me.loop_triangles) > 0
    )
    assert len(bpy.context.scene.objects) == 1 and all(
        img.packed_file for img in bpy.data.images if img.source == "FILE"
    )
    result = op_mesh_quality({"object": ob.name, "gameReady": {"triangleBudget": cap}})
    print(
        "MIF CHECK",
        result["gameReady"]["verdict"],
        [q["check"] for q in result["gameReady"]["reasons"]],
        flush=True,
    )
    assert result["gameReady"]["pass"], result["gameReady"]["reasons"]
    (TMP / (key + "-quality.json")).write_text(
        json.dumps(result, indent=1, default=str)
    )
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
