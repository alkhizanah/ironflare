"""Build the alpine saddle-notched log cabin in local metres. Run from the Ironflare root via run.sh."""

import os, sys, json
from random import Random
from pathlib import Path
from math import sin, cos, pi
import bpy
from mathutils import Vector as V

root = Path("/home/siduck/ssd/ironflare/rebuild323")
folder = root / "asset"
scratch = Path(os.environ["TMPDIR"]) / "logcabin_asset"
spec = json.loads((root / "spec.json").read_text())["020"]
Z = V((0, 0, 1))
X, Y = V((1, 0, 0)), V((0, 1, 0))
finishes = {
    "Pine": 0.82,
    "Heartwood": 0.78,
    "Trim": 0.73,
    "Gable": 0.84,
    "Door": 0.76,
    "Snow": 0.86,
    "Zinc": 0.39,
    "Iron": 0.61,
    "Glass": 0.26,
    "Sill": 0.90,
}


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    tree = m.node_tree
    b = tree.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = finishes[name]
    b.inputs["Specular IOR Level"].default_value = 0.15 if name == "Glass" else 0.28
    b.inputs["Metallic"].default_value = 0.45 if name in ("Zinc", "Iron") else 0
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


def panel(p, ax, side, out, m, uv=None):
    surface(
        [p - ax - side, p + ax - side, p + ax + side, p - ax + side], m, uv or quad(0, 0, 1, 1), out
    )


def beam(p, a, b, c, m="Trim", caps=True, skip_back=True):
    """A half-extent along the grain, across the face, and through its depth."""
    u = 0.012 + (0.38 * abs(p.x) + 0.21 * abs(p.y) + 0.34 * p.z) % 0.27
    v = 0.04 + (0.37 * abs(p.y) + 0.24 * p.z + 0.39 * p.x) % 0.58
    span = min(0.925 - u, a.length * 0.61 + 0.067)
    wide = min(0.97 - v, b.length * 1.55 + 0.06)
    uv = quad(u, v, u + span, v + wide)
    for side in [-1, 1]:
        if not (skip_back and side == -1):
            panel(p + c * side, a, b, c * side, m, uv)
        panel(p + b * side, a, c, b * side, m, uv)
        if caps:
            panel(p + a * side, b, c, a * side, m, quad(0.24, 0.37, 0.45, 0.65))


def trunk(axis, out, at, start, end, r, key, open_left=True, open_right=True, purlin=False):
    # Slightly out-of-round but continuous trunks. Each exposed cut has a different checked grain.
    sides = [6, 8, 10][tier] if purlin else [6, 8, 11][tier]
    seed = Random(key + 181)
    spin = seed.uniform(-0.107, 0.092)
    rings = []
    row = (key * 5 + int(at.z * 3)) % 12
    shade = seed.uniform(0.945, 1.006)
    for j, d in enumerate([start, end]):
        ring = []
        for i in range(sides):
            rng = Random(key * 39 + i + 117)
            t = 2 * pi * i / sides + spin
            x, z = cos(t), sin(t)
            radius = r * rng.uniform(0.955, 1.03)
            u = 0.5 + d / (8.61 if abs(axis.y) > 0.1 else 7.12)
            if key % 3 == 0:
                u = 1 - u
            v = (row + 0.50 + 0.461 * z) / 12
            # Each end is sawn at a slight angle and shifted to account for the saddle below it.
            q = d + 0.015 * cos(t + key + j) + 0.007 * sin(3 * t + j)
            pt = at + axis * q + out * x * radius + Z * z * r * shade * (1.12 if sides == 6 else 1)
            ring.append((pt, (u, v), (x, z)))
        rings.append(ring)
    for i in range(sides):
        j = (i + 1) % sides
        pts, uv, _ = zip(rings[0][i], rings[0][j], rings[1][j], rings[1][i])
        normal = (pts[0] + pts[1]) * 0.5 - at - start * axis
        surface(pts, "Pine", uv, normal, True, key)
    for j, on in enumerate((open_left, open_right)):
        if on:
            tile = (key * 9 + j * 7) % 16
            pts, _, xz = zip(*rings[j])
            uv = [((tile % 4 + 0.5 + 0.462 * x) / 4, (tile // 4 + 0.5 + 0.462 * z) / 4) for x, z in xz]
            surface(pts, "Heartwood", uv, axis * (j * 2 - 1), False, key)


def walls():
    # Front/rear courses sit half a diameter above the crossing side courses.
    for side, (axis, out, base, span) in enumerate(
        ((X, -Y, 3.32, 2.70), (X, Y, 3.32, 2.70), (Y, -X, 2.70, 3.32), (Y, X, 2.70, 3.32))
    ):
        for j in range(7):
            key = side * 10 + j + 3
            rnd = Random(966 + key)
            z = (0.419 if side < 2 else 0.197) + 0.462 * j
            at = out * (base + rnd.uniform(-0.012, 0.012)) + Z * (z + rnd.uniform(-0.008, 0.008))
            radius = rnd.uniform(0.258, 0.269)
            a = -span - (0.353 if (side + j) % 2 else 0.562) - rnd.uniform(-0.032, 0.049)
            b = span + (0.57 if (j + side) % 2 else 0.365) + rnd.uniform(-0.018, 0.047)
            opening = None
            if side == 0 and j < 5:
                opening = (-0.78, 0.78)
            if side == 1 and 2 <= j <= 4:
                opening = (-0.743, 0.743)
            if side == 3 and 3 <= j <= 5:
                opening = (-1.63, -0.05)
            if opening:
                trunk(axis, out, at, a, opening[0], radius, key, True, False)
                trunk(axis, out, at, opening[1], b, radius, key, False, True)
            else:
                trunk(axis, out, at, a, b, radius, key)
        # The recessed wall behind the notches also seals the narrow gap under the rafters.
        panel(out * (base - 0.085) + Z * 1.787, axis * span, Z * 1.675, out, "Gable")
    for sign in (-1, 1):
        p = Y * sign * 3.315
        surface(
            [p - X * 3.02 + Z * 3.29, p + X * 3.02 + Z * 3.29, p + Z * 6.33],
            "Gable",
            [(0, 0), (1, 0), (0.5, 1)],
            Y * sign,
        )
        beam(Y * sign * 3.411 + Z * 3.416, X * 2.99, Z * 0.114, Y * sign * 0.121)
        beam(X * sign * 2.711 + Z * 3.298, Y * 3.57, Z * 0.154, X * sign * 0.152)
        # Bottom fillet beneath the shadowed eaves.
        if tier:
            beam(Y * sign * 3.459 + Z * 3.532, X * 2.85, Z * 0.039, Y * sign * 0.091)
    for j, x in enumerate((-2.86, -2.06, -0.79, 0, 0.79, 2.06, 2.86)):
        r = 0.157 if x == 0 else 0.142
        trunk(
            Y, X, X * x + Z * (6.163 - abs(x) * 0.993 - r * 1.24), -4.163, 4.163, r, 50 + j, purlin=True
        )


def foundation():
    x, y, z = 2.993, 3.574, 0.164
    low = spec["lo"][2]
    h = (z - low) / 2
    for i in (-1, 1):
        panel(X * i * x + Z * (z - h), Y * y, Z * h, X * i, "Sill", quad(0.02, 0.03, 2.51, 1.014))
        panel(Y * i * y + Z * (z - h), X * x, Z * h, Y * i, "Sill", quad(0.02, 0.03, 2.11, 1.014))
    panel(Z * z, X * x, Y * y, Z, "Sill", quad(0, 0, 2, 3))
    # Buried pads support the two opposite projecting corners on a slope.
    for a, b in ((-3.17, -3.744), (2.972, 3.759)):
        extent = X * 0.34
        depth = Y * 0.39
        for sign in (-1, 1):
            panel(
                X * a + Y * b + sign * extent + Z * (low - 0.026) * 0.5,
                depth,
                Z * ((-low - 0.026) * 0.5),
                X * sign,
                "Sill",
                quad(0, 0, 0.27, 0.84),
            )
            panel(
                X * a + Y * b + sign * depth + Z * (low - 0.026) * 0.5,
                extent,
                Z * ((-low - 0.026) * 0.5),
                Y * sign,
                "Sill",
                quad(0, 0, 0.27, 0.84),
            )
        panel(X * a + Y * b - Z * 0.026, extent, depth, Z, "Sill", quad(0, 0, 0.27, 0.68))


def entrance():
    panel(-Y * 3.453 + Z * 1.30, X * 0.697, Z * 1.147, -Y, "Door")
    for s in (-1, 1):
        beam(X * 0.766 * s - Y * 3.447 + Z * 1.323, Z * 1.185, X * 0.101, -Y * 0.179, caps=False)
    beam(-Y * 3.474 + Z * 2.546, X * 1.013, Z * 0.124, -Y * 0.206)
    for z in (0.658, 1.958):
        beam(-Y * 3.491 + Z * z, X * 0.638, Z * 0.061, -Y * 0.034)
        beam(-X * 0.605 - Y * 3.549 + Z * z, Z * 0.122, X * 0.05, -Y * 0.037, "Iron")
        beam(-X * 0.418 - Y * 3.546 + Z * z, X * 0.183, Z * 0.03, -Y * 0.015, "Iron", False)
        if tier:
            for x in (-0.556, -0.332, 0.067, 0.53):
                fastener(X * x - Y * 3.565 + Z * z, -Y, 0.019)
    beam(X * 0.526 - Y * 3.49 + Z * 1.304, Z * 0.158, X * 0.058, -Y * 0.033, "Iron")
    beam(X * 0.434 - Y * 3.567 + Z * 1.304, X * 0.141, Z * 0.024, -Y * 0.021, "Iron")
    beam(X * 0.535 - Y * 3.53 + Z * 1.304, Y * 0.052, X * 0.033, Z * 0.033, "Iron", True, False)
    if tier:
        beam(-Y * 3.601 + Z * 2.429, X * 0.854, Z * 0.024, -Y * 0.045, "Iron")
    if tier == 2:
        for x in (-0.594, 0.52):
            for z in (0.571, 0.746, 1.871, 2.045) if x < 0 else (1.216, 1.396):
                fastener(X * x - Y * (3.595 if x < 0 else 3.524) + Z * z, -Y, 0.022)
        for x in (-0.69, 0.69):
            beam(X * x - Y * 3.626 + Z * 1.308, Z * 1.154, X * 0.023, -Y * 0.021)


def fastener(p, out, r):
    axis = out.cross(Z)
    pts = [p + (axis * cos(i * pi / 3) + Z * sin(i * pi / 3)) * r for i in range(6)]
    surface(
        pts,
        "Iron",
        [(0.5 + 0.35 * cos(i * pi / 3), 0.5 + 0.35 * sin(i * pi / 3)) for i in range(6)],
        out,
    )


def window(right):
    out, axis, base, offset, w, z = (
        (X, Y, 2.70, -0.84, 0.703, 1.879) if right else (Y, -X, 3.32, 0, 0.658, 1.88)
    )
    h = 0.563
    p = out * base + axis * offset + Z * z
    panel(p + out * 0.10, axis * (w + 0.03), Z * (h + 0.054), out, "Glass")
    for s in (-1, 1):
        beam(
            p + axis * s * (w + 0.044) + out * 0.128,
            Z * (h + 0.042),
            axis * 0.078,
            out * 0.167,
            caps=False,
        )
        t = 0.205 if s < 0 else 0.166
        beam(p + Z * s * (h + 0.085) + out * 0.149, axis * (w + 0.197), Z * 0.09, out * t)
        if tier:
            beam(p + axis * s * (w - 0.031) + out * 0.166, Z * h, axis * 0.018, out * 0.057, caps=False)
            beam(p + Z * s * (h - 0.019) + out * 0.159, axis * w, Z * 0.02, out * 0.049, caps=False)
        if tier == 2:
            for t in (-1, 1):
                fastener(
                    p + out * (0.358 if s < 0 else 0.319) + Z * s * (h + 0.085) + axis * t * (w + 0.08),
                    out,
                    0.022,
                )
    beam(p + out * 0.193, Z * h, axis * 0.04, out * 0.071, caps=False)
    beam(p + out * 0.174, axis * w, Z * 0.039, out * 0.059, caps=False)


def roof():
    for side in (-1, 1):
        eave = X * side * 3.579 + Z * 2.835
        ridge = Z * 6.389
        rafter = (ridge - eave) * 0.5
        up = V((side * 0.705, 0, 0.709))
        middle = (ridge + eave) * 0.5
        beam(middle, Y * 4.154, rafter, up * 0.102, "Gable", True, False)
        beam(eave - up * 0.028, Y * 4.191, Z * 0.104, X * side * 0.099, "Trim", True, False)
        beam(eave + Z * 0.084 + X * side * 0.082, Y * 4.223, Z * 0.049, X * side * 0.043, "Zinc")
        for end in (-1, 1):
            p = middle + end * 4.147 * Y
            beam(p - up * 0.036, rafter * 1.009, up * 0.129, end * Y * 0.086, "Trim", True, False)
            beam(p + up * 0.091, rafter * 1.011, up * 0.029, end * Y * 0.106, "Zinc")
            if tier:
                beam(p + end * Y * 0.087 - up * 0.119, rafter, up * 0.037, end * Y * 0.034, "Trim")
            if tier == 2:
                beam(
                    p - end * Y * 0.113 - up * 0.169,
                    rafter * 0.98,
                    up * 0.058,
                    end * Y * 0.069,
                    "Trim",
                    True,
                    False,
                )
        # The icicles taper independently along the two verge flashings.
        for j, y in enumerate(
            [-4.124, -3.58, -2.73, -1.29, 0.32, 2.67, 3.96, -3.46, 0.86, 2.794, 3.88, -0.91][
                : [7, 10, 12][tier]
            ]
        ):
            rng = Random(923 + side * 25 + j)
            p = eave + X * side * 0.103 + Z * 0.064 + Y * (side * y)
            dia = rng.uniform(0.015, 0.037)
            tip = p - Z * rng.uniform(0.14, 0.51) + Y * 0.016
            n = [3, 4, 5][tier]
            vs = [p + dia * (cos(2 * pi * i / n) * X + sin(2 * pi * i / n) * Y) for i in range(n)]
            for i, a in enumerate(vs):
                surface(
                    [a, vs[(i + 1) % n], tip],
                    "Zinc" if i % 3 else "Snow",
                    [(0, 0), (0.2, 0), (0.1, 0.84)],
                    a - p,
                )
    # The ridge shoe projects slightly farther than the barge boards.
    beam(Z * 6.561, Y * 4.30993, X * 0.225, Z * 0.089, "Trim", True, False)


def snowpack():
    n = [5, 9, 13][tier]
    row = []
    for j in range(n + 1):
        y = -4.284 + 8.568 * j / n
        profile = []
        for sign in (-1, 1):
            rng = Random(692 + sign + 231 * j)
            edge = 0.058 if j in (0, n) else 0
            dx = rng.uniform(-0.028, 0.01) - edge * 0.36
            dz = rng.uniform(-0.026, 0.034) - edge
            line = [
                (3.59, 2.95 + dz),
                (3.698 + dx, 3.038 + dz),
                (3.665 + dx, 3.192 + dz),
                (3.464 + dx, 3.418 + dz),
            ]
            if tier:
                line.append((2.62 + dx, 4.261 + dz))
            if tier == 2:
                line.append((1.29 + dx, 5.583 + dz))
            line.append((0.31, 6.671 + dz))
            if tier:
                line.append((0.145, 6.819 + dz * 0.68))
            pts = [V((sign * x, y, z)) for x, z in line]
            if not j or j == n:
                for m, v in enumerate(pts):
                    v.y -= (-1 if not j else 1) * (0.061 if m < 2 else rng.uniform(0.007, 0.034))
            if sign < 0:
                profile.extend(pts)
                profile.append(V((0, y, 6.932 + rng.uniform(-0.04, 0.02) - edge)))
            else:
                profile.extend(pts[::-1])
        row.append(profile)
    # Hold the exact surveyed eaves and crown, even where the wind strips away surface snow.
    for s in (-1, 1):
        row[2 if s < 0 else n - 1][1 if s < 0 else -2].x = spec["hi"][0] * s
    row[n // 2][len(profile) // 2].z = spec["hi"][2]

    def cap(pts, normal):
        surface(pts, "Snow", [(v.y / 8.62 + 0.5, v.x / 7.6 + 0.5) for v in pts], normal, True)

    for j in range(n):
        for i in range(len(profile) - 1):
            p, q = row[j][i : i + 2]
            normal = V((p.x / 3.55, 0, 0.63))
            cap([p, q, row[j + 1][i + 1], row[j + 1][i]], normal)
    for side, v in [(-1, row[0]), (1, row[-1])]:
        middle = len(v) // 2
        for pts in [v[: middle + 1], v[middle:]]:
            pts = list(pts)
            peak = V((0, side * 4.25, 6.475))
            pts += [peak] if pts[-1].x == 0 else []
            if pts[0].x == 0:
                pts.insert(0, peak)
            surface(pts, "Snow", [(0.5 + p.x * 0.24, p.z * 0.3) for p in pts], Y * side)


def drift():
    n = [8, 12, 15][tier]
    rows = []
    for i in range(n + 1):
        t = i / n
        q = Random(i + 181)
        y = -2.53 + 5.013 * t
        h = (0.53 + 0.125 * cos(t * 9.8) + q.uniform(-0.079, 0.061)) * sin(pi * t) ** 0.71
        w = 0.11 + 0.55 * sin(pi * t) ** 0.62
        rows.append(
            [
                V((-2.77, y, 0.027 + h)),
                V((-2.943 - w * 0.24, y + q.uniform(-0.028, 0.031), 0.013 + h * 0.75)),
                V((-2.96 - w, y + q.uniform(-0.091, 0.086), 0)),
            ]
        )
    for a, b in zip(rows, rows[1:]):
        for i in range(2):
            pts = [a[i], b[i], b[i + 1], a[i + 1]]
            surface(pts, "Snow", [(p.y * 0.22, p.x * 0.26) for p in pts], Z - X, True)


def cabin():
    foundation()
    walls()
    entrance()
    window(False)
    window(True)
    roof()
    snowpack()
    drift()


def main(name):
    global mesh, vertices, uvs, info, faces, index, slots, tier
    tier = ["020", "020-medium", "020-high"].index(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    mesh = bpy.data.meshes.new("Saddle-notched cabin")
    vertices = []
    uvs = []
    info = []
    faces = []
    index = {}
    slots = {m: material(m) for m in finishes}
    cabin()
    mesh.from_pydata(vertices, [], faces)
    assert not mesh.validate(verbose=True)
    uv = mesh.uv_layers.new(name="Saddle-notched cabin")
    uv.data.foreach_set("uv", [v for pair in uvs for v in pair])
    for p, (m, smooth) in zip(mesh.polygons, info):
        p.material_index = m
        p.use_smooth = smooth
    mesh.update()
    mesh.calc_loop_triangles()
    cap = int(spec["cap"] * (1 + 0.5 * tier))
    print(name, len(mesh.loop_triangles), "cap", cap, flush=True)
    assert len(mesh.loop_triangles) <= cap
    obj = bpy.data.objects.new("Saddle-notched cabin", mesh)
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
