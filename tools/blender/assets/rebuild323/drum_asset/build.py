"""Ironflare #013 weathered fuel tank on hewn saddles. X is the drum axis."""

import os
import random
import sys
from math import cos, pi, sin, sqrt, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpine_asset"))
import build as kit

X, Y, Z = kit.X, kit.Y, kit.Z
face, beam, tube = kit.face, kit.beam, kit.tube
kit.TEX = Path(os.environ["TMPDIR"]) / "if-drum013-asset"
QUAD = [(0, 0), (1, 0), (1, 1), (0, 1)]
CENTER = Z * 0.6


def rad(i):
    t = (i % segments) * tau / segments - pi / 2
    return -Y * cos(t) + Z * sin(t)


def revolved(pts, m, uv, normals):
    start = len(kit.uvs)
    face(pts, m, uv=uv, smooth=True)
    for k, n in enumerate(normals):
        split[start + k] = n.normalized()


def shell():
    # Rolled straps rise from recessed edges without hidden coplanar layers.
    profile = [
        (-0.452, 0.33),
        (-0.195, 0.33),
        (-0.191, 0.343),
        (-0.149, 0.343),
        (-0.145, 0.33),
        (0.145, 0.33),
        (0.149, 0.343),
        (0.191, 0.343),
        (0.195, 0.33),
        (0.452, 0.33),
    ]
    for (a, r), (b, s) in zip(profile, profile[1:]):
        m = "pine" if b - a > 0.09 else "band" if s == r else "zinc"
        for i in range(segments):
            c, d = rad(i), rad(i + 1)
            pts = [
                CENTER + X * a + c * r,
                CENTER + X * b + c * s,
                CENTER + X * b + d * s,
                CENTER + X * a + d * r,
            ]
            u, v = (0.5 + a / 0.904, 0.5 + b / 0.904) if m == "pine" else (0, 1)
            uv = [(u, i / segments), (v, i / segments), (v, (i + 1) / segments), (u, (i + 1) / segments)]
            if m == "zinc":
                face(pts, m, uv=uv)
            else:
                revolved(pts, m, uv, [c, c, d, d])
    for side in (-1, 1):
        # The pressed shoulder turns back into the rolled rim on the outside.
        sections = [(0.452, 0.33, 0.2), (0.469, 0.341, 0.60), (0.486, 0.316, 1.62), (0.522, 0.182, 6.1)]
        for j, (a, r, ga) in enumerate(sections):
            b, s, gb = sections[j + 1] if j + 1 < len(sections) else (0.534, 0, 16)
            for i in range(segments):
                c, d = rad(i), rad(i + 1)
                pts = [
                    CENTER + side * X * a + c * r,
                    CENTER + side * X * b + c * s,
                    CENTER + side * X * b + d * s,
                    CENTER + side * X * a + d * r,
                ]
                normals = [c + side * X * ga, c + side * X * gb, d + side * X * gb, d + side * X * ga]
                if s == 0:
                    del pts[2], normals[2]
                    normals[1] = side * X
                if side < 0:
                    pts.reverse()
                    normals.reverse()
                if j == 0:
                    face(pts, "zinc", scale=0.177)
                else:
                    uv = [(0.5 + side * p.y / 0.69, 0.5 + (p.z - 0.6) / 0.69) for p in pts]
                    revolved(pts, "head", uv, normals)
    # Eight-sided cleanout. Embossed bolt locations match the hatch UV map.
    a, b = 0.525, 0.5515 if tier == 2 else 0.55775
    ring = [
        CENTER + Y * 0.112 * cos(tau * i / 8 + pi / 8) + Z * 0.112 * sin(tau * i / 8 + pi / 8)
        for i in range(8)
    ]
    for i, p in enumerate(ring):
        q = ring[i - 1]
        face([q + X * a, p + X * a, p + X * b, q + X * b], "zinc", scale=0.18)
    face(
        [p + X * b for p in ring],
        "hatch",
        X,
        [(0.5 + p.y / 0.224, 0.5 + (p.z - 0.6) / 0.224) for p in ring],
    )
    if tier == 2:
        for p in ring:
            q = CENTER + (p - CENTER) * 0.810
            tube(q + X * 0.550, q + X * 0.55775, 0.0086, "zinc", n=6, caps=(False, True), smooth=False)


def clasp(center, u, v, w, h, d):
    """Clamping blocks. The rear face beds in the support."""
    o = V(center)
    t = u.cross(v)
    points = [o + u * (x - 0.5) * w + v * (y - 0.5) * h for x, y in QUAD]
    for i, p in enumerate(points):
        q = points[i - 1]
        face([q, p, p + t * d, q + t * d], "zinc", scale=0.271)
    face([p + t * d for p in points], "clasp", uv=QUAD)


def stretcher(a, b, w, h):
    a, b = V(a), V(b)
    axis = (b - a).normalized()
    v = Z.cross(axis) * w * 0.5
    t = Z * h * 0.5
    ring = [-v - t, v - t, v + t, -v + t]
    for j, k in enumerate(ring):
        r = ring[j - 1]
        face([a + r, a + k, b + k, b + r], "oak", uv=[(0, 0.15), (1, 0.15), (1, 1.53), (0, 1.53)])


def cradle():
    dust = random.Random(730)
    for s in [-1, 1]:
        x = s * 0.38
        for sy in [-1, 1]:
            y = sy * 0.42 + 0.005
            height = 0.448 if sy < 0 else 0.479
            points = [V((x + (i - 0.5) * 0.149, y + (j - 0.5) * 0.14, 0)) for i, j in QUAD]
            for i, p in enumerate(points):
                q = points[i - 1]
                uv = [(1 - u, v) for u, v in QUAD] if sy * s > 0 else QUAD
                face([q, p, p + Z * height, q + Z * height], "post", uv=uv)
            # Small crowns of settled snow oversail the exposed cut end.
            rim = [V((p.x, p.y, height)) for p in points]
            peak = V((x + dust.uniform(-0.02, 0.02), y + 0.005, height + dust.uniform(0.039, 0.061)))
            if tier:
                mid = [p.lerp(peak, dust.uniform(0.19, 0.41)) + Z * dust.uniform(0.009, 0.025) for p in rim]
                for i, p in enumerate(rim):
                    face([rim[i - 1], p, mid[i], mid[i - 1]], "snow", scale=0.21, smooth=True)
                rim = mid
            if tier:
                for i, p in enumerate(rim):
                    face([rim[i - 1], p, peak], "snow", smooth=True, scale=0.21)
            else:
                p = peak - X * 0.027 - Z * 0.004
                q = peak + X * 0.027
                face([rim[0], rim[1], q, p], "snow", scale=0.16, smooth=True)
                face([rim[1], rim[2], q], "snow", scale=0.16, smooth=True)
                face([rim[2], rim[3], p, q], "snow", scale=0.16, smooth=True)
                face([rim[3], rim[0], p], "snow", scale=0.16, smooth=True)
            # Housed triangular bearing block follows the 45 degree tangent.
            # It spans the strap station and the lengthwise timber.
            row = [V((s * 0.145, sy * a, z)) for a, z in [(0.118, 0.245), (0.222, 0.245), (0.222, 0.355)]]
            end = [V((s * 0.417, sy * a, z)) for a, z in [(0.126, 0.245), (0.358, 0.245), (0.358, 0.512)]]
            for i, p in enumerate(row):
                q = row[i - 1]
                face(
                    [q, p, end[i], end[i - 1]],
                    "oak",
                    [-Y * sy + Z, -Z, sy * Y][i],
                    uv=[(0, 0.12), (0.41, 0.12), (0.89, 0.93), (0, 0.93)],
                )
            face(row, "oak", -s * X, ax=Y, scale=0.41)
            face(end, "oak", s * X, ax=Y, scale=0.41)
        stretcher((x, -0.415, 0.207), (x, 0.415, 0.207), 0.139, 0.098)
    stretcher((-0.38, 0.414, 0.14), (0.38, 0.414, 0.14), 0.104, 0.09)
    for a in (-0.17, 0.17):
        clasp((a, -0.32, 0.55), X, Z, 0.067, 0.071, 0.041)
        if tier:
            clasp((a, 0.32, 0.55), -X, Z, 0.067, 0.071, 0.041)
    if tier == 2:
        for a in (-0.17, 0.17):
            for s in (-1, 1):
                p = X * a + Y * s * 0.359 + Z * 0.55
                tube(p, p + Y * s * 0.013, 0.012, "zinc", n=6, caps=(False, True), smooth=False)


def tray():
    # Folded continuous rim with dark walls and a recessed bottom.
    def section(w, d, h):
        return [V((w * (x - 0.5), -0.347 + d * (y - 0.5), h)) for x, y in QUAD]

    course = [
        section(0.433, 0.283, 0),
        section(0.458, 0.316, 0.085),
        section(0.437, 0.286, 0.085),
        section(0.414, 0.264, 0.012),
    ]
    if tier:
        course.insert(1, section(0.446, 0.295, 0.072))
    for j, (a, b) in enumerate(zip(course, course[1:])):
        for i in range(4):
            face([a[i - 1], a[i], b[i], b[i - 1]], "tray" if j == 0 else "zinc", uv=QUAD)
    face(course[-1], "rubber", Z, QUAD)


def tap():
    # Collar and ribbed union on crown.
    n = [4, 10, 12][tier]
    origin = V((0.05, 0, 0))
    radii = [(0.076, 0.899), (0.076, 0.966), (0.062, 1.077)]
    if tier:
        radii = [
            (0.076, 0.899),
            (0.076, 0.971),
            (0.064, 0.977),
            (0.064, 1.04),
            (0.046, 1.044),
            (0.046, 1.081),
        ]
    rows = []
    for r, z in radii:
        rows.append(
            [origin + X * r * cos(tau * i / n) + Y * r * sin(tau * i / n) + Z * z for i in range(n)]
        )
    for j, (a, b) in enumerate(zip(rows, rows[1:])):
        for i in range(n):
            k = (i + 1) % n
            face(
                [a[i], a[k], b[k], b[i]],
                "ribbed" if j == (2 if tier else 1) else "zinc",
                uv=[(i / n, 0), ((i + 1) / n, 0), ((i + 1) / n, 1), (i / n, 1)],
                smooth=True,
            )
    face(rows[-1], "zinc", Z, scale=0.23)
    line = [
        (0.064, 0, 1.061),
        (0.248, -0.023, 1.072),

        (0.417, -0.244, 0.955),
        (0.461, -0.36, 0.774),
        (0.465, -0.387, 0.431),
    ]
    if tier:
        line = [
            (0.064, 0, 1.061),
            (0.157, -0.002, 1.073),
            (0.252, -0.034, 1.078),
            (0.334, -0.111, 1.043),
            (0.396, -0.225, 0.975),
            (0.441, -0.322, 0.842),
            (0.465, -0.383, 0.628),
            (0.465, -0.387, 0.431),
        ]
    line = list(map(V, line))
    n = [4, 6, 7][tier]
    rows = []
    normal = Z.copy()
    for i, p in enumerate(line):
        tangent = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
        v = tangent.cross(normal).normalized()
        normal = v.cross(tangent).normalized()
        rows.append([p + 0.0185 * (normal * cos(j * tau / n) + v * sin(j * tau / n)) for j in range(n)])
    kit.loft(rows, ["zinc"] + ["rubber"] * (len(rows) - 2), smooth=True, scale=0.24)
    clasp((0.437, -0.386, 0.405), Y, Z, 0.079, 0.116, 0.066)
    # Snow is banked against and behind the fitting and follows the shell.
    rng = random.Random(9230)
    rim = []
    mid = []
    peak = V((-0.025, 0.033, 0.975))
    n = [8, 17, 21][tier]
    for i in range(n):
        t = tau * i / n
        x = -0.073 + 0.195 * cos(t) * rng.uniform(0.78, 1.11)
        y = 0.031 + 0.125 * sin(t) * rng.uniform(0.72, 1.12)
        p = V((x, y, 0.6 + sqrt(0.33**2 - y**2) - (0.017 if tier == 0 else 0.010)))
        rim.append(p)
        mid.append(p.lerp(peak, 0.36) + Z * rng.uniform(0.008, 0.024))
    for i in range(n):
        if tier:
            face([rim[i - 1], rim[i], mid[i], mid[i - 1]], "snow", smooth=True, scale=0.32)
        ring = mid if tier else rim
        face([ring[i - 1], ring[i], peak], "snow", Z, smooth=True, scale=0.32)


def drum():
    global split, segments
    split = {}
    segments = [14, 18, 22][tier]
    shell()
    cradle()
    tray()
    tap()
    for material in kit.mesh.materials:
        p = material.node_tree.nodes.get("Principled BSDF")
        if material.name in ["zinc", "band", "clasp", "head", "hatch", "tray"]:
            p.inputs["Metallic"].default_value = 0.51
            p.inputs["Roughness"].default_value = 0.51
        if material.name == "pine":
            p.inputs["Roughness"].default_value = 0.435
            p.inputs["Metallic"].default_value = 0.18


def save(key):
    global tier
    tier = ["013", "013-medium", "013-high"].index(key)
    spec = kit.SPEC["013"]
    cap = spec["cap"] * (tier + 2) // 2 if tier else 699
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    kit.mesh = bpy.data.meshes.new("Horizontal storage tank")
    kit.verts = []
    kit.faces = []
    kit.attrs = []
    kit.mats = {}
    kit.uvs = []
    kit.lookup = {}
    kit.rng = random.Random(382)
    drum()
    lo, hi = map(V, (spec["lo"], spec["hi"]))
    a, b = V(map(min, zip(*kit.verts))), V(map(max, zip(*kit.verts)))
    print(key, "tris", sum(len(f) - 2 for f in kit.faces), "cap", cap, "bounds", a, b, flush=True)

    def fit(point):
        x, y, z = point
        return (
            x * hi.x / b.x if x >= 0 else x * lo.x / a.x,
            y * hi.y / b.y if y >= 0 else y * lo.y / a.y,
            z * hi.z / b.z,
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
    mesh.normals_split_custom_set([split.get(i, (0, 0, 0)) for i in range(len(mesh.loops))])
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles) <= cap
    ob = bpy.data.objects.new("Green steel storage tank", mesh)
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
